"""Detail-Auswertung der spark-Metadaten: Zeitreihen (metrics), Speicher, Welt-Regeln, Datapacks,
Netzwerk, Ping und Hinweise fuer genauere Folge-Messungen.
Alle Funktionen fuellen einen Report (Abschnitte mit (Stufe, Text)) und die Empfehlungsliste."""
import math
import re

TB = ("▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")


def series(s):
    """Serie {start_timestamp_ms, timestamp_deltas_ms, values} -> [(t_ms, wert)]."""
    if not s or not s.get("values"):
        return []
    t, out = s.get("start_timestamp_ms", 0), []
    deltas = s.get("timestamp_deltas_ms") or []
    for i, v in enumerate(s["values"]):
        t += deltas[i] if i < len(deltas) else 0
        out.append((t, v))
    return out


def spark(vals, width=60):
    vals = list(vals)
    if not vals:
        return ""
    if len(vals) > width:  # Mittelwerte je Behaelter
        step = len(vals) / width
        vals = [sum(vals[int(i * step):max(int((i + 1) * step), int(i * step) + 1)]) /
                len(vals[int(i * step):max(int((i + 1) * step), int(i * step) + 1)]) for i in range(width)]
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        return TB[3] * len(vals)
    return "".join(TB[min(7, int((v - lo) / (hi - lo) * 8))] for v in vals)


def percentile(vals, p):
    v = sorted(vals)
    if not v:
        return 0.0
    k = (len(v) - 1) * p / 100
    f = math.floor(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def pearson(xs, ys):
    n = min(len(xs), len(ys))
    if n < 5:
        return 0.0
    xs, ys = xs[:n], ys[:n]
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0


def slope_per_hour(pts):
    """Lineare Regression (Wert pro Stunde) ueber [(t_ms, v)]."""
    if len(pts) < 5:
        return 0.0
    t0 = pts[0][0]
    xs = [(t - t0) / 3.6e6 for t, _ in pts]
    ys = [v for _, v in pts]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0


def resample(pts, times):
    """Nearest-neighbour-Werte von pts zu den Zeitpunkten times."""
    if not pts:
        return []
    out, j = [], 0
    for t in times:
        while j + 1 < len(pts) and abs(pts[j + 1][0] - t) <= abs(pts[j][0] - t):
            j += 1
        out.append(pts[j][1])
    return out


def gb(b):
    return b / 1024 ** 3


def mb(b):
    return b / 1024 ** 2


# ---------------------------------------------------------------------------
# 1. Zeitreihen
# ---------------------------------------------------------------------------
def analyse_metrics(md, rep, tips, m, healthy=False):
    mt = md.get("metrics") or {}
    if not mt:
        return
    ps = md.get("platform_statistics") or {}
    sec = rep.section("Zeitreihen im Detail (spark-Metriken)")
    tick = series(mt.get("tick_duration"))
    tps = series(mt.get("tps"))
    wi = series(mt.get("world_info"))
    span = (tick or tps or [(0, 0)])
    mins = (span[-1][0] - span[0][0]) / 60000 if len(span) > 1 else 0
    if mins:
        sec.append(("TEXT", f"Messzeitraum der Metriken: {mins:.1f} Minuten, {len(tick) or len(tps)} Messpunkte."))

    # Tick-Dauer
    if tick:
        med = [v["median"] for _, v in tick]
        p95 = [v["percentile95"] for _, v in tick]
        mx = [v["max"] for _, v in tick]
        sec.append(("TEXT", "Tick-Dauer (Median)  " + spark(med) + f"  {min(med):.1f}-{max(med):.1f} ms"))
        sec.append(("TEXT", "Tick-Dauer (95 %)     " + spark(p95) + f"  bis {max(p95):.1f} ms"))
        over50 = sum(1 for v in p95 if v > 50)
        m["tick_p95_max"], m["tick_max"] = max(p95), max(mx)
        m["tick_median_mean"] = sum(med) / len(med)
        txt = (f"Mittlerer Tick {sum(med) / len(med):.1f} ms (Budget 50 ms = {100 * sum(med) / len(med) / 50:.0f} %), "
               f"95-%-Wert im Mittel {sum(p95) / len(p95):.1f} ms, schlimmster Einzeltick {max(mx):.0f} ms.")
        if over50:
            sec.append(("WARNUNG", txt + f" In {over50} von {len(p95)} Messpunkten ({100 * over50 / len(p95):.0f} %) lag der 95-%-Wert ueber 50 ms."))
            tips.append("Tick-Dauer liegt zeitweise ueber 50 ms - Hotspots unter 'Wo geht die Zeit hin?' zuerst bearbeiten.")
        else:
            sec.append(("OK", txt))
        spikes = [(t, v["max"]) for t, v in tick if v["max"] > 100]
        if spikes:
            worst = max(spikes, key=lambda x: x[1])
            sec.append(("WARNUNG", f"{len(spikes)} Lagspitzen > 100 ms (schlimmste {worst[1]:.0f} ms um {_clock(worst[0])}). "
                                   f"Einzelne Spitzen verschwinden im Durchschnitt: /spark tickmonitor und danach "
                                   f"/spark profiler start --only-ticks-over {max(50, int(min(150, worst[1] / 3)))} einsetzen."))
            m["spitzen"] = len(spikes)
    # TPS
    if tps:
        v = [x for _, x in tps]
        low = sum(1 for x in v if x < 19.5)
        sec.append(("TEXT", "TPS                   " + spark(v) + f"  min {min(v):.1f}, Mittel {sum(v) / len(v):.2f}"))
        if low:
            sec.append(("WARNUNG", f"TPS lag in {100 * low / len(v):.0f} % der Messpunkte unter 19,5 (Minimum {min(v):.1f})."))
    # CPU
    cp, cs = series(mt.get("cpu_usage_process")), series(mt.get("cpu_usage_system"))
    if cp:
        v = [x * 100 for _, x in cp]
        sec.append(("TEXT", "CPU Prozess           " + spark(v) + f"  Mittel {sum(v) / len(v):.0f} %, max {max(v):.0f} %"))
        if cs:
            vs = [x * 100 for _, x in cs]
            if sum(vs) / len(vs) - sum(v) / len(v) > 30:
                sec.append(("WARNUNG", f"System-CPU ({sum(vs) / len(vs):.0f} %) liegt deutlich ueber der Server-CPU ({sum(v) / len(v):.0f} %): "
                                       "andere Prozesse/VMs auf demselben Host konkurrieren um die CPU."))
                tips.append("Andere CPU-Verbraucher auf dem Host beenden oder dem Server eigene Kerne zuweisen (CPU-Pinning/-Affinitaet).")
    # Heap-Verlauf
    hp = series(mt.get("memory_usage_heap"))
    if hp:
        used = [v["used"] for _, v in hp]
        maxh = max((v["max"] for _, v in hp), default=0) or max(used)
        sec.append(("TEXT", "Heap belegt          " + spark([u / 1024 ** 3 for u in used]) +
                    f"  {gb(min(used)):.1f}-{gb(max(used)):.1f} GB von {gb(maxh):.1f} GB"))
        # lokale Minima = Stand nach GC; steigende Minima = Speicherleck
        mins_pts = [(hp[i][0], used[i]) for i in range(1, len(hp) - 1) if used[i] <= used[i - 1] and used[i] <= used[i + 1]]
        span_h = (hp[-1][0] - hp[0][0]) / 3.6e6
        if len(mins_pts) >= 5 and span_h >= 0.25:
            sl = slope_per_hour(mins_pts)
            if sl > 0.05 * maxh:
                sec.append(("WARNUNG", f"Heap nach GC waechst um {mb(sl):.0f} MB pro Stunde (Minima steigen) - moegliches Speicherleck. "
                                       "Mit /spark heapsummary die groessten Objekte pruefen (Plugin-Caches, Entities, Chunks)."))
                tips.append("Heap-Minima steigen: /spark heapsummary ausfuehren und Speicherfresser identifizieren (moegliches Leck).")
            else:
                sec.append(("OK", f"Heap-Minima stabil ({mb(sl):+.0f} MB/h) - kein Hinweis auf ein Speicherleck."))
        if max(used) > 0.92 * maxh:
            sec.append(("WARNUNG", f"Heap erreichte {100 * max(used) / maxh:.0f} % des Maximums - GC-Druck/OutOfMemory-Gefahr. Heap erhoehen oder Speicherfresser reduzieren."))
            tips.append("Heap fast voll: Speicherverbrauch senken (view-distance, Plugins) oder -Xmx erhoehen.")
    nh = series(mt.get("memory_usage_non_heap"))
    if nh and len(nh) >= 5:
        sl = slope_per_hour([(t, v["used"]) for t, v in nh])
        if sl > 50 * 1024 ** 2 and (nh[-1][0] - nh[0][0]) > 15 * 60000:
            sec.append(("WARNUNG", f"Nicht-Heap-Speicher (Metaspace/Code-Cache) waechst um {mb(sl):.0f} MB/h - Klassen-Leck (Plugin-Reloads?)."))
    # Allokationsrate
    al = series(mt.get("memory_allocation"))
    if al:
        v = [x for _, x in al]
        mean, p95 = sum(v) / len(v), percentile(v, 95)
        txt = f"Speicher-Allokation: Mittel {mb(mean):.0f} MB/s, 95 % {mb(p95):.0f} MB/s, Spitze {mb(max(v)):.0f} MB/s"
        pools = (ps.get("memory") or {}).get("pools") or []
        eden = next((p for p in pools if "eden" in p["name"].lower() or "young" in p["name"].lower()), None)
        if eden and eden["usage"].get("committed") and mean:
            txt += f" - bei {gb(eden['usage']['committed']):.1f} GB Eden-Groesse etwa alle {eden['usage']['committed'] / mean:.0f} s ein Young-GC"
        m["alloc_mean_mb"] = mb(mean)
        if mean > 600 * 1024 ** 2:
            sec.append(("WARNUNG", txt + ". Sehr hohe Allokationsrate erzeugt GC-Druck; mit /spark profiler start --alloc den Verursacher suchen."))
            tips.append("Hohe Speicher-Allokationsrate: /spark profiler start --alloc ausfuehren und die Allokations-Hotspots beheben.")
        else:
            sec.append(("OK", txt + "."))
    # Welt-Entwicklung
    if wi:
        pl = [v["players"] for _, v in wi]
        en = [v["entities"] for _, v in wi]
        te = [v["tile_entities"] for _, v in wi]
        ch = [v["chunks"] for _, v in wi]
        sec.append(("TEXT", f"Welt: Spieler {min(pl)}-{max(pl)}, Entities {min(en)}-{max(en)}, Tile-Entities {min(te)}-{max(te)}, Chunks {min(ch)}-{max(ch)}."))
        if max(ch) and max(te) / max(ch) > 20:
            sec.append(("WARNUNG", f"{max(te)} Tile-Entities auf {max(ch)} Chunks = {max(te) / max(ch):.0f} pro Chunk (Truhen, Trichter, Schilder, Spawner). "
                                   "Viele Tile-Entities kosten Tick-Zeit (besonders Trichter) und Speicher - dichte Lager/Sortieranlagen pruefen."))
            tips.append("Tile-Entity-Dichte hoch: Trichter/Truhen-Farmen reduzieren, Hopper-Optionen (Paper) nutzen.")
        if max(ch) and max(en) / max(ch) > 25:
            sec.append(("WARNUNG", f"{max(en) / max(ch):.0f} Entities pro Chunk im Schnitt - Mob-/Item-Farmen begrenzen."))
        sl_e = slope_per_hour([(t, v["entities"]) for t, v in wi])
        if (wi[-1][0] - wi[0][0]) > 15 * 60000 and sl_e > 0.2 * max(en, default=1):
            sec.append(("WARNUNG", f"Entity-Zahl waechst um {sl_e:.0f} pro Stunde - nicht entfernte Items/Mobs sammeln sich an (Despawn-Einstellungen/Farmen)."))
        # Zusammenhang Tick-Dauer <-> Welt
        if tick and len(tick) >= 8:
            tt = [t for t, _ in tick]
            med = [v["median"] for _, v in tick]
            for name, pts in (("Spielerzahl", [(t, v["players"]) for t, v in wi]), ("Entities", [(t, v["entities"]) for t, v in wi]),
                              ("Chunks", [(t, v["chunks"]) for t, v in wi])):
                r = pearson(med, resample(pts, tt))
                if abs(r) > 0.7:
                    sec.append(("TEXT", f"Zusammenhang: Tick-Dauer folgt {name} (r = {r:+.2f})."))
    # Ping
    pg = series(mt.get("player_ping"))
    if pg:
        med = [v["median"] for _, v in pg]
        p95 = [v["percentile95"] for _, v in pg]
        if max(p95) > 0:
            lvl = "WARNUNG" if sum(med) / len(med) > 150 else "OK"
            sec.append((lvl, f"Spieler-Ping: Median im Mittel {sum(med) / len(med):.0f} ms, 95 % bis {max(p95):.0f} ms"
                             + (" - hohe Latenz liegt meist am Netzwerk/Standort, nicht an der Server-Leistung." if lvl == "WARNUNG" else ".")))
    if len(sec) <= 1:
        sec.append(("TEXT", "Keine Zeitreihen im Profil."))


def _clock(ms):
    import datetime
    return datetime.datetime.fromtimestamp(ms / 1000).strftime("%H:%M:%S")


# ---------------------------------------------------------------------------
# 2. Speicherbereiche, Netzwerk, JVM
# ---------------------------------------------------------------------------
def analyse_memory_net(md, rep, tips):
    ps = md.get("platform_statistics") or {}
    ss = md.get("system_statistics") or {}
    out = []
    pools = (ps.get("memory") or {}).get("pools") or []
    for p in pools:
        u, cu = p.get("usage") or {}, p.get("collection_usage") or {}
        if u.get("committed"):
            txt = f"{p['name']}: belegt {mb(u['used']):.0f} MB von {mb(u['committed']):.0f} MB reserviert"
            if cu.get("used"):
                txt += f", nach letztem GC {mb(cu['used']):.0f} MB"
            if "old" in p["name"].lower() and u.get("max", 0) > 0 and cu.get("used"):
                live = cu["used"] / u["max"]
                txt += f" (Live-Daten = {100 * live:.0f} % des Max-Heaps)"
                if live > 0.7:
                    out.append(("WARNUNG", txt + " - zu hoch, der GC hat kaum Luft; Heap erhoehen oder Verbrauch senken."))
                    tips.append("Live-Daten im Old Gen > 70 % des Heaps: Heap erhoehen oder Speicherfresser reduzieren.")
                    continue
            out.append(("TEXT", txt + "."))
    nh = (ps.get("memory") or {}).get("non_heap") or {}
    if nh.get("used"):
        out.append(("TEXT", f"Nicht-Heap (Metaspace, Code-Cache): {mb(nh['used']):.0f} MB."))
    am = (ps.get("memory") or {}).get("alloc_bps_last1m")
    if am and am.get("mean"):
        out.append(("TEXT", f"Allokationsrate letzte Minute: Mittel {mb(am['mean']):.0f} MB/s, 95 % {mb(am['percentile95']):.0f} MB/s."))
    jvm = ss.get("jvm") or {}
    if jvm.get("name"):
        txt = f"JVM: {jvm['name']} {jvm.get('version', '')} ({jvm.get('vendor', '')})."
        if re.search(r"openj9|dalvik|hotspot.*client", jvm["name"], re.I):
            out.append(("WARNUNG", txt + " Nicht-HotSpot-JVM - viele Minecraft-Flags/Optimierungen sind darauf nicht getestet."))
        else:
            out.append(("TEXT", txt))
    om = ps.get("online_mode")
    if om == 1:
        out.append(("WARNUNG", "online-mode ist AUS (Offline-Modus): Spieler-Konten werden nicht geprueft. Nur hinter einem authentifizierenden Proxy (Velocity/BungeeCord) oder mit Auth-Plugin betreiben."))
    elif om == 2:
        out.append(("OK", "online-mode ist AN (Spieler-Konten werden bei Mojang geprueft)."))
    for name, ni in (ss.get("net") or {}).items():
        if name == "lo" or not ni:
            continue
        rx, tx = (ni.get("rx_bytes_per_second") or {}), (ni.get("tx_bytes_per_second") or {})
        if rx.get("max") or tx.get("max"):
            txt = (f"Netzwerk {name}: Senden Mittel {tx.get('mean', 0) / 1024:.0f} KB/s (max {tx.get('max', 0) / 1024:.0f} KB/s), "
                   f"Empfangen Mittel {rx.get('mean', 0) / 1024:.0f} KB/s (max {rx.get('max', 0) / 1024:.0f} KB/s).")
            if tx.get("max", 0) > 60 * 1024 ** 2:
                out.append(("WARNUNG", txt + " Sehr hoher Durchsatz - Bandbreite/Chunk-Sendeleistung pruefen (view-distance, max-chunk-send-rate)."))
            else:
                out.append(("TEXT", txt))
    if out:
        sec = rep.section("Speicherbereiche, JVM und Netzwerk")
        for x in out:
            sec.append(x)


# ---------------------------------------------------------------------------
# 3. Gamerules und Datapacks
# ---------------------------------------------------------------------------
GAMERULE_HINTS = {
    "random_tick_speed": ("hoch", lambda v: _f(v) > 3, "Hoeheres random_tick_speed erhoeht die Last (Pflanzen, Gras, Feuer) stark."),
    "randomTickSpeed": ("hoch", lambda v: _f(v) > 3, "Hoeheres randomTickSpeed erhoeht die Last (Pflanzen, Gras, Feuer) stark."),
    "max_entity_cramming": ("mittel", lambda v: _f(v) == 0 or _f(v) > 24, "0 oder hohe Werte schalten das Cramming-Limit ab - Entity-Haufen (Lagmaschinen) werden nicht mehr begrenzt."),
    "maxEntityCramming": ("mittel", lambda v: _f(v) == 0 or _f(v) > 24, "0 oder hohe Werte schalten das Cramming-Limit ab."),
    "fire_spread_radius_around_player": ("niedrig", lambda v: _f(v) > 128, "Sehr grosser Feuer-Ausbreitungsradius."),
    "command_block_output": ("niedrig", lambda v: str(v).lower() == "true", "Befehlsblock-Ausgaben werden in den Chat/Log geschrieben - bei vielen Befehlsbloecken Log-Spam (auf false setzen)."),
    "commandBlockOutput": ("niedrig", lambda v: str(v).lower() == "true", "Befehlsblock-Ausgaben werden in den Chat/Log geschrieben - bei vielen Befehlsbloecken Log-Spam (auf false setzen)."),
    "log_admin_commands": ("niedrig", lambda v: str(v).lower() == "true", "Jeder Admin-Befehl wird protokolliert - bei Skripten/Plugins Log-Spam."),
    "logAdminCommands": ("niedrig", lambda v: str(v).lower() == "true", "Jeder Admin-Befehl wird protokolliert."),
    "send_command_feedback": ("niedrig", lambda v: str(v).lower() == "true", "Befehls-Rueckmeldungen an Spieler - bei Plugins/Skripten mit vielen Befehlen abschaltbar."),
    "max_command_forks": ("niedrig", lambda v: _f(v) > 65536, "Sehr hohes max_command_forks kann Datapack-Schleifen zu Lag-Maschinen machen."),
    "max_command_chain_length": ("niedrig", lambda v: _f(v) > 65536, "Sehr hohes Befehlsketten-Limit: Schleifen in Funktionen koennen den Tick blockieren."),
    "maxCommandChainLength": ("niedrig", lambda v: _f(v) > 65536, "Sehr hohes Befehlsketten-Limit."),
    "spawn_chunk_radius": ("mittel", lambda v: _f(v) > 2, "Grosser Spawn-Chunk-Radius haelt viele Chunks dauerhaft geladen und tickend."),
    "spawnChunkRadius": ("mittel", lambda v: _f(v) > 2, "Grosser Spawn-Chunk-Radius haelt viele Chunks dauerhaft geladen."),
    "spectators_generate_chunks": ("niedrig", lambda v: str(v).lower() == "true", "Zuschauer erzeugen neue Chunks - fuer Lag-Vermeidung auf false stellen (Chunk-Generierung ist teuer)."),
    "spectatorsGenerateChunks": ("niedrig", lambda v: str(v).lower() == "true", "Zuschauer erzeugen neue Chunks - fuer Lag-Vermeidung auf false stellen."),
    "players_sleeping_percentage": ("info", lambda v: False, ""),
}
FEATURE_PACKS = {
    "redstone_experiments": "Experimentelle Redstone-Mechaniken sind aktiv - sie koennen Redstone-Verhalten aendern und zusaetzliche Rechenzeit kosten; nur aktiv lassen, wenn gewollt.",
    "minecart_improvements": "Experimentelle Loren-Verbesserungen aktiv (aendert Loren-Verhalten/Kollisionen).",
    "trade_rebalance": "Neue Handels-Mechanik aktiv (Villager-Handelsrebalancing).",
    "update_1_21": "Experimentelles Feature-Pack aktiv.",
}


def _f(v):
    try:
        return float(v)
    except Exception:
        return 0.0


def analyse_world_rules(md, rep, tips):
    world = (md.get("platform_statistics") or {}).get("world") or {}
    rules, packs = world.get("game_rules") or [], world.get("data_packs") or []
    if not rules and not packs:
        return
    sec = rep.section("Welt-Regeln und Datapacks")
    by_world = []
    for r in rules:
        wv = r.get("world_values") or {}
        diff = {w: v for w, v in wv.items() if str(v) != str(r.get("default_value"))}
        if diff:
            by_world.append(f"{r['name']}: Standard {r.get('default_value')}, abweichend " + ", ".join(f"{w}={v}" for w, v in diff.items()))
        name = r["name"]
        h = GAMERULE_HINTS.get(name)
        if h and h[1] and any(h[1](v) for v in (wv.values() or [r.get("default_value")])):
            worlds = [w for w, v in wv.items() if h[1](v)]
            sec.append(("WARNUNG" if h[0] in ("hoch", "mittel") else "TEXT",
                        f"Spielregel {name} = {', '.join(sorted({str(wv[w]) for w in worlds}))} (Welt: {', '.join(worlds) or '?'}): {h[2]}"))
    if by_world:
        sec.append(("TEXT", f"{len(by_world)} Spielregeln weichen je nach Welt vom Standard ab:"))
        for t in by_world[:25]:
            sec.append(("TEXT", "  " + t))
    elif rules:
        sec.append(("OK", f"Alle {len(rules)} Spielregeln entsprechen dem Standard."))
    nb = [p for p in packs if not p.get("builtin")]
    if packs:
        sec.append(("TEXT", f"Datapacks/Features: " + ", ".join(f"{p['name']} ({p.get('source', '?')})" for p in packs)))
    for p in packs:
        if p["name"] in FEATURE_PACKS:
            sec.append(("WARNUNG" if p["name"] == "redstone_experiments" else "TEXT", f"Feature-Pack '{p['name']}': {FEATURE_PACKS[p['name']]}"))
            if p["name"] == "redstone_experiments":
                tips.append("Feature-Pack 'redstone_experiments' deaktivieren, falls die neuen Redstone-Mechaniken nicht gebraucht werden.")
    wp = [p for p in nb if p.get("source") == "world"]
    if wp:
        sec.append(("TEXT", "Datapacks aus dem Weltordner: " + ", ".join(p["name"] for p in wp) +
                    " - Datapack-Funktionen mit tick-Tag laufen jeden Tick; /spark zeigt sie als 'minecraft:...' Funktionen."))


# ---------------------------------------------------------------------------
# 4. Messqualitaet und Folge-Messung
# ---------------------------------------------------------------------------
def analyse_quality(md, rep, tips, m, dur, samples=None, load=None):
    """samples: Anzahl Stichproben des Hauptthreads (aktive Zeit / Intervall)."""
    sec = rep.section("Genauigkeit dieser Messung und naechster Schritt")
    interval = (md.get("interval") or 0) / 1000
    td = md.get("thread_dumper") or {}
    ag = md.get("data_aggregator") or {}
    ps = md.get("platform_statistics") or {}
    if samples:
        def ci(p):
            return 196 * math.sqrt(max(p, 0) * (1 - p) / samples) if samples else 0
        sec.append(("TEXT", f"{samples:.0f} Stichproben auf dem Hauptthread (Intervall {interval:g} ms). "
                            f"Messunsicherheit (95 %): Methode mit 10 % Anteil +-{ci(0.10):.1f} Prozentpunkte, mit 1 % Anteil +-{ci(0.01):.2f}."))
        if samples < 3000:
            sec.append(("WARNUNG", "Wenige Stichproben - kleine Anteile sind unsicher. Laenger profilen (5-10 Minuten) oder bei Last."))
    nxt = []
    if md.get("sampler_engine") == 0:
        nxt.append("Async-Profiler nutzen (Linux/macOS/Windows x64, aarch64): der Java-Sampler zeigt nur Safepoint-Stellen und kann Hotspots verzerren. "
                   "Neuere spark-Versionen verwenden async automatisch, wenn verfuegbar (nicht mit --force-java-sampler).")
    if td.get("type") == 1 or td.get("type") == 2:
        nxt.append("Es wurde nur ein Teil der Threads aufgezeichnet. Fuer vollstaendige Ergebnisse (Netty, Chunk-Worker, Async-Tasks): /spark profiler start --thread * --timeout 600.")
    if ps.get("player_count", 0) == 0:
        nxt.append("Zum Zeitpunkt der Messung waren keine Spieler online - Profil WAEHREND des Lags oder bei Spitzenlast aufnehmen.")
    if dur and dur < 300:
        nxt.append(f"Das Profil dauert nur {dur / 60:.1f} min - fuer verlaessliche Werte 5 bis 10 Minuten (--timeout 600) aufnehmen.")
    if interval and interval > 5:
        nxt.append(f"Intervall {interval:g} ms ist grob - 4 ms (Standard) liefert mehr Stichproben pro Zeit.")
    if interval and interval < 2:
        nxt.append(f"Intervall {interval:g} ms ist sehr fein - das Sampling selbst kostet Leistung und verfaelscht die Messung.")
    if ag.get("type") == 1:
        nxt.append("Das Profil war im Ticked-Modus (nur laggy Ticks) - fuer den Normalbetrieb ein zweites Profil ohne --only-ticks-over aufnehmen.")
    if m.get("spitzen") or (m.get("tick_max") or 0) > 150:
        thr = max(50, int(min(150, (m.get("tick_max") or 150) / 3)))
        nxt.append(f"Lagspitzen vorhanden: /spark tickmonitor zum Erkennen, danach /spark profiler start --only-ticks-over {thr} --timeout 900.")
    if m.get("gc_share", 0) > 3 or m.get("alloc_mean_mb", 0) > 400:
        nxt.append("GC-/Speicherdruck: /spark profiler start --alloc (zeigt Allokations-Hotspots) und /spark heapsummary (groesste Objekte).")
    if not nxt:
        nxt.append("Die Messung ist gut. Fuer Verlaufsvergleiche nach jeder Aenderung ein neues Profil mit gleicher Dauer aufnehmen und per 'Vergleichen' gegenueberstellen.")
    for t in nxt:
        sec.append(("TIP", t))
    return nxt


# ---------------------------------------------------------------------------
# 5. Entities je Welt, Cluster, Typ-Schwellen
# ---------------------------------------------------------------------------
ENTITY_LIMITS = {  # Typ (ohne minecraft:) -> (Schwelle, Hinweis)
    "item": (1500, "Viele Item-Entities: alt-item-despawn-rate, merge-radius.item, item-despawn-rate, Item-Farmen/Sortierer pruefen."),
    "villager": (150, "Viele Dorfbewohner: Villager-Limiter, tick-inactive-villagers=false, Handelshallen verkleinern."),
    "armor_stand": (400, "Viele Ruestungsstaender (Hologramme/Deko): Paper armor-stands.tick/do-collision-entity-lookups pruefen."),
    "experience_orb": (500, "Viele XP-Kugeln: merge-radius.exp erhoehen, XP-Farmen begrenzen."),
    "hopper_minecart": (30, "Trichterloren sind teuer - bei Farmen durch Trichter ersetzen."),
    "chest_minecart": (60, "Viele Loren mit Inhalt."),
    "minecart": (150, "Viele Loren: Bahnsysteme/Lagerloren pruefen."),
    "bat": (60, "Fledermaeuse haben keinen Nutzen: bukkit.yml spawn-limits.ambient=0."),
    "zombified_piglin": (300, "Viele Zombifizierte Piglins: Netherportal-Farmen begrenzen."),
    "chicken": (250, "Viele Huehner (Zucht/Eierfarmen) begrenzen."),
    "cow": (200, "Viele Kuehe begrenzen."),
    "sheep": (200, "Viele Schafe begrenzen."),
    "pig": (200, "Viele Schweine begrenzen."),
    "item_frame": (800, "Viele Bilderrahmen: Karten/Items in Rahmen kosten Tracking, maps.item-frame-cursor-update-interval erhoehen."),
    "glow_item_frame": (500, "Viele Leuchtrahmen."),
    "text_display": (300, "Viele Text-Displays (Hologramme): Plugin-Hologramme bevorzugt per Packet."),
    "item_display": (300, "Viele Item-Displays."),
    "block_display": (300, "Viele Block-Displays."),
    "interaction": (300, "Viele Interaction-Entities (Plugin-GUIs/Hologramme)."),
}


def analyse_entities(md, rep, tips):
    world = (md.get("platform_statistics") or {}).get("world") or {}
    if not world:
        return
    sec = rep.section("Entities im Detail (nach Welt, Typ und Bereich)")
    counts = world.get("entity_counts") or {}
    tot = world.get("total_entities") or sum(counts.values())
    if counts:
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:8]
        sec.append(("TEXT", f"{tot} Entities gesamt. Haeufigste Typen: " + ", ".join(f"{k.replace('minecraft:', '')}={v}" for k, v in top)))
        for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
            name = k.replace("minecraft:", "")
            lim = ENTITY_LIMITS.get(name)
            if lim and v > lim[0]:
                sec.append(("WARNUNG", f"{v}x {name} (Richtwert ab {lim[0]}): {lim[1]}"))
                tips.append(f"{v}x {name}: {lim[1]}")
    for w in world.get("worlds") or []:
        regions = w.get("regions") or []
        chunks = [c for r in regions for c in (r.get("chunks") or [])]
        sec.append(("TEXT", f"Welt '{w.get('name', '?')}': {w.get('total_entities', 0)} Entities in {len(regions)} Regionen"
                            + (f", {len(chunks)} Chunks mit Details." if chunks else ".")))
        if chunks:
            cells = {}
            for c in chunks:
                key = (c["x"] // 4, c["z"] // 4)  # 4x4 Chunks = 64x64 Bloecke
                e = cells.setdefault(key, {"n": 0, "types": {}, "chunks": 0})
                e["n"] += c.get("total_entities", 0)
                e["chunks"] += 1
                for t, v in (c.get("entity_counts") or {}).items():
                    e["types"][t] = e["types"].get(t, 0) + v
            top_cells = sorted(cells.items(), key=lambda kv: -kv[1]["n"])[:3]
            for (cx, cz), e in top_cells:
                if e["n"] < 50:
                    continue
                tt = max(e["types"].items(), key=lambda kv: kv[1])[0].replace("minecraft:", "") if e["types"] else "?"
                share = 100 * e["n"] / max(w.get("total_entities", 1), 1)
                sec.append(("WARNUNG" if share > 25 and e["n"] > 200 else "TEXT",
                            f"  Bereich um x={cx * 64 + 32}, z={cz * 64 + 32} (/tp): {e['n']} Entities ({share:.0f} % der Welt), Haupttyp {tt}"))
    if len(sec) == 1:
        sec.append(("TEXT", "Keine Entity-Details im Profil."))
