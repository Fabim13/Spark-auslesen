"""Simulation: zwei Programm-Kopien (zwei Prozesse mit getrennten Datenordnern = zwei PCs) arbeiten gleichzeitig mit EINEM Server.
Ein Fake-Crafty-HTTP-Server bildet Crafty, Spark und (optional) das Plugin SparkAuslesenAgent nach und protokolliert alle Konsolenbefehle.
Aufruf: python tests/sim/sim_multi.py   (Exit-Code 0 = alle Szenarien bestanden)"""
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HIER, "..", ".."))


# ----------------------------------------------------------------------------------------------- Fake-Server
class Server:
    def __init__(self, plugin):
        self.plugin = plugin
        self.lock = threading.Lock()
        self.log = ["[10:00:00 INFO]: Done (1s)!"]
        self.befehle = []                    # (token, befehl)
        self.profiler = None                 # Token des Startenden
        self.sperre = {"v": 1, "owner": "", "name": "", "bis": 0}
        self.n = 0

    def add(self, *zeilen):
        for z in zeilen:
            self.log.append(f"[{time.strftime('%H:%M:%S')} INFO]: [⚡] {z}")      # echte Sekunden: gleiche Zeilen moeglich

    def befehl(self, tok, cmd):
        with self.lock:
            self.befehle.append((tok, cmd))
            a = cmd.split()
            if a[:2] == ["spark", "tps"]:
                self.add("TPS from last 5s, 10s, 1m, 5m, 15m:", " *20.0, *20.0, *20.0, *20.0, *20.0",
                         "Tick durations (min/med/95%ile/max ms) from last 10s, 1m:", " 20.0/30.0/40.0/50.0;  20.0/30.0/40.0/50.0",
                         "CPU usage from last 10s, 1m, 15m:", " 10%, 10%, 10%  (system)", " 5%, 5%, 5%  (process)")
            elif a[:3] == ["spark", "profiler", "start"]:
                if self.profiler:
                    self.add("A profiler is already running! Run '/spark profiler stop' first.")
                else:
                    self.profiler = tok
                    self.add("Profiler is now running! (async)")
            elif a[:3] == ["spark", "profiler", "stop"]:
                if self.profiler:
                    self.n += 1
                    self.add("Profiler stopped & upload complete!", f"https://spark.lucko.me/PROF{self.n:04d}x")
                    self.profiler = None
                else:
                    self.add("The profiler isn't running!")
            elif a[:3] == ["spark", "profiler", "open"]:
                self.n += 1
                self.add("Profiler live viewer:", f"https://spark.lucko.me/LIVE{self.n:04d}x")
            elif a[0] == "sparkagent" and self.plugin:
                if a[1] == "lock":
                    if not self.sperre["owner"] or self.sperre["bis"] / 1000 <= time.time() or self.sperre["owner"] == a[2]:
                        self.sperre = {"v": 1, "owner": a[2], "name": " ".join(a[4:]), "bis": (time.time() + int(a[3])) * 1000}
                elif a[1] == "unlock" and a[2] in (self.sperre["owner"], "*"):
                    self.sperre = {"v": 1, "owner": "", "name": "", "bis": 0}

    def datei(self, pfad):
        if not self.plugin:
            return None
        if pfad.endswith("lock.json"):
            return json.dumps(self.sperre)
        if pfad.endswith("live.json"):
            t = int(time.time() * 1000)
            return json.dumps({"v": 1, "t": t, "tps": [20.0, 20.0, 20.0], "mspt": {"avg": 20, "med": 18, "p95": 30, "max": 45},
                               "jvm": {"heap_used": 3 << 30, "heap_max": 12 << 30, "cpu_proc": 30.0, "gc_ms": 0}, "spieler": {"online": 3, "max": 50},
                               "welten": [], "sampler": {"n": 100, "aktiv": 40, "plugins": {"X": 20}, "einstiege": {}, "heiss": {}},
                               "verlauf": [{"t": t - 10000, "tps": 20, "med": 18, "p95": 30, "max": 45, "ram": 25, "cpu": 30, "sp": 3, "ak": 40, "pl": {"X": 20}}]})
        return None


class RealServer:
    """Gleiche Schnittstelle wie Server, aber hinter dem Fake-Crafty laeuft ein ECHTER Paper-Server (mit echtem Spark und echtem Plugin):
    Befehle gehen in dessen Konsole (FIFO), das Log kommt aus logs/latest.log, Dateien von der Platte."""

    def __init__(self, verzeichnis, plugin_sichtbar=True):
        self.dir, self.plugin = verzeichnis, plugin_sichtbar
        self.lock = threading.Lock()
        self.befehle = []

    def log_von(self, datei):
        """datei=True: logs/latest.log (Dateiformat), False: Konsolenausgabe (server.log, wie die Crafty-Konsole)."""
        try:
            with open(os.path.join(self.dir, "logs", "latest.log") if datei else os.path.join(self.dir, "server.log"), encoding="utf-8", errors="replace") as f:
                return f.read().splitlines()[-1500:]
        except OSError:
            return []

    def befehl(self, tok, cmd):
        with self.lock:
            self.befehle.append((tok, cmd))
        with open(os.path.join(self.dir, "cmd"), "w", encoding="utf-8") as f:
            f.write(cmd + "\n")

    def datei(self, pfad):
        if not self.plugin and "SparkAuslesenAgent" in pfad:
            return None
        try:
            with open(os.path.join(self.dir, pfad), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    @property
    def sperre(self):
        try:
            return json.loads(self.datei("plugins/SparkAuslesenAgent/lock.json") or self.__class__._leer)
        except ValueError:
            return json.loads(self._leer)

    _leer = '{"owner": ""}'


def starte(server):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, obj, code=200):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _tok(self):
            return (self.headers.get("Authorization") or "").replace("Bearer ", "")

        def do_GET(self):
            if self.path.endswith("/api/v2/servers"):
                return self._send({"status": "ok", "data": [{"server_id": "S1", "server_name": "Test"}]})
            if self.path.endswith("/stats"):
                return self._send({"status": "ok", "data": {"running": True, "cpu": 30, "mem": 4 << 30, "mem_percent": 33, "online": 3, "max": 50,
                                                           "players": "['a', 'b', 'c']", "started": "2026-01-01", "crashed": False}})
            if "/logs" in self.path:
                with server.lock:
                    z = server.log_von("file=true" in self.path) if hasattr(server, "log_von") else list(server.log)
                    return self._send({"status": "ok", "data": z})
            self._send({"status": "error", "error": "NOT_FOUND"}, 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode("utf-8", "replace")
            if self.path.endswith("/stdin"):
                server.befehl(self._tok(), body.strip())
                return self._send({"status": "ok", "data": ""})
            if self.path.endswith("/files"):
                d = server.datei(json.loads(body).get("path", ""))
                if d is None:
                    return self._send({"status": "error", "error": "FILE_NOT_FOUND"}, 404)
                return self._send({"status": "ok", "data": d})
            self._send({"status": "error"}, 404)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ----------------------------------------------------------------------------------------------- Worker (ein "PC")
def worker(szenario, port, token, startat):
    import types
    sys.modules.setdefault("webview", types.ModuleType("webview"))
    sys.path.insert(0, ROOT)
    import spark_github
    import spark_gui
    spark_github.save_settings(zugang="crafty", crafty_url=f"http://127.0.0.1:{port}", crafty_token=token, live_intervall=5,
                               live_spark_alle=15, ticks_over=100, profil_minuten=5)
    api = spark_gui.Api()
    api._analyze = lambda code, opts=None: [("OK", f"ANALYSE {code}")]        # kein Netz: nur den Link merken
    while time.time() < startat:
        time.sleep(0.005)
    out = {}
    if szenario in ("start", "start_ohne"):
        out["start"] = " | ".join(str(x[-1]) if isinstance(x, (list, tuple)) else str(x) for x in api.rcon_start())
        time.sleep(float(os.environ.get("SIM_WARTE", "2")))
        out["stop"] = " | ".join(str(x[-1]) if isinstance(x, (list, tuple)) else str(x) for x in api.rcon_stop())
    elif szenario == "live":
        r = api.live_start({"intervall": 5, "spark_alle": 15, "last": False})
        time.sleep(float(os.environ.get("SIM_LIVE", "13")))
        st = api.live_status()
        out["live"] = {"ok": r.get("ok"), "agent": st["agent"].get("aktiv"), "punkte": len(st["punkte"]), "quelle": (st["letzte"] or {}).get("quelle"),
                       "tps": max([p.get("tps1m") or 0 for p in st["punkte"]] or [0]), "fehler": st["fehler"]}
        api.live_stop()
        if not st["agent"].get("aktiv"):                      # Diagnose: Spark-Weg direkt probieren
            import spark_live, spark_github
            _, sp = spark_live.quellen(spark_github.load_settings())
            t = sp()
            out["diag"] = {"antwort": (t or "")[-400:], "parse": spark_live.spark_parse(t or "")}
    print("RESULT " + json.dumps(out, ensure_ascii=False), flush=True)


# ----------------------------------------------------------------------------------------------- Szenarien
REAL = os.environ.get("SIM_REAL_DIR", "")


def lauf(szenario, plugin, anzahl=2, extra_env=None):
    srv = RealServer(REAL, plugin) if REAL else Server(plugin)
    http_srv = starte(srv)
    port = http_srv.server_address[1]
    startat = time.time() + 6
    extra_env = dict(extra_env or {}, **({"SIM_LIVE": "28", "SIM_WARTE": "4"} if REAL else {}))
    procs = []
    for i in range(anzahl):
        env = dict(os.environ, SPARK_AUSLESEN_HOME=tempfile.mkdtemp(prefix=f"pc{i}_"), PYTHONIOENCODING="utf-8", **(extra_env or {}))
        procs.append(subprocess.Popen([sys.executable, __file__, "--worker", szenario, str(port), f"TOKEN-PC{i + 1}", str(startat)],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", env=env))
    res = []
    for p in procs:
        out, _ = p.communicate(timeout=180)
        m = re.findall(r"^RESULT (.*)$", out, re.M)
        res.append(json.loads(m[-1]) if m else {"fehler": out[-1500:]})
    http_srv.shutdown()
    return srv, res


FAILS = []


def pruefe(bed, text):
    print(("  ok:   " if bed else "  FAIL: ") + text)
    if not bed:
        FAILS.append(text)


def zaehle(srv, teil):
    return [t for t, c in srv.befehle if teil in c]


def main():
    print("== 1. Zwei PCs starten gleichzeitig ein Lag-Profil (mit Plugin = Profil-Sperre)")
    srv, (a, b) = lauf("start", True)
    texte = [a.get("start", a.get("fehler", "")), b.get("start", b.get("fehler", ""))]
    print("   PC1:", texte[0][:160]); print("   PC2:", texte[1][:160])
    oks = [t for t in texte if "[OK]" in t]
    pruefe(len(oks) == 1, "genau einer startet das Profil")
    pruefe(any("hat gerade ein Profil gestartet" in t for t in texte), "der andere bekommt die Sperr-Meldung (wer hat es gestartet)")
    pruefe(len(zaehle(srv, "profiler start")) == 1, "am Server kommt nur ein 'profiler start' an")
    pruefe(any("Abholen nicht möglich" in x.get("stop", "") for x in (a, b)), "der Zweite kann das fremde Profil nicht abholen/stoppen")
    if REAL:
        pruefe(any(re.search(r"ANALYSE [A-Za-z0-9]{6,}", x.get("stop", "")) for x in (a, b)), "der Starter bekommt einen Spark-Link seines Profils")
    else:
        pruefe(any("ANALYSE PROF" in x.get("stop", "") for x in (a, b)) and not any("ANALYSE LIVE" in x.get("stop", "") for x in (a, b)),
               "der Starter bekommt sein eigenes Profil (Link PROF…)")
    pruefe(srv.sperre["owner"] == "", "Sperre ist nach dem Abholen wieder frei")

    print("== 2. Wie 1, aber OHNE Plugin (nur Spark-Schutz)")
    srv, (a, b) = lauf("start_ohne", False)
    texte = [a.get("start", a.get("fehler", "")), b.get("start", b.get("fehler", ""))]
    print("   PC1:", texte[0][:160]); print("   PC2:", texte[1][:160])
    pruefe(len([t for t in texte if "[OK]" in t]) <= 1, "höchstens einer meldet einen sauberen Start")
    pruefe(any("nicht angefasst" in t or "Gleichzeitig" in t for t in texte), "der andere wird abgelehnt oder auf die Gleichzeitigkeit hingewiesen")
    cmds = [c for _, c in srv.befehle]
    starts = [i for i, c in enumerate(cmds) if "profiler start" in c]
    stops = [i for i, c in enumerate(cmds) if "profiler stop" in c]
    pruefe(len(starts) == 2 and stops and min(stops) > max(starts),
           "beide 'start' kamen an (ohne Plugin keine Sperre), aber der Zweite hat den fremden Profiler nicht automatisch beendet")

    print("== 3. Live-Überwachung auf zwei PCs, mit Plugin")
    srv, (a, b) = lauf("live", True)
    print("   PC1:", a); print("   PC2:", b)
    pruefe(all(x.get("live", {}).get("ok") and x["live"]["agent"] and x["live"]["punkte"] >= 2 for x in (a, b)), "beide zeigen Live-Daten vom Plugin")
    pruefe(len(zaehle(srv, "spark tps")) == 0, "kein einziger '/spark tps' in der Konsole (nur Datei-Lesen)")

    print("== 4. Live-Überwachung auf zwei PCs, ohne Plugin (Spark-Weg)")
    srv, (a, b) = lauf("live", False)
    print("   PC1:", a); print("   PC2:", b)
    pruefe(all(x.get("live", {}).get("ok") and x["live"]["tps"] == 20.0 for x in (a, b)), "beide bekommen TPS über /spark tps")
    print("   Konsolenbefehle gesamt:", len(srv.befehle), "(davon /spark tps:", len(zaehle(srv, "spark tps")), ")")

    print("\nERGEBNIS:", "ALLES OK" if not FAILS else f"{len(FAILS)} FEHLER")
    for f in FAILS:
        print(" -", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(sys.argv[2], int(sys.argv[3]), sys.argv[4], float(sys.argv[5]))
    else:
        sys.exit(main())
