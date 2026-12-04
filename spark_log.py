"""Server-Log (latest.log / *.log.gz) auswerten und mit dem Spark-Zeitfenster abgleichen.

Findet: Lag-Meldungen ("Can't keep up"), Watchdog, OutOfMemory, Plugin-Exceptions (mit Plugin-Zuordnung),
"Could not pass event", Datenbank-Pool-Probleme, wiederholte Warnungen, Startdauer, Spieler-Zahl bei Lag.
Die Log-Uhrzeit ist Serverzeit; der Abgleich mit Spark nutzt die Zeitzone des Rechners, auf dem das Programm laeuft.
"""
import datetime
import gzip
import os
import re
from collections import Counter

MAX_BYTES = 40_000_000
LINE2 = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\s+([A-Z]+)\]:?\s?(?:\[([^\]]+)\]\s?)?(.*)$")          # [12:00:00 WARN]: [Plugin] text
LINE3 = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\]\s*\[([^\]/]+)/([A-Z]+)\]:?\s?(?:\[([^\]]+)\]\s?)?(.*)$")  # [12:00:00] [Server thread/WARN]: text

RX = {
    "lag": re.compile(r"Can't keep up! Is the server overloaded\? Running (\d+)ms or (\d+) ticks behind"),
    "watchdog": re.compile(r"The server has stopped responding|DO NOT REPORT THIS TO PAPER|Considering it to be crashed"),
    "oom": re.compile(r"OutOfMemoryError|Java heap space|GC overhead limit"),
    "pass_event": re.compile(r"Could not pass event (\w+) to ([\w\-\.]+)"),
    "tabcomplete": re.compile(r"Exception (?:in|while) (?:tab-?complet|executing command|handling)", re.I),
    "hikari": re.compile(r"Thread starvation or clock leap|Connection is not available|HikariPool.*(?:timeout|Failed)|Communications link failure|too many connections", re.I),
    "moved": re.compile(r"moved (?:too quickly|wrongly)"),
    "done": re.compile(r"Done \(([\d.,]+)s\)!"),
    "chunk": re.compile(r"Failed to save chunk|Chunk file at .* is in the wrong location|Detected setBlock in a far chunk|Failed to (?:load|read) chunk", re.I),
    "enable": re.compile(r"Error occurred while enabling ([\w\-\.]+)|Could not load '([^']+)'"),
    "join": re.compile(r"(\S+) joined the game"),
    "leave": re.compile(r"(\S+) left the game"),
    "exc_head": re.compile(r"((?:[\w$]+\.)+[\w$]*(?:Exception|Error)|java\.lang\.\w+)(?::\s*(.*))?$"),
    "jar": re.compile(r"[\\/~ \[]([A-Za-z0-9_\-]+?)(?:-v?[\d][\w.\-+]*)?\.jar"),
    "plug_in_stack": re.compile(r"^\s+at (?:[\w.$]+\.)?([\w$]+)\.[\w$<>]+\((.*)\)"),
}
NOISE_PLUGIN = {"server", "paper", "spigot", "bukkit", "minecraft", "craftbukkit", "java", "libraries", "versions", "cache", "patched"}


def read_text(path):
    """Liest .log oder .log.gz (letzte MAX_BYTES). Rueckgabe: (text, mtime-Datum)."""
    p = os.path.expanduser(path.strip().strip('"'))
    with open(p, "rb") as f:
        raw = f.read()
    if p.endswith(".gz") or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    if len(raw) > MAX_BYTES:
        raw = raw[-MAX_BYTES:]
    mt = datetime.datetime.fromtimestamp(os.path.getmtime(p))
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)-\d+", os.path.basename(p))
    if m:  # archivierte Logs: Datum steht im Dateinamen
        mt = datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 23, 59, 59)
    return raw.decode("utf-8", "replace"), mt


def _parse(line):
    for rx, order in ((LINE3, (4, 5, 6, 7)), (LINE2, (None, 4, 5, 6))):
        m = rx.match(line)
        if m:
            h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if rx is LINE3:
                return h, mi, s, m.group(4), m.group(5), m.group(6), m.group(7)
            return h, mi, s, "", m.group(4), m.group(5), m.group(6)
    return None


def analyse_text(text, end_date=None):
    """-> dict mit Ereignissen; Zeitstempel als datetime (lokal, aus Tageswechseln rekonstruiert)."""
    end_date = end_date or datetime.datetime.now()
    entries, last_t, day = [], None, 0
    for raw in text.splitlines():
        p = _parse(raw)
        if not p:
            if entries and raw.strip() and len(entries[-1]["stack"]) < 80:
                entries[-1]["stack"].append(raw)
            continue
        h, mi, s, thread, lvl, plugin, msg = p
        t = h * 3600 + mi * 60 + s
        if last_t is not None and t < last_t - 3600:
            day += 1
        last_t = t
        entries.append({"day": day, "sec": t, "thread": thread, "lvl": lvl, "plugin": plugin or "", "msg": msg, "stack": []})
    days = day
    base = datetime.datetime(end_date.year, end_date.month, end_date.day) - datetime.timedelta(days=days)
    for e in entries:
        e["ts"] = base + datetime.timedelta(days=e["day"], seconds=e["sec"])

    res = {"zeilen": len(entries), "von": entries[0]["ts"] if entries else None, "bis": entries[-1]["ts"] if entries else None,
           "lag": [], "watchdog": [], "oom": [], "events": [], "exceptions": Counter(), "exc_first": {}, "hikari": [],
           "moved": 0, "done": [], "chunk": 0, "enable": [], "warn": Counter(), "players": [], "online": 0, "all_events": []}
    online = set()
    for e in entries:
        msg, ts = e["msg"], e["ts"]
        m = RX["join"].search(msg)
        if m:
            online.add(m.group(1))
        m = RX["leave"].search(msg)
        if m:
            online.discard(m.group(1))
        if (m := RX["lag"].search(msg)):
            res["lag"].append((ts, int(m.group(1)), int(m.group(2)), len(online)))
        elif RX["watchdog"].search(msg):
            res["watchdog"].append((ts, msg[:120]))
        if RX["oom"].search(msg) or any(RX["oom"].search(x) for x in e["stack"][:2]):
            res["oom"].append((ts, msg[:120]))
        if (m := RX["pass_event"].search(msg)):
            res["events"].append((ts, m.group(1), m.group(2)))
        if RX["hikari"].search(msg):
            res["hikari"].append((ts, msg[:140]))
        if RX["moved"].search(msg):
            res["moved"] += 1
        if (m := RX["done"].search(msg)):
            res["done"].append(float(m.group(1).replace(",", ".")))
        if RX["chunk"].search(msg):
            res["chunk"] += 1
        if (m := RX["enable"].search(msg)):
            res["enable"].append((ts, m.group(1) or m.group(2)))
        # Exceptions: Kopfzeile oder erste Stack-Zeile -> Plugin ermitteln
        head_line = next((x.strip() for x in [msg] + e["stack"][:3] if RX["exc_head"].search(x.strip())), "")
        if head_line and (e["stack"] or e["lvl"] in ("ERROR", "WARN")) and any(x.lstrip().startswith("at ") for x in e["stack"]):
            noise = lambda n: n.lower() in NOISE_PLUGIN or n.lower().startswith(("paper", "spigot", "bukkit", "craftbukkit", "minecraft", "server", "libraries"))
            plug = ""
            if (m := RX["pass_event"].search(msg)):
                plug = re.sub(r"-v?[\d].*$", "", m.group(2))
            if not plug and e["plugin"] and not noise(e["plugin"]):
                plug = e["plugin"]
            if not plug:
                for ln in e["stack"][:60]:
                    mj = RX["jar"].search(ln)
                    if mj and not noise(mj.group(1)):
                        plug = mj.group(1)
                        break
            kind = RX["exc_head"].search(head_line).group(1).split(".")[-1]
            key = (plug or "unbekannt", kind)
            res["exceptions"][key] += 1
            res["exc_first"].setdefault(key, (ts, msg[:110]))
            res["all_events"].append((ts, f"Exception {kind} ({plug or 'unbekannt'})"))
        elif e["lvl"] == "WARN":
            norm = re.sub(r"\d+(\.\d+)?", "#", msg)[:90]
            res["warn"][norm] += 1
    for t_, ms, ticks, on in res["lag"]:
        res["all_events"].append((t_, f"Can't keep up: {ms} ms / {ticks} Ticks hinterher ({on} Spieler)"))
    for t_, m_ in res["watchdog"]:
        res["all_events"].append((t_, "Watchdog: Server hat nicht mehr geantwortet"))
    for t_, ev, pl in res["events"]:
        res["all_events"].append((t_, f"Event {ev} in {pl} fehlgeschlagen"))
    for t_, m_ in res["hikari"]:
        res["all_events"].append((t_, "Datenbank-Pool: " + m_[:60]))
    res["all_events"].sort(key=lambda x: x[0])
    return res


def in_window(res, start_ms, end_ms, slack_s=60):
    if not start_ms or not end_ms:
        return []
    a = datetime.datetime.fromtimestamp(start_ms / 1000) - datetime.timedelta(seconds=slack_s)
    b = datetime.datetime.fromtimestamp(end_ms / 1000) + datetime.timedelta(seconds=slack_s)
    return [e for e in res["all_events"] if a <= e[0] <= b]


def build_section(res, md, rep, tips, m):
    sec = rep.section("Server-Log")
    if not res["zeilen"]:
        sec.append(("WARNUNG", "Im Log wurden keine auswertbaren Zeilen gefunden (Format/Datei pruefen)."))
        return
    f = lambda d: d.strftime("%d.%m. %H:%M:%S")
    sec.append(("TEXT", f"{res['zeilen']} Zeilen von {f(res['von'])} bis {f(res['bis'])}."))
    lag = res["lag"]
    if lag:
        worst = max(lag, key=lambda x: x[1])
        sec.append(("KRITISCH" if len(lag) >= 20 or worst[1] >= 5000 else "WARNUNG",
                    f"\"Can't keep up\": {len(lag)}x, schlimmster Rueckstand {worst[1]} ms ({worst[2]} Ticks) um {f(worst[0])} bei {worst[3]} Spielern."))
        by_hour = Counter(t.strftime("%d.%m. %H:00") for t, *_ in lag)
        sec.append(("TEXT", "  Haeufung: " + ", ".join(f"{h} ({c}x)" for h, c in by_hour.most_common(4))))
        tips.append("Lag-Spitzen im Log: gezielt mit 'spark profiler start --only-ticks-over 100 --timeout 1800' aufzeichnen (Zeitpunkte siehe Server-Log).")
    else:
        sec.append(("OK", "Keine \"Can't keep up\"-Meldungen im Log."))
    for t_, msg in res["watchdog"][:3]:
        sec.append(("KRITISCH", f"Watchdog/Absturz {f(t_)}: {msg}"))
    if res["watchdog"]:
        tips.append("Watchdog hat zugeschlagen: Thread-Dump im Log ansehen - dort steht, was den Server-Thread blockiert hat.")
    for t_, msg in res["oom"][:2]:
        sec.append(("KRITISCH", f"Speichermangel {f(t_)}: {msg}"))
    if res["oom"]:
        tips.append("OutOfMemoryError im Log: Heap vergroessern bzw. Speicherfresser suchen (/spark heapsummary).")
    if res["exceptions"]:
        sec.append(("WARNUNG", "Exceptions im Log (nach Plugin):"))
        for (pl, kind), c in res["exceptions"].most_common(8):
            t_, msg = res["exc_first"][(pl, kind)]
            sec.append(("TEXT", f"  {c:4}x  {kind}  [{pl}]  erstmals {f(t_)}: {msg}"))
        pl, kind = res["exceptions"].most_common(1)[0][0]
        if res["exceptions"].most_common(1)[0][1] >= 5:
            tips.append(f"{pl}: {res['exceptions'].most_common(1)[0][1]}x {kind} im Log - Fehler beheben (Exceptions kosten Tick-Zeit und deuten auf Bugs hin).")
    if res["events"]:
        c = Counter((ev, pl) for _, ev, pl in res["events"])
        sec.append(("WARNUNG", "\"Could not pass event\" (Plugin-Listener werfen Fehler):"))
        for (ev, pl), n in c.most_common(5):
            sec.append(("TEXT", f"  {n:4}x  {ev} -> {pl}"))
    if res["hikari"]:
        sec.append(("WARNUNG", f"Datenbank-Verbindungsprobleme: {len(res['hikari'])}x (z. B. {res['hikari'][0][1][:80]}) - Pool-Groesse/Datenbankserver pruefen, Zugriffe asynchron."))
        tips.append("Datenbank-Pool-Probleme im Log: Pool-Groesse, Datenbank-Latenz und synchrone Zugriffe auf dem Hauptthread pruefen.")
    if res["enable"]:
        sec.append(("WARNUNG", "Plugins mit Lade-/Aktivierungsfehler: " + ", ".join(sorted({p for _, p in res["enable"]}))))
    if res["chunk"]:
        sec.append(("WARNUNG", f"Chunk-Fehler: {res['chunk']}x (Speichern/Laden) - Welt-Backup und Festplatte pruefen."))
    if res["moved"] >= 20:
        sec.append(("TEXT", f"\"moved too quickly/wrongly\": {res['moved']}x - bei Lag typisch (Spieler werden zurueckgesetzt)."))
    if res["done"]:
        sec.append(("TEXT", f"Startdauer: {res['done'][-1]:.1f} s (letzter Start)."))
    rep_w = [(n, c) for n, c in res["warn"].most_common(6) if c >= 5]
    if rep_w:
        sec.append(("TEXT", "Haeufig wiederholte Warnungen:"))
        for n, c in rep_w:
            sec.append(("TEXT", f"  {c:5}x  {n}"))
    w = in_window(res, md.get("start_time"), md.get("end_time"))
    if w:
        sec.append(("WARNUNG", f"Ereignisse WAEHREND der Spark-Messung ({len(w)}):"))
        for t_, d in w[:8]:
            sec.append(("TEXT", f"  {f(t_)}  {d}"))
        m["log_im_fenster"] = len(w)
    elif md.get("start_time") and res["all_events"]:
        sec.append(("TEXT", "Im Zeitfenster der Spark-Messung (Zeitzone des Rechners!) keine Log-Ereignisse - passt die Uhrzeit, oder war in der Messung alles ruhig?"))


def analyse_file(path):
    text, mt = read_text(path)
    return analyse_text(text, mt)
