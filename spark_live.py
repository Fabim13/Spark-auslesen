"""Live-Ueberwachung: fragt den laufenden Server regelmaessig ab (Crafty-Status + '/spark tps'), zeichnet den Verlauf auf
und meldet Probleme sofort (App-Banner, optional Discord)."""
import ast
import re
import threading
import time
from collections import deque

PREFIX = re.compile(r"^\[\d\d:\d\d:\d\d [A-Z]+\]:\s*(?:\[[^\]]{1,3}\]\s*)?")
MAX_PUNKTE = 720          # bei 10 s Abstand = 2 Stunden
MAX_EREIGNISSE = 80


def _zahlen(s):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]


def spark_parse(text):
    """Liest TPS, Tick-Dauer und CPU aus der Antwort von '/spark tps' (letzter Block). -> dict oder {}"""
    lines = [PREFIX.sub("", l).strip() for l in (text or "").splitlines()]
    lines = [re.sub(r"\x1b\[[0-9;]*m|§.", "", l) for l in lines]
    idx = max((i for i, l in enumerate(lines) if l.startswith("TPS from last")), default=None)
    if idx is None or idx + 1 >= len(lines):
        return {}
    out = {}
    v = _zahlen(lines[idx + 1])
    if len(v) >= 5:
        out.update(tps5s=v[0], tps10s=v[1], tps1m=v[2], tps5m=v[3], tps15m=v[4])
    else:
        return {}
    for i in range(idx + 2, min(idx + 14, len(lines))):
        l = lines[i]
        if l.startswith("Tick durations") and i + 1 < len(lines):
            parts = lines[i + 1].split(";")
            a = _zahlen(parts[0])
            if len(a) >= 4:
                out.update(mspt_min=a[0], mspt_med=a[1], mspt_p95=a[2], mspt_max=a[3])
        elif l.startswith("CPU usage"):
            for j in (i + 1, i + 2):
                if j < len(lines):
                    z = _zahlen(lines[j].split("(")[0])
                    if z and "(process)" in lines[j]:
                        out["cpu_proc"] = z[0]
                    elif z and "(system)" in lines[j]:
                        out["cpu_sys"] = z[0]
    return out


def _spieler(s):
    if isinstance(s, (list, tuple)):
        return sorted(str(x) for x in s)
    try:
        v = ast.literal_eval(s) if isinstance(s, str) and s.startswith("[") else []
        return sorted(str(x) for x in v)
    except Exception:
        return []


class Live:
    def __init__(self, stats=None, spark=None, senden=None, piepen=None, jetzt=time.time, profil=None):
        """stats() -> dict (Crafty-Status) | None; spark() -> Text der '/spark tps'-Antwort | None;
        profil(sekunden) -> (Ergebnis-Metriken | None, Hinweis) fuer die Last-Analyse (kurzes Spark-Profil)."""
        self.stats, self.spark, self.senden, self.piepen, self.jetzt = stats, spark, senden, piepen, jetzt
        self.profil = profil
        self.last = {"aktiv": False, "phase": "", "hinweis": "", "ergebnis": None, "verlauf": [], "naechste": 0}
        self._last_gemeldet = {}
        self.punkte = deque(maxlen=MAX_PUNKTE)
        self.ereignisse = deque(maxlen=MAX_EREIGNISSE)
        self.alarme = {}          # schluessel -> {"stufe","text","seit"}
        self.fehler = ""
        self.laeuft = False
        self.cfg = {}
        self._n = {}
        self._spark_zeit = 0
        self._gestartet = None
        self._spieler = None
        self._nicht_erreichbar = 0
        self._gemeldet = {}
        self._stop = threading.Event()
        self._thread = None
        self.letzte = {}

    # ---- Ereignisse / Alarme
    def _ereignis(self, stufe, text):
        self.ereignisse.appendleft({"zeit": time.strftime("%H:%M:%S", time.localtime(self.jetzt())), "stufe": stufe, "text": text})

    def _regel(self, key, bad, stufe, text, n_noetig=1, ok_text=""):
        """Alarm bei n_noetig aufeinanderfolgenden Verstoessen; Entwarnung beim ersten guten Wert."""
        if bad:
            self._n[key] = self._n.get(key, 0) + 1
            if self._n[key] >= n_noetig and key not in self.alarme:
                self.alarme[key] = {"stufe": stufe, "text": text, "seit": time.strftime("%H:%M", time.localtime(self.jetzt()))}
                self._ereignis(stufe, text)
                self._melden(key, stufe, text)
            elif key in self.alarme:
                self.alarme[key]["text"] = text
        else:
            self._n[key] = 0
            if key in self.alarme:
                del self.alarme[key]
                self._ereignis("OK", ok_text or "Wieder normal: " + text)

    def _melden(self, key, stufe, text):
        t = self.jetzt()
        if t - self._gemeldet.get(key, 0) < 600:
            return
        self._gemeldet[key] = t
        url = self.cfg.get("discord_url")
        if url and self.senden:
            try:
                self.senden(url, ("🔴 " if stufe == "KRITISCH" else "⚠️ ") + text)
            except Exception as e:
                self.fehler = f"Discord: {e}"
        if stufe == "KRITISCH" and self.piepen:
            try:
                self.piepen()
            except Exception:
                pass

    # ---- ein Messschritt
    def schritt(self):
        now = self.jetzt()
        p = {"t": now}
        st = None
        if self.stats:
            try:
                st = self.stats()
                self._nicht_erreichbar = 0
                self.fehler = ""
            except Exception as e:
                self._nicht_erreichbar += 1
                self.fehler = f"Server-Status nicht abrufbar: {e}"
        if st:
            p.update(running=bool(st.get("running")), cpu_jvm=st.get("cpu"), ram=st.get("mem_percent"), ram_gb=(st.get("mem") or 0) / 1024 ** 3,
                     spieler=st.get("online"), max=st.get("max"))
            names = _spieler(st.get("players"))
            if self._spieler is not None:
                for n in sorted(set(names) - set(self._spieler)):
                    self._ereignis("INFO", f"{n} ist beigetreten")
                for n in sorted(set(self._spieler) - set(names)):
                    self._ereignis("INFO", f"{n} hat verlassen")
            self._spieler = names
            if self._gestartet and st.get("started") and st["started"] != self._gestartet:
                self._ereignis("WARNUNG", "Server wurde neu gestartet")
            self._gestartet = st.get("started") or self._gestartet
            self._regel("offline", not st.get("running"), "KRITISCH",
                        "Server ist abgestürzt (Crash-Erkennung)" if st.get("crashed") else "Server läuft nicht", 1, "Server läuft wieder")
            self._regel("ram", (st.get("mem_percent") or 0) >= float(self.cfg.get("live_ram") or 92), "WARNUNG",
                        f"Arbeitsspeicher fast voll ({st.get('mem_percent')} % des Rechners)", 3)
        else:
            self._regel("offline", self._nicht_erreichbar >= 2 and self.stats is not None, "KRITISCH", "Server/Panel nicht erreichbar", 1, "Verbindung wieder da")
        laeuft = p.get("running") is not False
        if self.spark and laeuft and now - self._spark_zeit >= float(self.cfg.get("live_spark_alle") or 30):
            self._spark_zeit = now
            try:
                d = spark_parse(self.spark() or "")
            except Exception as e:
                d = {}
                self.fehler = f"/spark tps fehlgeschlagen: {e}"
            if d:
                p.update(d)
                g = float(self.cfg.get("waechter_tps") or 17)
                self._regel("tps", d["tps1m"] < g or d["tps10s"] < g - 3, "KRITISCH" if d["tps1m"] < 12 else "WARNUNG",
                            f"TPS nur {d['tps10s']:.1f} (10 s) / {d['tps1m']:.1f} (1 min), Grenze {g:g} – Lag-Profil aufnehmen!", 2)
                self._regel("mspt", d.get("mspt_med", 0) > float(self.cfg.get("live_mspt") or 45), "WARNUNG",
                            f"Tick-Dauer im Median {d.get('mspt_med', 0):.0f} ms (Grenze 50 ms) – kaum noch Reserve", 2)
                if d.get("mspt_max", 0) > 250:
                    self._ereignis("WARNUNG", f"Lag-Spitze: ein Tick dauerte {d['mspt_max']:.0f} ms")
                self._regel("cpu", (d.get("cpu_proc") or 0) >= 90, "WARNUNG", f"Prozessor-Last {d.get('cpu_proc'):.0f} %", 3)
        self.punkte.append(p)
        self.letzte = {k: v for k, v in p.items()}
        return p

    # ---- Hintergrund
    def start(self, cfg):
        self.cfg = dict(cfg)
        if self.laeuft:
            return
        self._stop.clear()
        self.laeuft = True
        self._spark_zeit = 0
        self._ereignis("INFO", "Live-Überwachung gestartet")

        def loop():
            while not self._stop.is_set():
                try:
                    self.schritt()
                except Exception as e:
                    self.fehler = repr(e)
                self._stop.wait(max(3.0, float(self.cfg.get("live_intervall") or 10)))
            self.laeuft = False
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        if self.profil and self.cfg.get("live_last"):
            threading.Thread(target=self._last_loop, daemon=True).start()

    # ---- Last-Analyse: laufend kurze Profile, die zeigen, WER gerade die Last verbraucht
    def _last_loop(self):
        dauer = max(20, min(180, int(self.cfg.get("live_last_dauer") or 45)))
        pause = max(5, min(900, int(self.cfg.get("live_last_pause") or 60)))
        self.last["aktiv"] = True
        while not self._stop.is_set():
            self.last["phase"] = f"Messung läuft ({dauer} s) …"
            self.last["naechste"] = 0
            try:
                self.last_schritt(dauer)
            except Exception as e:
                self.last["hinweis"] = f"Last-Analyse: {e}"
            self.last["phase"] = "Pause"
            self.last["naechste"] = self.jetzt() + pause
            self._stop.wait(pause)
        self.last["aktiv"] = False
        self.last["phase"] = ""

    def last_schritt(self, dauer):
        """Eine Messung. Gibt das Ergebnis zurueck (oder None, wenn uebersprungen)."""
        m, hinweis = self.profil(dauer)
        self.last["hinweis"] = hinweis or ""
        if not m:
            return None
        pl = sorted((m.get("sources") or {}).items(), key=lambda kv: -kv[1])[:10]
        erg = {"zeit": time.strftime("%H:%M:%S", time.localtime(self.jetzt())), "t": self.jetzt(), "dauer": dauer, "code": m.get("code", ""),
               "auslastung": m.get("auslastung"), "plugins": pl,
               "methoden": sorted((m.get("hot") or {}).items(), key=lambda kv: -kv[1])[:8],
               "bereiche": [(k, v) for k, v in sorted((m.get("kategorien") or {}).items(), key=lambda kv: -kv[1]) if v >= 1][:8],
               "einstiege": {k: v[:4] for k, v in (m.get("einstiege") or {}).items()},
               "frames": {k: v[:2] for k, v in list((m.get("plugin_frames") or {}).items())[:6]}}
        self.last["ergebnis"] = erg
        self.last["verlauf"] = (self.last["verlauf"] + [{"t": erg["t"], "auslastung": erg["auslastung"], "plugins": dict(pl[:5])}])[-60:]
        for name, p in pl[:3]:
            if p >= 25 and (erg["auslastung"] or 0) >= 35 and name.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit", "fabric", "forge") \
                    and self.jetzt() - self._last_gemeldet.get(name, 0) > 1800:
                self._last_gemeldet[name] = self.jetzt()
                self._ereignis("WARNUNG", f"Plugin „{name}“ verbraucht gerade {p:.0f} % der aktiven Server-Zeit")
        return erg

    def stop(self):
        self._stop.set()
        self.laeuft = False
        self._ereignis("INFO", "Live-Überwachung beendet")

    def zusammenfassung(self):
        pts = list(self.punkte)
        tps = [p["tps1m"] for p in pts if "tps1m" in p]
        ms = [p["mspt_med"] for p in pts if "mspt_med" in p]
        sp = [p["spieler"] for p in pts if p.get("spieler") is not None]
        return {"min_tps": min(tps) if tps else None, "mspt_mittel": sum(ms) / len(ms) if ms else None,
                "max_spieler": max(sp) if sp else None, "messungen": len(pts)}

    def status(self, seit=None):
        pts = [p for p in self.punkte if seit is None or p["t"] > seit]
        return {"laeuft": self.laeuft, "fehler": self.fehler, "alarme": list(self.alarme.values()), "ereignisse": list(self.ereignisse)[:40],
                "punkte": pts, "letzte": self.letzte, "last": self.last, "summe": self.zusammenfassung(), "jetzt": self.jetzt()}


def quellen(cfg):
    """(stats, spark) fuer den eingerichteten Zugang. Crafty: Status + Konsole/Log; RCON: nur '/spark tps'."""
    import spark_crafty
    import spark_rcon
    if spark_crafty.use_crafty(cfg):
        cl = spark_crafty.from_settings(cfg)

        def stats():
            return cl.stats()

        def spark():
            def letzter():
                t = "\n".join(cl.log_lines(file=False)[-60:])
                z = [l for l in t.splitlines() if "TPS from last" in l]
                return t, (z[-1] if z else "")
            _, vor = letzter()
            cl.command("spark tps")
            for _ in range(6):
                time.sleep(1.5)
                t, nach = letzter()
                if nach and nach != vor:
                    return t
            return None
        return stats, spark
    if cfg.get("rcon_pass"):
        def spark():
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                return rc.command("spark tps")
        return None, spark
    return None, None


def profil_quelle(cfg, analyse):
    """profil(sekunden) fuer die Last-Analyse: kurzes Spark-Profil aufnehmen und auswerten.
    Ein bereits laufendes (eigenes) Profil wird NICHT beendet - die Messung wird dann uebersprungen."""
    import spark_crafty
    import spark_rcon
    import spark_remote
    crafty = spark_crafty.use_crafty(cfg)
    if not crafty and not cfg.get("rcon_pass"):
        return None

    def profil(sekunden):
        if crafty:
            cl = spark_crafty.from_settings(cfg)
            vorher = cl.snapshot()
            ans = spark_rcon._antwort(cl, f"spark profiler start --timeout {int(sekunden)}")
            if spark_rcon.ALREADY_RX.search(ans) and not spark_rcon.STARTED_RX.search(ans):
                return None, "Es läuft bereits ein anderes Profil – Messung übersprungen."
            if not spark_rcon.STARTED_RX.search(ans):
                return None, "Profiler konnte nicht gestartet werden: " + (ans or "keine Antwort")[:120]
            time.sleep(sekunden + 2)            # Spark beendet das Profil selbst (--timeout), kein manuelles Stoppen
            code = cl.wait_new_link(vorher, 60)
        else:
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                ans = rc.command("spark profiler start") or ""
                if spark_rcon.ALREADY_RX.search(ans) and not spark_rcon.STARTED_RX.search(ans):
                    return None, "Es läuft bereits ein anderes Profil – Messung übersprungen."
                time.sleep(sekunden)
                code, _ = spark_rcon.stop_and_fetch(rc, cfg.get("logpfad", ""), wait_s=60, remote=spark_remote.from_settings(cfg))
        if not code:
            return None, "Kein Spark-Link im Log gefunden."
        res = analyse(code)
        m = dict(res.get("metrics") or {})
        m["code"] = code
        return m, ""
    return profil
