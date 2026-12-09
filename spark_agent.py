"""Anbindung an das optionale Plugin 'SparkAuslesenAgent': liest plugins/SparkAuslesenAgent/live.json
(ueber den Crafty-Dateimanager) und macht daraus Messpunkte fuer die Live-Ansicht."""
import json
import time

PFAD = "plugins/SparkAuslesenAgent/live.json"
RELEASE_URL = "https://github.com/Fabim13/Spark-auslesen/releases/latest"      # Jar heisst SparkAuslesenAgent-<Version>.jar (unter Assets)
ANLEITUNG = ("1. Datei SparkAuslesenAgent-<Version>.jar herunterladen (Link in der App).\n"
             "2. Im Crafty-Panel: Server -> Dateien -> Ordner plugins -> Hochladen.\n"
             "3. Server neu starten. Nach etwa einer Minute erscheinen die Daten in der Live-Ansicht.")


def parse(text):
    """live.json -> dict oder None (leer/kaputt/unbekanntes Format)."""
    try:
        d = json.loads(text)
    except Exception:
        return None
    return d if isinstance(d, dict) and d.get("v") == 1 and "tps" in d else None


def punkt(d):
    """Ein Messpunkt im selben Format wie Live.schritt (Spark/Crafty-Pfad)."""
    j = d.get("jvm") or {}
    m = d.get("mspt") or {}
    sp = d.get("spieler") or {}
    tps = d.get("tps") or [0, 0, 0]
    hm, hx = j.get("heap_max") or 0, j.get("heap_used") or 0
    avg = m.get("avg") or 0
    jetzt = min(20.0, 1000.0 / avg) if avg > 0 else tps[0]     # Durchschnitt der letzten ~100 Ticks (ca. 5 s)
    p = {"tps1m": tps[0], "tps5m": tps[1], "tps15m": tps[2], "tps10s": jetzt,
         "mspt_med": m.get("med"), "mspt_p95": m.get("p95"), "mspt_max": m.get("max"), "mspt_avg": m.get("avg"),
         "spieler": sp.get("online"), "max": sp.get("max"), "ping_avg": sp.get("ping_avg"), "ping_max": sp.get("ping_max"),
         "heap_pct": (hx * 100.0 / hm) if hm else None, "heap_gb": hx / 1024 ** 3, "gc_ms": j.get("gc_ms")}
    if (j.get("cpu_proc") or -1) >= 0:
        p["cpu_proc"] = j["cpu_proc"]
    return {k: v for k, v in p.items() if v is not None}


def last(d):
    """Last-Analyse aus dem Sampler des Plugins -> dasselbe Ergebnis-Format wie Live.last_schritt (oder None)."""
    s = d.get("sampler") or {}
    n = s.get("n") or 0
    if n <= 0:
        return None
    a = s.get("aktiv") or 0
    if a <= 0:
        return None

    def pro(m):
        return sorted(((k, v * 100.0 / a) for k, v in (m or {}).items()), key=lambda kv: -kv[1])
    pl = pro(s.get("plugins"))
    lb = (d.get("last") or {}).get("bereiche") or {}
    lsum = sum(lb.values())
    bereiche = [[k, round(v * 100.0 / lsum, 1)] for k, v in sorted(lb.items(), key=lambda kv: -kv[1])] if lsum > 0 else []
    return {"zeit": time.strftime("%H:%M:%S"), "t": d.get("t", 0) / 1000.0, "fenster": 1,
            "auslastung": (s.get("aktiv") or 0) * 100.0 / n, "plugins": pl[:10],
            "methoden": pro(s.get("heiss"))[:10],
            "bereiche": bereiche, "einstiege": {"Einstieg": [[v] + (k.split(": ", 1) if ": " in k else ["?", k]) for k, v in pro(s.get("einstiege"))[:10]]},
            "quelle": "plugin"}


def lesen(cl):
    """Datei ueber einen CraftyClient holen. -> dict | None (Plugin nicht installiert/kein Zugriff)."""
    try:
        return parse(cl.read_file(PFAD))
    except Exception:
        return None


def fenster(d, seit_ms=0):
    """Verlauf des Plugins -> Zeilen im Format von spark_dauer.fenster (fuer die Dauerkurve)."""
    out = []
    for h in d.get("verlauf") or []:
        t = h.get("t") or 0
        if t <= seit_ms:
            continue
        ak = h.get("ak") or 0
        pl = [[k, round(v * 100.0 / ak, 1)] for k, v in sorted((h.get("pl") or {}).items(), key=lambda kv: -kv[1]) if ak and v * 100.0 / ak >= 0.5][:6]
        out.append({"w": int(t // 1000), "start": t, "auslastung": round(ak, 1) if ak else None, "tps": h.get("tps"),
                    "mspt_med": h.get("med"), "mspt_max": h.get("max"), "spieler": h.get("sp"), "entities": None, "chunks": None,
                    "plugins": pl, "bereiche": [], "methoden": []})
    return out


def hotspots(d):
    return d.get("hotspots") if isinstance(d.get("hotspots"), dict) else None
