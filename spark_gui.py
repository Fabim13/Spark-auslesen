#!/usr/bin/env python3
"""Windows-App: Auswertung + eingebetteter Spark-Viewer (Edge WebView2 via pywebview)."""
import html
import re
import sys
import threading
import time

import webview

import spark_auslesen as sa
import spark_config

VIEWER_URL = "https://spark.lucko.me/"

PAGE = """<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
body{margin:0;font:14px Segoe UI,sans-serif;background:#181e30;color:#e6e9f2;display:flex;flex-direction:column;height:100vh}
.bar{display:flex;gap:6px;padding:8px 10px;background:#232b45;flex-wrap:wrap;align-items:center}
.bar+.bar{background:#1d243b;padding-top:4px}
input[type=text]{flex:1;min-width:240px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff}
button{padding:7px 12px;border:0;border-radius:6px;background:#f5b324;color:#222;font-weight:600;cursor:pointer}
button.s{background:#3b4670;color:#fff}button:disabled{opacity:.5}label{font-size:13px;color:#b9c1dc}
pre{flex:1;margin:0;padding:14px;overflow:auto;font:13px Consolas,monospace;white-space:pre-wrap}
.KRITISCH{color:#ff6b5b;font-weight:700}.WARNUNG{color:#ffb84d;font-weight:700}.OK{color:#5fd38d}.H{color:#6cb6ff;font-weight:700}.T{color:#9fe0a8}
</style></head><body>
<div class="bar" id="upbar" style="display:none;background:#2f5d2f"><span id="upban"></span>
<button id="upbtn" onclick="upinst()">Update installieren</button></div>
<div class="bar">
<input type="text" id="in" placeholder="Spark-Link oder Code einfügen …" autofocus>
<button id="go" onclick="run()">Auswerten</button>
<button class="s" onclick="pick('in')">Datei öffnen…</button>
<button class="s" onclick="viewer()">Spark-Viewer öffnen</button>
<button class="s" onclick="cur()">Seite aus Viewer auswerten</button>
</div>
<div class="bar">
<input type="text" id="in2" placeholder="Zweites Profil (nachher) zum Vergleichen …">
<button class="s" onclick="pick('in2')">…</button>
<button class="s" onclick="cmp()">Vergleichen</button>
<button class="s" onclick="hist()">Verlauf</button>
<button class="s" onclick="cfgall()">Alle Konfig-Infos</button>
<button class="s" onclick="leit()">Optimierungs-Leitfaden</button>
<button class="s" onclick="doku()">Paper-Config-Doku (Suchwort im 1. Feld)</button>
<button class="s" id="save" onclick="save()">Bericht speichern (HTML)</button>
<button class="s" onclick="saveMd()">Als Markdown</button>
<button class="s" onclick="copyOut()">Text kopieren</button>
<label><input type="checkbox" id="upd"> Plugin-Updates prüfen</label>
<label><input type="checkbox" id="deo"> Namen entschlüsseln</label>
</div>
<div class="bar">
<span id="ghban" style="color:#b9c1dc;font-size:13px">GitHub: –</span>
<input type="text" id="ghown" placeholder="GitHub-Konten (z. B. Fabim13, Org)" style="max-width:260px">
<input type="text" id="ghmap" placeholder="Zuordnung (optional): Plugin=Repo, …" style="max-width:260px">
<input type="password" id="ghtok" placeholder="Token (nur Lesezugriff, für private Repos)" style="flex:1;min-width:200px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff">
<button class="s" onclick="ghsave()">Speichern</button>
<button class="s" id="ghchk" onclick="ghcheck()">Meine Plugins (GitHub) prüfen</button>
<label><input type="checkbox" id="ghuse" checked> in Auswertung einbeziehen</label>
</div>
<div class="bar">
<input type="text" id="cru" placeholder="Crafty-Panel: https://host:8443" style="max-width:240px">
<input type="password" id="crt" placeholder="Crafty-API-Schlüssel" style="flex:1;min-width:150px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff">
<input type="text" id="crs" placeholder="Server (nur bei mehreren)" style="max-width:170px">
<button class="s" onclick="crsave()">Crafty speichern</button>
<button class="s" onclick="crtest()">Verbindung testen</button>
</div>
<div class="bar">
<input type="text" id="logp" placeholder="Log: Datei oder ftp(s)://host/logs/latest.log" style="max-width:320px">
<button class="s" onclick="pickLog()">…</button>
<input type="text" id="ftpu" placeholder="FTP-Benutzer" style="max-width:120px">
<input type="password" id="ftpw" placeholder="FTP-Passwort" style="max-width:130px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff">
<input type="text" id="rcon" placeholder="RCON Host:Port (z. B. 192.168.1.5:25575)" style="max-width:260px">
<input type="password" id="rpw" placeholder="RCON-Passwort" style="flex:1;min-width:140px;padding:7px;border:1px solid #3b4670;border-radius:6px;background:#12172a;color:#fff">
<button class="s" onclick="srvsave()">Server speichern</button>
<button class="s" id="rstart" onclick="rstart()">Lag-Profil starten</button>
<button class="s" id="rstop" onclick="rstop()">Profil abholen &amp; auswerten</button>
<label><input type="checkbox" id="loguse" checked> Log einbeziehen</label>
</div><pre id="out">Link oder Code einfügen und „Auswerten“ klicken – oder im Spark-Viewer
ein Profil öffnen und „Seite aus Viewer auswerten“ wählen.</pre>
<script>
const $=id=>document.getElementById(id),out=$('out'),go=$('go');
$('in').addEventListener('keydown',e=>{if(e.key==='Enter')run()});
const opts=()=>({updates:$('upd').checked,deobf:$('deo').checked,github:$('ghuse').checked,log:$('loguse').checked});
function show(lines){out.innerHTML=lines.map(l=>'<span class="'+l[0]+'">'+l[1]+'</span>').join('\\n');out.scrollTop=0}
async function wrap(p){go.disabled=true;out.textContent='Lade und werte aus …';try{show(await p)}finally{go.disabled=false}}
function run(){const v=$('in').value.trim();if(v)wrap(pywebview.api.analyze(v,opts()))}
function cur(){wrap(pywebview.api.analyze_viewer(opts()))}
function cmp(){const a=$('in').value.trim(),b=$('in2').value.trim();if(a&&b)wrap(pywebview.api.compare(a,b,opts()));else show([['WARNUNG','Bitte beide Felder (vorher und nachher) füllen.']])}
function cfgall(){wrap(pywebview.api.config_all())}
function leit(){wrap(pywebview.api.leitfaden())}
function doku(){wrap(pywebview.api.config_doku($('in').value.trim()))}
function hist(){wrap(pywebview.api.history())}
async function saveMd(){const r=await pywebview.api.save_report(null,'md');if(r)show([['OK',r]])}
function copyOut(){const t=out.innerText;const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();try{document.execCommand('copy')}catch(e){}ta.remove()}
async function save(){const r=await pywebview.api.save_report();if(r)show([['OK',r]])}
async function pick(id){const p=await pywebview.api.pick_file();if(p){$(id).value=p;if(id==='in')run()}}
async function ghload(){try{const g=await pywebview.api.gh_settings();$('ghown').value=g.owners;$('ghmap').value=g.zuordnung;$('logp').value=g.logpfad;$('cru').value=g.crafty_url;$('crs').value=g.crafty_server;$('crt').placeholder=g.crafty_gesetzt?'Crafty-API-Schlüssel gespeichert':'Crafty-API-Schlüssel';$('ftpu').value=g.log_user;$('ftpw').placeholder=g.log_pass_gesetzt?'FTP-Passwort gespeichert':'FTP-Passwort';$('rcon').value=g.rcon;$('rpw').placeholder=g.rcon_gesetzt?'RCON-Passwort gespeichert':'RCON-Passwort';$('ghtok').placeholder=g.token_gesetzt?'Token gespeichert (zum Ändern neu einfügen)':'Token (nur Lesezugriff, für private Repos)';$('ghban').textContent=g.banner}catch(e){}}
async function ghsave(){const r=await pywebview.api.gh_save($('ghown').value,$('ghtok').value,$('ghmap').value);$('ghtok').value='';show([['OK',r]]);ghload()}
function ghcheck(){wrap(pywebview.api.gh_check())}
window.addEventListener('pywebviewready',()=>{ghload();upload();setInterval(ghload,60000);setInterval(upload,300000)});
async function pickLog(){const p=await pywebview.api.pick_file();if(p)$('logp').value=p}
async function srvsave(){const r=await pywebview.api.srv_save($('logp').value,$('rcon').value,$('rpw').value,$('ftpu').value,$('ftpw').value);$('rpw').value='';$('ftpw').value='';show([['OK',r]]);ghload()}
function rstart(){wrap(pywebview.api.rcon_start())}
function rstop(){wrap(pywebview.api.rcon_stop(opts()))}
async function crsave(){const r=await pywebview.api.crafty_save($('cru').value,$('crt').value,$('crs').value);$('crt').value='';show([['OK',r]]);ghload()}
function crtest(){wrap(pywebview.api.crafty_test())}
function upinst(){wrap(pywebview.api.update_install())}
async function upload(){try{const u=await pywebview.api.update_status();$('upbar').style.display=u.neu?'flex':'none';$('upban').textContent=u.text;$('upbtn').style.display=u.neu?'':'none'}catch(e){}}
function viewer(){pywebview.api.open_viewer($('in').value.trim())}
</script></body></html>"""


def classify(text):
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
            return {"neu": False, "text": f"Version {spark_update.current_version()} - Update-Pruefung laeuft ..."}
        return {"neu": info["neu"], "text": spark_update.status_text(info) + (" " + info["notes"].splitlines()[0] if info["neu"] and info["notes"] else "")}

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
        threading.Timer(1.5, lambda: self._main and self._main.destroy()).start()
        return classify(f"[OK] Version {info['neueste']} wird installiert - das Programm startet danach neu.")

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

    def rcon_start(self):
        """Lag-Profil starten: ueber Crafty (wenn eingerichtet), sonst per RCON."""
        import spark_crafty
        import spark_github
        import spark_rcon
        cfg = spark_github.load_settings()
        try:
            if spark_crafty.use_crafty(cfg):
                ans = spark_rcon.start_profiler(spark_crafty.from_settings(cfg), cfg["ticks_over"], cfg["profil_minuten"])
                via = "Crafty"
            else:
                with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                    ans = spark_rcon.start_profiler(rc, cfg["ticks_over"], cfg["profil_minuten"])
                via = "RCON"
            return classify(f"[OK] Profiler über {via} gestartet: nur Ticks über {cfg['ticks_over']} ms werden aufgezeichnet "
                            f"(höchstens {cfg['profil_minuten']} min).\nServer-Antwort: {ans or '-'}\n"
                            "Nach dem Lag-Moment „Profil abholen & auswerten“ klicken.")
        except RuntimeError as e:   # RconError, CraftyError
            return classify(f"[KRITISCH] {e}")

    def rcon_stop(self, opts=None):
        import spark_crafty
        import spark_github
        import spark_rcon
        import spark_remote
        cfg = spark_github.load_settings()
        hint = ""
        try:
            if spark_crafty.use_crafty(cfg):
                code, hint = spark_crafty.stop_and_fetch(spark_crafty.from_settings(cfg), wait_s=60)
                ans = ""
            else:
                with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                    code, ans = spark_rcon.stop_and_fetch(rc, cfg.get("logpfad", ""), wait_s=60, remote=spark_remote.from_settings(cfg))
        except RuntimeError as e:   # RconError, CraftyError, RemoteError
            return classify(f"[KRITISCH] {e}")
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
        try:
            data, ctype = sa.load(arg)
            res = sa.analyse_data(data, ctype, self._with_log(opts))
            self._last = res
            self._cfg = res.get("config_full")
            try:
                sa.add_trend(res)
                sa.history_add(arg, res)
            except Exception:
                pass
            return classify(sa.render(res))
        except SystemExit as e:
            return classify(f"[KRITISCH] {e}")
        except Exception as e:
            return classify(f"[KRITISCH] Fehler beim Auswerten: {e!r}")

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
            f.write(sa.render(self._last, "md" if fmt == "md" else "html"))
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
        self._viewer = webview.create_window("Spark Viewer", url, width=1100, height=800)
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
    api.gh_background()
    api.update_background()
    api._main = webview.create_window("Spark Auslesen", html=PAGE, js_api=api, width=1000, height=720)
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
            res["neue_bedienelemente_ok"] = all(js("!!document.getElementById('%s')" % i) for i in ("in2", "upd", "deo", "save"))
            res["github_bedienelemente_ok"] = all(js("!!document.getElementById('%s')" % i) for i in ("ghown", "ghtok", "ghchk", "ghuse", "ghban", "ghmap", "logp", "rcon", "rpw", "rstart", "rstop", "loguse", "cru", "crt", "crs"))
            gs = api.gh_settings()
            res["github_einstellungen_ok"] = "Fabim13" in gs["owners"] and "GitHub" in gs["banner"]
            import spark_github as _g
            _g.save_settings(token="selftest-token-123", zuordnung="A=B")
            raw_set = open(os.path.join(_g.data_dir(), "einstellungen.json"), encoding="utf-8").read()
            res["token_verschluesselt_ok"] = _g.load_settings()["token"] == "selftest-token-123" and \
                ("selftest-token-123" not in raw_set if os.name == "nt" else True) and api.gh_settings()["zuordnung"] == "A=B"
            _g.save_settings(token="", zuordnung="")
            import tempfile as _tf
            lgp = os.path.join(_tf.gettempdir(), "selftest_latest.log")
            with open(lgp, "w", encoding="utf-8") as fh:
                fh.write("[21:14:03] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 3052ms or 61 ticks behind\\n")
            api.srv_save(lgp, "127.0.0.1:1", "pw")
            gset = api.gh_settings()
            out_log = " ".join(l[1] for l in api.analyze(path))
            res["log_und_rcon_ok"] = "Server-Log" in out_log and "3052" in out_log and gset["logpfad"] == lgp and gset["rcon_gesetzt"] \
                and "Keine Verbindung" in " ".join(l[1] for l in api.rcon_start())
            api.srv_save("", "127.0.0.1:25575", "")
            _g.save_settings(rcon_pass="", logpfad="")
            res["crafty_gui_ok"] = all(js("!!document.getElementById('%s')" % i) for i in ("cru", "crt", "crs")) and \
                "nicht eingerichtet" in api.crafty_test()[0][1] and "gespeichert" in api.crafty_save("https://x:8443", "tok", "")
            _g.save_settings(crafty_url="", crafty_token="", crafty_server="", crafty_fp="")
            res["update_gui_ok"] = all(js("!!document.getElementById('%s')" % i) for i in ("upbar", "upban", "upbtn")) and \
                js("typeof upinst==='function'") and "text" in api.update_status() and isinstance(api.update_refresh(), dict)
            res["github_funktionen_ok"] = all(js("typeof %s==='function'" % f) for f in ("ghsave", "ghcheck", "ghload", "srvsave", "rstart", "rstop", "pickLog", "crsave", "crtest"))
            js("document.getElementById('in').value=%s; run()" % json.dumps(path))
            out = wait_out("SPARK-PROFIL")
            res["auswertung_ok"] = all(k in out for k in ("KRITISCH", "LaggyPlugin", "Empfehlungen", "Zeitverlauf"))
            res["farbklassen_ok"] = js("document.querySelectorAll('span.KRITISCH').length") > 0
            js("document.getElementById('in2').value=%s; cmp()" % json.dumps(path))
            res["vergleich_ok"] = "Vergleich vorher" in wait_out("Vergleich vorher")
            res["konfig_alles_ok"] = any("Alle erkannten" in l[1] for l in api.config_all())
            res["konfig_doku_ok"] = any("disable-move-event" in l[1] for l in api.config_doku("hopper"))
            res["leitfaden_ok"] = any("LEITFADEN" in l[1] for l in api.leitfaden())
            res["konfig_buttons_ok"] = all(js("typeof %s==='function'" % f) for f in ("cfgall", "doku", "leit"))
            js("hist()")
            res["verlauf_ok"] = "VERLAUF" in wait_out("VERLAUF")
            rp = os.path.join(os.path.dirname(os.path.abspath(report)), "bericht.html")
            api.save_report(rp)
            res["export_ok"] = os.path.exists(rp) and os.path.getsize(rp) > 200
            mp = os.path.join(os.path.dirname(os.path.abspath(report)), "bericht.md")
            api.save_report(mp, "md")
            res["export_md_ok"] = os.path.exists(mp) and open(mp, encoding="utf-8").read().startswith("# Spark-Profil")
            res["kopieren_ok"] = all(js("typeof %s==='function'" % f) for f in ("copyOut", "saveMd"))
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
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2], sys.argv[3])
    api = Api()
    api._main = webview.create_window("Spark Auslesen " + __import__("spark_update").current_version(), html=PAGE, js_api=api, width=1100, height=760)
    webview.start()


if __name__ == "__main__":
    main()
