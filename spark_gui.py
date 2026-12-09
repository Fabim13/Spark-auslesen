#!/usr/bin/env python3
"""Windows-App: Auswertung + eingebetteter Spark-Viewer (Edge WebView2 via pywebview)."""
import html
import os
import re
import sys
import threading
import time

import webview

import spark_auslesen as sa
import spark_config

VIEWER_URL = "https://spark.lucko.me/"

from spark_ui import PAGE  # noqa: E402
from spark_text import schoener, einfach_text  # noqa: E402
import spark_bericht  # noqa: E402
import spark_update  # noqa: E402
import spark_extras  # noqa: E402
import spark_wissen  # noqa: E402
import spark_wo  # noqa: E402
import spark_live  # noqa: E402
import spark_dauer  # noqa: E402


# Befund-Thema -> passende Konfig-Empfehlungen (Pfad-Regex)
THEMA = [
    (r"Entities geladen|Entity|Mob", r"spawn-limits|entity-broadcast|activation-range|mob-spawn-range"),
    (r"TPS nur|MSPT|Chunk", r"simulation-distance|view-distance"),
    (r"Hopper", r"hopper"),
]


def classify(text):
    text = schoener(text)
    """Text -> [(css-klasse, html-escaped zeile)]"""
    rows = []
    for line in text.splitlines():
        cls = next((t for t in ("KRITISCH", "WARNUNG", "OK") if line.startswith(f"[{t}")), "")
        if line.startswith(("---", "===", " SPARK")):
            cls = "H"
        elif line.startswith("* "):
            cls = "T"
        rows.append((cls, html.escape(line)))
    return rows


class Api:
    def __init__(self):
        self._main = None
        self._viewer = None
        self._last = None  # letztes Ergebnis (fuer Export)
        self._cfg = None   # Konfig-Volltext des letzten Profils
        self._gh_lock = threading.Lock()
        self._gh_err = []
        self._waechter = spark_extras.Waechter()
        self._live = spark_live.Live()
        self._selftest = False

    def _gh_run(self):
        """Eine GitHub-Pruefung (Hintergrund oder Knopf). Gibt (aenderungen, fehler) zurueck."""
        import spark_github
        with self._gh_lock:
            st, ch, er = spark_github.check()
            spark_github.save_state(st)
            self._gh_err = er
        return st, ch, er

    # ---- Programm-Update (GitHub-Releases)
    def update_refresh(self):
        import spark_github
        import spark_update
        self._upd = spark_update.check(token=spark_github.load_settings().get("token", ""))
        return self._upd

    def update_background(self):
        """Prueft beim Start und danach alle 24 h auf eine neue Version."""
        def loop():
            while True:
                try:
                    self.update_refresh()
                except Exception as e:
                    self._upd = {"neu": False, "aktuell": "?", "neueste": "", "notes": "", "asset": None, "fehler": repr(e)}
                time.sleep(24 * 3600)
        threading.Thread(target=loop, daemon=True).start()

    def update_status(self):
        import spark_update
        info = getattr(self, "_upd", None)
        if not info:
            return {"neu": False, "fertig": False, "text": f"Version {spark_update.current_version()} - Update-Pruefung laeuft ..."}
        return {"neu": info["neu"], "fertig": True, "aktuell": info["aktuell"], "neueste": info["neueste"], "notes": info["notes"],
                "text": spark_update.status_text(info) + (" " + info["notes"].splitlines()[0] if info["neu"] and info["notes"] else "")}

    def update_install(self):
        import spark_github
        import spark_update
        info = getattr(self, "_upd", None) or self.update_refresh()
        if not info.get("neu"):
            return classify("[OK] " + spark_update.status_text(info))
        try:
            path = spark_update.download(info["asset"], token=spark_github.load_settings().get("token", ""))
            spark_update.install(path)
        except Exception as e:
            return classify(f"[KRITISCH] Update fehlgeschlagen: {e}")
        spark_extras.log(f"Update auf {info['neueste']} gestartet - Programm beendet sich")
        self._beenden(0.6, 3.0)
        return classify(f"[OK] Version {info['neueste']} wird installiert - das Programm schließt sich jetzt und startet danach neu.")

    def _beenden(self, fenster_s=0.6, hart_s=3.0):
        """Fenster schliessen; bleibt der Prozess trotzdem haengen, nach hart_s hart beenden (der Installer wartet kurz)."""
        threading.Timer(fenster_s, lambda: self._main and self._main.destroy()).start()
        if not self._selftest:
            threading.Timer(hart_s, lambda: os._exit(0)).start()

    # ---- Einstellungsseite
    def settings_get(self):
        import spark_crafty
        import spark_github
        import spark_update
        c = spark_github.load_settings()
        st = spark_github.load_state()
        z = c.get("zugang", "")
        if not z:       # automatische Auswahl wie bisher: Crafty > RCON > FTP > Datei
            z = "crafty" if spark_crafty.use_crafty(c) else "rcon" if c.get("rcon_pass") else "ftp" if c.get("log_url") else "lokal" if c.get("logpfad") else ""
        conf = {"crafty": spark_crafty.use_crafty(dict(c, zugang="")) , "ftp": bool(c.get("log_url")), "rcon": bool(c.get("rcon_pass")),
                "lokal": bool(c.get("logpfad"))}.get(z, False)
        names = {"crafty": "Crafty", "ftp": "FTP/SFTP (nur Log)", "rcon": "RCON", "lokal": "Log-Datei (nur Log)"}
        if conf:
            hint = "Profiler starten und abholen über " + names[z] + "." if z in ("crafty", "rcon") else \
                "Diese Methode liest nur das Log – für Profiler-Steuerung Crafty oder RCON einrichten (Einstellungen)."
        else:
            hint = "Noch kein Server-Zugang – unter Einstellungen einrichten, dann geht es hier mit einem Klick."
        gh_ok = bool(st.get("stand")) and not self._gh_err
        gh_status = (f"geprüft {st['stand']}" + (f", {st['unread']} neu" if st.get("unread") else "")) if st.get("stand") else "noch nicht geprüft"
        if self._gh_err:
            gh_status = "Fehler – siehe Einstellungen"
        return {"modus": c.get("modus", "einfach"), "theme": c.get("theme", "dunkel"), "sprache": c.get("sprache", "de"),
                "ziel_spieler": int(c.get("ziel_spieler") or 0), "live_intervall": c.get("live_intervall"), "live_spark_alle": c.get("live_spark_alle"), "live_autostart": bool(c.get("live_autostart")), "live_discord": c.get("live_discord", True) is not False, "live_tagesbericht": bool(c.get("live_tagesbericht")), "live_tagesbericht_h": 20 if c.get("live_tagesbericht_h") in (None, "") else c.get("live_tagesbericht_h"), "live_last": bool(c.get("live_last")), "live_last_pause": c.get("live_last_pause"), "hw_cpu": c.get("hw_cpu", ""), "hw_kerne": c.get("hw_kerne") or "", "hw_takt": c.get("hw_takt") or "", "hw_ram": c.get("hw_ram") or "", "hw_speicher": c.get("hw_speicher", ""), "hw_betrieb": c.get("hw_betrieb", ""), "hw_cpu_fest": bool(c.get("hw_cpu_fest")), "server_aktiv": c.get("server_aktiv", "Standard"), "server_liste": spark_github.server_liste(),
                "wissen_stand": spark_wissen.laden()["stand"], "letzte_version": c.get("letzte_version", ""), "wizard": bool(c.get("wizard")) or self._selftest,
                "waechter": bool(c.get("waechter")), "waechter_min": c.get("waechter_min"), "waechter_tps": c.get("waechter_tps"),
                "discord_url": c.get("discord_url", ""), "zugang": z or "crafty", "crafty_url": c.get("crafty_url", ""), "crafty_server": c.get("crafty_server", ""),
                "crafty_gesetzt": bool(c.get("crafty_token") or c.get("crafty_user")),
                "crafty_token": c.get("crafty_token", ""), "log_pass": c.get("log_pass", ""),
                "rcon_pass": c.get("rcon_pass", ""), "token": c.get("token", ""),
                "log_url": c.get("log_url", ""), "log_user": c.get("log_user", ""), "log_pass_gesetzt": bool(c.get("log_pass")),
                "rcon": f"{c['rcon_host']}:{c['rcon_port']}" if c.get("rcon_pass") or c.get("rcon_host") != "127.0.0.1" else "",
                "rcon_gesetzt": bool(c.get("rcon_pass")), "logpfad": c.get("logpfad", ""),
                "ticks_over": c.get("ticks_over"), "profil_minuten": c.get("profil_minuten"),
                "owners": ", ".join(c["owners"]), "zuordnung": c.get("zuordnung", ""), "interval_h": c.get("interval_h"),
                "token_gesetzt": bool(c.get("token")), "gh_stand": st.get("stand"), "gh_status": gh_status, "gh_ok": gh_ok,
                "version": spark_update.current_version(), "datenordner": spark_github.data_dir(),
                "server_status": names.get(z, "nicht eingerichtet") if conf else "nicht eingerichtet",
                "server_ok": conf and z in ("crafty", "rcon"), "live_hint": hint,
                "update_text": spark_update.status_text(self._upd) if getattr(self, "_upd", None) else ""}

    def settings_save(self, section, v):
        import spark_github
        v = v or {}
        try:
            if section == "github":
                hours = float(v.get("interval_h") or 6)
                if not 1 <= hours <= 168:
                    return {"ok": False, "msg": "Prüfintervall: 1 bis 168 Stunden."}
                owners = [x for x in re.split(r"[,; ]+", v.get("owners") or "") if x]
                spark_github.save_settings(owners=owners or None, zuordnung=(v.get("zuordnung") or "").strip(), interval_h=hours,
                                           token=v["token"].strip() if v.get("token", "").strip() else None)
                return {"ok": True, "msg": "GitHub gespeichert."}
            if section == "programm":
                th, sp = v.get("theme", "dunkel"), v.get("sprache", "de")
                if th not in ("dunkel", "hell") or sp not in ("de", "en"):
                    return {"ok": False, "msg": "Ungültige Auswahl."}
                try:
                    zs = int(str(v.get("ziel_spieler") or "").strip() or 0)
                except (TypeError, ValueError):
                    zs = -1
                if not 0 <= zs <= 50:
                    return {"ok": False, "msg": "Ziel-Spielerzahl: leer lassen oder 1 bis 50."}
                spark_github.save_settings(theme=th, sprache=sp, ziel_spieler=zs)
                return {"ok": True, "msg": "Gespeichert."}
            if section == "hardware":
                try:
                    kerne = int(str(v.get("hw_kerne") or "").strip() or 0)
                    takt = float(str(v.get("hw_takt") or "").replace(",", ".").strip() or 0)
                    ram = float(str(v.get("hw_ram") or "").replace(",", ".").strip() or 0)
                except ValueError:
                    return {"ok": False, "msg": "Kerne, Takt und RAM müssen Zahlen sein."}
                if not (0 <= kerne <= 512 and 0 <= takt <= 7 and 0 <= ram <= 4096):
                    return {"ok": False, "msg": "Werte außerhalb des erlaubten Bereichs (Kerne 1–512, Takt bis 7 GHz, RAM bis 4096 GB)."}
                sp, bt = v.get("hw_speicher", ""), v.get("hw_betrieb", "")
                if sp not in ("", "nvme", "ssd", "hdd") or bt not in ("", "physisch", "vm", "shared"):
                    return {"ok": False, "msg": "Ungültige Auswahl."}
                spark_github.save_settings(hw_cpu=(v.get("hw_cpu") or "").strip()[:80], hw_kerne=kerne, hw_takt=takt, hw_ram=ram, hw_speicher=sp, hw_betrieb=bt, hw_cpu_fest=bool(v.get("hw_cpu_fest")))
                return {"ok": True, "msg": "Hardware gespeichert – fließt in die nächste Auswertung ein."}
            if section == "waechter":
                mins, tps = int(v.get("waechter_min") or 30), float(v.get("waechter_tps") or 17)
                if not (5 <= mins <= 240 and 1 <= tps <= 20):
                    return {"ok": False, "msg": "Prüfabstand 5–240 min, TPS-Grenze 1–20."}
                url = (v.get("discord_url") or "").strip()
                if url and not re.match(r"^https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks/", url):
                    return {"ok": False, "msg": "Discord-Adresse muss mit https://discord.com/api/webhooks/ beginnen."}
                spark_github.save_settings(waechter=bool(v.get("waechter")), waechter_min=mins, waechter_tps=tps, discord_url=url)
                self._waechter._naechste = 0
                return {"ok": True, "msg": "Lag-Wächter gespeichert."}
            # Server-Zugang
            z = v.get("zugang") or ""
            if z not in ("crafty", "ftp", "rcon", "lokal"):
                return {"ok": False, "msg": "Bitte eine Zugangs-Methode wählen."}
            ticks, mins = int(v.get("ticks_over") or 100), int(v.get("profil_minuten") or 30)
            if not (0 <= ticks <= 5000 and 1 <= mins <= 720):
                return {"ok": False, "msg": "Profiler: Ticks 0–5000 ms, Dauer 1–720 min."}
            old = spark_github.load_settings()
            kw = {"zugang": z, "ticks_over": ticks, "profil_minuten": mins}
            if z == "crafty":
                url = (v.get("crafty_url") or "").strip()
                if not url:
                    return {"ok": False, "msg": "Bitte die Crafty-Adresse eintragen."}
                kw.update(crafty_url=url, crafty_server=(v.get("crafty_server") or "").strip(),
                          crafty_fp="" if url != old.get("crafty_url") else None)
                if (v.get("crafty_token") or "").strip():
                    kw["crafty_token"] = v["crafty_token"].strip()
                elif not (old.get("crafty_token") or old.get("crafty_user")):
                    return {"ok": False, "msg": "Bitte den Crafty-API-Schlüssel eintragen."}
            elif z == "ftp":
                url = (v.get("log_url") or "").strip()
                if not re.match(r"(?i)^(ftp|ftps|sftp)://[^/]+/.+", url):
                    return {"ok": False, "msg": "Adresse muss wie sftp://host/pfad/logs/latest.log aussehen."}
                kw.update(log_url=url, log_user=(v.get("log_user") or "").strip())
                if (v.get("log_pass") or "").strip():
                    kw["log_pass"] = v["log_pass"].strip()
            elif z == "rcon":
                host, _, pt = (v.get("rcon") or "").strip().partition(":")
                if not host:
                    return {"ok": False, "msg": "Bitte RCON-Adresse eintragen (host:25575)."}
                kw.update(rcon_host=host, rcon_port=int(pt) if pt.isdigit() else 25575, logpfad=(v.get("logpfad") or "").strip().strip('"'))
                if (v.get("rcon_pass") or "").strip():
                    kw["rcon_pass"] = v["rcon_pass"].strip()
                elif not old.get("rcon_pass"):
                    return {"ok": False, "msg": "Bitte das RCON-Passwort eintragen."}
            else:
                lp = (v.get("logpfad") or "").strip().strip('"')
                if not lp:
                    return {"ok": False, "msg": "Bitte den Pfad zur Log-Datei eintragen."}
                kw["logpfad"] = lp
            spark_github.save_settings(**kw)
            return {"ok": True, "msg": "Gespeichert."}
        except ValueError:
            return {"ok": False, "msg": "Bitte gültige Zahlen eintragen."}

    def settings_test(self, z):
        """Verbindung der gewaehlten Methode pruefen -> klassifizierte Zeilen."""
        import spark_crafty
        import spark_github
        import spark_rcon
        import spark_remote
        c = spark_github.load_settings()
        try:
            if z == "crafty":
                if not spark_crafty.use_crafty(c):
                    return classify("[WARNUNG] Crafty ist noch nicht eingerichtet.")
                cl = spark_crafty.from_settings(c)
                lines = ["[OK] " + x for x in spark_crafty.test_connection(cl)]
                return classify("\n".join(lines + (["[WARNUNG] " + cl.warning] if cl.warning else [])))
            if z == "ftp":
                rl = spark_remote.RemoteLog(c["log_url"], c.get("log_user", ""), c.get("log_pass", "")) if c.get("log_url") else None
                if not rl:
                    return classify("[WARNUNG] Noch keine Log-Adresse gespeichert.")
                n = rl.size()
                return classify(f"[OK] Verbunden, Log gefunden ({n:,} Bytes).".replace(",", ".") + ("\n[WARNUNG] " + rl.warning if rl.warning else ""))
            if z == "rcon":
                with spark_rcon.Rcon(c["rcon_host"], c["rcon_port"], c["rcon_pass"]) as rc:
                    rc.command("list")
                extra = ""
                if c.get("logpfad"):
                    extra = "\n[OK] Log-Datei gefunden." if os.path.isfile(c["logpfad"]) else "\n[WARNUNG] Log-Datei nicht gefunden: " + c["logpfad"]
                return classify("[OK] RCON-Anmeldung erfolgreich." + extra)
            lp = c.get("logpfad", "")
            return classify("[OK] Log-Datei gefunden." if lp and os.path.isfile(lp) else "[KRITISCH] Log-Datei nicht gefunden: " + (lp or "(leer)"))
        except RuntimeError as e:
            return classify(f"[KRITISCH] {e}")
        except Exception as e:
            return classify(f"[KRITISCH] Fehler: {e!r}")

    def gh_background(self):
        """Startet die regelmaessige Pruefung (Intervall aus den Einstellungen, Standard 6 h)."""
        import spark_github

        def loop():
            while True:
                try:
                    self._gh_run()
                except Exception as e:
                    self._gh_err = [repr(e)]
                time.sleep(max(spark_github.load_settings().get("interval_h", 6), 0.1) * 3600)
        threading.Thread(target=loop, daemon=True).start()

    def gh_settings(self):
        import spark_github
        s, st = spark_github.load_settings(), spark_github.load_state()
        banner = "GitHub: noch nicht geprüft"
        if st.get("stand"):
            banner = f"GitHub: geprüft {st['stand']}, {len(st.get('repos', {}))} Repos" + \
                     (f", {st['unread']} neue Änderung(en)!" if st.get("unread") else "")
        if self._gh_err:
            banner += " – Fehler: " + self._gh_err[0][:80]
        return {"owners": ", ".join(s["owners"]), "banner": banner, "token_gesetzt": bool(s.get("token")), "zuordnung": s.get("zuordnung", ""),
                "logpfad": s.get("log_url") or s.get("logpfad", ""), "log_user": s.get("log_user", ""),
                "log_pass_gesetzt": bool(s.get("log_pass")),
                "crafty_url": s.get("crafty_url", ""), "crafty_server": s.get("crafty_server", ""),
                "crafty_gesetzt": bool(s.get("crafty_token") or s.get("crafty_user")), "rcon": f"{s['rcon_host']}:{s['rcon_port']}" if s.get("rcon_pass") else "",
                "rcon_gesetzt": bool(s.get("rcon_pass"))}

    def gh_save(self, owners, token, zuordnung=None):
        import spark_github
        spark_github.save_settings(owners=[x.strip() for x in re.split(r"[,; ]+", owners or "") if x.strip()] or None,
                                   token=token.strip() if token and token.strip() else None,
                                   zuordnung=zuordnung.strip() if zuordnung is not None else None)
        return "GitHub-Einstellungen gespeichert."

    def srv_save(self, logpfad, rcon, pw, ftp_user=None, ftp_pw=None):
        import spark_github
        host, port = None, None
        if rcon and rcon.strip():
            host, _, pt = rcon.strip().partition(":")
            port = int(pt) if pt.isdigit() else 25575
        lp = (logpfad or "").strip().strip('"')
        remote = bool(re.match(r"(?i)^(ftp|ftps|sftp)://", lp))
        spark_github.save_settings(logpfad="" if remote else lp, log_url=lp if remote else "", rcon_host=host, rcon_port=port,
                                   rcon_pass=pw.strip() if pw and pw.strip() else None,
                                   log_user=ftp_user.strip() if ftp_user is not None else None,
                                   log_pass=ftp_pw.strip() if ftp_pw and ftp_pw.strip() else None)
        return "Server-Einstellungen gespeichert."

    def crafty_save(self, url, token, server):
        import spark_github
        old = spark_github.load_settings().get("crafty_url", "")
        url = (url or "").strip()
        spark_github.save_settings(crafty_url=url, crafty_server=(server or "").strip(),
                                   crafty_token=token.strip() if token and token.strip() else None,
                                   crafty_fp="" if url != old else None)
        return "Crafty-Einstellungen gespeichert. Mit „Verbindung testen“ prüfen."

    def crafty_test(self):
        import spark_crafty
        import spark_github
        cfg = spark_github.load_settings()
        if not spark_crafty.use_crafty(cfg):
            return classify("[WARNUNG] Crafty ist noch nicht eingerichtet (Adresse und API-Schlüssel eintragen).")
        try:
            return classify("\n".join("[OK] " + x for x in spark_crafty.test_connection(spark_crafty.from_settings(cfg))))
        except spark_crafty.CraftyError as e:
            return classify(f"[KRITISCH] {e}")

    def _with_log(self, opts):
        import spark_github
        opts = dict(opts or {})
        import spark_remote
        lp = spark_remote.log_option(spark_github.load_settings())
        opts["log"] = lp if (lp and opts.get("log", True)) else None
        return opts

    def rcon_start(self, minuten=None):
        """Lag-Profil starten: ueber Crafty (wenn eingerichtet), sonst per RCON.
        Mit 'minuten' (Assistent): Spark beendet selbst (--timeout); ohne: laeuft bis 'Abholen' (kein Timer, vermeidet Spark-NPE beim manuellen Stoppen)."""
        import spark_crafty
        import spark_github
        import spark_rcon
        import spark_sperre
        cfg = spark_github.load_settings()
        try:
            auto = minuten is not None
            mins = float(minuten) if auto else cfg["profil_minuten"]
            self._lag = None
            sp = None
            if spark_crafty.use_crafty(cfg):
                cl = spark_crafty.from_settings(cfg)
                sp = spark_sperre.Sperre(cl)
                sok, stext = sp.erwerben(mins * 60 + 150 if auto else max(1800, mins * 60 + 150))
                if not sok:
                    return classify("[WARNUNG] " + stext)
                vorher = cl.snapshot("profil") if auto else None
                ok, ans, hint = spark_rcon.start_geprueft(cl, cfg["ticks_over"], mins, timeout=auto)
                if ok is False:
                    sp.freigeben()
                else:
                    self._sp = sp
                if stext:
                    hint = (hint + " " if hint else "") + stext
                if auto and ok is not False:
                    self._lag = {"cl": cl, "vorher": vorher}
                via = "Crafty"
            else:
                with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                    ok, ans, hint = spark_rcon.start_geprueft(rc, cfg["ticks_over"], mins, timeout=False)
                via = "RCON"
            kopf = classify("[WARNUNG] " + hint) if hint else []
            if ok is False:
                return kopf + classify("[KRITISCH] Der Profiler konnte nicht gestartet werden. Server-Antwort: " + (ans or "-")[:300] +
                                       "\nTipp: Im Server mit /spark profiler cancel einen hängenden Profiler beenden und es erneut versuchen.")
            if ok is None:
                return kopf + classify("[WARNUNG] Befehl gesendet, aber keine Antwort von Spark gelesen (Log nicht erreichbar?). Prüfe in der Server-Konsole, ob der Profiler läuft.")
            return kopf + classify(f"[OK] Profiler über {via} gestartet: nur Ticks über {cfg['ticks_over']} ms werden aufgezeichnet "
                                   + ("(Spark beendet die Aufnahme selbst.)" if auto else "(läuft, bis du „Abholen & auswerten“ klickst).") +
                                   "\nNach dem Lag-Moment „Profil abholen & auswerten“ klicken.")
        except RuntimeError as e:   # RconError, CraftyError
            return classify(f"[KRITISCH] {e}")

    # ---- Messreihe (z. B. 5 Profile a 3 Minuten, Durchschnitt)
    def serie_start(self, n=5, minuten=3):
        import spark_github
        import spark_serie
        if getattr(self, "_serie", None) and self._serie.get("laeuft"):
            return {"ok": False, "msg": "Es läuft schon eine Messreihe."}
        try:
            n, minuten = spark_serie.pruefen(n, minuten)
        except (TypeError, ValueError) as e:
            return {"ok": False, "msg": str(e)}
        cfg = spark_github.load_settings()
        self._serie = {"laeuft": True, "abbruch": False, "i": 0, "n": n, "phase": "start", "rest": 0, "minuten": minuten, "fertig": False, "fehler": [], "runs": []}
        z = self._serie

        def ana(code):
            data, ctype = sa.load(code)
            res = sa.analyse_data(data, ctype, self._with_log({"log": False}))
            try:
                sa.history_add(code, res)
            except Exception:
                pass
            return res

        def st(i, total, phase, rest):
            z.update(i=i, phase=phase, rest=rest)

        import spark_sperre
        sp = spark_sperre.fuer(cfg)
        if sp:
            try:
                sok, stext = sp.erwerben(n * (minuten * 60 + 150) + 60)
            except RuntimeError as e:
                sok, stext = False, str(e)
            if not sok:
                self._serie = None
                return {"ok": False, "msg": stext}

        def job():
            try:
                z["runs"], z["fehler"] = spark_serie.lauf(n, minuten, spark_serie.Steuerung(cfg), ana, st, lambda: z["abbruch"])
            except Exception as e:
                z["fehler"].append(f"Fehler: {e!r}")
            finally:
                if sp:
                    sp.freigeben()
            z["laeuft"], z["fertig"] = False, True

        threading.Thread(target=job, daemon=True).start()
        return {"ok": True, "msg": "gestartet"}

    def serie_status(self):
        z = getattr(self, "_serie", None)
        if not z:
            return {"aktiv": False}
        return {"aktiv": z["laeuft"], "fertig": z["fertig"], "i": z["i"], "n": z["n"], "phase": z["phase"], "rest": z["rest"],
                "ok": len(z["runs"]), "fehler": z["fehler"]}

    def serie_abbrechen(self):
        z = getattr(self, "_serie", None)
        if z:
            z["abbruch"] = True
        return True

    def serie_ergebnis(self):
        import spark_serie
        z = getattr(self, "_serie", None)
        if not z or not z["runs"]:
            return classify("[KRITISCH] Keine Profile erhalten. " + " ".join((z or {}).get("fehler", [])))
        self._last = spark_serie.ergebnis(z["runs"], z["minuten"], z["fehler"])
        return classify(sa.render(self._last))

    def rcon_stop(self, opts=None, auto=False):
        import spark_crafty
        import spark_github
        import spark_rcon
        import spark_remote
        cfg = spark_github.load_settings()
        hint = ""
        lag = getattr(self, "_lag", None)
        sp = getattr(self, "_sp", None)
        try:
            if not sp and spark_crafty.use_crafty(cfg):
                import spark_sperre
                sp = spark_sperre.Sperre(spark_crafty.from_settings(cfg))
            fr = sp.fremd() if sp else ""
            if fr and not sp.gehalten:
                return classify("[WARNUNG] Abholen nicht möglich: " + fr)
            if auto and lag and lag.get("vorher") is not None:
                code = lag["cl"].wait_new_link(lag["vorher"], 90, art="profil")           # Spark hat selbst beendet und hochgeladen
                ans = ""
                if not code:
                    code, hint = spark_crafty.stop_and_fetch(lag["cl"], wait_s=60)
            elif spark_crafty.use_crafty(cfg):
                code, hint = spark_crafty.stop_and_fetch(spark_crafty.from_settings(cfg), wait_s=60)
                ans = ""
            else:
                with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                    code, ans = spark_rcon.stop_and_fetch(rc, cfg.get("logpfad", ""), wait_s=60, remote=spark_remote.from_settings(cfg))
        except RuntimeError as e:   # RconError, CraftyError, RemoteError
            return classify(f"[KRITISCH] {e}")
        finally:
            if sp:
                sp.freigeben()
            self._sp = None
        if not code:
            return classify("[WARNUNG] Kein Spark-Link erhalten. Antwort: " + (ans or "-")[:200] +
                            "\nTipp: Crafty einrichten oder Log-Pfad/FTP eintragen, dann wird der Link aus dem Log gelesen.")
        out = self._analyze(code, opts)
        return classify("[WARNUNG] " + hint) + out if hint else out

    def gh_check(self):
        import spark_github
        try:
            st, ch, er = self._gh_run()
            st["unread"] = 0
            spark_github.save_state(st)
            return classify(spark_github.report_text(st, er, alle=True))
        except Exception as e:
            return classify(f"[KRITISCH] GitHub-Prüfung fehlgeschlagen: {e!r}")

    def _analyze(self, arg, opts=None):
        self._last = None
        try:
            data, ctype = sa.load(arg)
            res = sa.analyse_data(data, ctype, self._with_log(opts))
            self._last = res
            self._cfg = res.get("config_full")
            try:
                sa.add_trend(res)
                sa.history_add(arg, res)
                sa.config_store(arg, res)
                spark_extras.massnahmen_pruefen(res)
            except Exception as e:
                spark_extras.log(f"Nachbearbeitung fehlgeschlagen: {e!r}")
            return classify(sa.render(res))
        except SystemExit as e:
            return classify(f"[KRITISCH] {e}")
        except Exception as e:
            spark_extras.log(f"Auswertung fehlgeschlagen: {e!r}")
            return classify(f"[KRITISCH] Fehler beim Auswerten: {e!r}")

    @staticmethod
    def _fixes(rep, kind, text):
        """Loesungen zu einem Befund: [{"was": ..., "ort": ...}]."""
        zl = getattr(rep, "config_lines", None)
        items = getattr(rep, "config_items", [])
        if kind == "TIP":
            ort = spark_wo.tip_ort(text, items, zl)
            return [{"was": "", "ort": schoener(ort)}] if ort else []
        if kind not in ("KRITISCH", "WARNUNG"):
            return []
        out = []
        for tip in getattr(rep, "fixes", {}).get(text, [])[:3]:
            ort = spark_wo.tip_ort(tip, items, zl)
            out.append({"was": schoener(tip), "ort": schoener(ort)})
        for tr, pr in THEMA:
            if re.search(tr, text):
                for it in getattr(rep, "config_items", []):
                    if re.search(pr, it["pfad"]) and it["wirkung"] in ("hoch", "mittel") and len(out) < 5:
                        fx = spark_extras.config_fix(it)
                        out.append({"was": schoener(f'{it["pfad"]}: {it["jetzt"]!r} → {it["ziel"]}. {it["warum"]}'),
                                    "ort": spark_wo.item_ort(it, zl),
                                    "kopie": fx["kopie"], "cfg": fx, "erledigt": fx["key"] in spark_extras.massnahmen_laden()})
                break
        return out

    def set_modus(self, m):
        import spark_github
        spark_github.save_settings(modus="experte" if m == "experte" else "einfach")
        return True

    def last_structured(self):
        """Letztes Ergebnis als Struktur fuer die uebersichtliche Ansicht (Kennzahlen, Abschnitte mit Stufen)."""
        r = self._last
        if not r or "report" not in r:
            return None
        secs = []
        for title, items in r["report"].sections:
            if not items:
                continue
            lv = sorted([i for i in items if i[0] in sa.LEVELS], key=lambda x: sa.LEVELS[x[0]])
            rest = [i for i in items if i[0] not in sa.LEVELS]
            ordered = rest + lv if title.startswith(("Zeitreihen", "Speicherbereiche", "Weitere Threads")) else lv + rest
            secs.append({"title": schoener(title), "items": [[k, schoener(t), self._fixes(r["report"], k, t), schoener(einfach_text(t))] for k, t in ordered]})
        m = r.get("metrics") or {}
        kp = []

        def add(label, val, fmt, sub, bad, warn, hi=True):
            if val is None:
                return
            lvl = "KRITISCH" if (val >= bad if hi else val <= bad) else "WARNUNG" if (val >= warn if hi else val <= warn) else "OK"
            kp.append({"label": label, "value": fmt.format(val), "sub": sub, "lvl": lvl})
        add("TPS", m.get("tps"), "{:.1f}", "Ziel 20", 15, 19, hi=False)
        add("MSPT (Median)", m.get("mspt_median"), "{:.1f} ms", "Limit 50 ms", 50, 35)
        add("Tick-Auslastung", m.get("auslastung"), "{:.0f} %", "Hauptthread", 95, 70)
        add("Heap", m.get("heap_pct"), "{:.0f} %", "Speicher belegt", 90, 80)
        add("GC-Anteil", m.get("gc_share"), "{:.1f} %", "Zeit in Garbage Collection", 10, 5)
        return {"head": [schoener(re.sub(r"\s+:", ":", h)) for h in (r.get("head") or [])], "sections": secs, "kpis": kp, "typ": r.get("typ")}

    def analyze(self, arg, opts=None):
        return self._analyze(arg.strip().strip('"'), opts)

    def compare(self, a, b, opts=None):
        try:
            ra = sa.analyse_data(*sa.load(a.strip().strip('"')), self._with_log(opts))
            rb = sa.analyse_data(*sa.load(b.strip().strip('"')), self._with_log(opts))
            self._last = sa.compare(ra, rb)
            self._cfg = rb.get("config_full") or ra.get("config_full")
            return classify(sa.render(self._last))
        except SystemExit as e:
            return classify(f"[KRITISCH] {e}")
        except Exception as e:
            return classify(f"[KRITISCH] Fehler beim Vergleich: {e!r}")

    def history(self):
        return classify("--- VERLAUF ---\n" + sa.history_text())

    def config_all(self):
        """Alle Konfigurationswerte des zuletzt ausgewerteten Profils mit Standard und Beschreibung."""
        full = self._cfg
        if not full:
            return classify("[WARNUNG] Erst ein Profil mit Konfigurationsdaten auswerten.")
        return classify(full)

    def configs_list(self):
        return sa.config_list()

    def configs_view(self, cid):
        """Gespeicherte Konfiguration: Werte und Aenderungen zur davor gespeicherten."""
        cur = sa.config_get(cid)
        if not cur:
            return {"titel": "", "werte": classify("[WARNUNG] Konfiguration nicht gefunden."), "diff": []}
        lst = sa.config_list()
        ids = [e["id"] for e in lst]
        prev = sa.config_get(ids[ids.index(cid) + 1]) if cid in ids and ids.index(cid) + 1 < len(ids) else None
        lab = spark_config.FILE_LABEL
        w = []
        for fid, vals in sorted(cur["files"].items()):
            w.append(f"--- {lab.get(fid, fid)} ---")
            w += [f"  {p} = {v!r}" for p, v in sorted(vals.items())]
        d = []
        if prev is None:
            d.append("[OK] Das ist die älteste gespeicherte Konfiguration – kein Vergleich möglich.")
        else:
            def sp(e):
                return "TPS " + (f"{e['tps']:.1f}" if e.get("tps") is not None else "–") + " · MSPT " + (f"{e['mspt']:.1f}" if e.get("mspt") is not None else "–")
            if cur.get("tps") is not None and prev.get("tps") is not None:
                dt = cur["tps"] - prev["tps"]
                d.append(f"[{'OK' if dt >= -0.2 else 'WARNUNG'}] Wirkung: {sp(prev)}  →  {sp(cur)}  ({'besser' if dt > 0.2 else 'schlechter' if dt < -0.2 else 'unverändert'})")
            diffs = sa.config_diff(cur, prev)
            if not diffs:
                d.append(f"[OK] Keine Änderungen gegenüber der Konfiguration vom {prev['zeit']}.")
            else:
                d.append(f"--- {len(diffs)} Änderungen gegenüber {prev['zeit']} ---")
                for art, fid, p, a, b in diffs:
                    f = lab.get(fid, fid)
                    d.append({"neu": f"[OK] neu: {f} {p} = {b!r}", "entfernt": f"[WARNUNG] entfernt: {f} {p} (war {a!r})",
                              "geaendert": f"[WARNUNG] geändert: {f} {p}: {a!r} -> {b!r}"}[art])
        return {"titel": f"{cur['zeit']} · {cur.get('plattform') or ''}", "werte": classify("\n".join(w)), "diff": classify("\n".join(d))}

    # ---- Massnahmen, Kurzbericht, Empfehlungsdatei, Verlaufsdaten, Waechter, Assistent
    def massnahme_toggle(self, fx):
        key = (fx or {}).get("key")
        if not key:
            return False
        if key in spark_extras.massnahmen_laden():
            spark_extras.massnahme_entfernen(key)
            return False
        tps = ((self._last or {}).get("metrics") or {}).get("tps")
        spark_extras.massnahme_markieren(fx, tps)
        return True

    def massnahmen_liste(self):
        return spark_extras.massnahmen_liste()

    def kurzbericht(self):
        return schoener(spark_extras.kurzbericht(self.last_structured()))

    def save_empfehlungen(self, path=None):
        items = getattr(((self._last or {}).get("report")), "config_items", None)
        if not items:
            return "Keine Konfigurations-Empfehlungen vorhanden – erst ein Profil mit Konfigurationsdaten auswerten."
        if path is None:
            r = self._main.create_file_dialog(webview.SAVE_DIALOG, save_filename="spark-empfehlungen.txt")
            path = r if isinstance(r, str) else (r[0] if r else None)
        if not path:
            return None
        with open(path, "w", encoding="utf-8") as f:
            f.write(schoener(spark_extras.empfehlungen_datei(items)))
        return f"Empfehlungen gespeichert: {path}"

    def history_data(self):
        h = sa.history_load()[-60:]
        return {"punkte": [{k: e.get(k) for k in ("zeit", "tps", "mspt", "heap", "last", "top", "quelle")} for e in h],
                "configs": [{"zeit": c["zeit"], "id": c["id"]} for c in sa.config_list()]}

    def waechter_status(self):
        w = self._waechter
        return {"alarm": schoener(w.alarm), "fehler": schoener(w.fehler), "tps": w.letzte_tps, "zeit": w.zeit}

    def waechter_test(self):
        import spark_github
        cfg = spark_github.load_settings()
        try:
            v = spark_extras.tps_abfragen(cfg)
        except RuntimeError as e:
            return classify(f"[KRITISCH] {e}")
        if v is None:
            return classify("[WARNUNG] Keine TPS-Antwort. Ist Spark installiert und der Server-Zugang (Crafty/RCON) eingerichtet?")
        return classify(f"[OK] Aktuelle TPS (letzte Minute): {v:.1f}")

    # ---- Live-Ueberwachung
    def live_start(self, opts=None):
        import spark_github
        c = spark_github.load_settings()
        o = opts or {}
        try:
            iv = max(5, min(120, int(o.get("intervall") or c.get("live_intervall") or 10)))
            sp = max(15, min(300, int(o.get("spark_alle") or c.get("live_spark_alle") or 30)))
        except (TypeError, ValueError):
            return {"ok": False, "msg": "Bitte gültige Sekundenwerte eingeben."}
        try:
            lp = max(30, min(1800, int(o.get("last_pause") or c.get("live_last_pause") or 300)))
        except (TypeError, ValueError):
            return {"ok": False, "msg": "Bitte gültige Sekundenwerte eingeben."}
        spark_github.save_settings(live_intervall=iv, live_spark_alle=sp, live_autostart=bool(o.get("autostart", c.get("live_autostart"))), live_discord=bool(o.get("discord", c.get("live_discord", True))), live_tagesbericht=bool(o.get("tagesbericht", c.get("live_tagesbericht"))), live_tagesbericht_h=max(0, min(23, int(next((x for x in (o.get("tagesbericht_h"), c.get("live_tagesbericht_h"), 20) if x not in (None, "")), 20)))),
                                   live_last=bool(o.get("last", c.get("live_last"))), live_last_pause=lp)
        c = spark_github.load_settings()
        stats, spark = spark_live.quellen(c)
        if not stats and not spark:
            return {"ok": False, "msg": "Kein Server-Zugang eingerichtet. Unter Einstellungen Crafty (empfohlen) oder RCON eintragen."}
        if self._live.laeuft:
            self._live.stop()
            time.sleep(0.2)
        snap = spark_dauer.snapshot_quelle(c)
        bc = ("?", "")
        if o.get("last", c.get("live_last")) and snap:
            try:
                bc = spark_dauer.broadcast_status(c)
            except Exception as e:
                bc = ("?", f"Prüfung fehlgeschlagen: {e}")
            if bc[0] != "aus" and not o.get("trotzdem"):
                snap = None
        self._live = spark_live.Live(stats, spark, spark_extras.discord_senden, self._piep, snapshot=snap, agent=spark_live.agent_quelle(c))
        try:
            import re as _re
            self._live.dauer_datei = os.path.join(spark_github.data_dir(), "live_verlauf_" + _re.sub(r"[^A-Za-z0-9_-]", "_", spark_github.server_aktiv()) + ".json")
            self._live.dauer.laden(self._live.dauer_datei)
        except Exception:
            self._live.dauer_datei = None
        self._live.last["broadcast"] = bc[0]
        if o.get("last") and not snap:
            self._live.last["hinweis"] = ("Dauer-Analyse nicht gestartet: Spark meldet sonst jeden Schnappschuss an alle Admins im Chat. "
                                          "Erst die Meldungen abschalten (Anleitung unten) – oder „trotzdem“ wählen.")
        self._live.start(c)
        return {"ok": True, "msg": "Live-Überwachung läuft."}

    @staticmethod
    def _piep():
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBeep(0x30)

    def live_stop(self):
        self._live.stop()
        return True

    def live_status(self, seit=None):
        d = self._live.status(seit)
        for a in d["alarme"]:
            a["text"] = schoener(a["text"])
        d["last"] = dict(d["last"])
        if d["last"].get("ergebnis") and d["last"]["ergebnis"].get("einstiege") and d["last"]["ergebnis"].get("quelle") != "plugin":
            d["last"]["ergebnis"] = dict(d["last"]["ergebnis"], einstiege={k: [[round(p, 1), pl, schoener(me)] for p, pl, me in v] for k, v in d["last"]["ergebnis"]["einstiege"].items()})
        if d.get("agent") and d["agent"].get("aktiv"):
            import spark_update
            info = getattr(self, "_upd", None)
            d["agent"] = dict(d["agent"], vergleich=spark_update.plugin_vergleich(d["agent"].get("version"), info), pruefung=bool(info) and not (info or {}).get("fehler"))
        return d

    def live_tagesbericht(self, senden=True):
        """Tagesbericht aus den Live-Daten; mit senden=True zusaetzlich per Discord (falls Adresse gesetzt)."""
        lv = getattr(self, "_live", None)
        if lv is None or not getattr(lv, "laeuft", False):
            return classify("[WARNUNG] Die Live-Überwachung läuft nicht – bitte erst starten, der Bericht nutzt deren Messdaten.")
        ok, txt = lv.tagesbericht_senden(nur_text=not senden)
        url = bool(lv.cfg.get("discord_url"))
        return classify(("[OK] " if ok else "[WARNUNG] ") + (("Per Discord gesendet." if senden and url else "Bericht (kein Discord gesetzt oder nur Anzeige):") if ok else "") + ("\n" + txt if ok else txt))

    def _chunks_client(self):
        import spark_crafty, spark_github
        cfg = spark_github.load_settings()
        if not spark_crafty.use_crafty(cfg):
            raise RuntimeError("Die Chunk-Auswertung liest die Claims über das Crafty-Panel – bitte zuerst unter Einstellungen einrichten.")
        return spark_crafty.from_settings(cfg)

    def chunks_spieler(self):
        """Alle Spieler mit Claims aus plugins/ChunkClaim/claims.yml (ueber Crafty)."""
        import spark_chunks
        try:
            cl = self._chunks_client()
            text = cl.read_file(spark_chunks.CLAIMS_PFAD)
        except Exception as e:
            return {"fehler": str(e)}
        if not text.strip():
            return {"fehler": "plugins/ChunkClaim/claims.yml nicht gefunden oder leer – ist das Plugin ChunkClaim installiert und wurden schon Chunks geclaimt?"}
        sp = spark_chunks.claims_parsen(text)
        self._claims = {s["uuid"]: s for s in sp}
        return {"spieler": [{"uuid": s["uuid"], "name": s["name"], "chunks": s["chunks"], "zonen": [[z["name"], len(z["chunks"])] for z in s["zonen"]]} for s in sp]}

    def chunks_gebiet(self, uuid):
        """Geclaimte Chunks eines Spielers mit der aktuellen Last je Chunk (chunks.json des Plugins SparkAuslesenAgent)."""
        import spark_chunks
        sp = (getattr(self, "_claims", None) or {}).get(uuid)
        if not sp:
            return {"fehler": "Spieler nicht gefunden – bitte die Spielerliste neu laden."}
        try:
            text = self._chunks_client().read_file(spark_chunks.CHUNKS_PFAD)
        except Exception as e:
            return {"fehler": str(e)}
        last = spark_chunks.last_parsen(text)
        g = spark_chunks.gebiet(sp, last)
        g["plugin"] = last is not None
        return g

    def chunks_laden_schub(self, uuid, liste):
        """Mehrere Chunks (Liste aus [welt, x, z]) kurz hintereinander anfordern; das Plugin laedt sie in kleinen Schueben und passt das Tempo dem Tick an."""
        import spark_chunks
        sp = (getattr(self, "_claims", None) or {}).get(uuid)
        if not sp:
            return {"fehler": "Spieler nicht gefunden – bitte die Spielerliste neu laden."}
        try:
            cl = self._chunks_client()
            vor = spark_chunks.last_parsen(cl.read_file(spark_chunks.CHUNKS_PFAD))
            t_vor = (vor or {}).get("t", 0)
            keys = []
            for welt, x, z in liste[:60]:
                cl.command(f"sparkagent chunk {welt} {int(x)} {int(z)}")
                keys.append(f"{welt} {int(x)} {int(z)}")
            last = None
            for _ in range(8):
                time.sleep(1.0)
                last = spark_chunks.last_parsen(cl.read_file(spark_chunks.CHUNKS_PFAD))
                if last and last.get("t", 0) > t_vor and all(k in last["chunks"] for k in keys):
                    break
        except Exception as e:
            return {"fehler": str(e)}
        g = spark_chunks.gebiet(sp, last)
        g["plugin"] = last is not None
        return g

    def live_dauer(self):
        """Verlauf der Zeitfenster (je ca. 1 Minute) aus dem Spark-Hintergrund-Profiler."""
        return {"v": self._live.dauer.version, "fenster": self._live.dauer.kurve()[-720:]}

    def live_broadcast(self):
        """Werden Spark-Meldungen an Admins im Chat gesendet? + Anleitung zum Abschalten."""
        import spark_github
        try:
            st, txt = spark_dauer.broadcast_status(spark_github.load_settings())
        except Exception as e:
            st, txt = "?", f"Prüfung fehlgeschlagen: {e}"
        return dict(spark_dauer.anleitung(), status=st, text=txt)

    def live_autostart(self):
        import spark_github
        c = spark_github.load_settings()
        if c.get("live_autostart") and not self._live.laeuft:
            try:
                self.live_start({"autostart": True})
            except Exception as e:
                spark_extras.log(f"Live-Autostart: {e!r}")

    def waechter_background(self):
        import spark_github

        def loop():
            while True:
                try:
                    if not self._live.laeuft:      # die Live-Ueberwachung liefert die TPS bereits
                        self._waechter.schritt(spark_github.load_settings())
                except Exception as e:
                    self._waechter.fehler = repr(e)
                time.sleep(30)
        threading.Thread(target=loop, daemon=True).start()

    # ---- Server-Profile
    def _srv_reset(self):
        if self._live.laeuft:
            self._live.stop()
        self._last = None
        self._cfg = None
        self._waechter = spark_extras.Waechter()

    def server_wechseln(self, name):
        import spark_github
        try:
            spark_github.server_wechseln(name)
        except KeyError:
            return {"ok": False, "msg": "Server nicht gefunden."}
        self._srv_reset()
        spark_extras.log(f"Server gewechselt: {name}")
        return {"ok": True, "msg": f"Aktiver Server: {name}"}

    def server_neu(self, name):
        import spark_github
        try:
            spark_github.server_neu(name)
        except ValueError as e:
            return {"ok": False, "msg": str(e)}
        self._srv_reset()
        return {"ok": True, "msg": f"Server „{name.strip()}“ angelegt – jetzt unter Einstellungen den Zugang eintragen."}

    def server_loeschen(self, name):
        import spark_github
        try:
            spark_github.server_loeschen(name)
        except ValueError as e:
            return {"ok": False, "msg": str(e)}
        self._srv_reset()
        return {"ok": True, "msg": f"Server „{name}“ entfernt."}

    # ---- Diagnose, Fehlerbericht, Wissensbasis, Neuerungen
    def _server_test_raw(self, cfg):
        import spark_crafty
        z = cfg.get("zugang") or ("crafty" if spark_crafty.use_crafty(cfg) else "ftp" if cfg.get("log_url") else "rcon" if cfg.get("rcon_pass")
                                  else "lokal" if cfg.get("logpfad") else "")
        if not z:
            return [("WARNUNG", "Kein Server-Zugang eingerichtet (Einstellungen).")]
        out = []
        for _cls, line in self.settings_test(z):
            t = html.unescape(line)
            m = re.match(r"^\[(KRITISCH|WARNUNG|OK)\]\s*(.*)$", t, re.S)
            out.append((m.group(1), m.group(2)) if m else ("OK", t))
        return out

    def diagnose(self):
        import spark_github
        res = spark_extras.diagnose(spark_github.load_settings(), spark_update.current_version(), self._server_test_raw)
        self._diag = res
        spark_extras.log("Diagnose: " + "; ".join(f"{k}:{t[:60]}" for k, t in res if k != "OK"))
        return classify("\n".join(f"[{k}] {t}" for k, t in res))

    def fehlerbericht(self):
        import spark_github
        return spark_extras.fehlerbericht(spark_github.load_settings(), spark_update.current_version(), getattr(self, "_diag", None))

    def js_error(self, msg):
        spark_extras.log("Oberfläche: " + str(msg)[:400])
        return True

    def wissen_update(self):
        import spark_github
        ok, t = spark_wissen.aktualisieren(spark_github.load_settings().get("token", ""))
        return {"ok": ok, "msg": t, "stand": spark_wissen.laden()["stand"]}

    def whats_new(self):
        """Neuerungen der installierten Version (einmalig nach einem Update) - aus den GitHub-Release-Notizen."""
        import spark_github
        ver = spark_update.current_version()
        c = spark_github.load_settings()
        if ver in ("", "dev") or c.get("letzte_version") == ver:
            return None
        spark_github.save_settings(letzte_version=ver)
        if not c.get("letzte_version"):      # erster Start nach Installation: nichts anzeigen
            return None
        try:
            r = spark_github._get(f"repos/{spark_update.REPO}/releases/tags/v{ver}", c.get("token", ""))
            return {"version": ver, "text": schoener(re.sub(r"\*\*|`|^#+\s*", "", r.get("body") or "", flags=re.M))[:2500]}
        except Exception:
            return None

    def wizard_ende(self):
        import spark_github
        spark_github.save_settings(wizard=True)
        return True

    def leitfaden_config(self, ziel=None):
        """Optimierungs-Leitfaden: liest die Server-Konfiguration (Crafty oder zuletzt gespeichert) und schlaegt anhand der echten Werte Aenderungen vor."""
        import spark_cfgread
        import spark_crafty
        import spark_github
        c = spark_github.load_settings()
        try:
            z = int(str(c.get("ziel_spieler") or 0) if ziel is None else (str(ziel).strip() or 0))
        except ValueError:
            z = -1
        if not 0 <= z <= 50:
            return {"fehler": "Bitte eine Spielerzahl von 1 bis 50 eingeben (oder das Feld leer lassen)."}
        spark_github.save_settings(ziel_spieler=z)
        spark_config.einstellungen_laden()
        quelle, texte, info, hinweise, zeilen, cfg = "", {}, {}, [], {}, None
        if spark_crafty.use_crafty(c):
            try:
                texte, info, fehler = spark_cfgread.aus_crafty(spark_crafty.from_settings(c))
                hinweise += [["WARNUNG", "Datei nicht lesbar – " + f] for f in fehler]
            except Exception as e:
                spark_extras.log(f"Leitfaden/Crafty: {e!r}")
                hinweise.append(["WARNUNG", f"Crafty-Dateizugriff nicht möglich: {e}"])
        if texte:
            sc, zeilen = spark_cfgread.parse_alle(texte)
            cfg = spark_config.Cfg(sc)
            quelle = f"Live von deinem Server (Crafty): {', '.join(sorted(texte))}"
        else:
            lst = sa.config_list()
            snap = sa.config_get(lst[0]["id"]) if lst else None
            if snap and snap.get("files"):
                cfg = spark_config.Cfg({})
                cfg.files = snap["files"]
                quelle = f"Zuletzt gespeicherte Konfiguration ({snap.get('zeit', '?')}, aus einem Spark-Profil) – Zeilennummern sind dabei nicht bekannt"
        if cfg is None or cfg.empty():
            return {"fehler": "Keine Server-Konfiguration verfügbar. Entweder Crafty unter Einstellungen einrichten (dann wird sie direkt vom Server gelesen) "
                              "oder zuerst ein Spark-Profil auswerten (daraus wird die Konfiguration gespeichert).", "hinweise": hinweise}
        md = {"system_statistics": {"java": {"vm_args": spark_cfgread.vm_args(info)}}, "platform_metadata": {}, "sources": {}}
        rep = sa.Report()
        tips = sa.Tips(rep)
        spark_config.analyse_config(md, rep, tips, False, None, cfg=cfg)
        rep.config_lines = zeilen
        items = sorted(rep.config_items, key=lambda x: {"hoch": 0, "mittel": 1, "niedrig": 2}.get(x["wirkung"], 3))
        karten = []
        done = spark_extras.massnahmen_laden()
        for it in items:
            fx = spark_extras.config_fix(it)
            karten.append({"datei": spark_wo.DATEI.get(it["fid"], it["fid"]), "pfad": it["pfad"], "jetzt": str(it["jetzt"]), "ziel": schoener(str(it["ziel"])),
                           "wirkung": it["wirkung"], "risiko": it["risiko"], "warum": schoener(it["warum"]),
                           "ort": spark_wo.item_ort(it, zeilen), "kopie": fx["kopie"], "cfg": fx, "erledigt": fx["key"] in done})
        extra = []
        for title, its in rep.sections:
            if title.startswith(("Eignung", "Konfiguration: Konsistenz")):
                extra.append({"title": schoener(title), "items": [[k, schoener(t), self._fixes(rep, k, t)] for k, t in its]})
        head = [f"Quelle: {quelle}", f"Optimiert für: {z} Spieler" if z else "Optimiert für: allgemeine Empfehlungen (keine Ziel-Spielerzahl gesetzt)"]
        self._last = {"typ": "leitfaden", "report": rep, "metrics": {}, "info": {"plattform": "Konfiguration", "dauer_s": 0}, "tips": list(tips), "head": head}
        return {"fehler": "", "quelle": quelle, "ziel": z, "head": head, "hinweise": hinweise, "karten": karten, "extra": extra,
                "dateien": sorted(cfg.files), "ok_text": "" if karten else "Keine der geprüften Einstellungen weicht von den Empfehlungen ab."}

    def leitfaden(self):
        return classify(spark_config.leitfaden_text())

    def config_doku(self, query=""):
        """Durchsucht die eingebaute Paper-Konfigurations-Doku (alle Optionen, Standardwerte, Beschreibungen)."""
        return classify("--- PAPER-KONFIGURATION: DOKU ---\n" + spark_config.doku_text(query))

    def save_report(self, path=None, fmt="html"):
        if self._last is None:
            return None
        if path is None:
            r = self._main.create_file_dialog(webview.SAVE_DIALOG, save_filename="spark-bericht." + ("md" if fmt == "md" else "html"))
            path = r if isinstance(r, str) else (r[0] if r else None)
        if not path:
            return None
        with open(path, "w", encoding="utf-8") as f:
            if fmt == "md":
                f.write(schoener(sa.render(self._last, "md")))
            else:
                import spark_github
                st = self.last_structured()
                f.write(spark_bericht.bericht(st, self.history_data()["punkte"], server=spark_github.server_aktiv(),
                                              version=spark_update.current_version()) if st else schoener(sa.render(self._last, "html")))
        return (f"Bericht gespeichert: {path}" + ("" if fmt == "md" else "  (im Browser öffnen, dort „Drucken → Als PDF speichern“)"))

    def analyze_viewer(self, opts=None):
        if self._viewer is None:
            return classify("[WARNUNG] Der Spark-Viewer ist nicht geöffnet. Erst „Spark-Viewer öffnen“ klicken.")
        try:
            url = self._viewer.get_current_url() or ""
        except Exception:
            return classify("[WARNUNG] Der Spark-Viewer wurde geschlossen.")
        if not sa.extract_code(url) or url.rstrip("/") == VIEWER_URL.rstrip("/"):
            return classify("[WARNUNG] Im Viewer ist gerade kein Profil geöffnet (URL: %s)." % url)
        return self._analyze(url, opts)

    def pick_file(self):
        r = self._main.create_file_dialog(webview.OPEN_DIALOG)
        return r[0] if r else None

    def open_viewer(self, arg=""):
        url = VIEWER_URL
        code = sa.extract_code(arg) if arg and "spark.lucko.me" in arg else None
        if code:
            url = VIEWER_URL + code
        if self._viewer is not None:
            try:
                self._viewer.load_url(url)
                return
            except Exception:
                self._viewer = None
        self._viewer = webview.create_window("Spark Viewer", url, width=1100, height=800, text_select=True)
        self._viewer.events.closed += lambda: setattr(self, "_viewer", None)


def selftest(path, report):
    """Automatischer Test der installierten App (fuer CI): SparkAuslesen.exe --selftest <profil> <report.json>"""
    import faulthandler
    import json
    import os
    import threading
    import time
    logf = open(report + ".log", "w", encoding="utf-8", buffering=1)
    faulthandler.enable(logf)
    faulthandler.dump_traceback_later(60, file=logf)

    def log(m):
        logf.write(time.strftime("%H:%M:%S ") + m + "\n")

    log("selftest start, python %s" % sys.version.split()[0])
    os.environ["SPARK_AUSLESEN_HOME"] = os.path.join(os.path.dirname(os.path.abspath(report)), "selftest_data")
    api = Api()
    api._selftest = True
    api.gh_background()
    api.update_background()
    api.waechter_background()
    threading.Thread(target=lambda: spark_wissen.auto_aktualisieren(__import__('spark_github').load_settings().get('token', '')), daemon=True).start()
    api._main = webview.create_window("Spark Auslesen", html=PAGE, js_api=api, width=1000, height=720, text_select=True)
    res = {}

    def js(code):
        log("js: " + code[:60])
        for attempt in range(3):  # WebView2-Start kann auf frischen Rechnern lange dauern
            try:
                return api._main.evaluate_js(code)
            except Exception as e:
                log("js-Fehler (Versuch %d): %r" % (attempt + 1, e))
                api._main.events.loaded.wait(60)
        return api._main.evaluate_js(code)

    def wait_out(needle, tries=60):
        out = ""
        for _ in range(tries):
            time.sleep(0.5)
            out = js("document.getElementById('out').textContent") or ""
            if needle in out:
                break
        return out

    def run():
        try:
            log("thread gestartet")
            log("loaded-Event: %r" % api._main.events.loaded.wait(90))
            time.sleep(1)
            res["seite_geladen"] = js("document.getElementById('go').textContent") == "Auswerten"
            ids = ("in", "in1", "in2", "go", "out", "upd", "deo", "ghuse", "loguse", "upbar", "upban", "upbtn", "rstart", "rstop", "dq",
                   "s_crafty_url", "s_crafty_token", "s_crafty_server", "s_ftp_url", "s_ftp_user", "s_ftp_pass", "s_rcon", "s_rcon_pass",
                   "charts", "ov", "dlg", "srvsel", "s_theme", "s_lang", "r-diag", "s_wissen", "alarm", "toast", "kt-m", "s_w_on", "s_w_min", "s_w_tps", "s_w_discord",
                   "s_logpfad", "s_ticks", "s_minutes", "s_gh_owners", "s_gh_token", "s_gh_map", "s_gh_hours", "s_version", "s_update")
            res["bedienelemente_ok"] = all(js("!!document.getElementById('%s')" % i) for i in ids)
            res["funktionen_ok"] = all(js("typeof %s==='function'" % f) for f in (
                "run", "cmp", "hist", "nav", "saveSection", "testConn", "loadSettings", "upinst", "rstart", "rstop", "cfgall", "leit", "doku",
                "copyOut", "saveMd", "save", "ghcheck", "pickInto", "zugang", "upcheck", "lagWizard", "setupWizard", "kurz", "empf",
                "drawCharts", "toast", "copyText", "wtest", "ktab", "openConfig", "srvChange", "srvNew", "diag", "fehlerbericht",
                "applyTheme", "applyLang", "showWhatsNew", "serieDlg", "serieStart"))
            import spark_github as _g
            import tempfile as _tf
            # Navigation: jede Seite wird sichtbar, die anderen verschwinden
            seiten = {}
            for v in ("auswerten", "vergleichen", "verlauf", "wissen", "einstellungen"):
                js("nav('%s')" % v)
                time.sleep(0.4)
                seiten[v] = js("document.querySelectorAll('.page.on').length") == 1 and js("document.getElementById('p-%s').classList.contains('on')" % v)
            res["navigation_ok"] = all(seiten.values())
            res["navigation_details"] = seiten
            # Einstellungsseite: Felder fuellen, speichern, Werte kommen zurueck, Geheimnisse nie im Klartext in der Datei
            js("nav('einstellungen')")
            time.sleep(0.6)
            lgp = os.path.join(_tf.gettempdir(), "selftest_latest.log")
            with open(lgp, "w", encoding="utf-8") as fh:
                fh.write("[21:14:03] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 3052ms or 61 ticks behind\n")
            js("zugang('lokal');document.getElementById('s_logpfad').value=%s;document.getElementById('s_ticks').value=150;"
               "document.getElementById('s_minutes').value=20;saveSection('server')" % json.dumps(lgp))
            time.sleep(1.5)
            sg = api.settings_get()
            res["einstellungen_server_ok"] = sg["logpfad"] == lgp and sg["zugang"] == "lokal" and sg["ticks_over"] == 150 and sg["profil_minuten"] == 20 and sg["server_status"].startswith("Log-Datei")
            js("document.getElementById('s_gh_owners').value='Fabim13, TestOrg';document.getElementById('s_gh_token').value='selftest-token-123';"
               "document.getElementById('s_gh_map').value='A=B';document.getElementById('s_gh_hours').value=3;saveSection('github')")
            time.sleep(1.5)
            sg = api.settings_get()
            raw_set = open(os.path.join(_g.data_dir(), "einstellungen.json"), encoding="utf-8").read()
            res["einstellungen_github_ok"] = sg["owners"] == "Fabim13, TestOrg" and sg["token_gesetzt"] and sg["zuordnung"] == "A=B" and sg["interval_h"] == 3 \
                and js("document.getElementById('s_gh_token').value") == "selftest-token-123" and _g.load_settings()["token"] == "selftest-token-123"
            res["token_verschluesselt_ok"] = "selftest-token-123" not in raw_set if os.name == "nt" else True
            res["einstellungen_validierung_ok"] = (not api.settings_save("github", {"interval_h": 999})["ok"]) and \
                (not api.settings_save("server", {"zugang": "ftp", "log_url": "kaputt"})["ok"]) and (not api.settings_save("server", {"zugang": ""})["ok"])
            res["verbindungstest_ok"] = any(l[0] == "OK" for l in api.settings_test("lokal"))
            out_log = " ".join(l[1] for l in api.analyze(path))
            res["log_ok"] = "Server-Log" in out_log and "3052" in out_log
            api.settings_save("server", {"zugang": "rcon", "rcon": "127.0.0.1:1", "rcon_pass": "pw", "ticks_over": 100, "profil_minuten": 30})
            res["rcon_fehler_ok"] = "Keine Verbindung" in " ".join(l[1] for l in api.rcon_start()) and api.settings_get()["rcon_gesetzt"]
            api.settings_save("server", {"zugang": "crafty", "crafty_url": "https://x:8443", "crafty_token": "tok", "ticks_over": 100, "profil_minuten": 30})
            res["crafty_ok"] = api.settings_get()["server_status"] == "Crafty" and "KRITISCH" == api.settings_test("crafty")[0][0]
            js("nav('auswerten')")
            time.sleep(0.5)
            res["live_status_ok"] = js("document.getElementById('live-tag').textContent") in ("bereit", "nicht eingerichtet")
            res["update_gui_ok"] = "text" in api.update_status() and isinstance(api.update_refresh(), dict)
            # Aufraeumen
            _g.save_settings(token="", zuordnung="", owners=["Fabim13"], interval_h=6, logpfad="", rcon_pass="", crafty_url="", crafty_token="",
                             crafty_fp="", zugang="", ticks_over=100, profil_minuten=30)
            js("nav('auswerten')")
            time.sleep(0.4)
            res["seite_geladen"] = js("document.getElementById('go').textContent") == "Auswerten"
            js("document.getElementById('in').value=%s; run()" % json.dumps(path))
            out = wait_out("SPARK-PROFIL")
            res["auswertung_ok"] = all(k in out for k in ("KRITISCH", "LaggyPlugin", "Empfehlungen", "Zeitverlauf"))
            st = api.last_structured()
            res["struktur_ok"] = bool(st and st["sections"] and st["kpis"] and any(len(i) >= 4 for sec in st["sections"] for i in sec["items"]))
            res["kurzbericht_ok"] = "Server-Check" in api.kurzbericht()
            ep = os.path.join(os.path.dirname(os.path.abspath(report)), "empfehlungen.txt")
            api.save_empfehlungen(ep)
            res["empfehlungen_ok"] = os.path.exists(ep) and os.path.getsize(ep) > 50
            cl = api.configs_list()
            res["configs_ok"] = bool(cl) and bool(api.configs_view(cl[0]["id"])["werte"])
            res["verlauf_daten_ok"] = len(api.history_data()["punkte"]) >= 1
            res["farbklassen_ok"] = js("document.querySelectorAll('span.KRITISCH').length") > 0
            js("nav('vergleichen');document.getElementById('in1').value=%s;document.getElementById('in2').value=%s; cmp()" % (json.dumps(path), json.dumps(path)))
            res["vergleich_ok"] = "Vergleich vorher" in wait_out("Vergleich vorher")
            res["konfig_alles_ok"] = any("Alle erkannten" in l[1] for l in api.config_all())
            res["konfig_doku_ok"] = any("disable-move-event" in l[1] for l in api.config_doku("hopper"))
            res["leitfaden_ok"] = any("LEITFADEN" in l[1] for l in api.leitfaden())
            js("nav('verlauf')")
            res["verlauf_ok"] = "VERLAUF" in wait_out("VERLAUF")
            rp = os.path.join(os.path.dirname(os.path.abspath(report)), "bericht.html")
            api.save_report(rp)
            res["export_ok"] = os.path.exists(rp) and os.path.getsize(rp) > 200
            res["bericht_ok"] = "Drucken" in open(rp, encoding="utf-8").read()
            dgl = api.diagnose()
            res["diagnose_ok"] = any("Datenordner" in l[1] for l in dgl) and "Spark Auslesen" in api.fehlerbericht()
            _last = api._last
            sv = api.server_neu("Selftest")
            res["server_profile_ok"] = sv["ok"] and "Selftest" in api.settings_get()["server_liste"] and api.server_loeschen("Selftest")["ok"] \
                and api.settings_get()["server_aktiv"] == "Standard"
            api._last = _last
            res["wissen_ok"] = bool(spark_wissen.laden()["plugin_hinweise"])
            mp = os.path.join(os.path.dirname(os.path.abspath(report)), "bericht.md")
            api.save_report(mp, "md")
            res["export_md_ok"] = os.path.exists(mp) and open(mp, encoding="utf-8").read().startswith("# Spark-Profil")
            res["ohne_viewer_warnung_ok"] = "nicht geöffnet" in api.analyze_viewer()[0][1]
            log("auswertung fertig, oeffne viewer")
            api.open_viewer("")
            url = ""
            for _ in range(40):
                time.sleep(1)
                try:
                    url = api._viewer.get_current_url() or ""
                except Exception:
                    url = ""
                if "spark.lucko.me" in url:
                    break
            res["viewer_url"] = url
            res["viewer_ok"] = "spark.lucko.me" in url
            res["viewer_ohne_profil_warnung_ok"] = "kein Profil" in api.analyze_viewer()[0][1]
            res["fehlerfall_ok"] = "weder Datei" in api.analyze("!!!")[0][1]
            time.sleep(2)
        except Exception as e:
            import traceback
            res["exception"] = repr(e)
            log(traceback.format_exc())
        log("ergebnis: %r" % res)
        res["ok"] = all(v for k, v in res.items() if k.endswith("_ok") or k == "seite_geladen") and "exception" not in res
        with open(report, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)
        os._exit(0 if res["ok"] else 1)

    try:
        webview.start(lambda: threading.Thread(target=run, daemon=True).start())
        log("webview.start beendet")
    except BaseException:
        import traceback
        log("webview.start Fehler: " + traceback.format_exc())
        raise


def main():
    if "--github-check" in sys.argv:        # Aufgabenplanung: ohne Fenster pruefen und beenden
        import spark_github
        spark_github.run_headless()
        return
    if len(sys.argv) >= 4 and sys.argv[1] == "--soak":          # Langzeittest ohne Fenster (CI)
        import spark_soak
        return sys.exit(spark_soak.main(sys.argv[2], sys.argv[3]))
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2], sys.argv[3])
    api = Api()
    api._main = webview.create_window("Spark Auslesen " + __import__("spark_update").current_version(), html=PAGE, js_api=api, width=1180, height=800, min_size=(760, 520), text_select=True)
    def hintergrund():
        for fn in (api.gh_background, api.update_background, api.waechter_background, api.live_autostart):
            try:
                fn()
            except Exception as e:
                spark_extras.log(f"Hintergrund-Start {fn.__name__}: {e!r}")
    webview.start(hintergrund)


if __name__ == "__main__":
    main()
