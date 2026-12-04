#!/usr/bin/env python3
"""Windows-App: Auswertung + eingebetteter Spark-Viewer (Edge WebView2 via pywebview)."""
import html
import sys

import webview

import spark_auslesen as sa

VIEWER_URL = "https://spark.lucko.me/"

PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
body{margin:0;font:14px Segoe UI,sans-serif;background:#181e30;color:#e6e9f2;display:flex;flex-direction:column;height:100vh}
#bar{display:flex;gap:6px;padding:10px;background:#232b45;flex-wrap:wrap}
input{flex:1;min-width:240px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff}
button{padding:7px 12px;border:0;border-radius:6px;background:#f5b324;color:#222;font-weight:600;cursor:pointer}
button.s{background:#3b4670;color:#fff}button:disabled{opacity:.5}
pre{flex:1;margin:0;padding:14px;overflow:auto;font:13px Consolas,monospace;white-space:pre-wrap}
.KRITISCH{color:#ff6b5b;font-weight:700}.WARNUNG{color:#ffb84d;font-weight:700}.OK{color:#5fd38d}.H{color:#6cb6ff;font-weight:700}
</style></head><body>
<div id="bar">
<input id="in" placeholder="Spark-Link oder Code einfügen …" autofocus>
<button id="go" onclick="run()">Auswerten</button>
<button class="s" onclick="pick()">Datei öffnen…</button>
<button class="s" onclick="viewer()">Spark-Viewer öffnen</button>
<button class="s" onclick="cur()">Seite aus Viewer auswerten</button>
</div><pre id="out">Link oder Code einfügen und „Auswerten“ klicken – oder im Spark-Viewer
ein Profil öffnen und dann „Seite aus Viewer auswerten“ wählen.</pre>
<script>
const out=document.getElementById('out'),inp=document.getElementById('in'),go=document.getElementById('go');
inp.addEventListener('keydown',e=>{if(e.key==='Enter')run()});
function show(lines){out.innerHTML=lines.map(l=>{const t=l[0];return '<span class="'+t+'">'+l[1]+'</span>'}).join('\\n');out.scrollTop=0}
async function wrap(p){go.disabled=true;out.textContent='Lade und werte aus …';try{show(await p)}finally{go.disabled=false}}
function run(){const v=inp.value.trim();if(v)wrap(pywebview.api.analyze(v))}
function cur(){wrap(pywebview.api.analyze_viewer())}
async function pick(){const p=await pywebview.api.pick_file();if(p){inp.value=p;run()}}
function viewer(){pywebview.api.open_viewer(inp.value.trim())}
</script></body></html>"""


def classify(text):
    """Text -> [(css-klasse, html-escaped zeile)]"""
    rows = []
    for line in text.splitlines():
        cls = next((t for t in ("KRITISCH", "WARNUNG", "OK") if line.startswith(f"[{t}")), "")
        if line.startswith(("---", "===", " SPARK")):
            cls = "H"
        rows.append((cls, html.escape(line)))
    return rows


class Api:
    def __init__(self):
        self.main = None
        self.viewer = None

    def _analyze(self, arg):
        try:
            data, ctype = sa.load(arg)
            rep = sa.build_report(data, ctype)
            if rep["typ"] == "health":
                return classify(sa.render_health(rep))
            return classify(sa.render(sa.analyse(rep["data"]), rep["data"]))
        except SystemExit as e:
            return classify(f"[KRITISCH] {e}")
        except Exception as e:
            return classify(f"[KRITISCH] Fehler beim Auswerten: {e!r}")

    def analyze(self, arg):
        return self._analyze(arg.strip().strip('"'))

    def analyze_viewer(self):
        if self.viewer is None:
            return classify("[WARNUNG] Der Spark-Viewer ist nicht geöffnet. Erst „Spark-Viewer öffnen“ klicken.")
        try:
            url = self.viewer.get_current_url() or ""
        except Exception:
            return classify("[WARNUNG] Der Spark-Viewer wurde geschlossen.")
        if not sa.extract_code(url) or url.rstrip("/") == VIEWER_URL.rstrip("/"):
            return classify("[WARNUNG] Im Viewer ist gerade kein Profil geöffnet (URL: %s)." % url)
        return self._analyze(url)

    def pick_file(self):
        r = self.main.create_file_dialog(webview.OPEN_DIALOG)
        return r[0] if r else None

    def open_viewer(self, arg=""):
        url = VIEWER_URL
        code = sa.extract_code(arg) if arg and "spark.lucko.me" in arg else None
        if code:
            url = VIEWER_URL + code
        if self.viewer is not None:
            try:
                self.viewer.load_url(url)
                return
            except Exception:
                self.viewer = None
        self.viewer = webview.create_window("Spark Viewer", url, width=1100, height=800)
        self.viewer.events.closed += lambda: setattr(self, "viewer", None)


def selftest(path, report):
    """Automatischer Test der installierten App (fuer CI): python SparkAuslesen.exe --selftest <profil> <report.json>"""
    import json
    import os
    import threading
    import time
    import faulthandler
    logf = open(report + ".log", "w", encoding="utf-8", buffering=1)
    faulthandler.enable(logf)
    faulthandler.dump_traceback_later(60, file=logf)  # Stack-Dump falls es haengt

    def log(m):
        logf.write(time.strftime("%H:%M:%S ") + m + "\n")

    log("selftest start, python %s" % sys.version.split()[0])
    api = Api()
    api.main = webview.create_window("Spark Auslesen", html=PAGE, js_api=api, width=1000, height=720)
    res = {}

    def js(code):
        log("js: " + code[:60])
        return api.main.evaluate_js(code)

    def run():
        try:
            log("thread gestartet")
            time.sleep(4)
            res["seite_geladen"] = js("document.getElementById('go').textContent") == "Auswerten"
            js("document.getElementById('in').value=%s; run()" % json.dumps(path))
            out = ""
            for _ in range(60):
                time.sleep(0.5)
                out = js("document.getElementById('out').textContent") or ""
                if "SPARK-PROFIL" in out:
                    break
            res["auswertung_ok"] = all(k in out for k in ("KRITISCH", "LaggyPlugin", "EMPFEHLUNGEN"))
            res["farbklassen_ok"] = js("document.querySelectorAll('span.KRITISCH').length") > 0
            res["ohne_viewer_warnung"] = "nicht geöffnet" in (api.analyze_viewer()[0][1])
            log("auswertung fertig, oeffne viewer")
            api.open_viewer("")
            url = ""
            for _ in range(40):
                time.sleep(1)
                try:
                    url = api.viewer.get_current_url() or ""
                except Exception:
                    url = ""
                if "spark.lucko.me" in url:
                    break
            res["viewer_url"] = url
            res["viewer_ok"] = "spark.lucko.me" in url
            res["viewer_ohne_profil_warnung"] = "kein Profil" in api.analyze_viewer()[0][1]
            res["fehlerfall_ok"] = "weder Datei" in api.analyze("!!!")[0][1]
            time.sleep(2)  # Zeit fuer Screenshot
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
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2], sys.argv[3])
    api = Api()
    api.main = webview.create_window("Spark Auslesen", html=PAGE, js_api=api, width=1000, height=720)
    webview.start()


if __name__ == "__main__":
    main()
