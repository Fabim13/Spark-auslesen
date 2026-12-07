"""Zusatzfunktionen: Kopier-Snippets, Massnahmen-Verfolgung, Kurzbericht, Lag-Waechter, Discord-Meldung."""
import json
import os
import re
import time
import urllib.request

import spark_github
import spark_io

# ---------------------------------------------------------------------------
# Fertige Config-Zeilen zum Kopieren
# ---------------------------------------------------------------------------
ORT_DATEI = {"paper-world-defaults": "config/paper-world-defaults.yml", "paper-global": "config/paper-global.yml",
             "spigot": "spigot.yml", "bukkit": "bukkit.yml", "server.properties": "server.properties"}
_SPIGOT_ROOT = ("settings.", "commands.", "messages.", "stats.", "advancements.", "players.", "config-version")


def konkreter_wert(ziel):
    """Aus Texten wie '5 bis 8 (nicht unter 5)' einen einzelnen Wert ziehen (bei Bereichen der strengere/erste)."""
    m = re.search(r"(?<![\w.])(-?\d+(?:\.\d+)?|true|false|lz4)(?![\w])", str(ziel))
    return m.group(1) if m else None


def snippet(fid, pfad, wert):
    """Zeile bzw. YAML-Ausschnitt, den man in die Datei einfuegen kann."""
    if wert is None:
        return ""
    if fid == "server.properties":
        return f"{pfad}={wert}"
    parts = pfad.split(".")
    if fid == "spigot" and not pfad.startswith(_SPIGOT_ROOT):
        parts = ["world-settings", "default"] + parts
    return "\n".join("  " * i + (p + ":" if i < len(parts) - 1 else f"{p}: {wert}") for i, p in enumerate(parts))


def config_fix(it):
    """Strukturierte Loesung zu einem Konfig-Befund (it = Eintrag aus check_advice)."""
    wert = konkreter_wert(it["ziel"])
    return {"fid": it["fid"], "pfad": it["pfad"], "wert": wert, "jetzt": str(it["jetzt"]), "key": f'{it["fid"]}:{it["pfad"]}',
            "kopie": snippet(it["fid"], it["pfad"], wert), "datei": ORT_DATEI.get(it["fid"], it["fid"])}


def empfehlungen_datei(items):
    """Textdatei mit allen empfohlenen Werten, nach Datei gruppiert."""
    out = ["Empfohlene Konfigurations-Änderungen (Richtwerte – vorher Backup machen, danach Server neu starten)", ""]
    by = {}
    for it in items:
        by.setdefault(it["fid"], []).append(it)
    if not by:
        out.append("Keine Abweichungen von den Empfehlungen gefunden.")
    for fid, lst in sorted(by.items()):
        out += ["=" * 60, ORT_DATEI.get(fid, fid), "=" * 60]
        for it in sorted(lst, key=lambda x: {"hoch": 0, "mittel": 1, "niedrig": 2}.get(x["wirkung"], 3)):
            f = config_fix(it)
            out.append(f'# {it["pfad"]}: jetzt {f["jetzt"]} → {it["ziel"]}  (Wirkung {it["wirkung"]}, Risiko {it["risiko"]})')
            out.append(f["kopie"] or f'# (kein einzelner Wert ableitbar – siehe Hinweis: {it["ziel"]})')
            out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Massnahmen verfolgen (erledigt markieren, Wirkung messen)
# ---------------------------------------------------------------------------
def _mpath():
    return os.path.join(spark_github.server_dir(), "massnahmen.json")


def massnahmen_laden():
    d = spark_io.lies_json(_mpath(), {})
    return d if isinstance(d, dict) else {}


def _speichern(d):
    spark_io.schreibe_json(_mpath(), d, indent=1)


def massnahme_markieren(fix, tps):
    with spark_io.sperre(_mpath()):
        d = massnahmen_laden()
        d[fix["key"]] = {"fid": fix["fid"], "pfad": fix["pfad"], "wert": fix.get("wert"), "jetzt": fix.get("jetzt"),
                         "markiert": time.strftime("%Y-%m-%d %H:%M"), "tps_vorher": tps, "status": "offen"}
        _speichern(d)


def massnahme_entfernen(key):
    with spark_io.sperre(_mpath()):
        d = massnahmen_laden()
        d.pop(key, None)
        _speichern(d)


def massnahmen_pruefen(res):
    """Nach einer Auswertung: markierte Massnahmen auf Umsetzung pruefen (Wert nicht mehr beanstandet)."""
    d = massnahmen_laden()
    if not d:
        return d
    rep = res.get("report")
    flat = res.get("config_flat") or {}
    offen = {f'{it["fid"]}:{it["pfad"]}' for it in getattr(rep, "config_items", [])}
    tps = (res.get("metrics") or {}).get("tps")
    ch = False
    for key, m in d.items():
        cur = (flat.get(m["fid"]) or {}).get(m["pfad"])
        if cur is None or key in offen:
            if m["status"] == "umgesetzt":      # wieder zurueckgesetzt
                m["status"] = "offen"
                ch = True
            continue
        if m["status"] != "umgesetzt" or m.get("tps_nachher") != tps:
            m.update(status="umgesetzt", wert_nachher=str(cur), tps_nachher=tps,
                     umgesetzt=m.get("umgesetzt") or time.strftime("%Y-%m-%d %H:%M"))
            ch = True
    if ch:
        with spark_io.sperre(_mpath()):
            neu = massnahmen_laden()
            neu.update(d)          # frischen Stand lesen, damit Markierungen anderer Fenster nicht verloren gehen
            _speichern(neu)
    return d


def massnahmen_liste():
    out = []
    for key, m in massnahmen_laden().items():
        v, n = m.get("tps_vorher"), m.get("tps_nachher")
        w = ""
        if m["status"] == "umgesetzt" and v is not None and n is not None:
            w = f"TPS {v:.1f} → {n:.1f}"
        out.append({"key": key, "titel": f'{m["pfad"]}', "datei": ORT_DATEI.get(m["fid"], m["fid"]), "status": m["status"],
                    "markiert": m.get("markiert"), "umgesetzt": m.get("umgesetzt"), "wirkung": w,
                    "text": (f'Soll {m.get("wert")}, vorher {m.get("jetzt")}' + (f', jetzt {m.get("wert_nachher")}' if m.get("wert_nachher") else ""))})
    return out


# ---------------------------------------------------------------------------
# Kurzbericht
# ---------------------------------------------------------------------------
def kurzbericht(d):
    """d = Api.last_structured(). Fuenf Zeilen fuer Discord/Teammitglieder."""
    if not d:
        return ""
    verdict = next((s["items"][0][3] if len(s["items"][0]) > 3 else s["items"][0][1]
                    for s in d["sections"] if s["title"] == "Gesamturteil" and s["items"]), "")
    lines = ["**Server-Check** – " + verdict]
    kp = " · ".join(f'{k["label"]} {k["value"]}' for k in d.get("kpis", [])[:4])
    if kp:
        lines.append(kp)
    probs = [i for s in d["sections"] if s["title"] not in ("Gesamturteil",) and not s["title"].startswith(("Top-Massnahmen", "Empfehlungen"))
             for i in s["items"] if i[0] in ("KRITISCH", "WARNUNG")]
    probs.sort(key=lambda i: 0 if i[0] == "KRITISCH" else 1)
    for i, p in enumerate(probs[:3], 1):
        t = p[3] if len(p) > 3 and p[3] else p[1]
        fx = p[2][0] if len(p) > 2 and p[2] else None
        lines.append(f"{i}. {t}" + (f"\n   → {fx['was'][:140]}" + (f" ({fx['ort']})" if fx.get("ort") else "") if fx else ""))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Lag-Waechter
# ---------------------------------------------------------------------------
_TPS_RX = re.compile(r"TPS from last[^\n]*\n\s*(?:\[[^\]]*\]:?\s*)*\**([\d.]+)\**,\s*\**([\d.]+)\**,\s*\**([\d.]+)\**,\s*\**([\d.]+)\**,\s*\**([\d.]+)", re.I)


def tps_parse(text):
    """Liest die TPS der letzten Minute (dritter Wert) aus der Antwort von '/spark tps'."""
    clean = re.sub(r"\x1b\[[0-9;]*m|§.", "", text or "")
    ms = _TPS_RX.findall(clean)
    return float(ms[-1][2]) if ms else None


def tps_abfragen(cfg):
    """Fragt '/spark tps' ueber Crafty oder RCON ab."""
    import spark_crafty
    import spark_rcon
    if spark_crafty.use_crafty(cfg):
        cl = spark_crafty.from_settings(cfg)
        import spark_agent
        d = spark_agent.lesen(cl)           # Plugin vorhanden: Datei lesen statt Befehl in die Konsole zu schicken (mehrere PCs!)
        if d and abs(time.time() - (d.get("t") or 0) / 1000.0) < 300 and d.get("tps"):
            return float(d["tps"][0])
        vor = sum(1 for z in cl.log_lines(file=False) if "TPS from last" in z)
        cl.command("spark tps")
        for _ in range(5):
            time.sleep(2)
            zeilen = cl.log_lines(file=False)
            if sum(1 for z in zeilen if "TPS from last" in z) == vor:      # noch keine neue Antwort (alte nicht als aktuell lesen)
                continue
            v = tps_parse("\n".join(zeilen[-40:]))
            if v is not None:
                return v
        return None
    if cfg.get("rcon_pass"):
        with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
            return tps_parse(rc.command("spark tps"))
    return None


def discord_senden(url, text):
    if not re.match(r"^https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks/", url or ""):
        raise ValueError("Keine gültige Discord-Webhook-Adresse.")
    req = urllib.request.Request(url, data=json.dumps({"content": text[:1900]}).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": "SparkAuslesen"})
    urllib.request.urlopen(req, timeout=15).read()


class Waechter:
    """Prueft regelmaessig die TPS und meldet Alarm (in der App, optional per Discord)."""

    def __init__(self):
        self.letzte_tps = None
        self.zeit = None
        self.alarm = ""
        self.fehler = ""
        self._niedrig = 0
        self._naechste = 0

    def schritt(self, cfg, jetzt=None, abfrage=tps_abfragen, senden=discord_senden):
        """Ein Pruefschritt. Rueckgabe: True, wenn geprueft wurde."""
        jetzt = jetzt or time.time()
        if not cfg.get("waechter"):
            self.alarm = ""
            return False
        if jetzt < self._naechste:
            return False
        self._naechste = jetzt + max(5, int(cfg.get("waechter_min") or 30)) * 60
        try:
            v = abfrage(cfg)
        except Exception as e:     # Server nicht erreichbar o. ae.
            self.fehler = f"Lag-Wächter: {e}"
            return True
        self.fehler = ""
        self.zeit = time.strftime("%H:%M")
        if v is None:
            self.fehler = "Lag-Wächter: keine TPS-Antwort erhalten."
            return True
        self.letzte_tps = v
        if v < float(cfg.get("waechter_tps") or 17):
            self._niedrig += 1
            if self._niedrig >= 2:      # zweimal hintereinander -> Alarm
                neu = not self.alarm
                self.alarm = f"TPS nur {v:.1f} (Grenze {float(cfg.get('waechter_tps') or 17):.0f}) – Lag-Profil aufnehmen!"
                if neu and cfg.get("discord_url") and cfg.get("live_discord", True):
                    try:
                        senden(cfg["discord_url"], "⚠️ " + self.alarm)
                    except Exception as e:
                        self.fehler = f"Discord: {e}"
                if neu and os.name == "nt":
                    try:
                        import ctypes
                        ctypes.windll.user32.MessageBeep(0x30)
                    except Exception:
                        pass
        else:
            self._niedrig = 0
            self.alarm = ""
        return True


# ---------------------------------------------------------------------------
# Programm-Protokoll, Diagnose, Fehlerbericht
# ---------------------------------------------------------------------------
def _logpfad():
    return os.path.join(spark_github.data_dir(), "programm.log")


def log(msg):
    """Kurzes Programmprotokoll (rotiert bei 200 KB). Enthaelt nie Passwoerter."""
    try:
        p = _logpfad()
        if os.path.exists(p) and os.path.getsize(p) > 200_000:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg).replace("\n", " | ")[:600] + "\n")
    except OSError:
        pass


def log_ende(n=40):
    try:
        with open(_logpfad(), encoding="utf-8") as f:
            return f.read().splitlines()[-n:]
    except OSError:
        return []


def netz_pruefen(url, token=""):
    """(ok, text) fuer eine HTTPS-Adresse."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SparkAuslesen"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return True, f"erreichbar (HTTP {r.status})"
    except Exception as e:
        return False, f"nicht erreichbar: {e}"


def diagnose(cfg, version, server_test=None, netz=netz_pruefen):
    """Fuehrt alle Pruefungen aus. Rueckgabe: [(stufe, text)]. server_test(cfg) -> [(stufe, text)] (optional)."""
    out = []
    try:
        p = os.path.join(spark_github.data_dir(), ".schreibtest")
        with open(p, "w") as f:
            f.write("x")
        os.remove(p)
        out.append(("OK", f"Datenordner schreibbar: {spark_github.data_dir()}"))
    except OSError as e:
        out.append(("KRITISCH", f"Datenordner nicht schreibbar: {e}"))
    out.append(("OK", f"Version {version}, aktiver Server: {cfg.get('server_aktiv') or 'Standard'}"))
    if server_test:
        try:
            out += server_test(cfg)
        except Exception as e:
            out.append(("KRITISCH", f"Server-Zugang: {e}"))
    else:
        out.append(("WARNUNG", "Kein Server-Zugang eingerichtet."))
    for name, url in (("GitHub-API", "https://api.github.com/rate_limit"), ("spark.lucko.me", "https://spark.lucko.me/")):
        ok, t = netz(url)
        out.append(("OK" if ok else "WARNUNG", f"{name}: {t}"))
    if cfg.get("token"):
        out.append(("OK", "GitHub-Token hinterlegt (Gültigkeit zeigt „GitHub prüfen“)."))
    else:
        out.append(("WARNUNG", "Kein GitHub-Token: private Plugin-Repos werden nicht gelesen."))
    try:
        import spark_wissen
        out.append(("OK", f"Wissensbasis Stand {spark_wissen.laden()['stand'] or 'unbekannt'}."))
    except Exception as e:
        out.append(("WARNUNG", f"Wissensbasis: {e}"))
    return out


def fehlerbericht(cfg, version, diag=None):
    """Text zum Weitergeben - ohne Passwoerter und Schluessel."""
    import platform
    def gesetzt(k):
        return "ja" if cfg.get(k) else "nein"
    z = [f"Spark Auslesen {version}", f"System: {platform.platform()}, Python {platform.python_version()}",
         f"Server: {cfg.get('server_aktiv') or 'Standard'} (Profile: {len(cfg.get('server_profile') or {})})",
         f"Zugang: {cfg.get('zugang') or 'automatisch'}; Crafty-URL gesetzt: {gesetzt('crafty_url')}; Crafty-Schlüssel: {gesetzt('crafty_token')}; "
         f"FTP-URL: {gesetzt('log_url')}; RCON-Passwort: {gesetzt('rcon_pass')}; GitHub-Token: {gesetzt('token')}; Discord: {gesetzt('discord_url')}",
         f"Modus: {cfg.get('modus')}, Wächter: {'an' if cfg.get('waechter') else 'aus'}", ""]
    if diag:
        z.append("--- Diagnose ---")
        z += [f"[{k}] {t}" for k, t in diag]
        z.append("")
    z.append("--- Programmprotokoll (letzte Einträge) ---")
    z += log_ende() or ["(leer)"]
    return "\n".join(z)

