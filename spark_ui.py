"""Oberflaeche (HTML/CSS/JS) der Windows-App. Die Python-Seite steht in spark_gui.py (pywebview js_api)."""

PAGE = r"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>Spark Auslesen</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--bg:#0e1322;--side:#0a0f1c;--card:#161d33;--card2:var(--sel);--line:#27325a;--text:#e8ecf8;--muted:#8d99bd;
--acc:#4c8dff;--acc2:#6ea3ff;--ok:#5fd38d;--warn:#ffb84d;--bad:#ff6b5b;--info:#6cb6ff;--r:10px;--s1:#121a31;--hov:#141b31;--sel:#222d52;--bd2:#41518a;--okbg:#1d3b29;--warnbg:#4a3a1a;--badbg:#4a2224;--vbad:#2a1618;--vwarn:#2a2113;--vok:#14281c;--text2:#c7cfe8;--upbg:#15264a;--upbd:#2b4a85;--alarmbg:#3b1a1f}
body.light{--bg:#f3f5fa;--side:#e6eaf4;--card:#ffffff;--card2:#f0f3fa;--line:#d3d9e8;--text:#1c2333;--muted:#5d6785;--acc:#2563eb;--acc2:#3b78f0;--ok:#1e8449;--warn:#9a6700;--bad:#c0392b;--info:#2563b0;--s1:#f3f6fc;--hov:#e9eef8;--sel:#dbe4f7;--bd2:#9fb0d8;--okbg:#d5f5e3;--warnbg:#fdebd0;--badbg:#fadbd8;--vbad:#fdecea;--vwarn:#fff6e0;--vok:#e8f6ee;--text2:#2d3652;--upbg:#e4edff;--upbd:#aac3f0;--alarmbg:#fdecea}
*{box-sizing:border-box;-webkit-user-select:text;user-select:text}html,body{height:100%}
body{margin:0;display:flex;font:14px/1.45 "Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--text)}
button,input,select{font:inherit}
/* Seitenleiste */
aside{width:208px;background:var(--side);border-right:1px solid var(--line);display:flex;flex-direction:column;padding:14px 10px;flex:none}
.brand{display:flex;align-items:center;gap:10px;padding:4px 8px 16px}
.logo{width:34px;height:34px;border-radius:9px;background:var(--acc);display:grid;place-items:center;color:#fff}.logo svg{width:20px;height:20px}
.brand b{display:block;font-size:15px}.brand small{color:var(--muted);font-size:11px}
nav{display:flex;flex-direction:column;gap:3px}
nav button{display:flex;align-items:center;gap:11px;width:100%;padding:9px 11px;border:0;border-radius:8px;background:none;color:var(--muted);text-align:left;cursor:pointer}
nav button .i{width:20px;height:20px;display:grid;place-items:center}nav button .i svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
nav button:hover{background:var(--hov);color:var(--text)}
nav button.on{background:var(--sel);color:var(--text);box-shadow:inset 3px 0 0 var(--acc)}nav button.on .i{color:var(--acc)}
.spacer{flex:1}
.status{padding:10px;border-top:1px solid var(--line);color:var(--muted);font-size:12px;display:flex;flex-direction:column;gap:5px}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#46507a;margin-right:7px}
.dot.ok{background:var(--ok)}.dot.bad{background:var(--bad)}.dot.warn{background:var(--warn)}
/* Hauptbereich */
main{flex:1;display:flex;flex-direction:column;min-width:0}
#upbar{display:none;align-items:center;gap:12px;padding:8px 18px;background:var(--upbg);border-bottom:1px solid var(--upbd)}
#upbar span{flex:1}
.page{display:none;flex:1;flex-direction:column;min-height:0;padding:18px 22px;gap:14px}.page.on{display:flex}
h1{margin:0;font-size:19px}h2{margin:0 0 4px;font-size:14px}
.sub{color:var(--muted);font-size:13px;margin-top:2px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.row>input[type=text],.row>input[type=password]{flex:1;min-width:200px}
input[type=text],input[type=password],input[type=number],select{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--s1);color:var(--text);outline:none}
input:focus,select:focus{border-color:var(--acc)}
input::placeholder{color:#59658f}
button.b{padding:8px 14px;border-radius:8px;border:1px solid var(--line);background:var(--card2);color:var(--text);cursor:pointer;white-space:nowrap}
button.b:hover{border-color:var(--bd2)}
button.b.p{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600}
button.b.p:hover{background:var(--acc2)}
button.b:disabled{opacity:.5;cursor:default}
button.b.sm{padding:5px 10px;font-size:13px}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.chip{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border:1px solid var(--line);border-radius:99px;color:var(--muted);font-size:12.5px;cursor:pointer}
.chip input{accent-color:var(--acc);margin:0}
.chip:has(input:checked){color:var(--text);border-color:var(--bd2);background:var(--sel)}
/* Ergebnis */
.page.done .chips,.page.done #live-card,.page.done .sub-h{display:none}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin-bottom:12px}
.tabs button{background:none;border:0;border-bottom:2px solid transparent;color:var(--muted);padding:8px 14px;font-size:14px;cursor:pointer}
.tabs button.on{color:var(--text);border-bottom-color:var(--acc);font-weight:600}
.modus{display:flex;margin:0 4px 12px;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.modus button{flex:1;background:none;border:0;color:var(--muted);padding:6px 4px;font-size:12.5px;cursor:pointer}
.modus button.on{background:var(--sel);color:var(--text);font-weight:600}
body.einfach .xp{display:none!important}
.fix{margin:2px 0 8px 85px;padding:8px 11px;border-left:3px solid var(--ok);background:var(--s1);border-radius:0 8px 8px 0;font-size:13px;line-height:1.5}
.fix b{color:var(--ok);font-size:12px;display:block;margin-bottom:2px}
.fix div+div{margin-top:5px}.fix .o{color:var(--acc);font-size:12.5px}
.pcard{border:1px solid var(--line);background:var(--s1);border-radius:10px;padding:10px 14px;margin-bottom:10px}
.pcard .it{padding:2px 0}.pcard .fix{margin-left:0}
.more{margin:6px 0 2px;color:var(--muted);font-size:12.5px}
.chip2{display:inline-block;font-size:11px;font-weight:700;padding:0 7px;border-radius:99px;margin-right:5px;background:var(--sel);color:var(--text2)}
.chip2.w-hoch{background:var(--okbg);color:var(--ok)}.chip2.w-mittel{background:var(--warnbg);color:var(--warn)}.chip2.r-mittel,.chip2.r-hoch{background:var(--badbg);color:var(--bad)}
.srv{display:flex;gap:6px;margin:0 4px 12px}.srv select{flex:1;min-width:0;padding:6px 8px}
body.light .it.tip,body.light .T{color:#1e6b3d}body.light .g:hover::after{box-shadow:0 6px 20px #0003}
.recent{margin:14px 4px 0;font-size:12.5px}
.recent h4{margin:0 0 6px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.recent a{display:block;padding:5px 8px;border-radius:6px;color:var(--muted);cursor:pointer;line-height:1.35;text-decoration:none}
.recent a:hover{background:var(--hov);color:var(--text)}.recent a small{display:block;opacity:.75}
.kgrid{display:grid;grid-template-columns:260px 1fr;gap:14px;flex:1;min-height:0}
.klist{overflow:auto;padding:8px}
.kitem{padding:9px 11px;border-radius:8px;cursor:pointer;border:1px solid transparent;line-height:1.4}
.kitem:hover{background:var(--hov)}.kitem.on{background:var(--sel);border-color:var(--bd2)}
.kitem small{display:block;color:var(--muted);font-size:12px}
#kout{font:13px/1.5 Consolas,"Cascadia Mono",monospace;white-space:pre-wrap;flex:1;margin:0;padding:14px 18px;overflow:auto;min-height:0}
.g{border-bottom:1px dotted var(--muted);cursor:help;position:relative}
.g.r:hover::after{left:auto;right:0}
.g:hover::after{content:attr(data-tip);position:absolute;left:0;top:125%;z-index:20;width:max-content;max-width:300px;white-space:normal;background:var(--s1);border:1px solid var(--bd2);color:var(--text);padding:7px 10px;border-radius:8px;font:12.5px/1.45 "Segoe UI",system-ui,sans-serif;font-weight:400;box-shadow:0 6px 20px #000a}
.ov{display:none;position:fixed;inset:0;background:#000b;z-index:50;align-items:center;justify-content:center}.ov.on{display:flex}
.dlg{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px 26px;width:min(540px,92vw);max-height:90vh;overflow:auto}
.dlg h2{margin:0 0 4px}.dlg .step{color:var(--muted);font-size:12.5px;margin-bottom:12px}.dlg .big{font-size:38px;font-weight:700;text-align:center;margin:14px 0}
.dlg .row{margin-top:14px;justify-content:flex-end}.dlg label{display:block;margin:10px 0 4px;color:var(--muted);font-size:12.5px}
#alarm{display:none;background:var(--alarmbg);border-bottom:1px solid var(--bad);border-left:4px solid var(--bad);padding:9px 22px;font-weight:600}#alarm.on{display:block}
#toast{position:fixed;right:22px;bottom:22px;background:var(--okbg);border:1px solid #2c6a43;color:var(--text);padding:9px 14px;border-radius:10px;opacity:0;transition:opacity .25s;pointer-events:none;z-index:60}#toast.on{opacity:1}
.cp{margin:5px 6px 0 0;font-size:12px;padding:3px 9px}
.tpbtn{margin-left:8px}
#charts{display:none;gap:14px;flex-wrap:wrap}#charts svg{background:var(--s1);border-radius:10px}
.chart h4{margin:0 0 4px;font-size:12.5px;color:var(--muted)}
.pane{display:none}.pane.on{display:block}
.out-wrap{flex:1;display:flex;flex-direction:column;min-height:0;background:var(--card);border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
.out-bar{display:flex;gap:6px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line);background:var(--s1)}
.out-bar b{flex:1;font-size:13px;color:var(--muted);font-weight:600}
#out{flex:1;margin:0;padding:14px 18px;overflow:auto;min-height:0}
#out.raw{font:13px/1.5 Consolas,"Cascadia Mono",monospace;white-space:pre-wrap;word-break:break-word}
#out .empty{color:var(--muted);font-family:"Segoe UI",system-ui,sans-serif;font-size:14px}
/* strukturierte Ansicht */
.rtools{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.rtools button{padding:4px 11px;border-radius:99px;border:1px solid var(--line);background:var(--s1);color:var(--muted);cursor:pointer;font-size:12.5px}
.rtools button.on{background:var(--sel);color:var(--text);border-color:var(--bd2)}
.meta{color:var(--muted);font-size:12.5px;margin-bottom:12px;line-height:1.6}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-bottom:14px}
.k{background:var(--s1);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.k small{color:var(--muted);font-size:11.5px;display:block}
.k b{font-size:22px;display:block;margin-top:1px}.k i{font-style:normal;color:var(--muted);font-size:11.5px}
.k.KRITISCH{border-color:#6b2f2f}.k.KRITISCH b{color:var(--bad)}.k.WARNUNG{border-color:#6b5222}.k.WARNUNG b{color:var(--warn)}.k.OK b{color:var(--ok)}
.verdict{padding:14px 16px;border-radius:10px;border:1px solid var(--line);background:var(--s1);margin-bottom:12px;font-size:15px;line-height:1.5}
.verdict.KRITISCH{background:var(--vbad);border-color:#7a3434}.verdict.WARNUNG{background:var(--vwarn);border-color:#7a5d27}.verdict.OK{background:var(--vok);border-color:#2c6a43}
.verdict .cnt{display:block;margin-top:6px;color:var(--muted);font-size:12.5px}
.top{padding:12px 16px;border-radius:10px;border:1px solid var(--line);border-left:4px solid var(--acc);background:var(--s1);margin-bottom:12px}
.top h3{margin:0 0 6px;font-size:13.5px;color:var(--acc)}.top div{padding:3px 0;font-size:13.5px}
details.sec{border:1px solid var(--line);border-radius:10px;margin-bottom:8px;background:var(--s1)}
details.sec>summary{cursor:pointer;padding:9px 14px;font-weight:600;list-style:none;display:flex;align-items:center;gap:10px}
details.sec>summary::-webkit-details-marker{display:none}
details.sec>summary:before{content:"▸";color:var(--muted);width:12px}
details.sec[open]>summary:before{content:"▾"}
details.sec>summary .n{margin-left:auto;display:flex;gap:6px}
.pill{font-size:11.5px;font-weight:700;padding:1px 8px;border-radius:99px}
.pill.KRITISCH{background:var(--badbg);color:var(--bad)}.pill.WARNUNG{background:var(--warnbg);color:var(--warn)}.pill.OK{background:var(--okbg);color:var(--ok)}
.sec .body{padding:2px 14px 12px;border-top:1px solid var(--line)}
.it{padding:5px 0;font-size:13.5px;display:flex;gap:9px;align-items:baseline;line-height:1.5}
.it .bd{flex:none;font-size:10.5px;font-weight:700;padding:1px 7px;border-radius:99px;width:76px;text-align:center}
.it.KRITISCH .bd{background:var(--badbg);color:var(--bad)}.it.WARNUNG .bd{background:var(--warnbg);color:var(--warn)}.it.OK .bd{background:var(--okbg);color:var(--ok)}
.it.tip{color:#a8e6b4}.it.tip:before{content:"➜";color:var(--ok)}
.it.txt{font:12.5px/1.5 Consolas,"Cascadia Mono",monospace;color:var(--text2);white-space:pre-wrap;display:block;padding:1px 0}
.it span.m{white-space:pre-wrap;flex:1;word-break:break-word}
.KRITISCH{color:var(--bad);font-weight:700}.WARNUNG{color:var(--warn);font-weight:700}.OK{color:var(--ok)}.H{color:var(--info);font-weight:700;display:inline-block;margin-top:8px}.T{color:#9fe0a8}
.busy{height:3px;background:linear-gradient(90deg,transparent,var(--acc),transparent);background-size:40% 100%;background-repeat:no-repeat;animation:mv 1s linear infinite;visibility:hidden}
.busy.on{visibility:visible}@keyframes mv{from{background-position:-40% 0}to{background-position:140% 0}}
/* Einstellungen */
.settings{overflow:auto;padding-right:4px;display:flex;flex-direction:column;gap:14px}
.grid{display:grid;grid-template-columns:150px 1fr;gap:9px 12px;align-items:center;margin-top:12px}
.grid label{color:var(--muted);font-size:13px}
.hint{color:var(--muted);font-size:12px;grid-column:2}
.seg{display:flex;gap:0;border:1px solid var(--line);border-radius:8px;overflow:hidden;width:max-content;max-width:100%;flex-wrap:wrap}
.seg button{padding:7px 14px;border:0;background:var(--s1);color:var(--muted);cursor:pointer}
.seg button.on{background:var(--sel);color:var(--text);box-shadow:inset 0 -2px 0 var(--acc)}
.fs{display:none}.fs.on{display:contents}
.actions{display:flex;gap:8px;align-items:center;margin-top:14px;flex-wrap:wrap}
.msg{font-size:13px;color:var(--ok)}.msg.err{color:var(--bad)}
.res{margin-top:10px;padding:9px 12px;background:var(--s1);border:1px solid var(--line);border-radius:8px;font:12.5px/1.5 Consolas,monospace;white-space:pre-wrap;display:none}
.res.on{display:block}
.dc{display:none!important}
.tag.warn{background:rgba(255,176,32,.18);color:var(--warn)}
.tag{display:inline-block;padding:1px 8px;border-radius:99px;background:var(--sel);color:var(--muted);font-size:11.5px;margin-left:8px;vertical-align:middle}
.tag.ok{background:var(--okbg);color:var(--ok)}
@media(max-width:820px){aside{width:58px}.brand div,nav button span.t,.status span.t{display:none}nav button{justify-content:center}.grid{grid-template-columns:1fr}.hint{grid-column:1}}
</style></head><body class="einfach">
<aside>
 <div class="brand"><div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l3-8 4 16 3-8h4"/></svg></div><div><b>Spark Auslesen</b><small id="ver">Version …</small></div></div>
 <div class="srv"><select id="srvsel" onchange="srvChange(this.value)" title="Aktiver Server"></select><button class="b sm" onclick="srvNew()" title="Neuen Server anlegen">＋</button></div>
 <nav>
  <button id="n-auswerten" class="on" onclick="nav('auswerten')"><span class="i"><svg viewBox="0 0 24 24"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg></span><span class="t">Auswerten</span></button>
  <button class="xp" id="n-vergleichen" onclick="nav('vergleichen')"><span class="i"><svg viewBox="0 0 24 24"><path d="M12 3v18M5 21h14M7 7l-4 8a4 4 0 0 0 8 0zM17 7l-4 8a4 4 0 0 0 8 0zM7 7h10"/></svg></span><span class="t">Vergleichen</span></button>
  <button id="n-live" onclick="nav('live')"><span class="i"><svg viewBox="0 0 24 24"><path d="M3 12h4l2-6 4 12 2-6h6"/></svg></span><span class="t">Live</span><span class="dot" id="n-live-dot" style="display:none"></span></button>
  <button id="n-chunks" onclick="nav('chunks')"><span class="i"><svg viewBox="0 0 24 24"><path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/></svg></span><span class="t">Chunks auswerten</span></button>
  <button id="n-verlauf" onclick="nav('verlauf')"><span class="i"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span><span class="t">Verlauf</span></button>
  <button class="xp" id="n-wissen" onclick="nav('wissen')"><span class="i"><svg viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 19V5M9 7h6"/></svg></span><span class="t">Wissen</span></button>
  <button id="n-konfigs" onclick="nav('konfigs')"><span class="i"><svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg></span><span class="t">Server-Configs</span></button>
  <button id="n-einstellungen" onclick="nav('einstellungen')"><span class="i"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14.2 3h-4l-.4 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5a7 7 0 0 0 0 2.4l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2l.4 2.7h4l.4-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z"/></svg></span><span class="t">Einstellungen</span></button>
 </nav>
 <div class="recent" id="recent"></div>
 <div class="spacer"></div>
 <div class="modus" title="Einfach: nur das Wichtigste. Experte: alle Details, Vergleich und Wissensbasis.">
  <button id="m-einfach" onclick="setModus('einfach')">Einfach</button><button id="m-experte" onclick="setModus('experte')">Experte</button>
 </div>
 <div class="status">
  <div><span class="dot" id="d-server"></span><span class="t" id="t-server">Server: nicht verbunden</span></div>
  <div><span class="dot" id="d-gh"></span><span class="t" id="t-gh">GitHub: –</span></div>
 </div>
</aside>
<main>
 <div id="upbar"><span id="upban"></span><button class="b p sm" id="upbtn" onclick="upinst()">Update installieren</button></div>
 <div id="alarm"></div>
 <div class="busy" id="busy"></div>
 <div class="ov" id="ov"><div class="dlg" id="dlg"></div></div>
 <div id="toast"></div>

 <!-- Auswerten -->
 <section class="page on" id="p-auswerten">
  <div><h1>Profil auswerten</h1><div class="sub sub-h">Spark-Link oder Code einfügen – oder eine gespeicherte Profil-Datei wählen.</div></div>
  <div class="card">
   <div class="row">
    <input type="text" id="in" placeholder="https://spark.lucko.me/… oder Code oder Datei" autofocus>
    <button class="b" onclick="pick('in')">Datei …</button>
    <button class="b p" id="go" onclick="run()">Auswerten</button>
   </div>
   <div class="chips">
    <label class="chip"><input type="checkbox" id="ghuse" checked> GitHub-Plugins einbeziehen</label>
    <label class="chip"><input type="checkbox" id="loguse" checked> Server-Log einbeziehen</label>
    <label class="chip xp"><input type="checkbox" id="upd"> Plugin-Updates prüfen</label>
    <label class="chip xp"><input type="checkbox" id="deo"> Namen entschlüsseln</label>
   </div>
  </div>
  <div class="card" id="live-card">
   <div class="row"><div style="flex:1"><h2>Live-Server <span class="tag" id="live-tag">nicht eingerichtet</span></h2>
    <div class="sub" id="live-sub">Lag-Profil direkt am Server aufzeichnen und danach auswerten.</div></div>
    <button class="b" id="rstart" onclick="rstart()">Lag-Profil starten</button>
    <button class="b" id="rstop" onclick="rstop()">Abholen &amp; auswerten</button>
    <button class="b" onclick="serieDlg()" title="Mehrere kurze Profile nacheinander aufnehmen und den Durchschnitt auswerten">Messreihe …</button>
    <button class="b" onclick="viewer()">Spark-Viewer</button>
    <button class="b" onclick="cur()">Aus Viewer auswerten</button>
    <button class="b p" onclick="lagWizard()" title="Schritt für Schritt: Profiler starten, Lag abwarten, auswerten">Mein Server lagt …</button></div>
  </div>
  <div class="out-wrap" id="ow-auswerten"></div>
 </section>

 <!-- Vergleichen -->
 <section class="page" id="p-vergleichen">
  <div><h1>Vorher / Nachher vergleichen</h1><div class="sub">Zwei Profile gegenüberstellen, zum Beispiel vor und nach einer Optimierung.</div></div>
  <div class="card"><div class="grid" style="grid-template-columns:90px 1fr auto;margin-top:0">
   <label>Vorher</label><input type="text" id="in1" placeholder="Link, Code oder Datei"><button class="b" onclick="pick('in1')">Datei …</button>
   <label>Nachher</label><input type="text" id="in2" placeholder="Link, Code oder Datei"><button class="b" onclick="pick('in2')">Datei …</button>
  </div><div class="actions"><button class="b p" onclick="cmp()">Vergleichen</button></div></div>
  <div class="out-wrap" id="ow-vergleichen"></div>
 </section>

<!-- Chunks auswerten -->
 <section class="page" id="p-chunks">
  <div><h1>Chunks auswerten</h1><div class="sub">Zeigt alle Spieler, die mit dem Plugin ChunkClaim Chunks geclaimt haben. Spieler wählen, dann die geclaimten Chunks nach und nach laden und die Auslastung des Gebiets ansehen (Last aus dem Plugin SparkAuslesenAgent, geschätzt). Beides wird über das Crafty-Panel gelesen.</div></div>
  <div class="card">
   <div class="row"><input type="text" id="ck-q" placeholder="Spielername eingeben …" autocomplete="off" oninput="ckFilter()" style="max-width:280px"><button class="b sm" onclick="ckLaden()">Spielerliste neu laden</button><span class="meta" id="ck-info"></span></div>
   <div id="ck-liste" style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px"></div>
  </div>
  <div class="card" id="ck-gebiet" style="display:none"></div>
 </section>

 <!-- Live -->
 <section class="page" id="p-live">
  <div><h1>Live-Überwachung <span class="tag" id="lv-tag">aus</span></h1><div class="sub">Fragt den laufenden Server regelmäßig ab (Status über Crafty, TPS und Tick-Dauer über /spark tps), zeichnet den Verlauf auf und meldet Probleme sofort im Programm.</div></div>
  <div class="card"><div class="row">
   <button class="b p" id="lv-btn" onclick="liveToggle()">Überwachung starten</button>
   <label class="sub">Status alle</label><select id="lv_iv" style="max-width:90px"><option value="5">5 s</option><option value="10" selected>10 s</option><option value="30">30 s</option><option value="60">60 s</option></select>
   <label class="sub">TPS alle</label><select id="lv_sp" style="max-width:90px"><option value="15">15 s</option><option value="30" selected>30 s</option><option value="60">60 s</option><option value="120">2 min</option></select>
   <label class="chip" style="width:max-content"><input type="checkbox" id="lv_auto"> beim Programmstart automatisch starten</label>
   <label class="chip dc" style="width:max-content" title="Arbeiten mehrere Personen mit dem Programm, sollte nur ein PC Discord-Meldungen senden – sonst kommt jede Meldung mehrfach."><input type="checkbox" id="lv_dc" checked> Discord-Meldungen von diesem PC senden</label>
   <span class="msg" id="lv-msg"></span>
  </div>
  <div class="row" style="margin-top:8px">
   <label class="chip" style="width:max-content" title="Liest den Hintergrund-Profiler, den Spark ohnehin dauerhaft mitlaufen lässt (/spark profiler open). Es wird kein Profil gestartet oder gestoppt."><input type="checkbox" id="lv_last"> Dauer-Analyse: Verlauf und Last-Verbraucher</label>
   <label class="sub">Daten holen alle</label><select id="lv_lp" style="max-width:90px"><option value="60">1 min</option><option value="180">3 min</option><option value="300" selected>5 min</option><option value="600">10 min</option></select>
   <label class="chip" style="width:max-content" title="Nur wählen, wenn du die Chat-Meldungen von Spark in Kauf nimmst."><input type="checkbox" id="lv_trotz"> trotzdem (Admins sehen Meldungen)</label>
  </div>
  <div class="row" style="margin-top:8px">
   <label class="chip dc" style="width:max-content" title="Sendet einmal am Tag eine Zusammenfassung per Discord (niedrigste TPS, Spitzen, größte Plugins, auffälligste Minuten). Braucht die Discord-Adresse unter Einstellungen → Lag-Wächter und läuft nur, solange das Programm mit Live-Überwachung geöffnet ist."><input type="checkbox" id="lv_tb"> Tagesbericht per Discord um</label>
   <select id="lv_tbh" class="dc" style="max-width:90px"><option value="0">00:00</option><option value="1">01:00</option><option value="2">02:00</option><option value="3">03:00</option><option value="4">04:00</option><option value="5">05:00</option><option value="6">06:00</option><option value="7">07:00</option><option value="8">08:00</option><option value="9">09:00</option><option value="10">10:00</option><option value="11">11:00</option><option value="12">12:00</option><option value="13">13:00</option><option value="14">14:00</option><option value="15">15:00</option><option value="16">16:00</option><option value="17">17:00</option><option value="18">18:00</option><option value="19">19:00</option><option value="20" selected>20:00</option><option value="21">21:00</option><option value="22">22:00</option><option value="23">23:00</option></select>
   <span class="sub">Tagesbericht:</span><button class="b sm" onclick="liveTb(false)" title="Zeigt eine Zusammenfassung der bisherigen Live-Daten (letzte 24 Stunden): niedrigste TPS, Spielerspitze, größte Plugins, auffälligste Minuten">Bericht anzeigen</button>
   <button class="b sm dc" onclick="liveTb(true)" title="Sendet den Bericht jetzt per Discord">Jetzt per Discord senden</button>
  </div></div>
  <div class="kpis" id="lv-kpis"></div>
  <div class="card" id="lv-bc" style="display:none"></div>
  <div class="card" id="lv-dauer" style="display:none"><h2>Verlauf der Last (Dauerkurve)</h2><div class="sub" id="lv-dsub"></div><div id="lv-dcharts"></div><div id="lv-dauff"></div></div>
  <div class="card" id="lv-agentc" style="display:none"><h2>Plugin „SparkAuslesenAgent“ <span class="tag" id="lv-agtag"></span></h2><div class="sub" id="lv-agsub"></div><div id="lv-agver" style="margin:0 0 8px"></div><div id="lv-ag"></div></div>
  <div class="card" id="lv-lastc" style="display:none"><h2>Was verbraucht die meiste Last? <span class="sub" style="font-weight:400">(Durchschnitt der letzten Stunde)</span></h2><div class="sub" id="lv-lstat"></div><div id="lv-last"></div></div>
  <div class="card" id="lv-charts" style="display:none"></div>
  <div class="card" id="lv-evc" style="display:none"><h2>Ereignisse</h2><div id="lv-ev"></div></div>
 </section>

 <!-- Verlauf -->
 <section class="page" id="p-verlauf">
  <div><h1>Verlauf</h1><div class="sub">Alle bisher ausgewerteten Profile mit TPS, MSPT, Heap und größtem Verbraucher.</div></div>
  <div class="card" id="charts" style="display:none"></div>
  <div class="out-wrap" id="ow-verlauf"></div>
 </section>

 <!-- Server-Configs -->
 <section class="page" id="p-konfigs">
  <div><h1>Server-Configs</h1><div class="sub">Bei jeder Auswertung wird die Konfiguration des Profils gespeichert (die letzten 30, nur wenn sie sich geändert hat).</div></div>
  <div class="kgrid">
   <div class="card klist" id="klist"></div>
   <div class="out-wrap"><div class="out-bar"><b id="ktitle">Config wählen</b><button class="b sm" id="kt-w" onclick="ktab('w')">Werte</button><button class="b sm" id="kt-d" onclick="ktab('d')">Änderungen</button><button class="b sm" id="kt-m" onclick="ktab('m')">Maßnahmen</button></div><pre id="kout" class="raw"></pre></div>
  </div>
 </section>

 <!-- Wissen -->
 <section class="page" id="p-wissen">
  <div><h1>Wissen</h1><div class="sub">Optimierungs-Leitfaden und die komplette Paper-Konfigurations-Dokumentation.</div></div>
  <div class="card"><div class="row">
   <button class="b" onclick="leit()">Allgemeiner Leitfaden</button>
   <button class="b" onclick="cfgall()">Alle Konfig-Werte des Profils</button>
   <span style="flex:1"></span>
   <input type="text" id="dq" placeholder="Konfig-Option suchen, z. B. hopper" style="max-width:260px" onkeydown="if(event.key==='Enter')doku()">
   <button class="b" onclick="doku()">Suchen</button>
  </div></div>
  <div class="card"><div class="row">
   <b>Optimierungs-Leitfaden für deinen Server</b>
   <span class="sub" style="flex:1;min-width:200px">Liest zuerst die Server-Konfiguration (über Crafty, sonst die zuletzt gespeicherte) und schlägt anhand deiner echten Werte Änderungen vor – mit Datei, Abschnitt und Zeile.</span>
   <label class="sub">Optimieren für</label><input type="number" id="lf_ziel" min="1" max="50" placeholder="Spieler (leer = allgemein)" style="max-width:190px">
   <button class="b p" onclick="leitCfg()">Konfig auslesen &amp; Vorschläge</button>
  </div></div>
  <div class="out-wrap" id="ow-wissen"></div>
 </section>

 <!-- Einstellungen -->
 <section class="page" id="p-einstellungen">
  <div><h1>Einstellungen</h1><div class="sub">Verbindungen zum Server und zu GitHub. Passwörter und Schlüssel werden verschlüsselt gespeichert und nie angezeigt.</div></div>
  <div class="settings">

   <div class="card">
    <h2>Server-Zugang <span class="tag" id="srv-tag">nicht eingerichtet</span></h2>
    <div class="sub">Wie kommt das Programm an Log und Profiler deines Servers? Eine Methode wählen.</div>
    <div class="seg" style="margin-top:12px" id="seg-zugang">
     <button data-v="crafty" onclick="zugang('crafty')">Crafty-Panel</button>
     <button data-v="ftp" onclick="zugang('ftp')">FTP / SFTP</button>
     <button data-v="rcon" onclick="zugang('rcon')">RCON</button>
     <button data-v="lokal" onclick="zugang('lokal')">Lokale Datei</button>
    </div>
    <div class="grid">
     <div class="fs" data-z="crafty">
      <label>Crafty-Adresse</label><input type="text" id="s_crafty_url" placeholder="https://dein-server:8443">
      <label>API-Schlüssel</label><input type="text" id="s_crafty_token" autocomplete="off" spellcheck="false" placeholder="">
      <div class="hint">Crafty: Benutzer → API-Schlüssel, Rechte „Logs“ und „Befehle“. Log und Profiler laufen darüber.</div>
      <label>Server</label><input type="text" id="s_crafty_server" placeholder="nur nötig bei mehreren Servern">
     </div>
     <div class="fs" data-z="ftp">
      <label>Log-Adresse</label><input type="text" id="s_ftp_url" placeholder="sftp://host:22/pfad/logs/latest.log">
      <div class="hint">ftp://, ftps:// oder sftp:// – auf einem Root-Server meist sftp:// (gleicher Zugang wie SSH).</div>
      <label>Benutzer</label><input type="text" id="s_ftp_user">
      <label>Passwort</label><input type="text" id="s_ftp_pass" autocomplete="off" spellcheck="false">
     </div>
     <div class="fs" data-z="rcon">
      <label>RCON-Adresse</label><input type="text" id="s_rcon" placeholder="host:25575">
      <label>RCON-Passwort</label><input type="text" id="s_rcon_pass" autocomplete="off" spellcheck="false">
      <div class="hint">server.properties: enable-rcon=true, rcon.password. Unverschlüsselt – Port per Firewall auf deine IP beschränken.</div>
      <label>Log-Datei (optional)</label><div class="row" style="flex-wrap:nowrap"><input type="text" id="s_logpfad_r" placeholder="damit der Spark-Link gelesen werden kann"><button class="b" onclick="pickInto('s_logpfad_r')">Datei …</button></div>
     </div>
     <div class="fs" data-z="lokal">
      <label>Log-Datei</label><div class="row" style="flex-wrap:nowrap"><input type="text" id="s_logpfad" placeholder="C:\\Server\\logs\\latest.log"><button class="b" onclick="pickInto('s_logpfad')">Datei …</button></div>
      <div class="hint">Nur Auswertung des Logs; Profiler-Steuerung am Server ist damit nicht möglich.</div>
     </div>
     <label>Profiler: Ticks über</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_ticks" min="0" max="5000" style="max-width:110px"><span class="sub">ms &nbsp;·&nbsp; Dauer</span><input type="number" id="s_minutes" min="1" max="720" style="max-width:110px"><span class="sub">min</span></div>
     <div class="hint">„Lag-Profil starten“ zeichnet nur Ticks auf, die länger als diese Zeit dauern.</div>
    </div>
    <div class="actions"><button class="b p" onclick="saveSection('server')">Speichern</button><button class="b" onclick="testConn()">Verbindung testen</button><button class="b" id="srvdel" onclick="srvDel()" style="display:none">Diesen Server entfernen</button><span class="msg" id="m-server"></span></div>
    <div class="res" id="r-server"></div>
   </div>

   <div class="card">
    <h2>GitHub – eigene Plugins <span class="tag" id="gh-tag">–</span></h2>
    <div class="sub">Das Programm prüft deine Repos regelmäßig auf Änderungen und wertet sie mit dem Profil aus.</div>
    <div class="grid">
     <label>Konten</label><input type="text" id="s_gh_owners" placeholder="Fabim13, MeineOrganisation">
     <label>Token</label><input type="text" id="s_gh_token" autocomplete="off" spellcheck="false">
     <div class="hint">Nur nötig für private Repos: Fine-grained Token, „Contents: Read-only“ auf deine Plugin-Repos.</div>
     <label>Zuordnung</label><input type="text" id="s_gh_map" placeholder="optional: PluginName=Repo, Anderes=Besitzer/Repo">
     <label>Prüfintervall</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_gh_hours" min="1" max="168" style="max-width:110px"><span class="sub">Stunden (solange die App läuft)</span></div>
    </div>
    <div class="actions"><button class="b p" onclick="saveSection('github')">Speichern</button><button class="b" onclick="ghcheck()">Jetzt prüfen</button><span class="msg" id="m-github"></span></div>
   </div>

   <div class="card">
    <h2>Hardware <span class="tag" id="hw-tag">leer</span></h2>
    <div class="sub">Optional: Angaben zu deinem Server-Rechner. Sie fließen in Bewertung und Empfehlungen ein (Richtwerte, Heap-Größe, Hinweise zu CPU, Speicher und Virtualisierung). Alles kann leer bleiben.</div>
    <div class="grid">
     <label>Prozessor</label><input type="text" id="s_hw_cpu" autocomplete="off" spellcheck="false" placeholder="z. B. AMD Ryzen 9 7950X">
     <label>Kerne / Threads</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_hw_kerne" min="1" max="512" style="max-width:110px"><span class="sub">die dem Server zur Verfügung stehen</span></div>
     <label>Einzelkern-Takt</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_hw_takt" min="0.5" max="7" step="0.1" style="max-width:110px"><span class="sub">GHz (Boost-Takt)</span></div>
     <label>Arbeitsspeicher</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_hw_ram" min="1" max="4096" style="max-width:110px"><span class="sub">GB insgesamt für den Server</span></div>
     <label>Datenträger</label><select id="s_hw_speicher"><option value="">unbekannt</option><option value="nvme">NVMe-SSD</option><option value="ssd">SSD</option><option value="hdd">Festplatte (HDD)</option></select>
     <label>Betrieb</label><select id="s_hw_betrieb"><option value="">unbekannt</option><option value="physisch">Eigener/dedizierter Server</option><option value="vm">Virtuelle Maschine (VPS/KVM)</option><option value="shared">Geteilter Host / Game-Hosting</option></select>
     <label>CPU-Typ</label><label class="chip" style="width:max-content" title="Dann wird die Umstellung nicht mehr als Problem gemeldet; stattdessen gelten strengere Richtwerte."><input type="checkbox" id="s_hw_fest"> vom Hoster festgelegt, Umstellung auf „host“ nicht möglich</label>
    </div>
    <div class="actions"><button class="b p" onclick="saveSection('hardware')">Speichern</button><span class="msg" id="m-hardware"></span></div>
   </div>

   <div class="card">
    <h2>Lag-Wächter <span class="tag" id="w-tag">aus</span></h2>
    <div class="sub">Fragt regelmäßig die TPS ab (solange die App läuft) und meldet Alarm, wenn sie zweimal hintereinander unter der Grenze liegen. Braucht Crafty oder RCON.</div>
    <div class="grid">
     <label>Wächter</label><label class="chip" style="width:max-content"><input type="checkbox" id="s_w_on"> einschalten</label>
     <label>Prüfabstand</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_w_min" min="5" max="240" style="max-width:110px"><span class="sub">Minuten</span></div>
     <label>TPS-Grenze</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_w_tps" min="1" max="20" step="0.5" style="max-width:110px"><span class="sub">Alarm darunter</span></div>
     <label class="dc">Discord-Webhook</label><input type="text" class="dc" id="s_w_discord" autocomplete="off" spellcheck="false" placeholder="optional: https://discord.com/api/webhooks/…">
    </div>
    <div class="actions"><button class="b p" onclick="saveSection('waechter')">Speichern</button><button class="b" onclick="wtest()">TPS jetzt abfragen</button><span class="msg" id="m-waechter"></span></div>
    <div class="res" id="r-waechter"></div>
   </div>

   <div class="card">
    <h2>Programm</h2>
    <div class="grid">
     <label>Version</label><div id="s_version">–</div>
     <label>Updates</label><div class="row" style="flex-wrap:nowrap"><span id="s_update" style="flex:1">–</span><button class="b sm" onclick="upcheck()">Jetzt suchen</button></div>
     <label>Datenordner</label><div id="s_dir" class="sub" style="word-break:break-all">–</div>
     <label>Darstellung</label><div class="row" style="flex-wrap:nowrap"><select id="s_theme" onchange="saveProg()"><option value="dunkel">Dunkel</option><option value="hell">Hell</option></select>
      <select id="s_lang" onchange="saveProg()"><option value="de">Deutsch</option><option value="en">English (Oberfläche)</option></select></div>
     <label>Ziel-Spielerzahl</label><div class="row" style="flex-wrap:nowrap"><input type="number" id="s_ziel" min="1" max="50" placeholder="leer" style="max-width:110px" onchange="saveProg()"><span class="sub">Optional, höchstens 50. Gleichzeitige Spieler, für die der Server ausgelegt sein soll (Richtwert Paper: 25–30). Leer = keine Zielvorgabe.</span></div>
     <label>Wissensbasis</label><div class="row" style="flex-wrap:nowrap"><span id="s_wissen" style="flex:1">–</span><button class="b sm" onclick="wissenUpdate()">Jetzt aktualisieren</button></div>
    </div>
   </div>

   <div class="card">
    <h2>Diagnose</h2>
    <div class="sub">Prüft alle Verbindungen auf einmal. Bei Problemen den Fehlerbericht kopieren und weitergeben – er enthält keine Passwörter.</div>
    <div class="actions"><button class="b p" onclick="diag()">Alle Verbindungen prüfen</button><button class="b" onclick="fehlerbericht()">Fehlerbericht kopieren</button></div>
    <div class="res" id="r-diag"></div>
   </div>
  </div>
 </section>
</main>
<script>
const $=id=>document.getElementById(id);
let view='auswerten',zug='';
const opts=()=>({updates:$('upd').checked,deobf:$('deo').checked,github:$('ghuse').checked,log:$('loguse').checked});
const EMPTY='<span class="empty">Noch keine Auswertung. Oben einen Spark-Link einfügen und auf „Auswerten“ klicken.<br>Tipp: Im Spark-Viewer ein Profil öffnen und „Aus Viewer auswerten“ wählen.</span>';
const BAR_X='<button class="b sm" onclick="kurz(this)" title="Fünf Zeilen zum Weitergeben">Kurzbericht</button><button class="b sm" onclick="empf()" title="Alle empfohlenen Werte als Datei zum Einfügen">Empfehlungen als Datei</button>';
const BAR='<div class="out-bar"><b id="outtitle">Ergebnis</b><button class="b sm" onclick="save()">HTML speichern</button><button class="b sm" onclick="saveMd()">Markdown</button><button class="b sm" onclick="copyOut()">Kopieren</button>@X@</div><div id="out" class="raw"></div>';
let lastRun=null,rawMode=false,curTab='ueb',modus='einfach';
function el(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e}
function nav(v){
  view=v;
  document.querySelectorAll('.page').forEach(p=>p.classList.toggle('on',p.id==='p-'+v));
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.id==='n-'+v));
  if(v==='einstellungen'){loadSettings();return}
  if(v==='konfigs'){loadConfigs();return}
  if(v==='live'){liveInit();return}
  if(v==='chunks'){chunksInit();return}
  document.querySelectorAll('[id^="ow-"]').forEach(w=>{if(w.id!=='ow-'+v)w.innerHTML=''});   // nur ein Ausgabe-Block (#out) gleichzeitig, sonst schreiben Funktionen in den unsichtbaren
  $('ow-'+v).innerHTML=BAR.replace('@X@',v==='auswerten'?BAR_X:'');
  if(v==='auswerten'){lastRun?showResult(lastRun.lines,lastRun.d,lastRun.title):emptyOut()}
  if(v==='verlauf'){hist();drawCharts()}
}
function emptyOut(){const pg=$('p-'+view);if(pg)pg.classList.remove('done');const o=$('out');o.className='raw';o.innerHTML=EMPTY}
function showRaw(lines,title){
  const o=$('out');if(!o)return;const pg=$('p-'+view);if(pg)pg.classList.remove('done');o.className='raw';
  o.innerHTML=lines.map(l=>'<span class="'+l[0]+'">'+l[1]+'</span>').join('\n');o.scrollTop=0;
  if(title&&$('outtitle'))$('outtitle').textContent=title;
}
function show(lines,title){showRaw(lines,title)}
function showResult(lines,d,title){
  if(title&&$('outtitle'))$('outtitle').textContent=title;
  if(d&&d.sections&&d.sections.length&&!rawMode)renderStruct(d,lines,title);else showRaw(lines,title);
  if(view==='auswerten'){lastRun={lines,d,title};loadRecent()}
}
function applyModus(m){modus=m;document.body.classList.toggle('einfach',m!=='experte');
  $('m-einfach').classList.toggle('on',m!=='experte');$('m-experte').classList.toggle('on',m==='experte')}
async function setModus(m){applyModus(m);try{await pywebview.api.set_modus(m)}catch(e){}
  if(view!=='auswerten'&&m!=='experte'&&['vergleichen','wissen'].includes(view))nav('auswerten');
  else if(lastRun&&view==='auswerten')showResult(lastRun.lines,lastRun.d,lastRun.title)}
const GLOSS={
 'TPS':'Ticks pro Sekunde. Minecraft soll 20 schaffen; weniger heißt: der Server hinkt hinterher.',
 'MSPT':'Millisekunden pro Tick. Ein Tick darf höchstens 50 ms dauern, sonst sinkt die TPS.',
 'Tick-Auslastung':'Wie viel vom 50-ms-Zeitbudget pro Tick verbraucht wird. Über 100 % heißt: der Server kommt nicht hinterher.',
 'Ticks':'Ein Rechenschritt des Servers. Es sollen 20 pro Sekunde sein.',
 'Tick':'Ein Rechenschritt des Servers. Es sollen 20 pro Sekunde sein.',
 'Heap':'Der Arbeitsspeicher, den Java für den Server nutzen darf (Einstellung -Xmx).',
 'Garbage Collection':'Java räumt ungenutzten Speicher auf. Dabei pausiert der Server kurz; zu häufig bremst das.',
 'GC':'Garbage Collection: Java räumt ungenutzten Speicher auf. Dabei pausiert der Server kurz.',
 'GC-Anteil':'Anteil der Zeit, in der Java mit Speicher-Aufräumen beschäftigt ist.',
 'Entities':'Alle Lebewesen und Objekte in der Welt: Tiere, Monster, Items, Loren …',
 'Chunks':'Ein Chunk ist ein 16×16-Block-Abschnitt der Welt.','Chunk':'Ein 16×16-Block-Abschnitt der Welt.',
 'simulation-distance':'Radius in Chunks um jeden Spieler, in dem Mobs, Redstone und Pflanzen aktiv sind.',
 'view-distance':'Radius in Chunks, den Spieler sehen. Kostet vor allem Arbeitsspeicher und Netzwerk.',
 'spawn-limits':'Obergrenze für Mobs pro Spieler (Mob-Cap). Weniger Mobs = weniger Last.',
 'Mob-Cap':'Obergrenze für Mobs pro Spieler. Weniger Mobs = weniger Last.',
 'Hopper':'Trichter. Prüfen jeden Tick Behälter und sind ein bekannter Lag-Verursacher.',
 '-Xmx':'Maximaler Arbeitsspeicher für Java, z. B. -Xmx8G.',
 'Aikar':'Aikars Flags: bewährte Java-Startparameter für Minecraft-Server.',
 'Netty':'Der Netzwerk-Teil des Servers (Verbindungen zu den Spielern).',
 'RCON':'Fernsteuerung der Server-Konsole übers Netzwerk.',
 'Thread':'Ein paralleler Arbeitsablauf im Programm.','Threads':'Parallele Arbeitsabläufe im Programm.',
 'Profiler':'Misst, wo der Server seine Zeit verbringt (Spark).'};
const GLRX=new RegExp('(?<![\\w-])('+Object.keys(GLOSS).sort((a,b)=>b.length-a.length).map(k=>k.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+')(?![\\w])','g');
function glossify(root){
  const panes=root.querySelectorAll('.pane');(panes.length?panes:[root]).forEach(pane=>{
    const seen=new Set(),w=document.createTreeWalker(pane,NodeFilter.SHOW_TEXT,{acceptNode:n=>n.parentElement.closest('summary,.bd,.pill,.chip2,.g,button,a')?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
    const nodes=[];while(w.nextNode())nodes.push(w.currentNode);
    nodes.forEach(n=>{const t=n.nodeValue;GLRX.lastIndex=0;if(!GLRX.test(t))return;GLRX.lastIndex=0;
      const f=document.createDocumentFragment();let last=0,m,any=false;
      while((m=GLRX.exec(t))){if(seen.has(m[1]))continue;seen.add(m[1]);any=true;
        f.appendChild(document.createTextNode(t.slice(last,m.index)));const a=el('span','g',m[1]);a.dataset.tip=GLOSS[m[1]];a.onmouseenter=()=>a.classList.toggle('r',a.getBoundingClientRect().left>innerWidth/2);f.appendChild(a);last=m.index+m[1].length}
      if(any){f.appendChild(document.createTextNode(t.slice(last)));n.parentNode.replaceChild(f,n)}})})}
function rich(text){
  const f=document.createDocumentFragment();text=String(text);
  const m=text.match(/^(?:\d+\.\s*)?\[Wirkung (hoch|mittel|niedrig)(?: \| Risiko (\w+))?\]\s*/);
  if(m){const pre=text.match(/^\d+\.\s*/);if(pre)f.appendChild(document.createTextNode(pre[0]));
    f.appendChild(el('span','chip2 w-'+m[1],'Wirkung '+m[1]));if(m[2])f.appendChild(el('span','chip2 r-'+m[2],'Risiko '+m[2]));
    f.appendChild(document.createTextNode(' '+text.slice(m[0].length)))}
  else f.appendChild(document.createTextNode(text));
  return f}
function fixEl(fx){
  if(!fx||!fx.length)return null;const b=el('div','fix');b.appendChild(el('b',null,fx.every(f=>!f.was)?'Wo ändern':'So behebst du es'));
  fx.forEach(f=>{const r=el('div');if(f.was){const w=el('div');w.appendChild(rich(f.was));r.appendChild(w)}if(f.ort)r.appendChild(el('div','o','Wo: '+f.ort));
    if(f.kopie){const bt=el('button','b sm cp','Zeile kopieren');bt.onclick=()=>{copyText(f.kopie);toast('Kopiert: '+f.kopie.split('\n').pop().trim())};r.appendChild(bt)}
    if(f.cfg){const lab=on=>on?'✓ Erledigt (zurücknehmen)':'Als erledigt markieren';const b2=el('button','b sm cp',lab(f.erledigt));
      b2.onclick=async()=>{const on=await pywebview.api.massnahme_toggle(f.cfg);f.erledigt=on;b2.textContent=lab(on);toast(on?'Markiert – beim nächsten Profil prüfe ich, ob es umgesetzt wurde.':'Markierung entfernt.')};r.appendChild(b2)}
    b.appendChild(r)});return b}
function setAll(open){document.querySelectorAll('#out details.sec').forEach(x=>x.open=open)}
function renderStruct(d,lines,title){
  const o=$('out');o.className='rep';o.innerHTML='';
  const pg=$('p-'+view);if(pg)pg.classList.add('done');
  const cnt=(items,k)=>items.filter(i=>i[0]===k).length;
  let nk=0,nw=0,no=0;d.sections.forEach(s=>{if(s.title==='Gesamturteil')return;nk+=cnt(s.items,'KRITISCH');nw+=cnt(s.items,'WARNUNG');no+=cnt(s.items,'OK')});
  const einfach=modus!=='experte';
  const tabs=el('div','tabs'),panes={};
  const mkTab=(id,t)=>{const b=el('button',null,t);b.onclick=()=>pickTab(id);b.dataset.t=id;tabs.appendChild(b);panes[id]=el('div','pane');return b};
  const pickTab=id=>{curTab=id;tabs.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.t===id));Object.keys(panes).forEach(k=>panes[k].classList.toggle('on',k===id))};
  mkTab('ein','Das Wichtigste');mkTab('ueb','Überblick');mkTab('prob','Probleme ('+(nk+nw)+')');mkTab('det','Alle Details');
  const tools=el('div','rtools');
  const mk=(t,f)=>{const b=el('button','',t);b.onclick=f;tools.appendChild(b)};
  mk('Alles aufklappen',()=>setAll(true));mk('Alles zuklappen',()=>setAll(false));mk('Rohtext',()=>{rawMode=true;showResult(lines,d,title)});
  o.appendChild(tabs);if(einfach)tabs.style.display='none';else tabs.querySelector('[data-t=ein]').style.display='none';o.appendChild(panes.ein);o.appendChild(panes.ueb);o.appendChild(panes.prob);o.appendChild(panes.det);
  // --- Das Wichtigste (Einsteiger)
  const E=panes.ein;
  const vs0=d.sections.find(s=>s.title==='Gesamturteil');
  if(vs0){const f0=vs0.items[0]||['TEXT',''];const v=el('div','verdict '+(f0[0]==='TEXT'?'':f0[0]));v.appendChild(document.createTextNode(f0[3]||f0[1]));E.appendChild(v)}
  if(d.kpis&&d.kpis.length){const g=el('div','kpis');d.kpis.slice(0,4).forEach(k=>{const t=el('div','k '+k.lvl);t.appendChild(el('small',null,k.label));t.appendChild(el('b',null,k.value));if(k.sub)t.appendChild(el('i',null,k.sub));g.appendChild(t)});E.appendChild(g)}
  const allp=[];d.sections.forEach(s=>{if(s.title==='Gesamturteil'||s.title.startsWith('Top-Massnahmen')||s.title.startsWith('Empfehlungen'))return;s.items.forEach(i=>{if(i[0]==='KRITISCH'||i[0]==='WARNUNG')allp.push(i)})});
  allp.sort((a,b)=>(a[0]==='KRITISCH'?0:1)-(b[0]==='KRITISCH'?0:1)||((b[2]||[]).length-(a[2]||[]).length));
  if(allp.length){E.appendChild(el('h3',null,'Das solltest du als Erstes angehen'));E.lastChild.style.cssText='margin:14px 0 8px;font-size:14px';
    const seenFix=new Set();allp.slice(0,5).forEach(i=>{const c=el('div','pcard');const r=el('div','it '+i[0]);r.appendChild(el('span','bd '+i[0],i[0]));r.appendChild(el('span','m',i[3]||i[1]));c.appendChild(r);const f=fixEl((i[2]||[]).filter(x=>!seenFix.has(x.was)));(i[2]||[]).forEach(x=>seenFix.add(x.was));if(f)c.appendChild(f);E.appendChild(c)});
    if(allp.length>5){const m=el('div','more');m.appendChild(document.createTextNode('+ '+(allp.length-5)+' weitere Hinweise – '));const a=el('a',null,'alle Details im Experten-Modus');a.href='#';a.style.color='var(--acc)';a.onclick=ev=>{ev.preventDefault();setModus('experte')};m.appendChild(a);E.appendChild(m)}}
  else E.appendChild(el('div','meta','Keine Probleme gefunden – alles in Ordnung.'));
  // --- Überblick
  const U=panes.ueb;
  if(d.head&&d.head.length){const m=el('div','meta',d.head.join('\n'));m.style.whiteSpace='pre-wrap';U.appendChild(m)}
  if(d.kpis&&d.kpis.length){const g=el('div','kpis');d.kpis.forEach(k=>{const t=el('div','k '+k.lvl);t.appendChild(el('small',null,k.label));t.appendChild(el('b',null,k.value));if(k.sub)t.appendChild(el('i',null,k.sub));g.appendChild(t)});U.appendChild(g)}
  const vs=d.sections.find(s=>s.title==='Gesamturteil');
  if(vs){const first=vs.items[0]||['TEXT',''];const v=el('div','verdict '+(first[0]==='TEXT'?'':first[0]));
    v.appendChild(document.createTextNode(first[1]));
    v.appendChild(el('span','cnt',nk+' kritisch · '+nw+' Warnungen · '+no+' in Ordnung'));U.appendChild(v)}
  const ts=d.sections.find(s=>s.title.startsWith('Top-Massnahmen'));
  if(ts){const c=el('div','top');c.appendChild(el('h3',null,'Wichtigste Maßnahmen (nach Nutzen sortiert)'));ts.items.forEach(i=>{const x=el('div');x.appendChild(rich(i[1]));const fx=fixEl(i[2]);if(fx)x.appendChild(fx);c.appendChild(x)});U.appendChild(c)}
  const emp=d.sections.find(s=>s.title.startsWith('Empfehlungen'));
  if(emp)U.appendChild(secEl(emp,true,false));
  // --- Probleme: nur Warnungen/Kritisches
  const P=panes.prob;
  const probs=d.sections.filter(s=>s!==vs&&s!==ts&&!s.title.startsWith('Empfehlungen')&&s.items.some(i=>i[0]==='KRITISCH'||i[0]==='WARNUNG'));
  if(!probs.length)P.appendChild(el('div','meta','Keine Probleme gefunden.'));
  probs.sort((a,b)=>cnt(b.items,'KRITISCH')-cnt(a.items,'KRITISCH')||cnt(b.items,'WARNUNG')-cnt(a.items,'WARNUNG'));
  probs.forEach(s=>P.appendChild(secEl(s,cnt(s.items,'KRITISCH')>0,true)));
  // --- Details: alles
  const D=panes.det;D.appendChild(tools);
  d.sections.forEach(s=>{if(s!==vs&&s!==ts)D.appendChild(secEl(s,false,false))});
  glossify(o);
  pickTab(einfach?'ein':(curTab&&curTab!=='ein'&&panes[curTab]?curTab:'ueb'));
  o.scrollTop=0;
}
function secEl(sec,open,onlyBad){
  const items=onlyBad?sec.items.filter(i=>i[0]==='KRITISCH'||i[0]==='WARNUNG'||i[0]==='TIP'):sec.items;
  const kr=sec.items.filter(i=>i[0]==='KRITISCH').length,wa=sec.items.filter(i=>i[0]==='WARNUNG').length,ok=sec.items.filter(i=>i[0]==='OK').length;
  const dt=el('details','sec');dt.open=open;
  const sm=el('summary');sm.appendChild(el('span',null,sec.title));const n=el('span','n');
  if(kr)n.appendChild(el('span','pill KRITISCH',kr+' kritisch'));if(wa)n.appendChild(el('span','pill WARNUNG',wa+' Warnung'+(wa>1?'en':'')));
  if(!kr&&!wa&&ok)n.appendChild(el('span','pill OK',ok+' OK'));sm.appendChild(n);dt.appendChild(sm);
  const body=el('div','body');
  items.forEach(i=>{
    const k=i[0];
    if(k==='KRITISCH'||k==='WARNUNG'||k==='OK'){const r=el('div','it '+k);r.appendChild(el('span','bd '+k,k));r.appendChild(el('span','m',i[1]));body.appendChild(r);const fx=fixEl(i[2]);if(fx)body.appendChild(fx)}
    else if(k==='TIP'){const r=el('div','it tip');const mm=el('span','m');mm.appendChild(rich(i[1]));r.appendChild(mm);body.appendChild(r);const fx=fixEl(i[2]);if(fx)body.appendChild(fx)}
    else{const t=el('div','it txt',i[1]);const hm=i[1].match(/Welt (\S+)\s+Chunk \((-?\d+), (-?\d+)\)/);
      if(hm){const dim=/nether/i.test(hm[1])?'minecraft:the_nether':/end/i.test(hm[1])?'minecraft:the_end':'minecraft:overworld';
        const x=hm[2]*16+8,z=hm[3]*16+8;const bt=el('button','b sm tpbtn','/tp kopieren');
        bt.onclick=()=>{copyText('/execute in '+dim+' run tp @s '+x+' 100 '+z);toast('Befehl kopiert – in der Spiel-Konsole als OP einfügen (Höhe 100, ggf. anpassen).')};t.appendChild(bt)}
      body.appendChild(t)}
  });
  dt.appendChild(body);return dt;
}
async function wrap(p,title,struct){
  rawMode=false;
  document.querySelectorAll('button.b').forEach(b=>b.disabled=true);$('busy').classList.add('on');
  if($('out')){$('out').className='raw';$('out').innerHTML='<span class="empty">Lade und werte aus …</span>'}
  try{
    const lines=await p;let d=null;
    if(struct){try{d=await pywebview.api.last_structured()}catch(e){}}
    showResult(lines,d,title);
  }catch(e){showRaw([['KRITISCH','Fehler: '+e]])}
  finally{document.querySelectorAll('button.b').forEach(b=>b.disabled=false);$('busy').classList.remove('on')}
}
function run(){const v=$('in').value.trim();if(v)wrap(pywebview.api.analyze(v,opts()),'Auswertung',true)}
function cur(){wrap(pywebview.api.analyze_viewer(opts()),'Auswertung (Viewer)',true)}
function cmp(){const a=$('in1').value.trim(),b=$('in2').value.trim();if(a&&b)wrap(pywebview.api.compare(a,b,opts()),'Vergleich',true);else show([['WARNUNG','Bitte beide Felder (vorher und nachher) füllen.']])}
function cfgall(){wrap(pywebview.api.config_all(),'Alle Konfig-Werte')}
async function leitCfg(){
  rawMode=false;document.querySelectorAll('button.b').forEach(b=>b.disabled=true);$('busy').classList.add('on');
  if($('out')){$('out').className='raw';$('out').innerHTML='<span class="empty">Lese Server-Konfiguration …</span>'}
  try{const d=await pywebview.api.leitfaden_config($('lf_ziel').value);renderLeit(d)}
  catch(e){showRaw([['KRITISCH','Fehler: '+e]])}
  finally{document.querySelectorAll('button.b').forEach(b=>b.disabled=false);$('busy').classList.remove('on')}
}
function renderLeit(d){
  const o=$('out');if(!o)return;if($('outtitle'))$('outtitle').textContent='Optimierungs-Leitfaden (Server-Konfiguration)';
  o.className='rep';o.innerHTML='';
  (d.hinweise||[]).forEach(h=>{const r=el('div','it '+h[0]);r.appendChild(el('span','bd '+h[0],h[0]));r.appendChild(el('span','m',h[1]));o.appendChild(r)});
  if(d.fehler){const r=el('div','it KRITISCH');r.appendChild(el('span','bd KRITISCH','KRITISCH'));r.appendChild(el('span','m',d.fehler));o.appendChild(r);return}
  const m=el('div','meta',(d.head||[]).join('\n'));m.style.whiteSpace='pre-wrap';o.appendChild(m);
  const ks=d.karten||[];
  o.appendChild(el('h3',null,ks.length?ks.length+' Änderungen empfohlen (wichtigste zuerst)':'Alles im grünen Bereich'));o.lastChild.style.cssText='margin:14px 0 8px;font-size:14px';
  if(d.ok_text)o.appendChild(el('div','meta',d.ok_text));
  ks.forEach(k=>{const c=el('div','pcard');const r=el('div','it tip');
    const hd=el('span','m');hd.appendChild(el('b',null,k.datei+' → '+k.pfad));hd.appendChild(document.createTextNode('  '));
    hd.appendChild(el('span','chip2 w-'+k.wirkung,'Wirkung '+k.wirkung));hd.appendChild(el('span','chip2 r-'+k.risiko,'Risiko '+k.risiko));r.appendChild(hd);c.appendChild(r);
    c.appendChild(el('div','meta','Jetzt: '+k.jetzt+'   →   Empfohlen: '+k.ziel));c.appendChild(el('div','meta',k.warum));
    const f=fixEl([{was:'',ort:k.ort,kopie:k.kopie,cfg:k.cfg,erledigt:k.erledigt}]);if(f)c.appendChild(f);o.appendChild(c)});
  (d.extra||[]).forEach(s=>o.appendChild(secEl(s,true,false)));
  o.scrollTop=0;
}
function leit(){wrap(pywebview.api.leitfaden(),'Optimierungs-Leitfaden')}
function doku(){wrap(pywebview.api.config_doku($('dq').value.trim()),'Paper-Konfig-Doku')}
function hist(){wrap(pywebview.api.history(),'Verlauf')}
function rstart(){wrap(pywebview.api.rcon_start(),'Lag-Profil')}
function rstop(){wrap(pywebview.api.rcon_stop(opts()),'Lag-Profil – Auswertung',true)}
function ghcheck(){nav('wissen');wrap(pywebview.api.gh_check(),'GitHub-Prüfung')}
function lastText(){const o=$('out');return o.className==='raw'?o.innerText:(lastRun&&lastRun.lines?lastRun.lines.map(l=>l[1]).join('\n'):o.innerText)}
async function saveMd(){const r=await pywebview.api.save_report(null,'md');if(r)show([['OK',r]])}
async function save(){const r=await pywebview.api.save_report();if(r)show([['OK',r]])}
function copyOut(){const t=lastText();const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();try{document.execCommand('copy')}catch(e){}ta.remove()}
async function pick(id){const p=await pywebview.api.pick_file();if(p){$(id).value=p;if(id==='in')run()}}
async function pickInto(id){const p=await pywebview.api.pick_file();if(p)$(id).value=p}
function viewer(){pywebview.api.open_viewer($('in').value.trim())}
$('in').addEventListener('keydown',e=>{if(e.key==='Enter')run()});

/* ---- Live-Ueberwachung */
let liveOn=false,liveData=[],liveSeit=0,liveTimer=null,liveAlarmText='';
function liveLvl(v,warn,bad,hi){if(v==null)return '';return (hi?v>=bad:v<=bad)?'KRITISCH':(hi?v>=warn:v<=warn)?'WARNUNG':'OK'}
function liveTicks(lo,hi){
  const r=hi-lo,raw=r/4,mag=Math.pow(10,Math.floor(Math.log10(raw))),n=raw/mag;
  const st=(n<=1?1:n<=2?2:n<=2.5?2.5:n<=5?5:10)*mag,out=[];
  for(let v=Math.ceil(lo/st-1e-9)*st;v<=hi+st*1e-6;v+=st)out.push(+v.toFixed(6));
  return out}
function liveFmt(v){return v==null?'–':Number.isInteger(v)?v.toFixed(0):v.toFixed(Math.abs(v)<10?2:1)}
function liveChart(title,series,o,pts0){
  o=o||{};const W=620,H=150,P=34;const pts=pts0||liveData;if(pts.length<2)return null;
  const t0=pts[0].t,t1=pts[pts.length-1].t,span=Math.max(t1-t0,1);
  let lo=o.min!=null?o.min:Infinity,hi=o.max!=null?o.max:-Infinity;
  series.forEach(s=>pts.forEach(p=>{const v=p[s.k];if(v!=null){if(o.min==null)lo=Math.min(lo,v);if(o.max==null)hi=Math.max(hi,v)}}));
  if(!isFinite(lo)||!isFinite(hi))return null;if(o.ref!=null&&o.max==null)hi=Math.max(hi,Math.ceil(o.ref*1.2/10)*10);
  if(hi<=lo)hi=lo+1;
  if(o.max==null){const tk=liveTicks(lo,hi);if(tk.length){const st=tk.length>1?tk[1]-tk[0]:1;if(tk[tk.length-1]<hi)hi=tk[tk.length-1]+st}}
  const X=t=>P+(W-P-4)*(t-t0)/span,Y=v=>H-16-(H-28)*(v-lo)/(hi-lo);
  let svg='<svg viewBox="0 0 '+W+' '+H+'" style="width:100%;height:auto;display:block">';
  liveTicks(lo,hi).forEach(v=>{svg+='<line x1="'+P+'" x2="'+(W-4)+'" y1="'+Y(v).toFixed(1)+'" y2="'+Y(v).toFixed(1)+'" stroke="var(--muted)" stroke-opacity=".22" stroke-width="1"/><text x="'+(P-4)+'" y="'+(Y(v)+3).toFixed(1)+'" font-size="9" text-anchor="end" fill="var(--muted)">'+liveFmt(v,o.dec)+'</text>'});
  if(o.ref!=null)svg+='<line x1="'+P+'" x2="'+(W-4)+'" y1="'+Y(o.ref)+'" y2="'+Y(o.ref)+'" stroke="var(--warn)" stroke-dasharray="4 3" stroke-width="1"/>';
  series.forEach(s=>{let d='';pts.forEach(p=>{const v=p[s.k];if(v==null)return;d+=(d?'L':'M')+X(p.t).toFixed(1)+' '+Y(v).toFixed(1)});if(d)svg+='<path d="'+d+'" fill="none" stroke="'+s.c+'" stroke-width="1.6"/>'});
  const f=t=>new Date(t*1000).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  const fs=t=>new Date(t*1000).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'});
  const sl=pts.length>1?(W-P-4)/(pts.length-1):W;
  pts.forEach(p=>{const tip=fs(p.t)+series.map(s=>p[s.k]!=null?'\n'+s.l+': '+liveFmt(p[s.k],o.dec)+(o.unit||''):'').join('');svg+='<rect x="'+(X(p.t)-sl/2).toFixed(1)+'" y="0" width="'+sl.toFixed(1)+'" height="'+(H-14)+'" fill="transparent"><title>'+tip.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</title></rect>'});
  svg+='<text x="'+P+'" y="'+(H-3)+'" font-size="9" fill="var(--muted)">'+f(t0)+'</text><text x="'+(W-4)+'" y="'+(H-3)+'" font-size="9" text-anchor="end" fill="var(--muted)">'+f(t1)+'</text></svg>';
  const c=el('div');c.style.marginBottom='12px';const h=el('div','sub',title+'  ');h.style.cssText='margin:0 0 2px;font-size:12px';
  series.forEach(s=>{const vs=pts.map(p=>p[s.k]).filter(v=>v!=null);let st='';
    if(vs.length){const av=vs.reduce((a,b)=>a+b,0)/vs.length;st=' jetzt '+liveFmt(vs[vs.length-1],o.dec)+(o.unit||'')+' · Ø '+liveFmt(av,o.dec)+' · max '+liveFmt(Math.max(...vs),o.dec)}
    const i=el('span',null,'■ '+s.l+st+'   ');i.style.color=s.c;h.appendChild(i)});c.appendChild(h);
  const d=document.createElement('div');d.innerHTML=svg;c.appendChild(d);return c}
function liveDraw(st){
  const l=st.letzte||{};const g=$('lv-kpis');g.innerHTML='';
  const k=(lab,val,sub,lvl,tip)=>{const t=el('div','k '+(lvl||''));t.appendChild(el('small',null,lab));t.appendChild(el('b',null,val));if(sub)t.appendChild(el('i',null,sub));if(tip)liveHover(t,[lab+': '+val].concat(sub?[sub]:[],tip));g.appendChild(t)};
  if(l.running===false)k('Server','AUS','läuft nicht','KRITISCH');else if(l.running)k('Server','online','','OK');
  if(l.tps1m!=null)k('TPS (1 min)',l.tps1m.toFixed(1),'10 s: '+(l.tps10s!=null?l.tps10s.toFixed(1):'–'),liveLvl(l.tps1m,19,15,false),['Ticks pro Sekunde, 20 ist ideal.','Unter 19: leichte Verzögerung, unter 15: deutlich spürbarer Lag.','Gemittelt über 1 Minute; die 10-Sekunden-Zahl reagiert schneller.']);
  if(l.mspt_med!=null)k('Tick-Dauer (Median)',l.mspt_med.toFixed(0)+' ms','95 %: '+(l.mspt_p95!=null?l.mspt_p95.toFixed(0):'–')+' · max '+(l.mspt_max!=null?l.mspt_max.toFixed(0):'–'),liveLvl(l.mspt_med,35,50,true),['Wie lange ein Tick dauert (Median der letzten Messung).','Ein Tick darf höchstens 50 ms dauern, sonst fällt die TPS unter 20.','95 %: nur jeder 20. Tick war langsamer; max: der langsamste Tick.']);
  const cp=l.cpu_proc!=null?l.cpu_proc:l.cpu_jvm;if(cp!=null)k('Prozessor',liveFmt(cp,0)+' %','Server-Prozess',liveLvl(cp,70,90,true),['Prozessor-Last des Server-Prozesses (Anteil am Rechner).','Dauerhaft über 70 % lässt wenig Reserve für Lastspitzen.']);
  if(l.ram!=null)k('Arbeitsspeicher',liveFmt(l.ram,0)+' %',(l.ram_gb?l.ram_gb.toFixed(1)+' GB belegt':''),liveLvl(l.ram,80,92,true),['Belegter Arbeitsspeicher des Server-Prozesses.','Über 92 % droht Ruckeln durch Speicher-Aufräumen (GC) oder Abstürze.']);
  if(l.spieler!=null)k('Spieler',l.spieler+(l.max?' / '+l.max:''),'','',['Aktuell online'+(l.max?' von maximal '+l.max:'')+'.']);
  const cc=$('lv-charts');cc.innerHTML='';
  [liveChart('TPS',[{k:'tps1m',c:'var(--acc)',l:'1 min'},{k:'tps10s',c:'var(--ok)',l:'10 s'}],{min:0,max:20,ref:19,dec:0}),
   liveChart('Tick-Dauer in ms (50 ms = Limit)',[{k:'mspt_med',c:'var(--acc)',l:'Median'},{k:'mspt_p95',c:'var(--warn)',l:'95 %'}],{min:0,ref:50}),
   liveChart('Prozessor in %',[{k:'cpu_proc',c:'var(--acc)',l:'Spark'},{k:'cpu_jvm',c:'var(--muted)',l:'Crafty'}],{min:0,max:100,unit:' %',dec:0}),
   liveChart('Arbeitsspeicher in %',[{k:'ram',c:'var(--acc)',l:'Server-Prozess'}],{min:0,max:100,unit:' %',dec:0}),
   liveChart('Spieler',[{k:'spieler',c:'var(--ok)',l:'online'}],{min:0})].forEach(x=>{if(x)cc.appendChild(x)});
  cc.style.display=cc.children.length?'block':'none';
  const ev=$('lv-ev');ev.innerHTML='';(st.ereignisse||[]).forEach(e=>{const r=el('div','it '+(e.stufe==='INFO'?'txt':e.stufe));r.appendChild(el('span','bd '+e.stufe,e.zeit));r.appendChild(el('span','m',e.text));ev.appendChild(r)});
  $('lv-evc').style.display=(st.ereignisse||[]).length?'block':'none';
  const s=st.summe||{};$('lv-msg').textContent=st.fehler||(s.messungen?s.messungen+' Messungen'+(s.min_tps!=null?' · niedrigste TPS '+s.min_tps.toFixed(1):'')+(s.max_spieler!=null?' · max. '+s.max_spieler+' Spieler':''):'')}

const DE_EXACT={block_entity:'Block-Entities (Truhen, Öfen …)',item:'Gegenstand (Item)',armor_stand:'Rüstungsständer',experience_orb:'Erfahrungskugel',experience_bottle:'Erfahrungsfläschchen',zombie:'Zombie',zombie_villager:'Zombie-Dorfbewohner',skeleton:'Skelett',wither_skeleton:'Wither-Skelett',stray:'Eiswanderer',creeper:'Creeper',spider:'Spinne',cave_spider:'Höhlenspinne',enderman:'Enderman',endermite:'Endermite',slime:'Schleim',magma_cube:'Magmawürfel',ghast:'Ghast',blaze:'Lohe',witch:'Hexe',pillager:'Plünderer',vindicator:'Diener',evoker:'Magier',ravager:'Verwüster',vex:'Plagegeist',drowned:'Ertrunkener',husk:'Wüstenzombie',phantom:'Phantom',guardian:'Wächter',elder_guardian:'Großer Wächter',shulker:'Shulker',silverfish:'Silberfischchen',wither:'Wither',ender_dragon:'Enderdrache',piglin:'Piglin',piglin_brute:'Piglin-Brutalo',zombified_piglin:'Zombifizierter Piglin',hoglin:'Hoglin',zoglin:'Zoglin',strider:'Schreiter',villager:'Dorfbewohner',wandering_trader:'Fahrender Händler',iron_golem:'Eisengolem',snow_golem:'Schneegolem',cow:'Kuh',mooshroom:'Pilzkuh',pig:'Schwein',sheep:'Schaf',chicken:'Huhn',horse:'Pferd',donkey:'Esel',mule:'Maultier',skeleton_horse:'Skelettpferd',zombie_horse:'Zombiepferd',llama:'Lama',trader_llama:'Händlerlama',wolf:'Wolf',cat:'Katze',ocelot:'Ozelot',fox:'Fuchs',rabbit:'Kaninchen',parrot:'Papagei',bat:'Fledermaus',bee:'Biene',turtle:'Schildkröte',dolphin:'Delfin',squid:'Tintenfisch',glow_squid:'Leuchttintenfisch',cod:'Kabeljau',salmon:'Lachs',pufferfish:'Kugelfisch',tropical_fish:'Tropenfisch',axolotl:'Axolotl',goat:'Ziege',frog:'Frosch',tadpole:'Kaulquappe',allay:'Hilfsgeist',warden:'Wärter',camel:'Kamel',sniffer:'Schnüffler',panda:'Panda',polar_bear:'Eisbär',armadillo:'Gürteltier',breeze:'Windböe',bogged:'Moorskelett',creaking:'Knarrer',player:'Spieler',arrow:'Pfeil',spectral_arrow:'Spektralpfeil',trident:'Dreizack',snowball:'Schneeball',egg:'Ei',ender_pearl:'Enderperle',eye_of_ender:'Enderauge',fireball:'Feuerball',small_fireball:'Kleiner Feuerball',wind_charge:'Windkugel',firework_rocket:'Feuerwerksrakete',tnt:'TNT',primed_tnt:'Gezündetes TNT',falling_block:'Fallender Block',painting:'Gemälde',item_frame:'Rahmen',glow_item_frame:'Leuchtrahmen',leash_knot:'Leinenknoten',minecart:'Lore',chest_minecart:'Truhenlore',hopper_minecart:'Trichterlore',furnace_minecart:'Ofenlore',tnt_minecart:'TNT-Lore',boat:'Boot',chest_boat:'Truhenboot',area_effect_cloud:'Effektwolke',marker:'Marker',interaction:'Interaktion',text_display:'Textanzeige',item_display:'Item-Anzeige',block_display:'Block-Anzeige',lightning_bolt:'Blitz',end_crystal:'Endkristall',evoker_fangs:'Magierfangzähne',potion:'Trank',
stone:'Stein',cobblestone:'Bruchstein',mossy_cobblestone:'Bemooster Bruchstein',dirt:'Erde',coarse_dirt:'Grobe Erde',grass_block:'Grasblock',podzol:'Podsol',mycelium:'Myzel',sand:'Sand',red_sand:'Roter Sand',gravel:'Kies',clay:'Ton',clay_ball:'Tonklumpen',netherrack:'Netherrack',soul_sand:'Seelensand',soul_soil:'Seelenerde',end_stone:'Endstein',obsidian:'Obsidian',crying_obsidian:'Weinendes Obsidian',bedrock:'Grundgestein',andesite:'Andesit',diorite:'Diorit',granite:'Granit',deepslate:'Tiefenschiefer',cobbled_deepslate:'Tiefenschiefer-Bruchstein',tuff:'Tuffstein',calcite:'Calcit',basalt:'Basalt',blackstone:'Schwarzstein',sandstone:'Sandstein',red_sandstone:'Roter Sandstein',prismarine:'Prismarin',glowstone:'Leuchtstein',glowstone_dust:'Leuchtsteinstaub',sea_lantern:'Seelaterne',ice:'Eis',packed_ice:'Packeis',blue_ice:'Blaueis',snow:'Schnee',snowball_item:'Schneeball',snow_block:'Schneeblock',glass:'Glas',glass_pane:'Glasscheibe',bricks:'Ziegelsteine',brick:'Ziegelstein',nether_brick:'Netherziegel',nether_bricks:'Netherziegel',stone_bricks:'Steinziegel',coal:'Kohle',charcoal:'Holzkohle',coal_ore:'Kohleerz',iron_ore:'Eisenerz',gold_ore:'Golderz',copper_ore:'Kupfererz',diamond_ore:'Diamanterz',emerald_ore:'Smaragderz',lapis_ore:'Lapislazulierz',redstone_ore:'Redstone-Erz',deepslate_coal_ore:'Tiefenschiefer-Kohleerz',deepslate_iron_ore:'Tiefenschiefer-Eisenerz',deepslate_gold_ore:'Tiefenschiefer-Golderz',deepslate_copper_ore:'Tiefenschiefer-Kupfererz',deepslate_diamond_ore:'Tiefenschiefer-Diamanterz',deepslate_redstone_ore:'Tiefenschiefer-Redstone-Erz',nether_quartz_ore:'Netherquarzerz',nether_gold_ore:'Nethergolderz',ancient_debris:'Antiker Schutt',raw_iron:'Roheisen',raw_gold:'Rohgold',raw_copper:'Rohkupfer',iron_ingot:'Eisenbarren',gold_ingot:'Goldbarren',copper_ingot:'Kupferbarren',netherite_ingot:'Netheritbarren',netherite_scrap:'Netheritschrott',iron_nugget:'Eisennugget',gold_nugget:'Opfergold',diamond:'Diamant',emerald:'Smaragd',lapis_lazuli:'Lapislazuli',quartz:'Netherquarz',amethyst_shard:'Amethystscherbe',redstone:'Redstone',redstone_torch:'Redstone-Fackel',repeater:'Redstone-Verstärker',comparator:'Redstone-Komparator',observer:'Beobachter',piston:'Kolben',sticky_piston:'Klebriger Kolben',hopper:'Trichter',dropper:'Spender',dispenser:'Werfer',lever:'Hebel',tripwire_hook:'Haken',slime_ball:'Schleimball',slime_block:'Schleimblock',honey_block:'Honigblock',honeycomb:'Honigwabe',honey_bottle:'Honigflasche',torch:'Fackel',soul_torch:'Seelenfackel',lantern:'Laterne',soul_lantern:'Seelenlaterne',campfire:'Lagerfeuer',furnace:'Ofen',blast_furnace:'Schmelzofen',smoker:'Räucherofen',crafting_table:'Werkbank',chest:'Truhe',trapped_chest:'Redstone-Truhe',ender_chest:'Endertruhe',barrel:'Fass',anvil:'Amboss',enchanting_table:'Verzauberungstisch',brewing_stand:'Braustand',cauldron:'Kessel',bookshelf:'Bücherregal',lectern:'Lesepult',bell:'Glocke',beacon:'Leuchtfeuer',conduit:'Aquisator',spawner:'Monsterspawner',ladder:'Leiter',rail:'Schiene',powered_rail:'Antriebsschiene',detector_rail:'Sensorschiene',activator_rail:'Aktivierungsschiene',bucket:'Eimer',water_bucket:'Wassereimer',lava_bucket:'Lavaeimer',milk_bucket:'Milcheimer',bowl:'Schüssel',stick:'Stock',string:'Faden',feather:'Feder',flint:'Feuerstein',flint_and_steel:'Feuerzeug',leather:'Leder',rabbit_hide:'Kaninchenfell',bone:'Knochen',bone_meal:'Knochenmehl',bone_block:'Knochenblock',gunpowder:'Schwarzpulver',blaze_rod:'Lohenrute',blaze_powder:'Lohenstaub',ender_eye:'Enderauge',ghast_tear:'Ghastträne',magma_cream:'Magmacreme',nether_star:'Netherstern',nether_wart:'Netherwarze',spider_eye:'Spinnenauge',fermented_spider_eye:'Fermentiertes Spinnenauge',rotten_flesh:'Verrottetes Fleisch',phantom_membrane:'Phantomhaut',prismarine_shard:'Prismarinscherbe',prismarine_crystals:'Prismarinkristalle',shulker_shell:'Shulkerpanzer',nautilus_shell:'Nautilusschale',turtle_scute:'Schildkrötenpanzer',scute:'Hornschild',ink_sac:'Tintenbeutel',glow_ink_sac:'Leuchttintenbeutel',paper:'Papier',book:'Buch',writable_book:'Buch und Feder',written_book:'Beschriebenes Buch',enchanted_book:'Verzaubertes Buch',map:'Karte',filled_map:'Karte',compass:'Kompass',clock:'Uhr',spyglass:'Fernrohr',name_tag:'Namensschild',lead:'Leine',saddle:'Sattel',elytra:'Elytren',totem_of_undying:'Totem der Unsterblichkeit',shield:'Schild',bow:'Bogen',crossbow:'Armbrust',fishing_rod:'Angel',carrot_on_a_stick:'Karottenangel',warped_fungus_on_a_stick:'Wirrpilzangel',shears:'Schere',brush:'Pinsel',mace:'Streitkolben',wind_charge_item:'Windkugel',apple:'Apfel',golden_apple:'Goldener Apfel',enchanted_golden_apple:'Verzauberter Goldener Apfel',bread:'Brot',wheat:'Weizen',wheat_seeds:'Weizensamen',beetroot:'Rote Bete',beetroot_seeds:'Rote-Bete-Samen',carrot:'Karotte',golden_carrot:'Goldene Karotte',potato:'Kartoffel',baked_potato:'Ofenkartoffel',poisonous_potato:'Giftige Kartoffel',melon_slice:'Melonenscheibe',melon:'Melone',melon_seeds:'Melonenkerne',pumpkin:'Kürbis',carved_pumpkin:'Geschnitzter Kürbis',jack_o_lantern:'Kürbislaterne',pumpkin_seeds:'Kürbiskerne',pumpkin_pie:'Kürbiskuchen',cake:'Kuchen',cookie:'Keks',sugar:'Zucker',sugar_cane:'Zuckerrohr',cocoa_beans:'Kakaobohnen',kelp:'Seetang',dried_kelp:'Getrockneter Seetang',bamboo:'Bambus',cactus:'Kaktus',vine:'Ranken',lily_pad:'Seerosenblatt',sweet_berries:'Süßbeeren',glow_berries:'Leuchtbeeren',chorus_fruit:'Chorusfrucht',beef:'Rohes Rindfleisch',cooked_beef:'Steak',porkchop:'Rohes Schweinefleisch',cooked_porkchop:'Gebratenes Schweinefleisch',chicken_item:'Rohes Hühnchen',cooked_chicken:'Gebratenes Hühnchen',mutton:'Rohes Hammelfleisch',cooked_mutton:'Gebratenes Hammelfleisch',rabbit:'Rohes Kaninchen',cooked_rabbit:'Gebratenes Kaninchen',rabbit_stew:'Kaninchenragout',mushroom_stew:'Pilzsuppe',beetroot_soup:'Rote-Bete-Suppe',suspicious_stew:'Verdächtiger Eintopf',red_mushroom:'Roter Pilz',brown_mushroom:'Brauner Pilz',red_mushroom_block:'Roter Pilzblock',brown_mushroom_block:'Brauner Pilzblock',mushroom_stem:'Pilzstiel',tnt_item:'TNT',oak_sapling:'Eichensetzling',dandelion:'Löwenzahn',poppy:'Mohn',cornflower:'Kornblume',lily_of_the_valley:'Maiglöckchen',azure_bluet:'Porzellansternchen',allium:'Zierlauch',blue_orchid:'Blaue Orchidee',oxeye_daisy:'Margerite',sunflower:'Sonnenblume',lilac:'Flieder',rose_bush:'Rosenstrauch',peony:'Pfingstrose',wither_rose:'Witherrose',short_grass:'Gras',grass:'Gras',tall_grass:'Hohes Gras',fern:'Farn',large_fern:'Großer Farn',dead_bush:'Toter Busch',seagrass:'Seegras',moss_block:'Moosblock',moss_carpet:'Moosteppich',azalea:'Azalee',flowering_azalea:'Blühende Azalee',cobweb:'Spinnennetz',sponge:'Schwamm',wet_sponge:'Nasser Schwamm',magma_block:'Magmablock',netherite_block:'Netheritblock',iron_block:'Eisenblock',gold_block:'Goldblock',diamond_block:'Diamantblock',emerald_block:'Smaragdblock',lapis_block:'Lapislazuliblock',redstone_block:'Redstone-Block',coal_block:'Kohleblock',copper_block:'Kupferblock',raw_iron_block:'Roheisenblock',quartz_block:'Quarzblock',amethyst_block:'Amethystblock',experience_bottle_item:'Erfahrungsfläschchen',glass_bottle:'Glasflasche',dragon_egg:'Drachenei',dragon_breath:'Drachenatem',elytra_item:'Elytren',trial_key:'Prüfungsschlüssel',ominous_trial_key:'Unheilvoller Prüfungsschlüssel',heavy_core:'Schwerer Kern',breeze_rod:'Windstab',netherite_upgrade_smithing_template:'Netherit-Aufwertung (Schmiedevorlage)',lodestone:'Leitstein',respawn_anchor:'Wiedergeburtsanker',scaffolding:'Gerüst',tnt_block:'TNT',barrier:'Barriere',light:'Licht',structure_void:'Strukturleere',command_block:'Befehlsblock',structure_block:'Strukturblock',jigsaw:'Verbundblock',dragon_head:'Drachenkopf',skeleton_skull:'Skelettschädel',wither_skeleton_skull:'Witherskelettschädel',zombie_head:'Zombiekopf',creeper_head:'Creeperkopf',player_head:'Spielerkopf',piglin_head:'Piglinkopf',
potion_item:'Trank',splash_potion:'Wurftrank',lingering_potion:'Verweiltrank',tipped_arrow:'Getränkter Pfeil',music_disc_13:'Schallplatte „13“',music_disc_cat:'Schallplatte „cat“',music_disc_pigstep:'Schallplatte „Pigstep“',music_disc_otherside:'Schallplatte „Otherside“',music_disc_relic:'Schallplatte „Relic“',music_disc_5:'Schallplatte „5“',disc_fragment_5:'Schallplattenfragment „5“'};
const DE_HOLZ={oak:'Eichen',spruce:'Fichten',birch:'Birken',jungle:'Tropenholz-',acacia:'Akazien',dark_oak:'Schwarzeichen',mangrove:'Mangroven',cherry:'Kirsch',bamboo:'Bambus',crimson:'Karmesin',warped:'Wirr',pale_oak:'Blasseichen'};
const DE_HOLZTEIL={planks:'holzbretter',log:'stamm',wood:'holz',stairs:'holztreppe',slab:'holzstufe',fence:'zaun',fence_gate:'zauntor',door:'tür',trapdoor:'falltür',button:'holzknopf',pressure_plate:'holzdruckplatte',sign:'schild',hanging_sign:'hängeschild',boat:'boot',chest_boat:'truhenboot',sapling:'setzling',leaves:'laub',propagule:'schössling',stem:'stiel',hyphae:'hyphen',mosaic:'mosaik'};
const DE_FARBE={white:'Weiß',orange:'Orange',magenta:'Magenta',light_blue:'Hellblau',yellow:'Gelb',lime:'Hellgrün',pink:'Rosa',gray:'Grau',light_gray:'Hellgrau',cyan:'Türkis',purple:'Violett',blue:'Blau',brown:'Braun',green:'Grün',red:'Rot',black:'Schwarz'};
const DE_FARBE_UNDEKL={orange:1,magenta:1,pink:1};
const DE_FARBTEIL={wool:['Wolle','f'],carpet:['Teppich','m'],concrete:['Beton','m'],concrete_powder:['Zement','m'],terracotta:['Terrakotta','f'],glazed_terracotta:['Glasierte Terrakotta','f'],stained_glass:['Buntglas','n'],stained_glass_pane:['Buntglasscheibe','f'],bed:['Bett','n'],banner:['Banner','n'],shulker_box:['Shulkerkiste','f'],candle:['Kerze','f'],dye:['Farbstoff','m'],bundle:['Bündel','n'],harness:['Geschirr','n'],wall_banner:['Wandbanner','n']};
const DE_MAT={wooden:'Holz',stone:'Stein',iron:'Eisen',golden:'Gold',gold:'Gold',diamond:'Diamant',netherite:'Netherit',leather:'Leder',chainmail:'Kettenhemd-',copper:'Kupfer',turtle:'Schildkröten'};
const DE_GER={sword:'schwert',pickaxe:'spitzhacke',axe:'axt',shovel:'schaufel',hoe:'hacke',helmet:'helm',chestplate:'brustplatte',leggings:'hose',boots:'stiefel',horse_armor:'pferderüstung',nugget:'nugget',ingot:'barren',block:'block',ore:'erz',spear:'speer'};
function deName(id){
  if(!id)return id;const k=String(id).toLowerCase().replace(/^minecraft:/,'');if(DE_EXACT[k])return DE_EXACT[k];
  if(k.startsWith('stripped_'))return deName(k.slice(9))+' (entrindet)';
  for(const w of Object.keys(DE_HOLZ).sort((a,b)=>b.length-a.length)){if(k.startsWith(w+'_')){const r=k.slice(w.length+1);if(DE_HOLZTEIL[r]){const t=DE_HOLZTEIL[r];const p=DE_HOLZ[w];const sp=t.indexOf(' ');const nm=sp>0?t.slice(0,sp):t;const ex=sp>0?t.slice(sp):'';const j=p.endsWith('-')?p:p;const o=(j+nm);return o.charAt(0).toUpperCase()+o.slice(1)+ex;}}}
  for(const f of Object.keys(DE_FARBE).sort((a,b)=>b.length-a.length)){if(k.startsWith(f+'_')){const r=k.slice(f.length+1);const t=DE_FARBTEIL[r];if(t){const e=t[1]==='m'?'er':t[1]==='f'?'e':'es';return DE_FARBE[f]+(DE_FARBE_UNDEKL[f]?'':e)+' '+t[0];}}}
  for(const m of Object.keys(DE_MAT)){if(k.startsWith(m+'_')){const r=k.slice(m.length+1);if(DE_GER[r]){const o=DE_MAT[m].replace(/-$/,'')+DE_GER[r];return o.charAt(0).toUpperCase()+o.slice(1)}}}
  let sfx=k.match(/^(.*)_(spawn_egg)$/);if(sfx)return deName(sfx[1])+'-Spawn-Ei';
  sfx=k.match(/^(.*)_(ore)$/);if(sfx&&DE_EXACT[sfx[1]])return DE_EXACT[sfx[1]]+'erz';
  sfx=k.match(/^(.*)_(block)$/);if(sfx&&DE_EXACT[sfx[1]])return DE_EXACT[sfx[1]]+'block';
  sfx=k.match(/^(.*)_(stairs|slab|wall)$/);if(sfx){const b=deName(sfx[1]);return b+' ('+({stairs:'Treppe',slab:'Stufe',wall:'Mauer'})[sfx[2]]+')'}
  sfx=k.match(/^(.*)_(bricks|brick)$/);if(sfx&&DE_EXACT[sfx[1]])return DE_EXACT[sfx[1]]+'ziegel';
  sfx=k.match(/^(.*)_(sapling)$/);
  return k.split('_').map(x=>x.charAt(0).toUpperCase()+x.slice(1)).join(' ')}
const deMit=id=>{const d=deName(id);return d.toLowerCase()===String(id).toLowerCase()?d:d+' ('+id+')'};
function ortPos(key,pos){const m=String(key).match(/^(.*) (-?\d+) (-?\d+)$/);if(!m)return{text:String(key),cmd:'',lines:[]};
  const w=m[1],cx=+m[2],cz=+m[3],p=pos&&pos[key];let x,y,z,txt,lines;
  const dim=/_nether$/.test(w)?'minecraft:the_nether':/_the_end$/.test(w)?'minecraft:the_end':w==='world'?'minecraft:overworld':'';
  if(p){x=p[0];y=p[1];z=p[2];txt=w+' · X '+x+' · Y '+y+' · Z '+z;lines=['Block-Bereich des Chunks: X '+cx+' bis '+(cx+15)+', Z '+cz+' bis '+(cz+15),'Höhe der Entities: Y '+p[3]+' bis '+p[4]+' (Mittel '+y+')']}
  else{x=cx+8;z=cz+8;y=null;txt=w+' · X '+x+' · Z '+z+' (Chunk-Mitte)';lines=['Block-Bereich des Chunks: X '+cx+' bis '+(cx+15)+', Z '+cz+' bis '+(cz+15),'Höhe unbekannt (Plugin aktualisieren für genaue Koordinaten)']}
  const tp=y!=null?'tp @s '+x+' '+y+' '+z:'tp @s '+x+' 100 '+z;
  return{text:txt,cmd:dim?'/execute in '+dim+' run '+tp:'/'+tp,lines:lines,welt:w}}
let _tip=null;
function liveTip(ev,lines){
  if(!_tip){_tip=document.createElement('div');_tip.style.cssText='position:fixed;z-index:99;max-width:min(420px,90vw);padding:8px 10px;border-radius:8px;font-size:12px;line-height:1.45;pointer-events:none;background:var(--card,#1b2336);color:var(--fg,#e6ebf5);border:1px solid var(--acc);box-shadow:0 6px 20px rgba(0,0,0,.45);display:none;white-space:normal;word-break:break-word';document.body.appendChild(_tip)}
  if(!lines){_tip.style.display='none';return}
  _tip.innerHTML='';lines.forEach((x,i)=>{const d=document.createElement('div');d.textContent=x;if(i===0)d.style.fontWeight='700';else if(/^•/.test(x))d.style.paddingLeft='6px';else d.style.opacity='.85';_tip.appendChild(d)});
  _tip.style.display='block';const r=_tip.getBoundingClientRect();let x=ev.clientX+14,y=ev.clientY+14;
  if(x+r.width>innerWidth-6)x=Math.max(6,ev.clientX-r.width-14);if(y+r.height>innerHeight-6)y=Math.max(6,ev.clientY-r.height-14);
  _tip.style.left=x+'px';_tip.style.top=y+'px'}
function liveHover(node,lines){
  node.style.cursor='help';node.addEventListener('mouseenter',e=>{node.style.background='rgba(120,140,200,.12)';liveTip(e,lines)});
  node.addEventListener('mousemove',e=>liveTip(e,lines));node.addEventListener('mouseleave',()=>{node.style.background='';liveTip(null,null)})}
const liveKV=(o,unit,de)=>Object.entries(o||{}).map(([k,v])=>'• '+(de?deMit(k):k)+': '+(unit==='%'?(+v).toFixed(1)+' %':Math.round(v)));
function liveBars(title,rows,unit,warn,detail){
  const c=el('div');c.style.cssText='flex:1;min-width:260px';c.appendChild(el('h3',null,title));c.lastChild.style.cssText='margin:6px 0;font-size:13px';
  if(!rows.length){c.appendChild(el('div','meta','–'));return c}
  const mx=Math.max(...rows.map(r=>r[1]),1);
  rows.forEach(r=>{const w=el('div');w.style.cssText='display:grid;grid-template-columns:minmax(0,1fr) 68px;gap:8px;align-items:center;margin:3px 0;padding:1px 3px;border-radius:5px;font-size:12.5px';
    const l=el('div');l.style.cssText='min-width:0';const nm=el('div',null,r[0]);nm.style.cssText='white-space:nowrap;overflow:hidden;text-overflow:ellipsis';l.appendChild(nm);
    const bar=el('div');bar.style.cssText='height:6px;border-radius:3px;margin-top:2px;background:'+(r[1]>=(warn||999)?'var(--warn)':'var(--acc)')+';width:'+Math.max(2,r[1]/mx*100)+'%';l.appendChild(bar);
    w.appendChild(l);const v=el('b',null,(Number.isInteger(r[1])?r[1].toFixed(0):r[1].toFixed(1))+unit);v.style.textAlign='right';w.appendChild(v);
    if(r[3]){w.addEventListener('click',()=>{copyText(r[3]);toast('Befehl kopiert: '+r[3])})}
    const d=detail?detail(r):null;liveHover(w,[r[0]+' – '+(Number.isInteger(r[1])?r[1].toFixed(0):r[1].toFixed(1))+unit].concat(d||[]));
    c.appendChild(w)});return c}
const LIVE_BEREICH={entities:'Lebewesen, Items und Fahrzeuge: KI, Bewegung, Kollisionen',chunks:'Laden, Speichern und Generieren von Chunks',redstone:'Redstone-Schaltungen und Block-Updates',hopper:'Trichter, die Items bewegen',tile:'Block-Entities (Truhen, Ofen, Spawner ...)',ticks:'Block-Ticks (Pflanzen, Fluessigkeiten, Feuer)',world:'Welt-Tick: Wetter, Zeit, Block-Ticks',network:'Netzwerk: Pakete an Spieler senden und empfangen',players:'Spieler: Bewegung, Chunk-Senden, Inventare',plugins:'Code von Plugins (Events, Tasks, Befehle)',scheduler:'Geplante Plugin-Aufgaben (Scheduler)',commands:'Befehle',gc:'Speicher-Aufraeumen der JVM'};
function liveLast(st){
  const L=st.last||{};const card=$('lv-lastc');
  if(!L.aktiv&&!L.ergebnis){card.style.display='none';return}card.style.display='block';
  const e=L.ergebnis;let s=L.phase||'';if(L.naechste){const r=Math.max(0,Math.round(L.naechste-st.jetzt));s='Nächste Messung in '+r+' s'}
  if(e&&e.quelle==='plugin')s+=(s?' · ':'')+'Live vom Plugin, Stand '+e.zeit+' (letzte Messung ca. 10 s, Server-Auslastung '+(e.auslastung!=null?e.auslastung.toFixed(0)+' %':'–')+')';
  else if(e)s+=(s?' · ':'')+'Stand '+e.zeit+' (Durchschnitt über '+e.fenster+' Minuten, Server-Auslastung '+(e.auslastung!=null?e.auslastung.toFixed(0)+' %':'–')+')';
  if(L.hinweis)s+=(s?' · ':'')+L.hinweis;$('lv-lstat').textContent=s;
  const box=$('lv-last');box.innerHTML='';if(!e){box.appendChild(el('div','meta','Hole die ersten Daten …'));return}
  const g=el('div');g.style.cssText='display:flex;gap:22px;flex-wrap:wrap';
  const am=e.auslastung||0,gesamt=p=>am?['≈ '+(p*am/100).toFixed(1)+' % der gesamten Tick-Zeit (aktive Zeit '+am.toFixed(0)+' %)']:[];
  const ein=e.einstiege||{};
  const eRows=(pl)=>{const o=[];Object.keys(ein).forEach(k=>ein[k].forEach(x=>{if(k==='Einstieg'){if(x[1]===pl)o.push([x[2],x[0],'Aufruf'])}else if(k===pl)o.push([x[2],x[0],x[1]])}));return o.sort((a,b)=>b[1]-a[1])};
  g.appendChild(liveBars('Wofür geht die Zeit drauf (Bereiche, % der aktiven Zeit)',e.bereiche||[],' %',35,r=>{const k=Object.keys(LIVE_BEREICH).find(x=>r[0].toLowerCase().includes(x));return gesamt(r[1]).concat(k?['Was das ist: '+LIVE_BEREICH[k]]:[])}));
  g.appendChild(liveBars('Plugins / Mods (% der aktiven Zeit)',e.plugins||[],' %',15,r=>{const x=eRows(r[0]);return gesamt(r[1]).concat(x.length?['Wo die Zeit verbraucht wird:'].concat(x.slice(0,5).map(y=>'• '+y[0]+(y[2]?' ['+y[2]+']':'')+': '+(+y[1]).toFixed(1)+' %')):['Keine Einzelheiten (Plugin ruft keine eigenen Methoden direkt auf oder zu kurz gemessen)'])}));
  g.appendChild(liveBars('Heißeste Methoden (Eigenzeit)',(e.methoden||[]).map(m=>[m[0].replace(/^net\.minecraft\./,'').replace(/^(?:[a-z0-9_]+\.){2,}/,''),m[1],m[0]]),' %',8,r=>['Vollständiger Name: '+r[2]].concat(gesamt(r[1]),['Eigenzeit = Zeit in dieser Methode selbst, ohne Unteraufrufe'])));
  box.appendChild(g);
  const rows=[];Object.keys(ein).forEach(k=>ein[k].forEach(x=>rows.push(k==='Einstieg'?[x[1]+': '+x[2],x[0]]:[k+': '+x[2]+' ['+x[1]+']',x[0]])));
  rows.sort((a,b)=>b[1]-a[1]);if(rows.length){const g2=el('div');g2.style.marginTop='10px';g2.appendChild(liveBars('Plugin-Einstiegspunkte (Events, Befehle, Tasks – inkl. Unteraufrufe)',rows.slice(0,10),' %',8,r=>[r[0]].concat(gesamt(r[1]),['Einstiegspunkt = erster Plugin-Aufruf; die Zeit enthält alles, was er aufruft'])));box.appendChild(g2)}
}

function liveAgent(st){
  const a=st.agent||{};const card=$('lv-agentc');if(!a.vorhanden){card.style.display='none';return}card.style.display='block';
  const tag=$('lv-agtag');tag.className='tag'+(a.aktiv?' ok':'');tag.textContent=a.aktiv?'liefert Live-Daten'+(a.version?' · v'+a.version:''):'nicht gefunden';
  const vg=$('lv-agver');if(vg){vg.innerHTML='';if(a.aktiv){const v=a.vergleich||{};let t,c='tag';
    if(v.stand==='neu'){t='Neuere Plugin-Version verfügbar: v'+v.neueste+' (installiert: v'+(a.version||'?')+')';c='tag warn'}
    else if(v.stand==='aktuell'){t='Plugin ist auf dem neuesten Stand (v'+(a.version||'?')+')';c='tag ok'}
    else t=a.pruefung?'Plugin-Version konnte nicht mit GitHub verglichen werden':'Prüfe die neueste Plugin-Version auf GitHub …';
    const x=el('span',c,t);vg.appendChild(x);
    if(v.stand==='neu'){const b=el('button','b sm cp','Download-Link kopieren');b.style.marginLeft='10px';b.onclick=()=>{copyText(v.url||a.url);toast('Link kopiert')};vg.appendChild(b);
      const h=el('div','meta','So aktualisierst du: im Crafty-Panel Server → Dateien → Ordner plugins → die alte SparkAuslesenAgent-…jar ersetzen (hochladen), danach den Server neu starten.');h.style.marginTop='6px';vg.appendChild(h)}}}
  const box=$('lv-ag');box.innerHTML='';
  if(!a.aktiv){$('lv-agsub').textContent='Optional: ein kleines, rein passives Plugin liefert genauere Live-Daten (Last pro Plugin sekundengenau, Tick-Verteilung, Welten, Entity-Hotspots) – ohne Chat-Meldungen. Ohne Plugin nutzt die App Spark.'+(a.hinweis?' · '+a.hinweis:'');
    const d=el('div','fix');['1. SparkAuslesenAgent-<Version>.jar unter „Assets“ des neuesten Release herunterladen (Link kopieren).','2. Im Crafty-Panel: Server → Dateien → Ordner plugins → Hochladen.','3. Server neu starten – nach etwa einer Minute erscheinen hier die Daten.'].forEach(x=>{const r=el('div',null,x);r.style.margin='4px 0';d.appendChild(r)});
    const b=el('button','b sm cp','Release-Seite kopieren');b.onclick=()=>{copyText(a.url);toast('Link kopiert')};d.appendChild(b);box.appendChild(d);return}
  $('lv-agsub').textContent='Das Plugin schreibt nur eine Datei (live.json); die App liest sie über Crafty. Es hat keine Befehle und schreibt nichts in den Chat.';
  const h=a.hotspots;const w=a.welten||[];
  if(a.selbst&&a.selbst[0]){const s=a.selbst[0];const t=el('div','meta','Eigener Aufwand des Plugins: Messung '+(+s.messen_ms).toFixed(1)+' ms alle 10 s auf dem Haupt-Thread (max '+(+s.messen_ms_max).toFixed(1)+' ms), Stichprobe hält ihn ca. '+Math.round(a.selbst[1]||0)+' µs auf.');t.style.marginBottom='8px';box.appendChild(t)}
  if(w.length){const t=el('div','meta',w.map(x=>x.name+': '+x.chunks+' Chunks, '+x.entities+' Entities, '+x.tiles+' Tile-Entities, '+x.spieler+' Spieler').join(' · '));t.style.marginBottom='8px';box.appendChild(t)}
  const sl=a.spieler_liste||[];
  if(sl.length){const hoch=sl.filter(x=>x.p>=200),mitte=sl.filter(x=>x.p>=100&&x.p<200);
    const pc=el('div');pc.style.cssText='margin:0 0 12px';const hd=el('div',null,'');hd.style.cssText='font-size:13px;font-weight:700;margin-bottom:4px';
    hd.textContent='Spieler und Ping ('+sl.length+' online'+(hoch.length?' · '+hoch.length+' über 200 ms':'')+(mitte.length?' · '+mitte.length+' zwischen 100 und 200 ms':'')+')';pc.appendChild(hd);
    const rowsP=sl.map(x=>[x.n,x.p,x.w]);const mxp=Math.max(...rowsP.map(r=>r[1]),100);
    const grid=el('div');grid.style.cssText='display:flex;flex-wrap:wrap;gap:6px';
    rowsP.forEach(r=>{const c=el('div');c.style.cssText='padding:3px 9px;border-radius:99px;font-size:12px;border:1px solid '+(r[1]>=200?'var(--bad,#e5484d)':r[1]>=100?'var(--warn)':'var(--line)')+';background:'+(r[1]>=200?'rgba(229,72,77,.15)':r[1]>=100?'rgba(255,176,32,.12)':'transparent');c.textContent=r[0]+' · '+r[1]+' ms';
      liveHover(c,[r[0]+' – Ping '+r[1]+' ms','Welt: '+r[2],r[1]>=200?'Hoher Ping: meist die Verbindung des Spielers (WLAN, weite Entfernung, Download im Hintergrund), nur bei schlechten TPS der Server.':r[1]>=100?'Mittlerer Ping: spielbar, aber spürbar.':'Guter Ping.']);grid.appendChild(c)});
    pc.appendChild(grid);if(hoch.length>=1){const n=el('div','meta',(a.tps_ok===false?'':'Läuft der Server normal (TPS ≥ 19), liegt hoher Ping fast immer an der Verbindung der Spieler und nicht am Server.'));n.style.marginTop='6px';pc.appendChild(n)}
    box.appendChild(pc)}
  const ls=a.langsam&&a.langsam.liste||[];
  if(a.langsam){const lc=el('div');lc.style.cssText='margin:0 0 12px';const hd=el('div',null,'Langsamste Ticks (ab '+a.langsam.schwelle+' ms, insgesamt '+a.langsam.gesamt+' seit Serverstart)');hd.style.cssText='font-size:13px;font-weight:700;margin-bottom:4px';lc.appendChild(hd);
    if(!ls.length)lc.appendChild(el('div','meta','Noch kein Tick über '+a.langsam.schwelle+' ms – sehr gut.'));
    else{const rows=ls.slice().reverse().slice(0,8).map(z=>{const pl=Object.entries(z.pl||{});const w=new Date(z.t).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'});return [w+' – '+(pl.length?pl.map(x=>x[0]).slice(0,2).join(', '):'keine Zuordnung'),z.ms,z]});
      lc.appendChild(liveBars('',rows,' ms',200,r=>{const z=r[2],l=['Dauer: '+Math.round(z.ms)+' ms (normal: höchstens 50 ms)'];const pl=Object.entries(z.pl||{});
        if(pl.length){l.push('Plugins in diesem Tick:');pl.forEach(x=>l.push('• '+x[0]+': '+x[1].toFixed(0)+' % der aktiven Zeit'))}else l.push('Kein Plugin zugeordnet – eher Server-Eigenes, Speicher-Aufräumen (GC) oder Warten auf die Festplatte.');
        if(z.ein)l.push('Einstieg: '+z.ein);if(z.hot)l.push('Heißeste Methode: '+z.hot);l.push('Stichproben: '+z.aktiv+' aktive von '+z.n+(z.n<6?' (wenige – Zuordnung ungenau)':''));return l}));}
    box.appendChild(lc)}
  if(h){const g=el('div');g.style.cssText='display:flex;gap:22px;flex-wrap:wrap';
    const td=h.typen_detail||{},cd=h.chunks_detail||{},ges=Object.values(h.typen||{}).reduce((a,b)=>a+b,0);
    const lastT=(a.last&&a.last.typen)||{},lastB=(a.last&&a.last.bereiche)||{},hatLast=!!(a.last&&a.last.n>0);
    const lastTxt=t=>lastT[t]!=null?' · '+(+lastT[t]).toFixed(1)+' % Last':'';
    g.appendChild(liveBars('Entities nach Typ (Anzahl · gemessene Last)',Object.entries(h.typen||{}).map(([k,v])=>[deName(k)+lastTxt(k),v,k]),'',16,r=>{const d=td[r[2]]||{},o=['Englisch/intern: '+r[2]];
      o.push((ges?(100*r[1]/ges).toFixed(0)+' % aller geladenen Entities (Top-10: '+ges+')':''));
      if(!hatLast)o.push('Last: Plugin aktualisieren, dann wird gemessen, wie viel Server-Zeit dieser Typ braucht');
      else if(lastT[r[2]]!=null)o.push('Gemessene Last: '+(+lastT[r[2]]).toFixed(1)+' % der Server-Zeit (letzte ca. 60 s; 100 % = Tick-Budget voll ausgelastet)');
      else o.push('Last: in den letzten 60 s kein messbarer Anteil (unter der Messgrenze)');
      if(d.arten&&Object.keys(d.arten).length)o.push('Welche Items liegen herum:'),o.push(...liveKV(d.arten,'',true));
      if(d.orte&&Object.keys(d.orte).length){o.push('Wo (Block-Koordinaten):');Object.entries(d.orte).forEach(([k,v])=>o.push('\u2022 '+ortPos(k,h.chunks_pos||{}).text+': '+Math.round(v)))}
      if(!d.orte)o.push('Details kommen mit dem nächsten Scan (Plugin aktualisieren für Orte/Items)');return o}));
    const cp=h.chunks_pos||{};
    const chunkLast=key=>{let t=0;Object.entries(cd[key]||{}).forEach(([ty,n])=>{const tot=(h.typen||{})[ty];if(lastT[ty]&&tot)t+=lastT[ty]*n/tot});return t};
    const ck=Object.entries(h.chunks||{}),lf=x=>x>=0.05?'≈ '+x.toFixed(1)+' %':'< 0,1 %';
    const cLast=ck.map(([k])=>chunkLast(k)),cSum=cLast.reduce((x,y)=>x+y,0);
    const det=document.createElement('details');det.className='chunklist';det.style.cssText='flex:1;min-width:300px;border:1px solid var(--line);border-radius:8px;padding:6px 10px';det.open=!!window._chunkOpen;
    det.addEventListener('toggle',()=>{window._chunkOpen=det.open});
    const sm=document.createElement('summary');sm.style.cssText='cursor:pointer;font-weight:700;font-size:13px';
    sm.textContent='Chunks mit den meisten Entities – Top '+ck.length+' (Block-Koordinaten)'+(hatLast&&ck.length?' · zusammen '+lf(cSum)+' Last (geschätzt)':'');det.appendChild(sm);
    if(!ck.length)det.appendChild(el('div','meta','–'));
    else{
      const cb=el('button','b sm cp','Alle '+ck.length+' kopieren');cb.style.margin='8px 0 4px';
      const zeilen=ck.map(([k,v],i)=>{const o=ortPos(k,cp),d=cd[k]||{};return (i+1)+'. '+o.text+' · '+v+' Entities'+(hatLast?' · Last '+lf(cLast[i])+' (geschätzt)':'')+(Object.keys(d).length?' · '+Object.entries(d).map(([t,n])=>deName(t)+' '+Math.round(n)).join(', '):'')+' · '+o.cmd});
      cb.onclick=()=>{copyText(zeilen.join('\n'));toast(ck.length+' Chunks kopiert')};det.appendChild(cb);
      const rowsC=ck.map(([k,v],i)=>{const o=ortPos(k,cp);return[o.text+(hatLast?' · '+lf(cLast[i])+' Last':''),v,k,o.cmd,cLast[i]]});
      const bars=liveBars('',rowsC,'',22,r=>{const o=ortPos(r[2],cp),d=cd[r[2]];
        const l=hatLast?['Geschätzte Last: '+lf(r[4])+' der Server-Zeit','So gerechnet: gemessene Last je Entity-Typ, verteilt nach Anzahl in diesem Chunk (Schätzung, nicht direkt gemessen)']:['Last: Plugin aktualisieren für die Lastanzeige'];
        return l.concat(o.lines,d?['Was dort ist:'].concat(liveKV(d,'',true)):['Details kommen mit dem nächsten Scan'],['Ingame hinteleportieren (Klick kopiert den Befehl):',o.cmd])});
      bars.style.minWidth='0';det.appendChild(bars)}
    g.appendChild(det);box.appendChild(g)}
  const slst=a.spieler_last;
  if(slst&&(slst.liste||[]).length){const pc=el('div');pc.style.cssText='margin:14px 0 0';
    const hatL=!!(a.last&&a.last.n>0),lf=x=>x>=0.05?'≈ '+(+x).toFixed(1)+' %':'< 0,1 %',MS=x=>x*0.5,mf=x=>MS(x)>=0.05?'≈ '+MS(x).toFixed(1)+' ms':'< 0,1 ms';
    const hd=el('div',null,'Spieler online und ihre geschätzte Last (ms pro Tick; Entities, Trichter und Block-Entities im Umkreis von '+slst.sim+' Chunks + Enderperlen-Chunk-Loader)');hd.style.cssText='font-size:13px;font-weight:700;margin-bottom:4px';pc.appendChild(hd);
    const L=slst.liste.slice().sort((x,y)=>(y.on?1:0)-(x.on?1:0)||y.l-x.l).slice(0,20),pingv={};(a.spieler_liste||[]).forEach(x=>pingv[x.n]=x);
    const onl=L.filter(e=>e.on),ssum=onl.reduce((q,e)=>q+MS(e.l),0),mm=st.letzte&&st.letzte.mspt_med;
    const sumz=el('div','meta',onl.length+' Spieler online · zusammen '+(ssum>=0.05?'≈ '+ssum.toFixed(1)+' ms':'< 0,1 ms')+' pro Tick'+(slst.ohne&&slst.ohne.l>0?' · ohne Spielerbezug '+mf(slst.ohne.l):'')+(mm!=null?' · Server insgesamt im Mittel '+(+mm).toFixed(1)+' ms pro Tick (50 ms sind das Maximum für 20 TPS)':''));sumz.style.marginBottom='6px';pc.appendChild(sumz);
    const cmd=(w,x,y,z)=>{const dim=/_nether$/.test(w)?'minecraft:the_nether':/_the_end$/.test(w)?'minecraft:the_end':w==='world'?'minecraft:overworld':'';return (dim?'/execute in '+dim+' run ':'/')+'tp @s '+x+' '+y+' '+z};
    const txt=e=>e.n+(e.on?'':' (offline)')+' · '+mf(e.l)+' pro Tick ('+lf(e.l)+' der Server-Zeit, geschätzt) · '+Math.round(e.e)+' Entities'+(Object.keys(e.tp||{}).length?' · '+Object.entries(e.tp).map(([t,n])=>deName(t)+' '+Math.round(n)).join(', '):'')+(e.perlen&&e.perlen.length?' · Chunk-Loader: '+e.perlen.map(p=>cmd(p.w,p.x,p.y,p.z)).join(' ; '):'');
    const cb=el('button','b sm cp','Alle kopieren');cb.style.margin='2px 0 6px';
    const alle=L.map((e,i)=>(i+1)+'. '+txt(e)).concat(slst.ohne&&slst.ohne.e>0?['Keinem Spieler zuordenbar: '+mf(slst.ohne.l)+' pro Tick · '+Math.round(slst.ohne.e)+' Entities']:[]);
    cb.onclick=()=>{copyText(alle.join('\n'));toast('Spielerliste kopiert')};pc.appendChild(cb);
    const rows=L.map(e=>[e.n+(e.on?'':' (offline)')+(e.perlen&&e.perlen.length?' · '+e.perlen.length+' Enderperle'+(e.perlen.length>1?'n':''):'')+(hatL?' · '+mf(e.l)+' pro Tick':''),MS(e.l),e]);
    if(slst.ohne&&slst.ohne.e>0)rows.push(['Keinem Spieler zuordenbar'+(hatL?' · '+mf(slst.ohne.l)+' pro Tick':''),MS(slst.ohne.l),{ohne:1,e:slst.ohne.e}]);
    const bars=liveBars('',rows,' ms',8,r=>{const e=r[2];if(e.ohne)return[Math.round(e.e)+' Entities/Trichter/Block-Entities weiter als '+slst.sim+' Chunks von jedem Spieler und nicht von einer Enderperle gehalten (Spawn-Chunks, Portale, Farmen ohne Spieler …)'];
      const pg_=pingv[e.n],o=[hatL?'Geschätzte Last: '+mf(e.l)+' pro Tick = '+lf(e.l)+' der Server-Zeit (ein Tick darf höchstens 50 ms dauern)':'Last: Plugin aktualisieren'].concat(pg_?['Online · Welt '+pg_.w+' · Ping '+pg_.p+' ms']:[]).concat([Math.round(e.e)+' Entities in seiner Umgebung'+(e.on?'':' (nur seine Enderperlen, Spieler ist offline)')]);
      if(Object.keys(e.tp||{}).length){o.push('Hauptverursacher:');Object.entries(e.tp).forEach(([t,n])=>o.push('• '+deName(t)+': '+Math.round(n)))}
      if(e.perlen&&e.perlen.length){o.push('Chunk-Loader (Enderperle) – Klick auf den Spieler kopiert alles:');e.perlen.forEach(p=>o.push('• '+p.w+' · X '+p.x+' · Y '+p.y+' · Z '+p.z+' · '+lf(p.l)+' · '+Math.round(p.e)+' Entities → '+cmd(p.w,p.x,p.y,p.z)))}
      o.push('Das ist eine Schätzung, keine exakte Messung pro Spieler: gemessene Last je Entity-Typ, verteilt auf die Chunks in seiner Nähe. Gemeinsame Chunks mehrerer Spieler werden geteilt. Trichter und Block-Entities sind anteilig nach Anzahl eingerechnet (gemessene Bereichs-Last).');return o});
    bars.querySelectorAll('div[style*="grid"]').forEach((w,i)=>{const e=rows[i][2];w.addEventListener('click',()=>{copyText(e.ohne?alle[alle.length-1]:txt(e));toast('Kopiert')})});
    pc.appendChild(bars);box.appendChild(pc)}
}
let ckSp=[],ckG=null,ckN=0,ckSort=false,ckBusy=false,ckStop=false,ckSt='';
async function chunksInit(){if(!ckSp.length)await ckLaden()}
async function ckLaden(){
  const li=$('ck-liste');li.innerHTML='';$('ck-info').textContent='Lade Claims über Crafty …';
  let r;try{r=await pywebview.api.chunks_spieler()}catch(e){r={fehler:String(e)}}
  if(r.fehler){$('ck-info').textContent='';const f=el('div','fix',r.fehler);li.appendChild(f);ckSp=[];return}
  ckSp=r.spieler||[];$('ck-info').textContent=ckSp.length+' Spieler mit Claims';ckFilter()}
function ckFilter(){
  const q=($('ck-q').value||'').trim().toLowerCase(),li=$('ck-liste');li.innerHTML='';
  const t=ckSp.filter(s=>!q||s.name.toLowerCase().includes(q));
  if(!t.length){li.appendChild(el('div','meta',ckSp.length?'Kein Spieler mit diesem Namen hat Chunks geclaimt.':'Keine Claims gefunden.'));return}
  t.forEach(s=>{const b=el('button','b sm',s.name+' · '+s.chunks+' Chunk'+(s.chunks===1?'':'s'));b.title=s.zonen.map(z=>z[0]+': '+z[1]).join('\n');b.onclick=()=>ckWaehlen(s.uuid);
    if(ckG&&ckG.uuid===s.uuid)b.classList.add('p');li.appendChild(b)})}
async function ckWaehlen(uuid){
  const box=$('ck-gebiet');box.style.display='block';box.innerHTML='';box.appendChild(el('div','meta','Lade Chunk-Last …'));
  let g;try{g=await pywebview.api.chunks_gebiet(uuid)}catch(e){g={fehler:String(e)}}
  if(g.fehler){box.innerHTML='';box.appendChild(el('div','fix',g.fehler));return}
  const neu=!ckG||ckG.uuid!==uuid;ckG=g;if(neu)ckN=0;else ckN=Math.min(ckN,g.chunks.length);
  ckFilter();ckDraw()}
async function ckStart(){
  if(ckBusy||!ckG)return;ckBusy=true;ckStop=false;ckN=0;const uuid=ckG.uuid,ziel=ckG.chunks.length;let neuGem=0,versucht=0;
  while(ckN<ziel&&!ckStop&&ckG&&ckG.uuid===uuid){
    const von=ckN,bis=Math.min(ziel,ckN+5),liste=ckG.chunks.slice(von,bis).map(c=>[c.welt,c.x,c.z]);
    ckSt='Lade Chunks '+(von+1)+'–'+bis+' von '+ziel+' (in kleinen Schüben, damit der Server nicht laggt) …';ckDraw();
    versucht+=liste.length;try{const g=await pywebview.api.chunks_laden_schub(uuid,liste);if(g&&!g.fehler&&g.uuid===uuid){ckG=g;for(let i=von;i<bis;i++)if(g.chunks[i]&&g.chunks[i].gemessen)neuGem++}}catch(e){}
    ckN=bis}
  ckBusy=false;ckSt=ckStop?'Angehalten bei '+ckN+' von '+ziel+' Chunks.':(versucht&&!neuGem?'Hinweis: Es kam keine Messung zurück – Plugin SparkAuslesenAgent ab Version 1.0.103 nötig (Chunks gezielt laden), oder die Chunks sind noch nicht erzeugt.':'Fertig: alle '+ziel+' Chunks ausgewertet.');ckDraw()}
function ckDraw(){
  const g=ckG,box=$('ck-gebiet');if(!g)return;box.innerHTML='';
  const lf=x=>x>=0.005?'≈ '+(+x).toFixed(2)+' %':'< 0,01 %';
  const gel=g.chunks.slice(0,ckN),summe=gel.reduce((a,c)=>a+c.l,0),ents=gel.reduce((a,c)=>a+c.e,0),tiles=gel.reduce((a,c)=>a+c.t,0),hop=gel.reduce((a,c)=>a+c.h,0);
  const h=el('h2',null,g.name+' – '+g.chunks.length+' geclaimte Chunks');box.appendChild(h);
  if(!g.plugin)box.appendChild(Object.assign(el('div','fix','Keine Chunk-Last gefunden: das Plugin SparkAuslesenAgent (Version ab 1.0.100) liefert die Datei chunks.json – bitte aktualisieren und den Server neu starten. Die Chunks werden trotzdem aufgelistet.'),{}));
  else if(g.alter_s!=null)box.appendChild(el('div','meta','Letzte Messung vor '+(g.alter_s<120?g.alter_s+' s':Math.round(g.alter_s/60)+' min')+' (das Plugin misst etwa jede Minute neu). Nur geladene Chunks werden gemessen: leere oder nicht geladene zeigen 0.'));
  const bar=el('div','row');bar.style.margin='10px 0';
  const b1=el('button','b p','Start');b1.disabled=ckBusy;b1.onclick=ckStart;
  const bs=el('button','b','Stopp');bs.disabled=!ckBusy;bs.onclick=()=>{ckStop=true};
  const lb=el('label');lb.style.cssText='font-size:12.5px;display:flex;gap:6px;align-items:center';const cbx=el('input');cbx.type='checkbox';cbx.checked=ckSort;cbx.onchange=()=>{ckSort=cbx.checked;ckDraw()};lb.appendChild(cbx);lb.appendChild(document.createTextNode('nach Last sortieren'));
  const b4=el('button','b sm cp','Geladene kopieren');
  bar.appendChild(b1);bar.appendChild(bs);bar.appendChild(lb);bar.appendChild(b4);bar.appendChild(el('span','meta',ckN+' von '+g.chunks.length+' geladen'+(ckN===0&&!ckBusy?' – mit „Start“ werden alle Chunks nacheinander geladen, ausgewertet und wieder entladen':'')));box.appendChild(bar);
  if(ckSt){const st=el('div','meta',ckSt);st.style.margin='0 0 6px';box.appendChild(st)}
  const ty={};gel.forEach(c=>{if(c.typen)c.typen.split(', ').forEach(x=>{const m=x.match(/^(.*) (\d+)$/);if(m)ty[m[1]]=(ty[m[1]]||0)+ +m[2]})});
  const tyL=Object.entries(ty).sort((x,y)=>y[1]-x[1]).slice(0,8),tyS=tyL.reduce((q,x)=>q+x[1],0);
  const gemN=gel.filter(c=>c.gemessen).length;
  const struktur=[
    {k:'Auslastung des Gebiets',v:lf(summe)+' der Server-Zeit',d:'Geschätzte Last aller bisher geladenen Chunks zusammen (100 % = ein Tick ist komplett ausgelastet).'},
    {k:'Entities',v:String(ents),d:'Lebewesen und Objekte, die sich bewegen: Mobs, Tiere, Dorfbewohner, herumliegende Items, Rüstungsständer, Loren …',sub:tyL.map(x=>[deName(x[0]),String(x[1])]),subNote:ents>tyS&&tyL.length?'(je Chunk sind nur die 3 häufigsten Typen bekannt; weitere: '+(ents-tyS)+')':''},
    {k:'Trichter',v:String(hop),d:'Trichter: bewegen und prüfen laufend Items und sind deshalb besonders teuer.'},
    {k:'Block-Entities',v:String(tiles),d:'Blöcke mit eigenen Daten: Truhen, Öfen, Spawner, Schilder, Fässer … (ohne Trichter).'}];
  const md='## Auswertung '+g.name+' ('+ckN+' von '+g.chunks.length+' Chunks, davon '+gemN+' mit Messung)\n'+struktur.map(e=>'- **'+e.k+':** '+e.v+(e.sub&&e.sub.length?'\n'+e.sub.map(x=>'  - '+x[0]+': '+x[1]).join('\n'):'')).join('\n');
  const det0=document.createElement('details');det0.open=true;det0.style.cssText='margin:8px 0 12px;border:1px solid var(--line);border-radius:8px;padding:8px 12px';
  const sm0=document.createElement('summary');sm0.textContent='Aufschlüsselung: was ist wie viel? (geladene Chunks)';sm0.style.cssText='cursor:pointer;font-weight:700;font-size:13px';det0.appendChild(sm0);
  const ul=el('ul');ul.style.cssText='margin:8px 0 4px;padding-left:20px;line-height:1.6;font-size:13px';
  struktur.forEach(e=>{const li=el('li');const b=el('b',null,e.k+': ');li.appendChild(b);li.appendChild(document.createTextNode(e.v));const d=el('div','meta',e.d);d.style.margin='0 0 2px';li.appendChild(d);
    if(e.sub&&e.sub.length){const u2=el('ul');u2.style.cssText='margin:2px 0 4px;padding-left:18px';e.sub.forEach(x=>{const l2=el('li',null,x[0]+': '+x[1]);u2.appendChild(l2)});if(e.subNote)u2.appendChild(el('li','meta',e.subNote));li.appendChild(u2)}
    ul.appendChild(li)});det0.appendChild(ul);
  const mb=el('button','b sm cp','Als Markdown kopieren');mb.onclick=()=>{copyText(md);toast('Aufschlüsselung kopiert')};det0.appendChild(mb);box.appendChild(det0);
  const zs={};gel.forEach(c=>{zs[c.zone]=zs[c.zone]||{n:0,l:0};zs[c.zone].n++;zs[c.zone].l+=c.l});
  if(Object.keys(zs).length>1){const zl=el('div','meta','Nach Zone: '+Object.entries(zs).map(([k,v])=>k+' ('+v.n+' Chunks, '+lf(v.l)+')').join(' · '));zl.style.marginBottom='8px';box.appendChild(zl)}
  const sorted=gel.slice();if(ckSort)sorted.sort((a,c)=>c.l-a.l);
  const info=c=>{const o=ortPos(c.welt+' '+c.x*16+' '+c.z*16,{});return{o,text:c.zone+' – '+o.text+' · Chunk '+c.x+'/'+c.z+(c.gemessen?' · '+c.e+' Entities, '+c.h+' Trichter, '+c.t+' Block-Entities · '+lf(c.l)+' Last (geschätzt)':' · keine Last gemessen')+' · '+o.cmd}};
  b4.onclick=()=>{copyText(sorted.map(c=>info(c).text).join('\n'));toast(sorted.length+' Chunks kopiert')};
  const rows=sorted.map(c=>{const o=info(c).o;return[c.zone+' · '+o.text.replace(' (Chunk-Mitte)',''),c.l,c,o.cmd]});
  const bars=liveBars('',rows,' %',2,r=>{const c=r[2],o=info(c).o;const l=[c.gemessen?'Geschätzte Last: '+lf(c.l)+' der Server-Zeit':'Keine Entities oder Block-Entities gemessen (leer oder gerade nicht geladen)','Zone: '+c.zone+' · Chunk '+c.x+' / '+c.z+' · Welt '+c.welt];
    if(c.gemessen){l.push(c.e+' Entities · '+c.h+' Trichter · '+c.t+' Block-Entities');if(c.typen)l.push('Meiste Entities: '+c.typen.split(', ').map(x=>{const m=x.match(/^(.*) (\d+)$/);return m?deName(m[1])+' '+m[2]:x}).join(', '))}
    return l.concat(o.lines,['Ingame hinteleportieren (Klick kopiert den Befehl):',o.cmd])});
  bars.style.minWidth='0';box.appendChild(bars)}
let dauerV=-1,dauerRows=[];
async function liveBc(){
  try{const b=await pywebview.api.live_broadcast();const c=$('lv-bc');c.style.display='block';c.innerHTML='';
    const h=el('h2',null,'Chat-Meldungen von Spark ');h.appendChild(el('span','tag'+(b.status==='aus'?' ok':''),b.status==='aus'?'abgeschaltet':b.status==='an'?'aktiv – Admins sehen sie':'unbekannt'));c.appendChild(h);
    c.appendChild(el('div','sub',b.text));
    if(b.status!=='aus'){const d=el('div','fix');d.appendChild(el('b',null,'So schaltest du sie ab (einmalig, danach Server neu starten)'));
      b.schritte.forEach((x,i)=>{const r=el('div',null,(i+1)+'. '+x);r.style.margin='4px 0';d.appendChild(r)});
      [['Startparameter kopieren',b.flag],['config.json-Inhalt kopieren',b.config]].forEach(p=>{const bt=el('button','b sm cp',p[0]);bt.onclick=()=>{copyText(p[1]);toast('Kopiert: '+p[1])};d.appendChild(bt)});c.appendChild(d)}
  }catch(e){}}
function dauerCharts(rows){
  const box=$('lv-dcharts');box.innerHTML='';if(rows.length<2){box.appendChild(el('div','meta','Noch zu wenig Daten.'));return}
  const names=(key)=>{const t={};rows.forEach(r=>(r[key]||[]).forEach(x=>t[x[0]]=(t[x[0]]||0)+x[1]));return Object.keys(t).sort((a,b)=>t[b]-t[a]).slice(0,4)};
  const pb=names('bereiche'),pp=names('plugins');
  const pts=rows.map(r=>{const o={t:r.start/1000,auslastung:r.auslastung,mspt_med:r.mspt_med,mspt_max:r.mspt_max,tps:r.tps,spieler:r.spieler};
    pb.forEach((n,i)=>o['b'+i]=((r.bereiche||[]).find(x=>x[0]===n)||[0,0])[1]);pp.forEach((n,i)=>o['p'+i]=((r.plugins||[]).find(x=>x[0]===n)||[0,0])[1]);return o});
  const col=['var(--acc)','var(--warn)','var(--ok)','var(--bad)'];
  [liveChart('Tick-Auslastung des Hauptthreads in % (100 % = keine Reserve)',[{k:'auslastung',c:'var(--acc)',l:'Auslastung'}],{min:0,max:100,ref:70,unit:' %',dec:0},pts),
   liveChart('Tick-Dauer pro Minute in ms (50 ms = Limit)',[{k:'mspt_med',c:'var(--acc)',l:'Median'},{k:'mspt_max',c:'var(--warn)',l:'Maximum'}],{min:0,ref:50},pts),
   liveChart('Wofür geht die Zeit drauf (Bereiche, % der aktiven Zeit)',pb.map((n,i)=>({k:'b'+i,c:col[i],l:n})),{min:0},pts),
   liveChart('Größte Plugins im Verlauf (% der aktiven Zeit)',pp.map((n,i)=>({k:'p'+i,c:col[i],l:n})),{min:0},pts)].forEach(x=>{if(x)box.appendChild(x)})}
async function liveDauer(st){
  const L=st.last||{};const card=$('lv-dauer');
  if(!L.aktiv&&!(L.dauer_v>0)){card.style.display='none';return}card.style.display='block';
  if(L.dauer_v!==dauerV){dauerV=L.dauer_v;try{const d=await pywebview.api.live_dauer();dauerRows=d.fenster||[]}catch(e){}
    const n=dauerRows.length;$('lv-dsub').textContent=n?(st.agent&&st.agent.aktiv?n+' Messpunkte vom Plugin (Abstand ca. 10 s).':n+' Minuten Verlauf von Spark (Hintergrund-Profiler, Schnappschuss alle paar Minuten); das Fenster reicht rückwirkend bis zu einer Stunde.'):'Warte auf die ersten Daten …';
    dauerCharts(dauerRows)}
  const au=$('lv-dauff');au.innerHTML='';const rows=st.auffaellig||[];
  if(rows.length){au.appendChild(el('h3',null,'Auffälligste Minuten und ihre Ursachen'));au.lastChild.style.cssText='margin:12px 0 6px;font-size:13px';
    rows.forEach(r=>{const t=new Date(r.start).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
      const ur=[].concat((r.bereiche||[]).slice(0,2).map(x=>x[0]+' '+x[1]+' %'),(r.plugins||[]).slice(0,2).map(x=>'Plugin '+x[0]+' '+x[1]+' %'));
      const x=el('div','it txt',t+' Uhr – Auslastung '+(r.auslastung!=null?r.auslastung.toFixed(0)+' %':'–')+', Tick-Dauer '+(r.mspt_med!=null?r.mspt_med.toFixed(0):'–')+' ms (max '+(r.mspt_max!=null?r.mspt_max.toFixed(0):'–')+'), '+(r.spieler!=null?r.spieler+' Spieler':'')+(ur.length?' → '+ur.join(', '):''));au.appendChild(x)})}}
async function liveRefresh(){
  try{const st=await pywebview.api.live_status(liveSeit);
    liveOn=st.laeuft;(st.punkte||[]).forEach(p=>{liveData.push(p);liveSeit=Math.max(liveSeit,p.t)});if(liveData.length>720)liveData=liveData.slice(-720);
    $('lv-btn').textContent=liveOn?'Überwachung beenden':'Überwachung starten';$('lv-btn').classList.toggle('p',!liveOn);
    $('lv-tag').textContent=liveOn?'läuft':'aus';$('lv-tag').className='tag'+(liveOn?' ok':'');
    const a=st.alarme||[];liveAlarmText=a.map(x=>x.text).join(' · ');
    const d=$('n-live-dot');d.style.display=liveOn?'inline-block':'none';d.className='dot '+(a.length?'bad':'ok');
    const b=$('alarm');if(liveAlarmText){b.textContent='Live: '+liveAlarmText;b.classList.add('on')}else if(b.dataset.live){b.classList.remove('on')}b.dataset.live=liveAlarmText?'1':'';
    if(view==='live'){liveDraw(st);liveLast(st);liveAgent(st);liveDauer(st)}}catch(e){}
}
async function liveToggle(){
  if(liveOn){await pywebview.api.live_stop();liveOn=false;liveRefresh();return}
  const r=await pywebview.api.live_start({intervall:$('lv_iv').value,spark_alle:$('lv_sp').value,autostart:$('lv_auto').checked,discord:$('lv_dc').checked,tagesbericht:$('lv_tb').checked,tagesbericht_h:$('lv_tbh').value,last:$('lv_last').checked,last_pause:$('lv_lp').value,trotzdem:$('lv_trotz').checked});
  $('lv-msg').textContent=r.msg;if(r.ok){liveData=[];liveSeit=0;liveRefresh()}}
async function liveInit(){
  try{const s=await pywebview.api.settings_get();$('lv_iv').value=String(s.live_intervall||10);$('lv_sp').value=String(s.live_spark_alle||30);$('lv_auto').checked=!!s.live_autostart;$('lv_dc').checked=s.live_discord!==false;$('lv_tb').checked=!!s.live_tagesbericht;$('lv_tbh').value=String(s.live_tagesbericht_h||20);$('lv_last').checked=!!s.live_last;$('lv_lp').value=String(s.live_last_pause||300)}catch(e){}
  liveBc();
  liveRefresh()}
/* ---- Programm-Update */
function upinst(){wrap(pywebview.api.update_install(),'Update')}
async function upload(){try{const u=await pywebview.api.update_status();$('upbar').style.display=u.neu?'flex':'none';$('upban').textContent=u.text;$('s_update').textContent=u.text}catch(e){}}
const esc=x=>String(x==null?'':x).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
async function liveTb(senden){try{const r=await pywebview.api.live_tagesbericht(senden);dlg('<h2>Tagesbericht</h2><div class="step">Aus den Live-Daten der letzten 24 Stunden</div><div style="white-space:pre-wrap;font-size:13px">'+r.map(l=>esc(l[1])).join('\n')+'</div><div class="row"><button class="b p" onclick="dlgClose()">Schließen</button></div>')}catch(e){toast('Bericht fehlgeschlagen')}}
let updAsked=false;
async function updStart(n){
  n=n||0;if(updAsked||n>40)return;
  try{const u=await pywebview.api.update_status();
    if(!u.fertig){setTimeout(()=>updStart(n+1),1500);return}
    if(!u.neu){updAsked=true;return}
    if($('ov').classList.contains('on')){setTimeout(()=>updStart(n+1),4000);return}
    updAsked=true;const note=(u.notes||'').split('\n').map(x=>x.trim()).filter(x=>x&&!/^#/.test(x)).slice(0,6);
    dlg('<h2>Neue Version verfügbar</h2><div class="step">Installiert: '+esc(u.aktuell)+' · Neu: '+esc(u.neueste)+'</div><div>Es gibt eine neuere Version von Spark Auslesen. Das Update wird heruntergeladen und installiert, danach startet das Programm neu.</div>'+(note.length?'<div class="meta" style="margin-top:10px">'+note.map(x=>esc(x)).join('<br>')+'</div>':'')+'<div id="up_res" class="res" style="margin-top:12px"></div><div class="row"><button class="b" onclick="dlgClose()">Später</button><button class="b p" id="up_go" onclick="updGo()">Jetzt aktualisieren</button></div>')
  }catch(e){setTimeout(()=>updStart(n+1),2000)}}
async function updGo(){const b=$('up_go');if(b){b.disabled=true;b.textContent='Lade herunter …'}
  try{const r=await pywebview.api.update_install();$('up_res').innerHTML=r.map(l=>'<div class="'+l[0]+'">'+l[1]+'</div>').join('');if(b&&r.some(l=>l[0]==='KRITISCH')){b.disabled=false;b.textContent='Erneut versuchen'}}catch(e){if(b){b.disabled=false;b.textContent='Erneut versuchen'}}}
async function upcheck(){$('s_update').textContent='Suche …';try{await pywebview.api.update_refresh()}catch(e){}upload()}
function copyText(t){const ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();try{document.execCommand('copy')}catch(e){}ta.remove()}
let toastT=null;function toast(m){const t=$('toast');t.textContent=m;t.classList.add('on');clearTimeout(toastT);toastT=setTimeout(()=>t.classList.remove('on'),3500)}
async function kurz(){const t=await pywebview.api.kurzbericht();if(!t){toast('Erst ein Profil auswerten.');return}copyText(t);toast('Kurzbericht kopiert.')}
async function empf(){const r=await pywebview.api.save_empfehlungen();if(r)toast(r)}
/* ---- Verlauf-Diagramme */
function chart(P,k,label,color,fixedMax,cfgs){
  const W=290,H=120,L=34,R=8,T=8,B=18,n=P.length;const nums=P.map(p=>p[k]).filter(v=>v!=null);if(!nums.length)return null;
  let mn=Math.min(...nums),mx=Math.max(...nums);if(fixedMax!=null)mx=Math.max(mx,fixedMax);if(k==='tps')mn=Math.min(mn,15);else mn=Math.min(mn,0);
  if(mx===mn)mx=mn+1;const X=i=>L+(n>1?i*(W-L-R)/(n-1):0),Y=v=>T+(H-T-B)*(1-(v-mn)/(mx-mn));
  let pts=[];P.forEach((p,i)=>{if(p[k]!=null)pts.push(X(i).toFixed(1)+','+Y(p[k]).toFixed(1))});
  let g='<text x="2" y="'+(T+8)+'" fill="#8b95b8" font-size="10">'+mx.toFixed(k==='mspt'?0:1)+'</text><text x="2" y="'+(H-B)+'" fill="#8b95b8" font-size="10">'+mn.toFixed(k==='mspt'?0:1)+'</text>';
  g+='<line x1="'+L+'" y1="'+(H-B)+'" x2="'+(W-R)+'" y2="'+(H-B)+'" stroke="#2a3558"/>';
  (cfgs||[]).forEach(c=>{const i=P.findIndex(p=>p.zeit>=c.zeit);if(i>0){const x=X(i-0.5);g+='<line x1="'+x+'" y1="'+T+'" x2="'+x+'" y2="'+(H-B)+'" stroke="#a78bfa" stroke-dasharray="3,3"><title>Config geändert '+String(c.zeit).replace(/[<>&"]/g,'')+'</title></line>'}});
  g+='<polyline fill="none" stroke="'+color+'" stroke-width="2" points="'+pts.join(' ')+'"/>';
  P.forEach((p,i)=>{if(p[k]!=null)g+='<circle cx="'+X(i).toFixed(1)+'" cy="'+Y(p[k]).toFixed(1)+'" r="2.6" fill="'+color+'"><title>'+String(p.zeit).replace(/[<>&"]/g,'')+': '+p[k].toFixed(1)+'</title></circle>'});
  g+='<text x="'+L+'" y="'+(H-4)+'" fill="#8b95b8" font-size="10">'+String(P[0].zeit).slice(5,10)+'</text><text x="'+(W-R)+'" y="'+(H-4)+'" text-anchor="end" fill="#8b95b8" font-size="10">'+String(P[n-1].zeit).slice(5,10)+'</text>';
  const d=el('div','chart');d.appendChild(el('h4',null,label));const wrap_=document.createElement('div');wrap_.innerHTML='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">'+g+'</svg>';d.appendChild(wrap_);return d}
async function drawCharts(){
  const box=$('charts');if(!box)return;let d;try{d=await pywebview.api.history_data()}catch(e){return}
  const P=d.punkte||[];box.innerHTML='';if(P.length<2){box.style.display='none';return}
  box.style.display='flex';
  [['tps','TPS (Ziel 20)','#4ade80',20],['mspt','MSPT in ms (Limit 50)','#fbbf24',null],['heap','Heap in %','#60a5fa',null]].forEach(c=>{const x=chart(P,c[0],c[1],c[2],c[3],d.configs);if(x)box.appendChild(x)});
  box.appendChild(el('div','sub','Gestrichelte violette Linien = Server-Config wurde geändert (Details unter „Server-Configs“).'))}
/* ---- Assistenten */
function dlg(html){$('dlg').innerHTML=html;$('ov').classList.add('on')}
function dlgClose(){clearInterval(lagT);$('ov').classList.remove('on')}
let lagT=null;
async function lagWizard(){
  const s=await pywebview.api.settings_get();
  if(!s.server_ok){dlg('<h2>Mein Server lagt</h2><div class="step">Dafür brauche ich einen Server-Zugang (Crafty oder RCON).</div><div class="row"><button class="b" onclick="dlgClose()">Abbrechen</button><button class="b p" onclick="dlgClose();nav(\'einstellungen\')">Zugang einrichten</button></div>');return}
  dlg('<h2>Mein Server lagt</h2><div class="step">Schritt 1 von 3 · Aufnahme starten</div><div>Ich starte den Profiler auf dem Server. Danach lässt du den Lag auftreten oder wartest, bis er wieder kommt.</div><label>Wie lange aufnehmen?</label><select id="lagmin"><option value="2">2 Minuten</option><option value="3" selected>3 Minuten</option><option value="5">5 Minuten</option><option value="10">10 Minuten</option></select><div class="row"><button class="b" onclick="dlgClose()">Abbrechen</button><button class="b p" onclick="lagStart()">Aufnahme starten</button></div>')}
let serieT=null;
async function serieDlg(){
  const s=await pywebview.api.settings_get();
  if(!s.server_ok){dlg('<h2>Messreihe</h2><div class="step">Dafür brauche ich einen Server-Zugang (Crafty oder RCON).</div><div class="row"><button class="b" onclick="dlgClose()">Abbrechen</button><button class="b p" onclick="dlgClose();nav(\'einstellungen\')">Zugang einrichten</button></div>');return}
  dlg('<h2>Messreihe</h2><div class="step">Durchschnitt aus mehreren Profilen</div><div>Ich nehme mehrere kurze Profile nacheinander auf und werte den Durchschnitt aus – zuverlässiger als eine Einzelmessung. Der Server sollte dabei normal genutzt werden.</div><label>Anzahl Profile</label><input type="number" id="sn" min="2" max="10" value="5"><label>Minuten je Profil</label><input type="number" id="sm" min="1" max="30" value="3"><div class="row"><button class="b" onclick="dlgClose()">Abbrechen</button><button class="b p" onclick="serieStart()">Messreihe starten</button></div>')}
async function serieStart(){
  const r=await pywebview.api.serie_start(parseInt($('sn').value),parseFloat($('sm').value));
  if(!r.ok){toast(r.msg);return}
  serieT=setInterval(serieDraw,1500);serieDraw()}
async function serieDraw(){
  const s=await pywebview.api.serie_status();
  if(s.fertig&&!s.aktiv){clearInterval(serieT);dlgClose();nav('auswerten');wrap(pywebview.api.serie_ergebnis(),'Messreihe – Durchschnitt',true);return}
  const ph=s.phase==='holen'?'Hole und werte Profil aus …':s.phase==='start'?'Starte Profiler …':'Aufnahme läuft – noch '+String(Math.floor(s.rest/60)).padStart(2,'0')+':'+String(s.rest%60).padStart(2,'0');
  dlg('<h2>Messreihe läuft</h2><div class="step">Profil '+s.i+' von '+s.n+' · '+s.ok+' fertig</div><div class="big">'+ph+'</div><div class="sub">Bitte den Server normal weiter nutzen. Du kannst das Programm geöffnet lassen.</div>'+(s.fehler&&s.fehler.length?'<div class="sub">'+s.fehler.join('<br>')+'</div>':'')+'<div class="row"><button class="b" onclick="serieStop()">Abbrechen und mit bisherigen auswerten</button></div>')}
async function serieStop(){await pywebview.api.serie_abbrechen()}
async function lagStart(){
  const mins=parseInt($('lagmin').value);dlg('<h2>Mein Server lagt</h2><div class="step">Schritt 1 von 3 · Starte …</div><div>Verbinde mit dem Server …</div>');
  const r=await pywebview.api.rcon_start(mins);
  if(r.some(l=>l[0]==='KRITISCH')){dlg('<h2>Das hat nicht geklappt</h2><div class="step">Aufnahme konnte nicht gestartet werden</div><div>'+r.map(l=>l[1]).join('<br>')+'</div><div class="row"><button class="b" onclick="dlgClose()">Schließen</button><button class="b p" onclick="nav(\'einstellungen\');dlgClose()">Einstellungen prüfen</button></div>');return}
  let left=mins*60+15;
  const draw=()=>dlg('<h2>Mein Server lagt</h2><div class="step">Schritt 2 von 3 · Aufnahme läuft</div><div>Der Profiler zeichnet jetzt auf. Spiel normal weiter oder löse den Lag aus – je mehr Lag in dieser Zeit passiert, desto besser die Analyse.</div><div class="big">'+String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0')+'</div><div class="row"><button class="b" onclick="dlgClose()">Abbrechen</button><button class="b p" onclick="lagFinish()">Jetzt auswerten</button></div>');
  draw();lagT=setInterval(()=>{left--;if(left<=0){lagFinish();return}draw()},1000)}
function lagFinish(){clearInterval(lagT);dlg('<h2>Mein Server lagt</h2><div class="step">Schritt 3 von 3 · Auswertung</div><div>Hole das Profil vom Server und werte es aus – das kann bis zu einer Minute dauern …</div>');
  const p=pywebview.api.rcon_stop(opts(),true);nav('auswerten');wrap(p,'Lag-Profil – Auswertung',true).then(dlgClose)}
function setupWizard(){
  dlg('<h2>Willkommen</h2><div class="step">Einrichtung · 1 Minute</div><div>Damit ich Logs lesen und den Profiler starten kann, verbinde ich mich mit deinem Server über <b>Crafty</b>. (Andere Wege wie FTP oder RCON gibt es später unter „Einstellungen“.)</div><label>Crafty-Adresse</label><input type="text" id="w_url" placeholder="https://dein-server:8443"><label>API-Schlüssel</label><input type="text" id="w_key" autocomplete="off" spellcheck="false"><label>Servername (nur bei mehreren Servern)</label><input type="text" id="w_srv"><div id="w_res" class="res" style="margin-top:12px"></div><div class="row"><button class="b" onclick="pywebview.api.wizard_ende();dlgClose()">Später</button><button class="b p" onclick="setupGo()">Verbinden &amp; testen</button></div>')}
async function setupGo(){
  const r=$('w_res');r.className='res on';r.textContent='Teste …';
  const v={zugang:'crafty',crafty_url:$('w_url').value,crafty_token:$('w_key').value,crafty_server:$('w_srv').value,ticks_over:100,profil_minuten:30};
  const sv=await pywebview.api.settings_save('server',v);if(!sv.ok){r.innerHTML='<span class="KRITISCH">'+sv.msg+'</span>';return}
  const l=await pywebview.api.settings_test('crafty');r.innerHTML=l.map(x=>'<span class="'+x[0]+'">'+x[1]+'</span>').join('\n');
  if(!l.some(x=>x[0]==='KRITISCH')){await pywebview.api.wizard_ende();toast('Verbunden – fertig!');dlgClose();refreshStatus()}}
async function wtest(){const r=$('r-waechter');r.className='res on';r.textContent='Frage TPS ab …';await saveSection('waechter');const l=await pywebview.api.waechter_test();r.innerHTML=l.map(x=>'<span class="'+x[0]+'">'+x[1]+'</span>').join('\n')}
/* ---- Server-Profile, Diagnose, Darstellung */
async function srvReload(msg){await refreshStatus();lastRun=null;kcur=null;kdata=null;nav(view);if(msg)toast(msg)}
async function srvChange(n){const r=await pywebview.api.server_wechseln(n);await srvReload(r.msg)}
async function srvNew(){
  dlg('<h2>Neuer Server</h2><div class="step">Eigene Verbindung, Verlauf und Configs pro Server</div><label>Name</label><input type="text" id="srvname" placeholder="z. B. Lobby, Survival, Testserver" autofocus><div id="srvmsg" class="msg err"></div><div class="row"><button class="b" onclick="dlgClose();refreshStatus()">Abbrechen</button><button class="b p" onclick="srvNewGo()">Anlegen</button></div>');
  $('srvname').addEventListener('keydown',e=>{if(e.key==='Enter')srvNewGo()})}
async function srvNewGo(){const r=await pywebview.api.server_neu($('srvname').value);if(!r.ok){$('srvmsg').textContent=r.msg;return}dlgClose();await srvReload(r.msg);nav('einstellungen')}
async function srvDel(){const n=$('srvsel').value;if(!confirm('Server „'+n+'“ aus der Liste entfernen? (Gespeicherte Verläufe bleiben im Datenordner.)'))return;
  const r=await pywebview.api.server_loeschen(n);await srvReload(r.msg)}
async function diag(){const r=$('r-diag');r.className='res on';r.textContent='Prüfe …';const l=await pywebview.api.diagnose();r.innerHTML=l.map(x=>'<span class="'+x[0]+'">'+x[1]+'</span>').join('\n')}
async function fehlerbericht(){const t=await pywebview.api.fehlerbericht();copyText(t);toast('Fehlerbericht kopiert – ohne Passwörter, bereit zum Einfügen.')}
async function wissenUpdate(){$('s_wissen').textContent='Suche …';const r=await pywebview.api.wissen_update();$('s_wissen').textContent=r.ok?'Stand '+r.stand:r.msg;toast(r.msg)}
async function saveProg(){const r=await pywebview.api.settings_save('programm',{theme:$('s_theme').value,sprache:$('s_lang').value,ziel_spieler:$('s_ziel').value});if(r.ok){applyTheme($('s_theme').value);applyLang($('s_lang').value)}else toast(r.msg)}
function applyTheme(t){document.body.classList.toggle('light',t==='hell')}
/* ---- Englische Oberfläche (nur Bedienelemente; Auswertungstexte bleiben deutsch) */
const EN={'Auswerten':'Analyze','Vergleichen':'Compare','Verlauf':'History','Wissen':'Knowledge','Server-Configs':'Server configs','Einstellungen':'Settings','Letzte Configs':'Recent configs',
 'Einfach':'Simple','Experte':'Expert','Profil auswerten':'Analyze profile','Datei …':'File …','Plugin-Updates prüfen':'Check plugin updates','Namen entschlüsseln':'Deobfuscate names',
 'GitHub-Plugins einbeziehen':'Include GitHub plugins','Server-Log einbeziehen':'Include server log','Live-Server':'Live server','Lag-Profil starten':'Start lag profile','Abholen & auswerten':'Fetch & analyze',
 'Spark-Viewer':'Spark viewer','Aus Viewer auswerten':'Analyze from viewer','Mein Server lagt …':'My server lags …','Ergebnis':'Result','HTML speichern':'Save report','Markdown':'Markdown','Kopieren':'Copy',
 'Kurzbericht':'Short report','Empfehlungen als Datei':'Recommendations file','Überblick':'Overview','Alle Details':'All details','Das Wichtigste':'Essentials','Alles aufklappen':'Expand all','Alles zuklappen':'Collapse all','Rohtext':'Raw text',
 'Das solltest du als Erstes angehen':'Start with these','So behebst du es':'How to fix it','Zeile kopieren':'Copy line','Als erledigt markieren':'Mark as done','✓ Erledigt (zurücknehmen)':'✓ Done (undo)',
 'Wichtigste Maßnahmen (nach Nutzen sortiert)':'Top measures (by impact)','Gespeichert.':'Saved.','Speichern':'Save','Verbindung testen':'Test connection','Diesen Server entfernen':'Remove this server',
 'Werte':'Values','Änderungen':'Changes','Maßnahmen':'Measures','Crafty-Adresse':'Crafty address','API-Schlüssel':'API key','Server':'Server','Benutzer':'User','Passwort':'Password','Konten':'Accounts','Zuordnung':'Mapping','Prüfintervall':'Check interval',
 'GitHub – eigene Plugins':'GitHub – own plugins','Lag-Wächter':'Lag watcher','Wächter':'Watcher','einschalten':'enable','Minuten':'minutes','TPS-Grenze':'TPS limit','TPS jetzt abfragen':'Query TPS now','Programm':'Program','Version':'Version',
 'Updates':'Updates','Jetzt suchen':'Search now','Datenordner':'Data folder','Darstellung':'Appearance','Wissensbasis':'Knowledge base','Jetzt aktualisieren':'Update now','Diagnose':'Diagnostics',
 'Alle Verbindungen prüfen':'Check all connections','Fehlerbericht kopieren':'Copy error report','Update installieren':'Install update','Abbrechen':'Cancel','Anlegen':'Create','Später':'Later','Verbinden & testen':'Connect & test',
 'Aufnahme starten':'Start recording','Jetzt auswerten':'Analyze now','Schließen':'Close','Neuer Server':'New server','Name':'Name','Wie lange aufnehmen?':'How long to record?','Mein Server lagt':'My server lags','Willkommen':'Welcome',
 'Werte':'Values','Config wählen':'Choose a config','Wissen':'Knowledge','Suchen':'Search','Alle Konfig-Werte des Profils':'All config values','Optimierungs-Leitfaden':'Optimization guide','Profil auswerten':'Analyze profile',
 'Spark-Link oder Code einfügen – oder eine gespeicherte Profil-Datei wählen.':'Paste a Spark link or code – or choose a saved profile file.',
 'Noch keine Auswertung. Oben einen Spark-Link einfügen und auf „Auswerten“ klicken.':'No analysis yet. Paste a Spark link above and click “Analyze”.',
 'Nur Probleme':'Problems only','Server: nicht verbunden':'Server: not connected','Aktiver Server':'Active server','Neuen Server anlegen':'Create new server','Programm':'Program'};
let langCur='de';const ENrev={};const origText=new WeakMap(),origAttr=new WeakMap();
function trNode(n,en){
  if(n.nodeType===3){const t=n.nodeValue.trim();if(!t)return;if(!origText.has(n)){if(EN[t]===undefined)return;origText.set(n,n.nodeValue)}
    const o=origText.get(n);const k=o.trim();n.nodeValue=en?o.replace(k,EN[k]||k):o;return}
  if(n.nodeType!==1||['SCRIPT','STYLE'].includes(n.tagName))return;
  ['placeholder','title'].forEach(a=>{const v=n.getAttribute&&n.getAttribute(a);if(!v)return;const key=a+':'+v;let st=origAttr.get(n)||{};if(!(a in st)){if(EN[v]===undefined)return;st[a]=v;origAttr.set(n,st)}n.setAttribute(a,en?(EN[st[a]]||st[a]):st[a])});
  n.childNodes.forEach(c=>trNode(c,en))}
function applyLang(l){langCur=l;trNode(document.body,l==='en');document.documentElement.lang=l}
new MutationObserver(ms=>{if(langCur!=='en')return;ms.forEach(m=>m.addedNodes.forEach(n=>trNode(n,true)))}).observe(document.documentElement,{childList:true,subtree:true});
/* ---- Tastenkürzel */
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&$('ov').classList.contains('on')){dlgClose();return}
  if(!(e.ctrlKey||e.metaKey))return;
  const map={'1':'auswerten','2':'vergleichen','3':'verlauf','4':'wissen','5':'konfigs','6':'einstellungen'};
  if(map[e.key]){e.preventDefault();if(document.getElementById('n-'+map[e.key]).offsetParent||modus==='experte')nav(map[e.key]);return}
  if(e.key==='Enter'&&view==='auswerten'){e.preventDefault();run()}});
window.addEventListener('error',e=>{try{pywebview.api.js_error((e.message||'')+' @'+(e.lineno||'?'))}catch(x){}});
async function showWhatsNew(){try{const w=await pywebview.api.whats_new();if(w)dlg('<h2>Neu in Version '+w.version+'</h2><div class="step">Das hat sich geändert</div><pre class="notes" style="white-space:pre-wrap;font:13px/1.5 inherit;max-height:50vh;overflow:auto"></pre><div class="row"><button class="b p" onclick="dlgClose()">Verstanden</button></div>'),document.querySelector('#dlg .notes').textContent=w.text}catch(e){}}
/* ---- Server-Configs */
let kcur=null,kdata=null,ktabv='w';
async function ktab(t){ktabv=t;['w','d','m'].forEach(x=>$('kt-'+x).classList.toggle('p',t===x));
  const o=$('kout');
  if(t==='m'){const m=await pywebview.api.massnahmen_liste();const L=[];
    if(!m.length)L.push(['','Noch keine Maßnahme markiert. In der Auswertung bei einer Lösung „Als erledigt markieren“ klicken – beim nächsten Profil prüfe ich automatisch, ob die Änderung umgesetzt wurde und was sie gebracht hat.']);
    m.forEach(x=>{if(x.status==='umgesetzt')L.push(['OK','[OK] ✓ umgesetzt: '+x.titel+' ('+x.datei+') – '+x.text+(x.wirkung?'  →  Wirkung: '+x.wirkung:'')]);else L.push(['WARNUNG','[WARNUNG] ○ offen seit '+x.markiert+': '+x.titel+' ('+x.datei+') – '+x.text])});
    o.innerHTML=L.map(x=>'<span class="'+x[0]+'">'+x[1]+'</span>').join('\n');return}
  if(!kdata){o.innerHTML='';return}
  const l=t==='w'?kdata.werte:kdata.diff;o.innerHTML=l.map(x=>'<span class="'+x[0]+'">'+x[1]+'</span>').join('\n');o.scrollTop=0}
async function openConfig(id){
  kcur=id;kdata=await pywebview.api.configs_view(id);$('ktitle').textContent=kdata.titel;ktab(ktabv);
  document.querySelectorAll('.kitem').forEach(x=>x.classList.toggle('on',x.dataset.id===id))}
async function loadConfigs(){
  const l=await pywebview.api.configs_list();const box=$('klist');box.innerHTML='';
  if(!l.length){box.appendChild(el('div','empty','Noch keine Konfiguration gespeichert. Erst ein Profil auswerten, das Konfigurationsdaten enthält.'));$('kout').innerHTML='';return}
  l.forEach(e=>{const d=el('div','kitem'+(e.id===kcur?' on':''));d.dataset.id=e.id;d.appendChild(el('b',null,e.zeit));
    const nx=l[l.indexOf(e)+1];const dl=(nx&&nx.tps!=null&&e.tps!=null)?' ('+(e.tps-nx.tps>=0?'+':'')+(e.tps-nx.tps).toFixed(1)+')':'';
    d.appendChild(el('small',null,(e.plattform||'Server')+' · '+e.anzahl+' Werte'+(e.tps!=null?' · TPS '+Number(e.tps).toFixed(1)+dl:'')));
    d.onclick=()=>openConfig(e.id);box.appendChild(d)});
  openConfig(kcur&&l.some(e=>e.id===kcur)?kcur:l[0].id)}
async function loadRecent(){
  try{const l=await pywebview.api.configs_list();const r=$('recent');r.innerHTML='';if(!l.length)return;
    r.appendChild(el('h4',null,'Letzte Configs'));
    l.slice(0,4).forEach(e=>{const a=el('a');a.appendChild(document.createTextNode(e.zeit));a.appendChild(el('small',null,(e.plattform||'Server')));a.onclick=()=>{kcur=e.id;nav('konfigs')};r.appendChild(a)})}catch(x){}}
/* ---- Einstellungen */
function zugang(z){zug=z;document.querySelectorAll('#seg-zugang button').forEach(b=>b.classList.toggle('on',b.dataset.v===z));
  document.querySelectorAll('.fs').forEach(f=>f.classList.toggle('on',f.dataset.z===z))}
function setMsg(id,t,err){const m=$(id);m.textContent=t;m.className='msg'+(err?' err':'');setTimeout(()=>{if(m.textContent===t)m.textContent=''},6000)}
async function loadSettings(){
  const s=await pywebview.api.settings_get();
  zugang(s.zugang||'crafty');
  $('s_crafty_url').value=s.crafty_url;$('s_crafty_server').value=s.crafty_server;
  $('s_crafty_token').value=s.crafty_token||'';$('s_crafty_token').placeholder=s.crafty_gesetzt?'':'API-Schlüssel';
  $('s_ftp_url').value=s.log_url;$('s_ftp_user').value=s.log_user;$('s_ftp_pass').value=s.log_pass||'';$('s_ftp_pass').placeholder=s.log_pass_gesetzt?'':'Passwort';
  $('s_rcon').value=s.rcon;$('s_rcon_pass').value=s.rcon_pass||'';$('s_rcon_pass').placeholder=s.rcon_gesetzt?'':'RCON-Passwort';
  $('s_logpfad').value=s.logpfad;$('s_logpfad_r').value=s.logpfad;
  $('s_ticks').value=s.ticks_over;$('s_minutes').value=s.profil_minuten;
  $('s_gh_owners').value=s.owners;$('s_gh_map').value=s.zuordnung;$('s_gh_hours').value=s.interval_h;
  $('s_gh_token').value=s.token||'';$('s_gh_token').placeholder=s.token_gesetzt?'':'GitHub-Token (optional)';
  $('s_w_on').checked=!!s.waechter;$('s_w_min').value=s.waechter_min;$('s_w_tps').value=s.waechter_tps;$('s_w_discord').value=s.discord_url||'';$('w-tag').textContent=s.waechter?'aktiv':'aus';$('w-tag').className='tag'+(s.waechter?' ok':'');
  $('s_hw_cpu').value=s.hw_cpu||'';$('s_hw_kerne').value=s.hw_kerne||'';$('s_hw_takt').value=s.hw_takt||'';$('s_hw_ram').value=s.hw_ram||'';$('s_hw_speicher').value=s.hw_speicher||'';$('s_hw_betrieb').value=s.hw_betrieb||'';$('s_hw_fest').checked=!!s.hw_cpu_fest;
  $('hw-tag').textContent=(s.hw_cpu||s.hw_kerne||s.hw_takt||s.hw_ram||s.hw_speicher||s.hw_betrieb)?'gesetzt':'leer';
  $('s_theme').value=s.theme;$('s_ziel').value=s.ziel_spieler||'';$('s_lang').value=s.sprache;$('s_wissen').textContent='Stand '+(s.wissen_stand||'–');$('srvdel').style.display=s.server_aktiv==='Standard'?'none':'';
  $('s_version').textContent=s.version;$('s_dir').textContent=s.datenordner;
  $('srv-tag').textContent=s.server_status;$('srv-tag').className='tag'+(s.server_ok?' ok':'');
  $('gh-tag').textContent=s.gh_status;$('gh-tag').className='tag'+(s.gh_ok?' ok':'');
  upload();
}
function collect(section){
  if(section==='hardware')return{hw_cpu:$('s_hw_cpu').value,hw_kerne:$('s_hw_kerne').value,hw_takt:$('s_hw_takt').value,hw_ram:$('s_hw_ram').value,hw_speicher:$('s_hw_speicher').value,hw_betrieb:$('s_hw_betrieb').value,hw_cpu_fest:$('s_hw_fest').checked};
  if(section==='waechter')return{waechter:$('s_w_on').checked,waechter_min:$('s_w_min').value,waechter_tps:$('s_w_tps').value,discord_url:$('s_w_discord').value};
  if(section==='github')return{owners:$('s_gh_owners').value,token:$('s_gh_token').value,zuordnung:$('s_gh_map').value,interval_h:$('s_gh_hours').value};
  return{zugang:zug,crafty_url:$('s_crafty_url').value,crafty_token:$('s_crafty_token').value,crafty_server:$('s_crafty_server').value,
    log_url:$('s_ftp_url').value,log_user:$('s_ftp_user').value,log_pass:$('s_ftp_pass').value,
    rcon:$('s_rcon').value,rcon_pass:$('s_rcon_pass').value,logpfad:zug==='rcon'?$('s_logpfad_r').value:$('s_logpfad').value,
    ticks_over:$('s_ticks').value,profil_minuten:$('s_minutes').value}
}
async function saveSection(section){
  const r=await pywebview.api.settings_save(section,collect(section));
  setMsg('m-'+section,r.msg,!r.ok);
  if(r.ok){await loadSettings();refreshStatus()}
}
async function testConn(){
  await saveSection('server');
  const r=$('r-server');r.className='res on';r.textContent='Teste …';
  const lines=await pywebview.api.settings_test(zug);
  r.innerHTML=lines.map(l=>'<span class="'+l[0]+'">'+l[1]+'</span>').join('\n');
}
let wizShown=false,newsShown=false;
async function refreshStatus(){
  try{const s=await pywebview.api.settings_get();
   $('ver').textContent='Version '+s.version;loadRecent();applyModus(s.modus);applyTheme(s.theme);if(s.sprache!==langCur)applyLang(s.sprache);
   const sel=$('srvsel');if(sel.dataset.sig!==s.server_liste.join('|')+'|'+s.server_aktiv){sel.innerHTML='';s.server_liste.forEach(n=>{const o=document.createElement('option');o.value=o.textContent=n;sel.appendChild(o)});sel.value=s.server_aktiv;sel.dataset.sig=s.server_liste.join('|')+'|'+s.server_aktiv}
   $('d-server').className='dot'+(s.server_ok?' ok':'');$('t-server').textContent='Server: '+s.server_status;
   $('d-gh').className='dot'+(s.gh_ok?' ok':(s.token_gesetzt||s.gh_stand?' warn':''));$('t-gh').textContent='GitHub: '+s.gh_status;
   $('live-tag').textContent=s.server_ok?'bereit':'nicht eingerichtet';$('live-tag').className='tag'+(s.server_ok?' ok':'');
   $('live-sub').textContent=s.live_hint;
   if(!newsShown){newsShown=true;showWhatsNew()}
   if(!s.server_ok&&!s.wizard&&!wizShown){wizShown=true;setupWizard()}
   try{const w=await pywebview.api.waechter_status();const a=$('alarm');if(liveAlarmText){}else if(w.alarm){a.textContent=w.alarm;a.classList.add('on')}else a.classList.remove('on')}catch(e){}
  }catch(e){}
}
window.addEventListener('pywebviewready',()=>{refreshStatus();upload();updStart();liveRefresh();setInterval(liveRefresh,4000);setInterval(refreshStatus,60000);setInterval(upload,300000)});
document.addEventListener('DOMContentLoaded',()=>nav('auswerten'));
</script></body></html>"""
