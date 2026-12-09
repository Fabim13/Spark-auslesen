"""Live-Ueberwachung: fragt den laufenden Server regelmaessig ab (Crafty-Status + '/spark tps'), zeichnet den Verlauf auf
und meldet Probleme sofort (App-Banner, optional Discord)."""
import ast
import re
import threading
import time
from collections import deque

PREFIX = re.compile(r"^\[\d\d:\d\d:\d\d(?: [A-Z]+\]| \[[^\]]*/[A-Z]+\]|\] \[[^\]]*/[A-Z]+\]):\s*(?:\[[^\]]{1,3}\]\s*)?")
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


def _block_ort(key, pos=None):
    """'world 160 320' (Chunk-Ecke in Bloecken) -> lesbare Block-Koordinaten, wenn moeglich die Mitte der Entities."""
    try:
        w, cx, cz = str(key).rsplit(" ", 2)
        cx, cz = int(cx), int(cz)
    except ValueError:
        return str(key)
    p = (pos or {}).get(key)
    if p:
        return f"{w} X {p[0]:.0f} Y {p[1]:.0f} Z {p[2]:.0f}"
    return f"{w} X {cx + 8} Z {cz + 8}"


class Live:
    def __init__(self, stats=None, spark=None, senden=None, piepen=None, jetzt=time.time, snapshot=None, agent=None):
        """stats() -> dict (Crafty-Status) | None; spark() -> Text der '/spark tps'-Antwort | None;
        snapshot() -> (SamplerData | None, Hinweis): Schnappschuss des Spark-Hintergrund-Profilers fuer die Last-Analyse."""
        import spark_dauer
        self.stats, self.spark, self.senden, self.piepen, self.jetzt = stats, spark, senden, piepen, jetzt
        self.snapshot = snapshot
        self.agent = agent            # agent() -> dict aus live.json | None (Plugin SparkAuslesenAgent)
        self._agent_t = None
        self._agent_neu = 0
        self._agent_hist = 0
        self._agent_d = None
        self._tb_tag = ""
        self.dauer_datei = None
        self._dauer_v = -1
        self._dauer_t = 0.0
        self.agent_info = {"aktiv": False, "hinweis": ""}
        self.dauer = spark_dauer.Dauer()
        self.last = {"aktiv": False, "phase": "", "hinweis": "", "ergebnis": None, "naechste": 0, "dauer_v": 0}
        self._last_gemeldet = {}
        self.punkte = deque(maxlen=MAX_PUNKTE)
        self.ereignisse = deque(maxlen=MAX_EREIGNISSE)
        self.alarme = {}          # schluessel -> {"stufe","text","seit"}
        self.fehler = ""
        self.laeuft = False
        self.cfg = {}
        self._lock = threading.RLock()   # schuetzt Messpunkte/Ereignisse/Alarme/Dauer gegen gleichzeitiges Lesen (Oberflaeche) und Schreiben (Mess-Thread)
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
        with self._lock:
            self._ereignis_(stufe, text)

    def _ereignis_(self, stufe, text):
        self.ereignisse.appendleft({"zeit": time.strftime("%H:%M:%S", time.localtime(self.jetzt())), "stufe": stufe, "text": text})

    def _regel(self, key, bad, stufe, text, n_noetig=1, ok_text=""):
        """Alarm bei n_noetig aufeinanderfolgenden Verstoessen; Entwarnung beim ersten guten Wert."""
        with self._lock:
            self._regel_(key, bad, stufe, text, n_noetig, ok_text)

    def _regel_(self, key, bad, stufe, text, n_noetig, ok_text):
        if bad:
            self._n[key] = self._n.get(key, 0) + 1
            if self._n[key] >= n_noetig and key not in self.alarme:
                self.alarme[key] = {"stufe": stufe, "text": text, "seit": time.strftime("%H:%M", time.localtime(self.jetzt()))}
                self._ereignis(stufe, text)
                ur = self._ursache() if key in ("tps", "mspt") else ""
                if ur:
                    self._ereignis("INFO", "Mögliche Ursache: " + ur)
                self._melden(key, stufe, text + ("\nMögliche Ursache: " + ur if ur else ""))
            elif key in self.alarme:
                self.alarme[key]["text"] = text
        else:
            self._n[key] = 0
            if key in self.alarme:
                del self.alarme[key]
                self._ereignis("OK", ok_text or "Wieder normal: " + text)

    def _dauer_sichern(self, now, sofort=False):
        if not self.dauer_datei or self.dauer.version == self._dauer_v or (not sofort and now - self._dauer_t < 300):
            return
        self._dauer_t, self._dauer_v = now, self.dauer.version
        self.dauer.speichern(self.dauer_datei)

    def tagesbericht_text(self):
        import spark_dauer
        return spark_dauer.tagesbericht(self.dauer.kurve(), self.jetzt(), grenze=float(self.cfg.get("waechter_tps") or 17))

    def tagesbericht_senden(self, nur_text=False):
        """-> (ok, Text/Hinweis). Sendet per Discord, wenn eine Adresse gesetzt ist."""
        txt = self.tagesbericht_text()
        if not txt:
            return False, "Noch zu wenig Messdaten für einen Bericht (mindestens 3 Minuten Live-Daten nötig)."
        url = self.cfg.get("discord_url")
        if nur_text or not url or not self.senden:
            return True, txt
        try:
            self.senden(url, txt)
        except Exception as e:
            return False, f"Discord-Versand fehlgeschlagen: {e}"
        return True, txt

    def _tagesbericht_pruefen(self, now):
        """Einmal pro Tag zur eingestellten Stunde (nur wenn dieser PC Discord-Meldungen senden darf)."""
        if not self.cfg.get("live_tagesbericht") or not self.cfg.get("live_discord", True) or not self.cfg.get("discord_url"):
            return
        lt = time.localtime(now)
        tag = time.strftime("%Y-%m-%d", lt)
        h = self.cfg.get("live_tagesbericht_h")
        if lt.tm_hour < (20 if h in (None, "") else int(h)) or self._tb_tag == tag:
            return
        self._tb_tag = tag
        ok, txt = self.tagesbericht_senden()
        self._ereignis("INFO" if ok else "WARNUNG", "Tagesbericht per Discord gesendet" if ok else txt)

    def _ping_regel(self, d, pa):
        liste = [x for x in (d.get("spieler_liste") or []) if isinstance(x, dict)]
        hoch = [x for x in liste if (x.get("p") or 0) >= 200]
        schlecht = len(hoch) >= 3 and len(hoch) * 4 >= len(liste)
        tps_ok = (pa.get("tps1m") or 0) >= 19
        self._regel("ping", schlecht, "WARNUNG",
                    f"Hoher Ping bei {len(hoch)} von {len(liste)} Spielern (ab 200 ms)" + (" – der Server selbst läuft normal, das liegt eher an deren Verbindung" if tps_ok else ""), 3,
                    "Ping wieder normal")

    def _langsamer_tick(self):
        ag = (self._agent_d or {}).get("langsam") or {}
        liste = ag.get("liste") or []
        if not liste:
            return ""
        z = liste[-1]
        if self.jetzt() * 1000 - (z.get("t") or 0) > 180000:
            return ""
        pl = ", ".join(f"{n} {p:.0f} %" for n, p in list((z.get("pl") or {}).items())[:2])
        return f"letzter langsamer Tick {z.get('ms', 0):.0f} ms" + (f" – {pl}" if pl else "") + (f" ({z['ein']})" if z.get("ein") else "")

    def _ursache(self):
        """Kurzer Text, woher die Last gerade kommt (groesste Plugins, Entities) - aus den letzten Plugin- bzw. Spark-Daten."""
        try:
            teile = []
            erg = self.last.get("ergebnis") or {}
            am = erg.get("auslastung") or 0
            pl = [(n, p) for n, p in (erg.get("plugins") or []) if n.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit")][:3]
            if pl:
                teile.append("Plugins: " + ", ".join(f"{n} {p * am / 100:.0f} % der Tick-Zeit" if am else f"{n} {p:.0f} %" for n, p in pl))
            ag = self._agent_d or {}
            ent = sum(w.get("entities") or 0 for w in ag.get("welten") or [])
            hs = ag.get("hotspots") or {}
            ch = hs.get("chunks") or {}
            if ent:
                teile.append(f"{ent} Entities geladen" + (f", dichtester Chunk bei {_block_ort(next(iter(ch)), hs.get('chunks_pos'))} ({next(iter(ch.values())):.0f} Entities)" if ch else ""))
            lt = self._langsamer_tick()
            if lt:
                teile.append(lt)
            br = [(n, p) for n, p in (erg.get("bereiche") or [])][:1]
            if br and not pl:
                teile.append(f"Bereich {br[0][0]} {br[0][1]:.0f} %")
            return "; ".join(teile)
        except Exception:
            return ""

    def _melden(self, key, stufe, text):
        t = self.jetzt()
        if t - self._gemeldet.get(key, 0) < 600:
            return
        self._gemeldet[key] = t
        url = self.cfg.get("discord_url") if self.cfg.get("live_discord", True) else ""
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

    def _regeln(self, d):
        g = float(self.cfg.get("waechter_tps") or 17)
        if "tps1m" in d:
            self._regel("tps", d["tps1m"] < g or d.get("tps10s", 20) < g - 3, "KRITISCH" if d["tps1m"] < 12 else "WARNUNG",
                        f"TPS nur {d.get('tps10s', d['tps1m']):.1f} (aktuell) / {d['tps1m']:.1f} (1 min), Grenze {g:g} – Lag-Profil aufnehmen!", 2)
        self._regel("mspt", d.get("mspt_med", 0) > float(self.cfg.get("live_mspt") or 45), "WARNUNG",
                    f"Tick-Dauer im Median {d.get('mspt_med', 0):.0f} ms (Grenze 50 ms) – kaum noch Reserve", 2)
        if d.get("mspt_max", 0) > 250:
            self._ereignis("WARNUNG", f"Lag-Spitze: ein Tick dauerte {d['mspt_max']:.0f} ms")
        self._regel("cpu", (d.get("cpu_proc") or 0) >= 90, "WARNUNG", f"Prozessor-Last {d.get('cpu_proc') or 0:.0f} %", 3)

    def _agent_lesen(self, now):
        """Frische Daten des Plugins oder None (nicht installiert / haengt) -> dann gilt der Spark-Weg."""
        import spark_agent
        try:
            d = self.agent()
        except Exception as e:
            d = None
            self.agent_info["hinweis"] = f"Plugin: {e}"
        if d and d.get("t") != self._agent_t:
            self._agent_t = d.get("t")
            self._agent_neu = now
            if not self.agent_info["aktiv"]:
                self._ereignis("INFO", "Plugin „SparkAuslesenAgent“ liefert Live-Daten")
            if not self._agent_hist:           # erster Kontakt: Verlauf des Plugins uebernehmen
                for h in d.get("verlauf") or []:
                    q = spark_agent.punkt({"tps": [h.get("tps") or 0] * 3, "mspt": {"med": h.get("med"), "p95": h.get("p95"), "max": h.get("max")},
                                           "jvm": {"cpu_proc": h.get("cpu", -1)}, "spieler": {"online": h.get("sp")}})
                    q["t"] = (h.get("t") or 0) / 1000.0
                    q["quelle"] = "plugin"
                    with self._lock:
                        self.punkte.append(q)
            rows = spark_agent.fenster(d, self._agent_hist)
            if rows:
                with self._lock:
                    self.dauer.aufnehmen(rows)
                self._agent_hist = max(r["start"] for r in rows)
            erg = spark_agent.last(d)
            if erg:
                self.last["ergebnis"] = erg
                self._last_warnen(erg)
            self._agent_d = d
        frisch = bool(d) and now - self._agent_neu < max(45.0, 4 * float(self.cfg.get("live_intervall") or 10))
        if not frisch and self._agent_neu and self.agent_info["aktiv"]:
            self._ereignis("WARNUNG", "Plugin liefert keine neuen Daten mehr – Rückfall auf Spark-Abfragen")
        self.agent_info["aktiv"] = frisch
        if frisch:
            self.agent_info["hinweis"] = ""
            return self._agent_d
        return None

    # ---- ein Messschritt
    def schritt(self):
        now = self.jetzt()
        try:
            self._tagesbericht_pruefen(now)
            self._dauer_sichern(now)
        except Exception as e:
            self.fehler = f"Tagesbericht: {e}"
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
        d = self._agent_lesen(now) if (self.agent and laeuft) else None
        if d:
            import spark_agent
            pa = spark_agent.punkt(d)
            p.update(pa)
            p["quelle"] = "plugin"
            self._regeln(pa)
            self._ping_regel(d, pa)
        elif self.spark and laeuft and now - self._spark_zeit >= float(self.cfg.get("live_spark_alle") or 30):
            self._spark_zeit = now
            try:
                d = spark_parse(self.spark() or "")
            except Exception as e:
                d = {}
                self.fehler = f"/spark tps fehlgeschlagen: {e}"
            if d:
                p.update(d)
                self._regeln(d)
        with self._lock:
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
        if self.snapshot and self.cfg.get("live_last"):
            threading.Thread(target=self._last_loop, daemon=True).start()

    # ---- Last-Analyse / Dauerkurve: Schnappschuesse des dauerhaft laufenden Spark-Hintergrund-Profilers
    def _last_loop(self):
        pause = max(30, min(1800, int(self.cfg.get("live_last_pause") or 300)))
        self.last["aktiv"] = True
        while not self._stop.is_set():
            if self.agent_info["aktiv"]:
                self.last["phase"] = "Plugin liefert live"
                self._stop.wait(10)
                continue
            self.last["phase"] = "Hole Daten …"
            self.last["naechste"] = 0
            try:
                self.last_schritt()
            except Exception as e:
                self.last["hinweis"] = f"Last-Analyse: {e}"
            self.last["phase"] = "Pause"
            self.last["naechste"] = self.jetzt() + pause
            self._stop.wait(pause)
        self.last["aktiv"] = False
        self.last["phase"] = ""

    def last_schritt(self):
        """Ein Schnappschuss. Gibt das Ergebnis zurueck (oder None, wenn nichts geholt werden konnte)."""
        import spark_dauer
        sd, hinweis = self.snapshot()
        self.last["hinweis"] = hinweis or ""
        if not sd:
            return None
        rows = spark_dauer.fenster(sd)
        with self._lock:
            self.dauer.aufnehmen(rows)
        m = spark_dauer.uebersicht(sd)
        pl = sorted((m.get("sources") or {}).items(), key=lambda kv: -kv[1])[:10]
        erg = {"zeit": time.strftime("%H:%M:%S", time.localtime(self.jetzt())), "t": self.jetzt(), "fenster": len(rows),
               "auslastung": m.get("auslastung"), "plugins": pl,
               "methoden": sorted((m.get("hot") or {}).items(), key=lambda kv: -kv[1])[:8],
               "bereiche": [(k, v) for k, v in sorted((m.get("kategorien") or {}).items(), key=lambda kv: -kv[1]) if v >= 1][:8],
               "einstiege": {k: v[:4] for k, v in (m.get("einstiege") or {}).items()}}
        self.last["ergebnis"] = erg
        self._last_warnen(erg)
        return erg

    def _last_warnen(self, erg):
        pl = erg["plugins"]
        for name, p in pl[:3]:
            if p >= 25 and (erg["auslastung"] or 0) >= 35 and name.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit", "fabric", "forge") \
                    and self.jetzt() - self._last_gemeldet.get(name, 0) > 1800:
                self._last_gemeldet[name] = self.jetzt()
                self._ereignis("WARNUNG", f"Plugin „{name}“ verbraucht im Schnitt {p:.0f} % der aktiven Server-Zeit")

    def stop(self):
        try:
            self._dauer_sichern(self.jetzt(), True)
        except Exception:
            pass
        self._stop.set()
        self.laeuft = False
        self._ereignis("INFO", "Live-Überwachung beendet")

    def zusammenfassung(self):
        with self._lock:
            pts = list(self.punkte)
        tps = [p["tps1m"] for p in pts if "tps1m" in p]
        ms = [p["mspt_med"] for p in pts if "mspt_med" in p]
        sp = [p["spieler"] for p in pts if p.get("spieler") is not None]
        return {"min_tps": min(tps) if tps else None, "mspt_mittel": sum(ms) / len(ms) if ms else None,
                "max_spieler": max(sp) if sp else None, "messungen": len(pts)}

    def status(self, seit=None):
        with self._lock:
            return self._status(seit)

    def _status(self, seit):
        pts = [p for p in self.punkte if seit is None or p["t"] > seit]
        return {"laeuft": self.laeuft, "fehler": self.fehler, "alarme": list(self.alarme.values()), "ereignisse": list(self.ereignisse)[:40],
                "punkte": pts, "letzte": self.letzte, "last": dict(self.last, dauer_v=self.dauer.version), "auffaellig": self.dauer.auffaellig(), "agent": dict(self.agent_info, vorhanden=self.agent is not None, url=__import__("spark_agent").RELEASE_URL, version=(self._agent_d or {}).get("version") if self.agent_info["aktiv"] else None, selbst=((self._agent_d or {}).get("selbst"), ((self._agent_d or {}).get("sampler") or {}).get("pause_us_avg")) if self.agent_info["aktiv"] else None, hotspots=(self._agent_d or {}).get("hotspots") if self.agent_info["aktiv"] else None, welten=(self._agent_d or {}).get("welten") if self.agent_info["aktiv"] else None, spieler_liste=(self._agent_d or {}).get("spieler_liste") if self.agent_info["aktiv"] else None, langsam=(self._agent_d or {}).get("langsam") if self.agent_info["aktiv"] else None, last=(self._agent_d or {}).get("last") if self.agent_info["aktiv"] else None, spieler_last=(self._agent_d or {}).get("spieler_last") if self.agent_info["aktiv"] else None), "summe": self.zusammenfassung(), "jetzt": self.jetzt()}


def quellen(cfg):
    """(stats, spark) fuer den eingerichteten Zugang. Crafty: Status + Konsole/Log; RCON: nur '/spark tps'."""
    import spark_crafty
    import spark_rcon
    if spark_crafty.use_crafty(cfg):
        cl = spark_crafty.from_settings(cfg)

        def stats():
            return cl.stats()

        def spark():
            def stand():
                zeilen = cl.log_lines(file=False)
                # Neue Antwort erkennen ueber die ANZAHL der Antworten (nicht ueber den Zeilentext: zwei PCs koennen in derselben Sekunde
                # dieselbe Zeile erzeugen)
                return "\n".join(zeilen[-60:]), sum(1 for z in zeilen if "TPS from last" in z)
            _, vor = stand()
            cl.command("spark tps")
            for _ in range(6):
                time.sleep(1.5)
                t, nach = stand()
                if nach > vor or (nach != vor and nach > 0):
                    return t
            return None
        return stats, spark
    if cfg.get("rcon_pass"):
        def spark():
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                return rc.command("spark tps")
        return None, spark
    return None, None



def agent_quelle(cfg):
    """agent() fuer das Plugin SparkAuslesenAgent (nur ueber Crafty lesbar) oder None."""
    import spark_agent
    import spark_crafty
    if not spark_crafty.use_crafty(cfg):
        return None
    cl = spark_crafty.from_settings(cfg)
    return lambda: spark_agent.lesen(cl)
