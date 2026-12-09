"""Erzeugt eine HTML-Seite der Oberflaeche mit simulierter pywebview-API (fuer die automatischen UI-Tests).
Aufruf: python make_mock.py [einfach|experte] [dunkel|hell] [de|en] [ausgabe.html]
Benoetigt sample_profile.bin (wird von test_spark_auslesen.py erzeugt)."""
import sys, json, os, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import types
sys.modules['webview'] = types.ModuleType('webview')
import spark_ui, spark_gui, spark_auslesen as sa, gzip
os.environ["SPARK_AUSLESEN_HOME"] = tempfile.mkdtemp()
raw = gzip.decompress(open(os.path.join(ROOT, "sample_profile.bin"), "rb").read())
res = sa.analyse_data(raw, "application/x-spark-sampler")
lines = spark_gui.classify(sa.render(res))
api=spark_gui.Api(); api._last=res; STRUCT=json.dumps(api.last_structured())
sa.config_store('mock', res)
LEIT=json.dumps(api.leitfaden_config(25))
LEIT0=json.dumps(api.leitfaden_config('x'))
import time as _t
_n=_t.time()
BCJ=json.dumps({"status":"an","text":"Spark meldet Start/Stopp/Links an ALLE Admins.","flag":"-Dspark.disableResponseBroadcast=true","config":"{\"disableResponseBroadcast\": true}","schritte":["Schritt eins","Schritt zwei"]})
DAUERJ=json.dumps({"v":3,"fenster":[{"w":i,"start":int((_n-3600+i*60)*1000),"auslastung":40+(i%10)*3+(25 if i>40 else 0),"tps":20,"mspt_med":15+(i>40)*20,"mspt_max":40+(i>40)*60,"spieler":3,"plugins":[["GravesX",5+(i>40)*12],["AuraSkills",3]],"bereiche":[["Chunks laden/generieren",20+(i>40)*15],["Entities (Bewegung/Kollision/Tick)",18]],"methoden":[]} for i in range(60)]})
LIVE=json.dumps({"laeuft":True,"fehler":"","alarme":[{"stufe":"WARNUNG","text":"TPS nur 15.2 (10 s) / 16.1 (1 min), Grenze 17 - Lag-Profil aufnehmen!","seit":"12:00"}],
 "ereignisse":[{"zeit":"12:00:10","stufe":"WARNUNG","text":"TPS nur 15.2"},{"zeit":"11:59:00","stufe":"INFO","text":"Alex ist beigetreten"}],
 "punkte":[{"t":_n-300+i*10,"running":True,"cpu_jvm":20+i%7,"ram":44,"ram_gb":14.2,"spieler":2+i//10,"max":50,"tps1m":20-(i>25)*4,"tps10s":20-(i>25)*5,"mspt_med":12+(i>25)*30,"mspt_p95":18+(i>25)*30,"mspt_max":30,"cpu_proc":10+i%5} for i in range(30)],
 "letzte":{"t":_n,"running":True,"cpu_jvm":22,"ram":44,"ram_gb":14.2,"spieler":4,"max":50,"tps1m":16.1,"tps10s":15.2,"mspt_med":42,"mspt_p95":48,"mspt_max":90,"cpu_proc":14},
 "agent":{"vorhanden":True,"aktiv":True,"spieler_liste":[{"n":"Alex","p":35,"w":"world"},{"n":"Steve","p":140,"w":"world"},{"n":"Notch","p":310,"w":"world_nether"}],"langsam":{"schwelle":100,"gesamt":3,"liste":[{"t":1700000000000,"ms":340,"n":17,"aktiv":15,"pl":{"GravesX":80.0,"Essentials":13.3},"ein":"GravesX: Listener.onMove","hot":"Level.tick"}]},"pruefung":True,"vergleich":{"stand":"neu","neueste":"1.0.100","url":"https://example.invalid/SparkAuslesenAgent-1.0.100.jar"},"hinweis":"","url":"https://example.invalid/releases/latest","version":"1.0.99","selbst":[{"messen_ms":1.8,"messen_ms_max":4.1,"hotspot_ms":0},40],"hotspots":{"typen":{"zombie":90,"item":40},"chunks":{"world 160 320":70,"world_nether 0 -16":30},"chunks_pos":{"world 160 320":[172,64,330,60,70]},"typen_detail":{"zombie":{"orte":{"world 160 320":60,"world 0 0":30}},"item":{"orte":{"world 0 0":40},"arten":{"cobblestone":25,"rotten_flesh":15}}},"chunks_detail":{"world 160 320":{"zombie":60,"item":10}}},"last":{"n":3000,"bereiche":{"Entities":22.5,"Plugins":8.0},"typen":{"zombie":12.0,"item":3.0}},"spieler_last":{"t":1,"sim":10,"liste":[{"n":"Alex","on":True,"l":6.2,"e":340,"tp":{"zombie":200,"item":140,"hopper":60},"perlen":[{"w":"world","x":500,"y":70,"z":-300,"l":2.1,"e":90}]},{"n":"Notch","on":False,"l":1.0,"e":50,"tp":{"item":50},"perlen":[]}],"ohne":{"l":0.4,"e":20}},"welten":[{"name":"world","chunks":900,"entities":1200,"tiles":300,"spieler":7}]},
 "auffaellig":[{"w":50,"start":int((_n-600)*1000),"auslastung":88,"mspt_med":38,"mspt_max":120,"spieler":4,"plugins":[["GravesX",17]],"bereiche":[["Chunks laden/generieren",35]]}],
 "last":{"aktiv":True,"phase":"Pause","hinweis":"","naechste":_n+40,"dauer_v":3,"ergebnis":{"zeit":"12:00:00","t":_n,"fenster":60,"code":"abc","auslastung":62.0,"plugins":[["GravesX",18.5],["AuraSkills",6.1],["Essentials",3.0]],"methoden":[["net.minecraft.world.level.Level.tickBlockEntities",9.0],["net.minecraft.world.entity.Entity.tick",5.5]],"bereiche":[["Entities (Bewegung/Kollision/Tick)",22.0],["Chunks laden/generieren",20.3],["Block-Entities",18.6]],"einstiege":{"Event-Listener":[[7.5,"GravesX","de.x.Listener.onMove"]]}}},
 "summe":{"min_tps":16.1,"mspt_mittel":20,"max_spieler":4,"messungen":30},"jetzt":_n})
html = spark_ui.PAGE
mock = """<script>
const LINES=%s;const STRUCT=%s;const LIVE=%s;const BC=%s;const DAUER=%s;const LEIT=%s;const LEIT0=%s;const MODUS='%s';const THEME='%s';const LANG='%s';
const S={ziel_spieler:0,theme:THEME,sprache:LANG,server_aktiv:'Standard',server_liste:['Standard','Lobby','Survival'],wissen_stand:'2026-12-05',modus:MODUS,zugang:'crafty',crafty_url:'https://panel.example:8443',crafty_server:'Survival',crafty_gesetzt:true,log_url:'',log_user:'',log_pass_gesetzt:false,rcon:'',rcon_gesetzt:false,logpfad:'',ticks_over:100,profil_minuten:30,owners:'Fabim13',zuordnung:'',interval_h:6,token_gesetzt:false,gh_stand:'2026-12-04 12:00',gh_status:'geprüft 2026-12-04 12:00',gh_ok:true,version:'1.0.31',datenordner:'C:\\\\Users\\\\Fabi\\\\AppData\\\\Roaming\\\\SparkAuslesen',server_status:'Crafty',server_ok:true,live_hint:'Profiler starten und abholen über Crafty.'};
window.pywebview={api:{analyze:async()=>LINES,set_modus:async()=>true,server_wechseln:async()=>({ok:true,msg:'Aktiver Server'}),server_neu:async()=>({ok:true,msg:'ok'}),diagnose:async()=>[['OK','[OK] Datenordner schreibbar'],['WARNUNG','[WARNUNG] Kein GitHub-Token'],['OK','[OK] Crafty: verbunden']],fehlerbericht:async()=>'x',wissen_update:async()=>({ok:true,msg:'aktuell',stand:'2026-12-05'}),whats_new:async()=>null,js_error:async()=>true,massnahme_toggle:async()=>true,massnahmen_liste:async()=>[{key:'a',titel:'simulation-distance',datei:'server.properties',status:'umgesetzt',markiert:'2026-12-04 10:00',wirkung:'TPS 15.0 → 19.2',text:'Soll 6, vorher 12, jetzt 6'},{key:'b',titel:'view-distance',datei:'server.properties',status:'offen',markiert:'2026-12-05 09:00',text:'Soll 10, vorher 16'}],kurzbericht:async()=>'x',save_empfehlungen:async()=>'ok',waechter_status:async()=>({alarm:'TPS nur 14.2 (Grenze 17) – Lag-Profil aufnehmen!'}),waechter_test:async()=>[['OK','[OK] TPS 19.9']],wizard_ende:async()=>true,history_data:async()=>({punkte:[1,2,3,4,5,6].map(i=>({zeit:'2026-12-0'+i+' 12:00',tps:[19.8,19.5,15,16,19.2,19.9][i-1],mspt:[30,33,62,58,35,28][i-1],heap:[60,65,94,90,70,62][i-1]})),configs:[{zeit:'2026-12-03 09:00',id:'x'},{zeit:'2026-12-05 09:00',id:'y'}]}),configs_list:async()=>[{id:'20261205-101500',zeit:'2026-12-05 10:15',plattform:'Paper 26.3',tps:15,anzahl:240},{id:'20261204-120000',zeit:'2026-12-04 12:00',plattform:'Paper 26.3',tps:19.5,anzahl:238}],configs_view:async()=>({titel:'2026-12-05 10:15 · Paper 26.3',werte:[['H','--- server.properties ---'],['','  view-distance = 16']],diff:[['H','--- 2 Änderungen ---'],['WARNUNG','[WARNUNG] geändert: server.properties view-distance: 10 → 16'],['OK','[OK] neu: bukkit.yml spawn-limits.monsters = 70']]}),last_structured:async()=>STRUCT,compare:async()=>LINES.slice(0,30),history:async()=>[['H','--- VERLAUF ---'],['','2026-12-04 12:00   18.2   31.0   55   62  LaggyPlugin   x']],
 config_all:async()=>LINES,live_start:async()=>({ok:true,msg:'Live-Überwachung läuft.'}),live_stop:async()=>true,live_tagesbericht:async()=>[['OK','[OK] Bericht'],['','📊 Tagesbericht Live-Überwachung (letzte 24 h, 50 Minuten Daten)\\n• TPS: niedrigste 15.0 um 06:18']],live_broadcast:async()=>BC,live_dauer:async()=>DAUER,live_status:async()=>LIVE,leitfaden_config:async(z)=>(String(z)==='x'||+z>50?LEIT0:LEIT),leitfaden:async()=>LINES.slice(0,40),config_doku:async()=>LINES.slice(0,20),pick_file:async()=>'',settings_get:async()=>S,
 settings_save:async()=>({ok:true,msg:'Gespeichert.'}),settings_test:async()=>[['OK','[OK] Verbindung OK. Server in Crafty: Survival'],['OK','[OK] Log lesbar (1.204 Zeilen).']],
 update_status:async()=>({neu:%s,fertig:true,aktuell:'1.0.31',neueste:'v1.0.40',notes:'## Neu\\n- Dialog beim Start\\n- Plugin-Versionsvergleich',text:'Neue Version v1.0.40 verfügbar (installiert: 1.0.31).'}),update_refresh:async()=>({}),gh_check:async()=>LINES.slice(0,10),
 rcon_start:async()=>[['OK','[OK] Profiler gestartet']],serie_start:async()=>({ok:true}),serie_status:async()=>({aktiv:true,fertig:false,i:2,n:5,phase:'aufnahme',rest:95,ok:1,fehler:[]}),serie_abbrechen:async()=>true,serie_ergebnis:async()=>LINES.slice(0,20),rcon_stop:async()=>LINES,save_report:async()=>'',open_viewer:async()=>{},analyze_viewer:async()=>LINES}};
setTimeout(()=>window.dispatchEvent(new Event('pywebviewready')),50);
</script>"""
import sys
MODUSV=sys.argv[1] if len(sys.argv)>1 else 'einfach'
THEMEV=sys.argv[2] if len(sys.argv)>2 else 'dunkel'
LANGV=sys.argv[3] if len(sys.argv)>3 else 'de'
def page(upd): return html.replace("</head>", (mock % (json.dumps([[a,b] for a,b in lines]), STRUCT, LIVE, BCJ, DAUERJ, LEIT, LEIT0, MODUSV, THEMEV, LANGV, "true" if upd else "false")) + "</head>")
OUT = sys.argv[4] if len(sys.argv) > 4 else os.path.join(tempfile.gettempdir(), "ui_mock.html")
open(OUT, "w", encoding="utf-8").write(page(True))
print(OUT)
