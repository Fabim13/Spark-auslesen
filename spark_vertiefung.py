"""Zusaetzliche Auswertungen aus Spark-Daten: Allocation-Profile, Profil-Kontext (Laufzeit, Alter, Aufnahme-Einstellungen, Zusatzdaten)
und Zuordnung von Heap-Eintraegen zu Plugins."""
import re
import time
from collections import defaultdict

import spark_auslesen as sa

ALLOC_HINTS = [
    (r"regex\.Pattern\.compile|String\.(?:matches|replaceAll|replaceFirst|split)", "Regex/Split wird bei jedem Aufruf neu aufgebaut: Pattern einmal vorkompilieren, Ergebnis wiederverwenden."),
    (r"String\.format|Formatter\.format", "String.format allokiert viel: StringBuilder/Konkatenation nutzen oder das Ergebnis zwischenspeichern."),
    (r"getNearbyEntities|getEntities|getChunkSnapshot|getLoadedChunks|getOnlinePlayers|getWorlds", "Bukkit-Aufrufe, die jedes Mal neue Listen/Kopien erzeugen: Ergebnis cachen und nicht pro Tick/Event abfragen."),
    (r"CraftItemStack|ItemStack\.clone|asBukkitCopy|asNMSCopy|asCraftMirror", "Item-Umwandlungen/Klone kopieren Daten: Items nicht wiederholt klonen oder zwischen Bukkit und NMS konvertieren."),
    (r"getState\(|BlockState|createBlockData|getBlockData", "Block.getState()/BlockData kopiert Zustaende: wo moeglich getType() verwenden und Schleifen ueber viele Bloecke vermeiden."),
    (r"CompoundTag|NBT|PersistentDataContainer|PersistentData", "NBT/PersistentData wird im Tick oft gelesen oder geschrieben: Werte zwischenspeichern, seltener schreiben."),
    (r"MiniMessage|Component|adventure|serializ", "Chat-/Text-Komponenten werden staendig neu gebaut (Scoreboard, Tab, Actionbar): Komponenten vorbauen und Aktualisierungs-Intervall erhoehen."),
    (r"Packet|FriendlyByteBuf|ByteBuf|netty", "Viele Paket-Objekte: Paketflut pruefen (Anti-Cheat/ProtocolLib-Listener, view-distance, Hologramme/Display-Entities)."),
    (r"ChunkGenerator|NoiseChunk|ChunkStatus|worldgen", "Chunk-Generierung allokiert viel: Welt mit Chunky vorgenerieren und Weltgrenze setzen."),
    (r"java\.util\.stream|ArrayList\.<init>|Arrays\.copyOf|HashMap\.resize|ArrayList\.grow", "Streams/Kollektionen in heissen Pfaden: Kapazitaet vorgeben, Zwischenlisten und Streams vermeiden."),
    (r"jdbc|\.sql\.|HttpClient|java\.net|okhttp", "Datenbank-/HTTP-Zugriffe allokieren viel: Abfragen buendeln, Ergebnisse cachen, nicht im Haupt-Thread."),
]


def _modus(md):
    return md.get("sampler_mode") or 0


def analyse_alloc(sd, rep, m, tips, dur):
    """Allocation-Profil: Werte sind Bytes, nicht Zeit. Gibt den Haupt-Thread zurueck (fuer die weitere Verarbeitung)."""
    md = sd.get("metadata") or {}
    threads = sd["threads"]
    mt = sa.main_thread(threads)
    if not mt:
        return None
    cs = sd["class_sources"]
    ps = md.get("platform_statistics") or {}
    players = ps.get("player_count") or 0
    nt = md.get("number_of_ticks") or 0
    per_thread = {}
    meth = defaultdict(float)
    lines = defaultdict(lambda: defaultdict(float))
    callers = defaultdict(lambda: defaultdict(float))
    plug = defaultdict(float)
    cat = defaultdict(float)
    for t in threads:
        tot = sa.thread_total(t)
        if tot <= 0:
            continue
        per_thread[t["name"]] = tot
        nodes = t["children"]
        for n, key, pkey, idle_a, last_src, srcs, amask, lcat in sa.walk_state(t, cs, None, sa.categorize):
            own = max(sa.node_total(n) - sum(sa.node_total(nodes[j]) for j in n["children_refs"] if j < len(nodes)), 0)
            if own <= 0:
                continue
            meth[key] += own
            lines[key][n["line_number"]] += own
            if pkey:
                callers[key][pkey] += own
            sr = cs.get(n["class_name"]) or last_src
            if sr:
                plug[sr] += own
            cat[lcat or "Sonstiges"] += own
    total = sum(per_thread.values())
    if total <= 0:
        return mt
    m["alloc_total_bytes"] = total
    sec = rep.section("Speicher-Allokation (Allocation-Profil)")
    sec.append(("TEXT", "Dieses Profil misst, WER Speicher anfordert (nicht CPU-Zeit). Die Prozente unten sind Anteile an der aufgezeichneten Allokationsmenge."))
    rate = total / dur / 1024 ** 2 if dur else 0
    txt = f"Aufgezeichnet: {sa.fmt_mem(total)}" + (f" in {dur:.0f} s = ca. {rate:.0f} MB/s" if dur else "")
    if nt:
        txt += f", ca. {total / nt / 1024:.0f} KB pro Tick"
    if players:
        txt += f", ca. {total / max(players, 1) / 1024 ** 2:.0f} MB je Spieler"
    sec.append(("TEXT", txt + " (Sampling-Naeherung, keine exakte Summe)."))
    if rate >= 500:
        sec.append(("WARNUNG", f"Sehr hohe Allokationsrate (~{rate:.0f} MB/s): Der GC muss ununterbrochen aufraeumen - die Verursacher unten zuerst angehen."))
        tips.append(f"Allokationsrate ~{rate:.0f} MB/s ist sehr hoch: groesste Allokatoren (siehe Allocation-Profil) beheben, das senkt GC-Last und Ruckler.")
    elif rate >= 250:
        sec.append(("TEXT", f"Allokationsrate ~{rate:.0f} MB/s ist erhoeht (Richtwert: unter ca. 250 MB/s ist meist unkritisch) - bei GC-Pausen die Top-Verursacher pruefen."))
    sec.append(("TEXT", "\nGroesste Allokatoren (Methode:Zeile, <- Aufrufer):"))
    top = sorted(meth.items(), key=lambda kv: -kv[1])[:12]
    seen = set()
    for k, v in top:
        ln = max(lines[k].items(), key=lambda kv: kv[1])[0] if lines[k] else 0
        cl = max(callers[k].items(), key=lambda kv: kv[1])[0] if callers[k] else "-"
        sec.append(("TEXT", f"  {sa.pct(v, total):5.1f}%  {sa.fmt_mem(v):>9}  {k}" + (f":{ln}" if ln > 0 else "")))
        sec.append(("TEXT", f"            <- {cl}"))
        p = sa.pct(v, total)
        for rx, tip in ALLOC_HINTS:
            if p >= 4 and re.search(rx, k + " " + cl) and tip not in seen:
                seen.add(tip)
                tips.append(f"Allokation {k} ({p:.0f} %): {tip}")
                break
    m["alloc_top"] = {k: sa.pct(v, total) for k, v in top[:5]}
    if plug:
        sec.append(("TEXT", "\nNach Plugin/Mod:"))
        for k, v in sorted(plug.items(), key=lambda kv: -kv[1])[:8]:
            p = sa.pct(v, total)
            sec.append(("WARNUNG" if p > 25 and k.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit") else "TEXT", f"  {p:5.1f}%  {k}"))
            if p > 25 and k.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit", "fabric", "forge"):
                tips.append(f'Plugin "{k}" verursacht {p:.0f} % aller Allokationen - Config pruefen, updaten oder ersetzen.')
    cats = [(k, v) for k, v in sorted(cat.items(), key=lambda kv: -kv[1]) if sa.pct(v, total) >= 1][:8]
    if cats:
        sec.append(("TEXT", "\nNach Bereich:"))
        for k, v in cats:
            sec.append(("TEXT", f"  {sa.pct(v, total):5.1f}%  {k}"))
    sec.append(("TEXT", "\nNach Thread:"))
    for k, v in sorted(per_thread.items(), key=lambda kv: -kv[1])[:6]:
        sec.append(("TEXT", f"  {sa.pct(v, total):5.1f}%  {k}"))
    return mt


def kontext(md, rep, tips, dur, ctype=""):
    """Profil-Kontext: Laufzeit des Servers, Alter, Aufnahme-Einstellungen, Zusatzdaten."""
    ps = md.get("platform_statistics") or {}
    out = []
    up = ps.get("uptime") or 0
    if up > 0:
        up_min = up / 60000
        t = f"Server lief zum Zeitpunkt des Profils seit {up_min / 60:.1f} h." if up_min >= 90 else f"Server lief zum Zeitpunkt des Profils erst {up_min:.0f} min."
        if up_min < 15:
            out.append(("WARNUNG", t + " Kurz nach dem Start sind JIT-Compiler, Caches und Chunk-Ladung noch nicht eingeschwungen - die Werte sind nicht repraesentativ."))
            tips.append("Profil erst nach mindestens 15 bis 30 Minuten Laufzeit aufnehmen (JIT-Aufwaermphase).")
        else:
            out.append(("TEXT", t))
    ende = md.get("end_time") or md.get("generated_time") or 0
    if ende > 10 ** 11:
        alter_h = (time.time() * 1000 - ende) / 3600000
        if alter_h > 24 * 7:
            out.append(("WARNUNG", f"Das Profil ist {alter_h / 24:.0f} Tage alt - Konfiguration und Plugins koennen sich seitdem geaendert haben."))
        elif alter_h > 24:
            out.append(("TEXT", f"Das Profil ist {alter_h / 24:.1f} Tage alt."))
    ag = md.get("data_aggregator") or {}
    td = md.get("thread_dumper") or {}
    if ag.get("type") == 1 and ag.get("number_of_included_ticks"):
        out.append(("TEXT", f"Ticked-Modus: {ag['number_of_included_ticks']} Ticks mit Laenge ueber dem Schwellwert wurden aufgezeichnet."))
    grp = {0: "nach Namen", 1: "nach Thread-Pool (Zahlen im Namen zusammengefasst)", 2: "alle zu einem Thread zusammengefasst"}.get(ag.get("thread_grouper"))
    if ag.get("thread_grouper") == 2:
        out.append(("WARNUNG", "Threads wurden zu EINEM zusammengefasst (--combine-all): Hauptthread und Hintergrundarbeit sind nicht trennbar, die Auslastung ist nicht aussagekraeftig."))
        tips.append("Profil ohne --combine-all neu aufnehmen, damit Hauptthread und Hintergrund-Threads getrennt ausgewertet werden koennen.")
    elif grp and ag.get("thread_grouper") == 1:
        out.append(("TEXT", f"Threads gruppiert {grp}."))
    if td.get("type") == 2 and td.get("patterns"):
        out.append(("TEXT", "Aufgezeichnete Thread-Muster: " + ", ".join(td["patterns"][:6])))
    extra = md.get("extra_platform_metadata") or {}
    if extra:
        out.append(("TEXT", "Zusatzdaten der Plattform: " + "; ".join(f"{k}={str(v)[:60]}" for k, v in list(extra.items())[:6])))
    pm = md.get("platform_metadata") or {}
    if pm.get("brand") and pm.get("brand") != pm.get("name"):
        out.append(("TEXT", f"Server-Marke: {pm['brand']}."))
    ts = (ps.get("tps") or {}).get("game_target_tps")
    mi = (ps.get("mspt") or {}).get("game_max_ideal_mspt")
    if ts and ts != 20:
        out.append(("WARNUNG", f"Ziel-TPS des Servers ist {ts} (nicht 20) - Tick-Rate wurde veraendert, MSPT-Grenze {mi or 1000 // ts} ms."))
    if out:
        s = rep.section("Profil-Kontext")
        for x in out:
            s.append(x)


HEAP_HINTS = [
    (r"net\.minecraft\.world\.level\.chunk\.(LevelChunk|ProtoChunk)|ChunkHolder", "Viele Chunk-Objekte im Speicher: view-distance/simulation-distance senken, Pregeneration und Weltgrenze pruefen, keep-spawn-loaded (Paper-world: keep-spawn-loaded=false)."),
    (r"net\.minecraft\.world\.item\.ItemStack|ItemEntity", "Sehr viele ItemStacks: Item-Farmen/Sortierer und Plugin-Datenbanken (Auktionshaeuser, Kisten-Plugins) pruefen."),
    (r"net\.minecraft\.world\.entity\.", "Viele Entity-Objekte: Entity-Limits und Tierzuchten begrenzen."),
    (r"Component|adventure|MiniMessage", "Viele Text-Komponenten: Plugins, die Nachrichten/Scoreboards vorhalten, pruefen."),
    (r"java\.util\.concurrent\.ConcurrentHashMap\$Node|java\.util\.HashMap\$Node", "Grosse Maps: ein Plugin haelt vermutlich einen unbegrenzten Cache - Cache-Einstellungen und Plugin-Updates pruefen."),
    (r"\[B$|byte\[\]", "Grosse Byte-Arrays: oft Chunk-/Paket-Puffer oder Plugin-Caches (Dynmap-Kacheln, Bluemap, Datenbank-Treiber)."),
]


def heap_plugins(entries, md):
    """Ordnet Heap-Eintraege Plugins zu (Paketname enthaelt den Plugin-Namen). -> [(Plugin, Bytes, Instanzen)]"""
    names = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
    norm = {n: re.sub(r"[^a-z0-9]", "", n.lower()) for n in names}
    acc = defaultdict(lambda: [0, 0])
    for e in entries:
        t = re.sub(r"[^a-z0-9.]", "", e["type"].lower())
        for n, nn in norm.items():
            if len(nn) >= 4 and (f".{nn}." in "." + t + "." or t.startswith(nn + ".")):
                acc[n][0] += e["size"]
                acc[n][1] += e["instances"]
                break
    return sorted(((n, v[0], v[1]) for n, v in acc.items()), key=lambda x: -x[1])


def heap_tipps(entries, total, tips, sec):
    seen = set()
    for e in sorted(entries, key=lambda e: -e["size"])[:12]:
        p = sa.pct(e["size"], total)
        if p < 5:
            continue
        for rx, tip in HEAP_HINTS:
            if re.search(rx, e["type"]) and tip not in seen:
                seen.add(tip)
                sec.append(("WARNUNG" if p >= 20 else "TEXT", f'{e["type"]} ({p:.0f} %): {tip}'))
                if p >= 15:
                    tips.append(f'{e["type"]} ({p:.0f} % des Heaps): {tip}')
                break
