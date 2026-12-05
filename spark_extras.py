"""Zusatzfunktionen: Kopier-Snippets, Massnahmen-Verfolgung, Kurzbericht, Lag-Waechter, Discord-Meldung."""
import json
import os
import re
import time
import urllib.request

import spark_github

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
    return os.path.join(spark_github.data_dir(), "massnahmen.json")


def massnahmen_laden():
    try:
        with open(_mpath(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _speichern(d):
    with open(_mpath(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def massnahme_markieren(fix, tps):
    d = massnahmen_laden()
    d[fix["key"]] = {"fid": fix["fid"], "pfad": fix["pfad"], "wert": fix.get("wert"), "jetzt": fix.get("jetzt"),
                     "markiert": time.strftime("%Y-%m-%d %H:%M"), "tps_vorher": tps, "status": "offen"}
    _speichern(d)


def massnahme_entfernen(key):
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
        _speichern(d)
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
        cl.command("spark tps")
        for _ in range(5):
            time.sleep(2)
            v = tps_parse("\n".join(cl.log_lines(file=False)[-40:]))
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
                if neu and cfg.get("discord_url"):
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
