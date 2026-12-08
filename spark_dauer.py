"""Dauerkurve: wertet den dauerhaft laufenden Hintergrund-Profiler von Spark aus.
Spark zeichnet (ab Version 1.10, auf Paper eingebaut) rund um die Uhr auf und teilt die Daten in Fenster von ca. 1 Minute.
'/spark profiler open' liefert einen Schnappschuss der letzten ~60 Fenster, ohne einen Profiler zu starten oder zu stoppen.
Dadurch gibt es keine Start-/Stopp-Meldungen im Chat - Voraussetzung: 'disableResponseBroadcast' ist an (sonst sehen Admins die Link-Meldung)."""
import json
import re
import threading
import time
from collections import defaultdict

import spark_auslesen as sa

MAX_FENSTER = 1440      # 24 h
FLAG = "-Dspark.disableResponseBroadcast=true"
CONFIG_JSON = '{"disableResponseBroadcast": true}'


def fenster(sd):
    """Pro Zeitfenster: Auslastung, Tick-Werte, groesste Plugins/Bereiche/Methoden. -> Liste von dicts (aelteste zuerst)"""
    tw = sd.get("time_windows") or []
    stats = sd.get("time_window_statistics") or {}
    mt = sa.main_thread(sd.get("threads") or [])
    if not mt or not tw:
        return []
    W = len(tw)
    cs = sd.get("class_sources") or {}
    nodes = mt["children"]
    pad = [0.0] * W

    def arr(n):
        t = n["times"]
        return t if len(t) == W else (list(t) + pad)[:W]

    total = [0.0] * W
    for j in mt["children_refs"]:
        if j < len(nodes):
            for i, v in enumerate(arr(nodes[j])):
                total[i] += v
    idle = [0.0] * W
    plug, cat, hot = (defaultdict(lambda: [0.0] * W) for _ in range(3))
    for n, key, pkey, idle_a, last_src, srcs, amask, lcat in sa.walk_state(mt, cs, None, sa.categorize):
        if idle_a:
            continue
        t = arr(n)
        if sa.is_idle_key(key):
            for i in range(W):
                idle[i] += t[i]
            continue
        kids = [0.0] * W
        for j in n["children_refs"]:
            if j < len(nodes):
                for i, v in enumerate(arr(nodes[j])):
                    kids[i] += v
        c, h = cat[lcat or "Sonstiges"], hot[key]
        for i in range(W):
            s = t[i] - kids[i]
            if s > 0:
                c[i] += s
                h[i] += s
        src = cs.get(n["class_name"])
        if src and src not in srcs:
            p = plug[src]
            for i in range(W):
                p[i] += t[i]

    def top(d, i, work, k):
        rows = sorted(((nm, v[i]) for nm, v in d.items() if v[i] > 0), key=lambda x: -x[1])[:k]
        return [[nm, round(100 * v / work, 1)] for nm, v in rows if work and 100 * v / work >= 0.5]

    out = []
    for i, wid in enumerate(tw):
        work = max(total[i] - idle[i], 0)
        st = stats.get(wid) or {}
        start = st.get("start_time") or wid * 60000
        out.append({"w": wid, "start": start, "auslastung": round(100 * work / total[i], 1) if total[i] else None,
                    "tps": st.get("tps"), "mspt_med": st.get("mspt_median"), "mspt_max": st.get("mspt_max"),
                    "spieler": st.get("players"), "entities": st.get("entities"), "chunks": st.get("chunks"),
                    "plugins": top(plug, i, work, 6), "bereiche": top(cat, i, work, 6), "methoden": top(hot, i, work, 4)})
    return out


def uebersicht(sd):
    """Gesamt-Kennzahlen des Schnappschusses (Plugins, Bereiche, heisse Methoden, Einstiegspunkte)."""
    rep = sa.Report()
    m = {}
    sa.analyse_profile(sd, rep, m, sa.Tips(rep))
    return m


class Dauer:
    """Sammelt Zeitfenster aus mehreren Schnappschuessen (neuere Daten ueberschreiben das letzte, noch unvollstaendige Fenster)."""

    def __init__(self):
        self.fenster = {}
        self.version = 0
        self._lock = threading.RLock()

    def aufnehmen(self, rows):
        with self._lock:
            for r in rows:
                self.fenster[r["w"]] = r
            for w in sorted(self.fenster)[:-MAX_FENSTER]:
                del self.fenster[w]
            self.version += 1

    def kurve(self):
        with self._lock:
            return [self.fenster[w] for w in sorted(self.fenster)]

    def laden(self, pfad, jetzt_s=None):
        """Liest den gespeicherten Verlauf (nur die letzten 24 h), damit er einen Programmneustart ueberlebt."""
        import spark_io
        try:
            rows = spark_io.lies_json(pfad, [])
            ab = ((jetzt_s or time.time()) - 24 * 3600) * 1000
            rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("w"), int) and (r.get("start") or 0) >= ab]
            if rows:
                self.aufnehmen(rows)
            return len(rows)
        except Exception:
            return 0

    def speichern(self, pfad):
        import spark_io
        try:
            spark_io.schreibe_json(pfad, self.kurve())
            return True
        except Exception:
            return False

    def auffaellig(self, n=5):
        """Schlechteste Minuten (nach Tick-Dauer, sonst Auslastung) mit ihren Hauptverursachern."""
        rows = [r for r in self.kurve() if r.get("auslastung") is not None]
        rows.sort(key=lambda r: -((r.get("mspt_max") or 0) / 4 + (r.get("mspt_med") or 0) + (r.get("auslastung") or 0) / 2))
        return rows[:n]


def tagesbericht(rows, jetzt_s, stunden=24, grenze=17.0):
    """Kurzer Bericht (Discord-tauglich) ueber die letzten `stunden` Stunden aus den Minuten-Fenstern der Dauerkurve."""
    ab = (jetzt_s - stunden * 3600) * 1000
    r = [x for x in rows if (x.get("start") or 0) >= ab]
    if len(r) < 3:
        return ""
    uhr = lambda x: time.strftime("%H:%M", time.localtime((x.get("start") or 0) / 1000))
    z = [f"📊 Tagesbericht Live-Überwachung (letzte {stunden} h, {len(r)} Minuten Daten)"]
    tp = [x for x in r if x.get("tps") is not None]
    if tp:
        mn = min(tp, key=lambda x: x["tps"])
        unter = sum(1 for x in tp if x["tps"] < grenze)
        z.append(f"• TPS: niedrigste {mn['tps']:.1f} um {uhr(mn)}, Ø {sum(x['tps'] for x in tp) / len(tp):.1f}; {unter} Minuten unter {grenze:g}")
    ms = [x for x in r if x.get("mspt_med") is not None]
    if ms:
        mx = max(ms, key=lambda x: x.get("mspt_max") or x["mspt_med"])
        z.append(f"• Tick-Dauer: Ø {sum(x['mspt_med'] for x in ms) / len(ms):.0f} ms, schlechteste Minute {(mx.get('mspt_max') or mx['mspt_med']):.0f} ms um {uhr(mx)}")
    sp = [x for x in r if x.get("spieler") is not None]
    if sp:
        mx = max(sp, key=lambda x: x["spieler"])
        z.append(f"• Spieler: Spitze {mx['spieler']} um {uhr(mx)}, Ø {sum(x['spieler'] for x in sp) / len(sp):.0f}")
    au = [x for x in r if x.get("auslastung") is not None]
    pl = {}
    for x in au:
        for n, pr in x.get("plugins") or []:
            pl[n] = pl.get(n, 0) + pr * x["auslastung"] / 100
    if au and pl:
        top = sorted(pl.items(), key=lambda kv: -kv[1])[:4]
        z.append("• Größte Plugins (Ø der gesamten Tick-Zeit): " + ", ".join(f"{n} {v / len(au):.1f} %" for n, v in top))
    if au:
        z.append(f"• Haupt-Thread im Schnitt zu {sum(x['auslastung'] for x in au) / len(au):.0f} % ausgelastet")
    sl = sorted(au, key=lambda x: -((x.get("mspt_max") or 0) / 4 + (x.get("mspt_med") or 0) + (x.get("auslastung") or 0) / 2))[:3]
    if sl:
        z.append("• Auffälligste Minuten: " + "; ".join(f"{uhr(x)} (Auslastung {x['auslastung']:.0f} %" + (f", {x['plugins'][0][0]} {x['plugins'][0][1]:.0f} %" if x.get("plugins") else "") + ")" for x in sl))
    return "\n".join(z)


# ---------------------------------------------------------------------------
# Schnappschuss vom Server holen + Chat-Meldungen pruefen
# ---------------------------------------------------------------------------
def snapshot_quelle(cfg):
    """snapshot() -> (SamplerData-dict | None, Hinweis). Sendet '/spark profiler open' (ohne Profiler zu starten/stoppen)."""
    import spark_crafty
    import spark_rcon
    crafty = spark_crafty.use_crafty(cfg)
    if not crafty and not cfg.get("rcon_pass"):
        return None

    def snapshot():
        if crafty:
            cl = spark_crafty.from_settings(cfg)
            vorher = cl.snapshot("live")
            ans = spark_rcon._antwort(cl, "spark profiler open", wait_s=10.0)
            if re.search(r"isn't running|not running", ans, re.I):
                return None, ("Der Hintergrund-Profiler von Spark läuft nicht. Er startet automatisch mit dem Server – "
                              "prüfe, dass „backgroundProfiler“ nicht abgeschaltet ist (-Dspark.backgroundProfiler=true), und starte den Server neu.")
            code = cl.wait_new_link(vorher, 40, art="live")
        else:
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                ans = rc.command("spark profiler open") or ""
            if re.search(r"isn't running|not running", ans, re.I):
                return None, "Der Hintergrund-Profiler von Spark läuft nicht."
            code = spark_rcon.find_link(ans)
        if not code:
            return None, "Kein Spark-Link erhalten (läuft der Hintergrund-Profiler?)."
        data, _ = sa.load(code)
        return sa.decode("SamplerData", data), ""
    return snapshot


def broadcast_status(cfg):
    """Prueft, ob Spark seine Meldungen an Admins abgeschaltet hat. -> (status 'aus'|'an'|'?', Erklaerung)"""
    import spark_crafty
    if not spark_crafty.use_crafty(cfg):
        return "?", "Ohne Crafty nicht prüfbar – bitte -Dspark.disableResponseBroadcast=true im Startbefehl setzen."
    cl = spark_crafty.from_settings(cfg)
    try:
        info = cl.server_info()
    except Exception as e:
        return "?", f"Server-Info nicht lesbar: {e}"
    if re.search(r"spark\.disableResponseBroadcast=true", info.get("execution_command") or "", re.I):
        return "aus", "Im Startbefehl ist -Dspark.disableResponseBroadcast=true gesetzt."
    basis = (info.get("path") or "").rstrip("/\\")
    for rel in ("plugins/spark/config.json", "config/spark/config.json"):
        try:
            txt = cl.read_file(f"{basis}/{rel}")
        except Exception:
            continue
        if txt:
            try:
                if json.loads(txt).get("disableResponseBroadcast") is True:
                    return "aus", f"In {rel} ist disableResponseBroadcast aktiv."
            except ValueError:
                pass
    return "an", ("Spark meldet Start/Stopp/Links an ALLE Admins im Chat. Das lässt sich nicht an einzelnen Spielern, "
                  "sondern nur in Spark selbst abschalten (siehe Anleitung).")


def anleitung():
    return {"flag": FLAG, "config": CONFIG_JSON,
            "schritte": ["Crafty → Server → Config (Zahnrad) → „Execution Command“: " + FLAG + " vor „-jar“ einfügen (zum Beispiel: java -Xms8G -Xmx8G " + FLAG + " -jar paper.jar nogui) und speichern.",
                         "Alternativ: Datei plugins/spark/config.json anlegen mit dem Inhalt " + CONFIG_JSON + " (die Datei gibt es standardmäßig nicht).",
                         "Server einmal neu starten. Danach sehen Admins keine Spark-Meldungen mehr, die du auslöst; wer selbst einen Spark-Befehl eingibt, sieht seine eigene Antwort weiter."]}
