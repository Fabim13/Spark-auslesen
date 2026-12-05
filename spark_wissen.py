"""Wissensbasis (Plugin-Hinweise): mitgeliefert, per Internet aktualisierbar ohne neues Programm-Release.

Die Datei wissen.json liegt im Repository; die App holt sie ueber die GitHub-API (mit Token auch aus privaten Repos)
und legt sie im Datenordner ab. Es gilt der neuere Stand (Feld "stand"). Das Format wird streng geprueft.
"""
import json
import os
import re
import sys
import time

import spark_github

REPO = "Fabim13/Spark-auslesen"
MAX_BYTES = 200_000
STUFEN = ("KRITISCH", "WARNUNG", "TIP")


def _bundle():
    for base in (getattr(sys, "_MEIPASS", None), os.path.dirname(os.path.abspath(__file__))):
        if base and os.path.exists(os.path.join(base, "wissen.json")):
            return os.path.join(base, "wissen.json")
    return None


def _cache():
    return os.path.join(spark_github.data_dir(), "wissen_cache.json")


def pruefen(d):
    """Gueltige Daten zurueckgeben oder ValueError."""
    if not isinstance(d, dict) or not isinstance(d.get("stand"), str):
        raise ValueError("Feld 'stand' fehlt")
    out = []
    for h in d.get("plugin_hinweise") or []:
        if not (isinstance(h, dict) and isinstance(h.get("plugin"), str) and isinstance(h.get("text"), str)):
            raise ValueError("Hinweis ungueltig")
        if h.get("stufe", "TIP") not in STUFEN or len(h["text"]) > 600 or len(h["plugin"]) > 200:
            raise ValueError("Hinweis ungueltig")
        re.compile(h["plugin"])
        out.append({"plugin": h["plugin"], "stufe": h.get("stufe", "TIP"), "text": h["text"]})
    return {"stand": d["stand"], "plugin_hinweise": out}


def _lesen(path):
    try:
        with open(path, encoding="utf-8") as f:
            return pruefen(json.load(f))
    except Exception:
        return None


def laden():
    cands = [x for x in (_lesen(_bundle()) if _bundle() else None, _lesen(_cache())) if x]
    return max(cands, key=lambda d: d["stand"]) if cands else {"stand": "", "plugin_hinweise": []}


def aktualisieren(token="", get=spark_github._get):
    """Holt wissen.json aus dem Repository. Rueckgabe (ok, Text)."""
    try:
        raw = get(f"repos/{REPO}/contents/wissen.json", token, raw=True)
        if len(raw) > MAX_BYTES:
            raise ValueError("Datei zu gross")
        neu = pruefen(json.loads(raw))
    except Exception as e:
        return False, f"Wissensbasis nicht aktualisiert: {e}"
    alt = laden()
    if neu["stand"] > alt["stand"]:
        with open(_cache(), "w", encoding="utf-8") as f:
            json.dump(neu, f, ensure_ascii=False)
        return True, f"Wissensbasis aktualisiert (Stand {neu['stand']})."
    return True, f"Wissensbasis ist aktuell (Stand {alt['stand']})."


def auto_aktualisieren(token=""):
    """Hoechstens einmal pro Tag."""
    p = os.path.join(spark_github.data_dir(), "wissen_pruefung.txt")
    try:
        if time.time() - os.path.getmtime(p) < 86400:
            return None
    except OSError:
        pass
    r = aktualisieren(token)
    try:
        with open(p, "w") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M"))
    except OSError:
        pass
    return r


def hinweise(sources):
    """[(stufe, text)] fuer die im Profil gefundenen Plugins."""
    names = sorted({s.get("name") for s in (sources or {}).values() if s.get("name") and not s.get("builtin")})
    out = []
    for h in laden()["plugin_hinweise"]:
        rx = re.compile(h["plugin"], re.I)
        for n in names:
            if rx.search(n):
                out.append((h["stufe"], f"{n}: {h['text']}"))
    return out
