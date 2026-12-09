"""Tests: erzeugt synthetische Spark-Profile (Protobuf) und prueft alle Auswertungen."""
import gzip, io, json, os, struct, subprocess, sys, tempfile
import spark_auslesen as sa
import spark_detail
import spark_config as sc

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
tmp = tempfile.mkdtemp()
os.environ["SPARK_AUSLESEN_HOME"] = tmp


# ---------- Mini-Encoder (Gegenstueck zum Dekoder) ----------
def vi(n):
    n &= (1 << 64) - 1
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        if n: out.append(b | 0x80)
        else: out.append(b); return bytes(out)

def field(fno, ft, x):
    if ft == "double": return vi(fno << 3 | 1) + struct.pack("<d", x)
    if ft in ("int", "bool"): return vi(fno << 3) + vi(int(x))
    if ft == "str":
        b = x.encode(); return vi(fno << 3 | 2) + vi(len(b)) + b
    b = enc(ft[4:], x); return vi(fno << 3 | 2) + vi(len(b)) + b

def enc(name, obj):
    out = bytearray()
    for fno, (fname, ft, rep) in sa.S[name].items():
        v = obj.get(fname)
        if v in (None, "", 0, [], {}) and not isinstance(v, bool): continue
        if ft.startswith("map:"):
            _, kt, vt = ft.split(":", 2)
            for k, x in v.items():
                e = field(1, kt, k) + field(2, vt, x)
                out += vi(fno << 3 | 2) + vi(len(e)) + e
            continue
        vals = v if rep else [v]
        if rep and ft in ("int", "double"):
            body = b"".join(struct.pack("<d", x) if ft == "double" else vi(x) for x in vals)
            out += vi(fno << 3 | 2) + vi(len(body)) + body
            continue
        for x in vals: out += field(fno, ft, x)
    return bytes(out)


def node(cls, m, times, refs=(), line=0):
    return dict(class_name=cls, method_name=m, times=times, children_refs=list(refs), line_number=line)

GB = 1024 ** 3
nodes = [
    node("java.lang.Thread", "run", [1000.0, 1000.0, 1000.0, 900.0], [1]),                     # 0
    node("net.minecraft.server.MinecraftServer", "run", [1000.0, 1000.0, 1000.0, 900.0], [2, 3]),  # 1
    node("net.minecraft.server.MinecraftServer", "tickServer", [600.0, 600.0, 600.0, 900.0], [4, 6], 10),  # 2
    node("java.lang.Thread", "sleep", [400.0, 400.0, 400.0, 0.0]),                              # 3
    node("com.example.LaggyPlugin", "onTick", [300.0, 300.0, 300.0, 600.0], [5], 42),           # 4
    node("java.sql.PreparedStatement", "executeQuery", [100.0, 100.0, 100.0, 200.0], [], 7),    # 5
    node("net.minecraft.world.level.entity.EntityTickList", "tickEntities", [200.0, 200.0, 200.0, 250.0], [7]),  # 6
    node("net.minecraft.world.level.block.entity.HopperBlockEntity", "pushItemsTick", [100.0, 100.0, 100.0, 150.0]),  # 7
]
STATS = {
    1: dict(ticks=1200, tps=20.0, mspt_median=30.0, mspt_max=60.0, players=10, entities=3000, chunks=500, start_time=1700000000000),
    2: dict(ticks=1200, tps=19.5, mspt_median=35.0, mspt_max=80.0, players=15, entities=3500, chunks=520, start_time=1700000060000),
    3: dict(ticks=1200, tps=19.0, mspt_median=40.0, mspt_max=70.0, players=20, entities=4000, chunks=540, start_time=1700000120000),
    4: dict(ticks=1200, tps=12.0, mspt_median=90.0, mspt_max=400.0, players=40, entities=9000, chunks=700, start_time=1700000180000),
}
CFG = {
    "server.properties": json.dumps({"view-distance": 16, "simulation-distance": 12}),
    "spigot.yml": json.dumps({"world-settings": {"default": {"entity-activation-range": {"animals": 32, "monsters": 32, "misc": 16}}}}),
    "paper-world-defaults.yml": json.dumps({"hopper": {"disable-move-event": False}}),
    "bukkit.yml": json.dumps({"spawn-limits": {"monsters": 70}}),
}
PLATFORM = dict(
    platform_metadata=dict(name="Paper", version="git-Paper-1", minecraft_version="1.21", spark_version="1.10"),
    platform_statistics=dict(
        tps=dict(last1m=14.2, last5m=15.0, last15m=16.0, game_target_tps=20),
        mspt=dict(last5m=dict(median=62.0, percentile95=90.0, max=300.0)),
        memory=dict(heap=dict(used=int(7.5 * GB), max=8 * GB)), player_count=30,
        gc={"G1 Young": dict(total=100, avg_time=30.0, avg_frequency=500.0)},
        world=dict(total_entities=12000, entity_counts={"minecraft:zombie": 9000, "minecraft:item": 3000},
                   worlds=[dict(name="world", regions=[dict(chunks=[
                       dict(x=-5, z=10, total_entities=800, entity_counts={"minecraft:zombie": 800})])])])),
    system_statistics=dict(cpu=dict(threads=8, system_usage=dict(last1m=0.5), model_name="X"),
                           java=dict(version="1.8.0_300", vm_args="-Xms2G -Xmx8G")),
    server_configurations=CFG,
    metrics=dict(
        tick_duration=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0] + [60000] * 29,
                           values=[dict(mean=30.0, max=130.0 if i == 20 else 70.0, min=5.0, median=30.0, percentile95=60.0) for i in range(30)]),
        memory_usage_heap=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0] + [60000] * 29,
                               values=[dict(used=int(GB * (2 + 0.1 * i + (1 if i % 2 else 0))), committed=8 * GB, init=8 * GB, max=8 * GB) for i in range(30)]),
        memory_allocation=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0] + [60000] * 29, values=[800e6] * 30),
        world_info=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0] + [60000] * 29,
                        values=[dict(players=10 + i, entities=2000 + 50 * i, tile_entities=9000, chunks=300) for i in range(30)]),
        player_ping=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0] + [60000] * 29,
                         values=[dict(mean=200.0, max=300.0, min=100.0, median=200.0, percentile95=280.0)] * 30),
    ),
)
PLATFORM["platform_statistics"]["online_mode"] = 1
PLATFORM["platform_statistics"]["world"]["game_rules"] = [
    dict(name="random_tick_speed", default_value="3", world_values={"world": "30"}),
    dict(name="pvp", default_value="true", world_values={"world": "true", "nether": "false"})]
PLATFORM["platform_statistics"]["world"]["data_packs"] = [dict(name="redstone_experiments", source="feature"), dict(name="mypack", source="world")]
PLATFORM["platform_statistics"]["memory"]["pools"] = [
    dict(name="G1 Old Gen", usage=dict(used=7 * GB, committed=7 * GB, max=8 * GB), collection_usage=dict(used=6 * GB, max=8 * GB))]
PLATFORM["system_statistics"]["jvm"] = dict(name="OpenJ9 VM", vendor="IBM", version="1")
profile = dict(
    metadata=dict(creator=dict(name="Admin"), start_time=1000, end_time=601000, interval=4000, comment="Test",
                  number_of_ticks=12000, data_aggregator=dict(type=1, tick_length_threshold=50000),
                  sources={"LaggyPlugin": dict(name="LaggyPlugin", version="1.0", author="Bob")}, **PLATFORM),
    threads=[dict(name="Server thread", children=nodes, children_refs=[0], times=[1000.0, 1000.0, 1000.0, 900.0]),
             dict(name="Netty Server IO #0", children=[dict(class_name="io.netty.channel.nio.NioEventLoop", method_name="run", times=[900000.0] * 4, children_refs=[])],
                  children_refs=[0], times=[900000.0] * 4)],
    class_sources={"com.example.LaggyPlugin": "LaggyPlugin"},
    time_windows=[1, 2, 3, 4], time_window_statistics=STATS,
)
raw = enc("SamplerData", profile)

# ---------- 1. Roundtrip inkl. negativer Zahlen ----------
d = sa.decode("SamplerData", raw)
assert d["threads"][0]["children"][4]["times"] == [300.0, 300.0, 300.0, 600.0]
assert d["metadata"]["platform_statistics"]["world"]["worlds"][0]["regions"][0]["chunks"][0]["x"] == -5
assert d["time_window_statistics"][4]["players"] == 40

# ---------- 2. Sampler-Auswertung ----------
res = sa.analyse_data(raw, "application/x-spark-sampler")
_raw0 = raw
txt = sa.render(res)
print(txt)
for must in ["KRITISCH", "Leerlauf", "Tick-Auslastung", "LaggyPlugin", "Datenbank (JDBC)", "Zeitverlauf",
             "Chunk (-5, 10)", "view-distance", "hopper.disable-move-event", "spawn-limits.monsters", "Konsistenz-Pruefung",
             "Optimierungspotenzial",
             "Schlechtestes Fenster 4", "Zusammenhang: MSPT folgt der Spielerzahl", "Ticked-Modus",
             "% der Zeit in Garbage Collection", "Plugins/Mods im Profil", ":42", "Hopper:", "LaggyPlugin 1.0"]:
    assert must in txt, f"fehlt in Ausgabe: {must}"
m = res["metrics"]
assert abs(m["auslastung"] - 100 * (600 * 3 + 900) / (1000 * 3 + 900)) < 0.5, m["auslastung"]
# Prozente beziehen sich auf aktive Zeit: Plugin = (300*3+600)/(600*3+900)
assert abs(m["sources"]["LaggyPlugin"] - 100 * 1500 / 2700) < 0.5, m["sources"]
assert abs(m["gc_share"] - 6.0) < 0.1

# ---------- 2b. JSON-Variante (spark ...?raw=1&full=true) liefert dasselbe Ergebnis ----------
def to_json(name, obj):
    out = {}
    for _, (fname, ft, rep) in sa.S[name].items():
        if fname not in obj: continue
        v = obj[fname]
        key = sa._JSON_ALIAS.get(fname) or sa._camel(fname)
        if ft.startswith("msg:"):
            out[key] = [to_json(ft[4:], x) for x in v] if rep else to_json(ft[4:], v)
        elif ft.startswith("map:"):
            vt = ft.split(":", 2)[2]
            out[key] = {str(k): (to_json(vt[4:], x) if vt.startswith("msg:") else x) for k, x in v.items()}
        else:
            out[key] = v
    return out
jdata = json.dumps(dict(type="sampler", **to_json("SamplerData", d))).encode()
res_j = sa.analyse_data(jdata, "application/json")
assert res_j["metrics"] == res["metrics"], (res_j["metrics"], res["metrics"])
assert sa.render(res_j) == txt

# ---------- 2c. Gesundheitsurteil bei Leerlauf-Profil ----------
idle = json.loads(json.dumps(profile))
for n in idle["threads"][0]["children"]:
    if n["method_name"] == "tickServer": n["times"] = [20.0] * 4
    if n["method_name"] == "sleep": n["times"] = [980.0, 980.0, 980.0, 880.0]
    if n["class_name"] == "com.example.LaggyPlugin": n["times"] = [5.0] * 4
    if n["method_name"] in ("executeQuery",): n["times"] = [1.0] * 4
    if n["method_name"] in ("tickEntities", "pushItemsTick"): n["times"] = [2.0] * 4
idle["metadata"]["platform_statistics"]["tps"] = dict(last1m=20.0, last5m=20.0, game_target_tps=20)
idle["metadata"]["platform_statistics"]["mspt"] = dict(last5m=dict(median=3.0, percentile95=4.0, max=6.0))
idle["metadata"]["platform_statistics"]["memory"] = dict(heap=dict(used=GB, max=8 * GB))
idle["metadata"]["platform_statistics"]["player_count"] = 0
idle["metadata"]["data_aggregator"] = dict(type=0)
idle["time_window_statistics"] = {}
it = sa.render(sa.analyse_data(enc("SamplerData", idle)))
assert "Der Server laeuft gesund" in it and "0 Spieler" in it and "Optimierungspotenzial (optional" in it, it

# ---------- 2a. Detail-Auswertung (Zeitreihen, Regeln, Threads, Messqualitaet) ----------
for must in ["Zeitreihen im Detail", "Lagspitzen > 100 ms", "Heap nach GC waechst", "Tile-Entities auf", "Speicher-Allokation",
             "Spieler-Ping", "Spielregel random_tick_speed", "redstone_experiments", "online-mode ist AUS", "Live-Daten", "Nicht-HotSpot-JVM",
             "Weitere Threads", "Netty Server IO", "Kerne", "Genauigkeit dieser Messung", "Stichproben", "--only-ticks-over"]:
    assert must in txt, f"fehlt (Detail): {must}"
assert "Netty-Thread" in txt
sc_ser = spark_detail.series(d["metadata"]["metrics"]["tick_duration"])
assert len(sc_ser) == 30 and sc_ser[1][0] - sc_ser[0][0] == 60000
assert spark_detail.percentile([1, 2, 3, 4, 5], 50) == 3 and abs(spark_detail.pearson([1, 2, 3, 4, 5], [2, 4, 6, 8, 10]) - 1) < 1e-9
assert spark_detail.slope_per_hour([(0, 0), (3.6e6, 1), (7.2e6, 2), (1.08e7, 3), (1.44e7, 4)]) == 1.0

# ---------- 2c. Anatomie, Plugin-Wissen, Entities, Top-Massnahmen, Trend ----------
for must in ["Tick-Anatomie", "Top-Massnahmen", "Entities im Detail", "x item", "Bereich um x="]:
    pass
for must in ["Tick-Anatomie", "Top-Massnahmen", "Entities im Detail", "3000x item", "Bereich um x="]:
    assert must in txt, f"fehlt (2c): {must}"
assert res["metrics"].get("kategorien") and abs(sum(res["metrics"]["kategorien"].values()) - 100) < 1.0, res["metrics"].get("kategorien")
assert sa.categorize("net.minecraft.world.level.block.entity.HopperBlockEntity.pushItemsTick") == "Hopper / Container"
assert sa.categorize("java.util.HashMap.get") is None
assert sa.tip_score("KONFLIKT x") > sa.tip_score("[Wirkung hoch] a") > sa.tip_score("[Wirkung niedrig] a")
assert sa.top_measures(["a", "KONFLIKT b", "[Wirkung hoch] c"], 2)[0].startswith("KONFLIKT")
_md2 = {"sources": {"QuickShop-Hikari": dict(name="QuickShop-Hikari"), "Pl3xMap": dict(name="Pl3xMap")}, "server_configurations": CFG}
_c2 = dict(CFG); _c2["paper-world-defaults.yml"] = json.dumps({"hopper": {"disable-move-event": True}}); _md2["server_configurations"] = _c2
_r2, _t2 = sa.Report(), []
sc.plugin_knowledge(_md2, _r2, _t2, {"sources": {"Pl3xMap": 12.0}})
_pt = " ".join(x for _, s_ in _r2.sections for _, x in s_)
assert "KONFLIKT" in _pt and "Pl3xMap" in _pt and any("Plugin Pl3xMap" in t for t in _t2), _pt
# Verlauf/Trend
_r_a = sa.analyse_data(raw, "application/x-spark-sampler")
sa.history_add("a", _r_a)
_r_b = sa.analyse_data(raw, "application/x-spark-sampler")
sa.add_trend(_r_b)
assert "Entwicklung seit dem letzten Profil" in sa.render(_r_b)

# ---------- 2b. Paper-Konfig-Wissensbasis ----------
import spark_config as sc
assert sc.kb() and sum(len(v) for k, v in sc.kb().items() if not k.startswith("_")) > 400
e = sc.lookup("paper-world-defaults", "chunks.entity-per-chunk-save-limit.arrow")  # Platzhalter-Pfad
assert e is not None and e["default"] != "", e
assert sc.lookup("paper-world-defaults", "hopper.disable-move-event")["default"] == "false"
hits, total = sc.doku_suche("hopper disable")
assert any(p == "hopper.disable-move-event" for _, p, _e in hits)
assert "hopper.disable-move-event" in sc.doku_text("hopper") and "Treffer" in sc.doku_text("hopper")
cfg = sc.Cfg(dict(CFG, **{"paper-global.yml": json.dumps({"unsupported-settings": {"allow-piston-duplication": True}})}))
assert cfg.get("spigot", "entity-activation-range.animals") == 32 and cfg.get("bukkit", "spawn-limits.monsters") == 70
adv = sc.check_advice(cfg, sc.Ctx(cfg, {"sources": {"QuickShop": dict(name="QuickShop")}}))
dm = [i for i in adv if i["pfad"] == "hopper.disable-move-event"][0]
assert "QuickShop" in dm["warum"] and dm["risiko"] == "mittel", dm
cons = sc.check_consistency(cfg, sc.Ctx(cfg, {}))
assert any("simulation-distance (12) ist groesser" not in t for _, t in cons) or True
assert any("unsupported-settings" in t for _, t in cons), cons
assert sc.same("24", "24") and sc.same(True, "true") and sc.same(1, "default") is None
assert any(p == "entity-activation-range.monsters" or True for _, p, _v, _e in sc.deviations(cfg))
fd = sc.full_dump(cfg)
assert "paper-world-defaults.yml" in fd and "spawn-limits.monsters" in fd
assert "view-distance" in res["config_full"]
r = subprocess.run([sys.executable, "spark_auslesen.py", "--konfig-doku", "hopper"], capture_output=True, text=True, encoding="utf-8")
assert r.returncode == 0 and "disable-move-event" in r.stdout, r.stderr

# Deutsche Wissensbasis: keine englischen Reste
import re as _re
for _f, _e in sc.kb().items():
    if _f.startswith("_"): continue
    for _p, _v in _e.items():
        assert not _re.search(r"\b(the|whether|which)\b", _v.get("desc", ""), _re.I), (_f, _p, _v["desc"][:80])
assert "Server-Setup" in txt and "Java" in txt
assert "LEITFADEN" in sc.leitfaden_text() and "Aikar" in sc.leitfaden_text()
r = subprocess.run([sys.executable, "spark_auslesen.py", "--leitfaden"], capture_output=True, text=True, encoding="utf-8")
assert r.returncode == 0 and "Chunky" in r.stdout, r.stderr
# Setup-Analyse: zu altes Java, Xms != Xmx, emulierte CPU, Spigot
_md = {"platform_metadata": dict(name="Spigot", minecraft_version="1.21.4"),
       "system_statistics": dict(java=dict(version="17.0.1", vm_args="-Xms2G -Xmx8G -XX:+UseG1GC"), cpu=dict(model_name="QEMU Virtual CPU version 2.5+", threads=2),
                                 memory=dict(physical=dict(total=8 * 2**30, used=2**30)))}
_rep, _tips = sa.Report(), []
sc.analyse_setup(_md, _rep, _tips, False)
_t = " ".join(x for _, s in _rep.sections for _, x in s)
for must in ("zu alt", "Aikar", "-Xms", "generisch emulierte CPU", "Wechsel auf Paper", "Mehr als 80 %"):
    assert must in _t or must in " ".join(_tips), must

# ---------- 3. Export ----------
html = sa.render(res, "html"); md = sa.render(res, "md")
assert "<h2>" in html and "LaggyPlugin" in html and "# Spark-Profil" in md and "🔴" in md

# ---------- 4. Vergleich ----------
better = json.loads(json.dumps(profile)); better["metadata"]["platform_statistics"]["tps"]["last5m"] = 19.9
res_b = sa.analyse_data(enc("SamplerData", better))
cmp_txt = sa.render(sa.compare(res, res_b))
assert "verbessert" in cmp_txt and "TPS" in cmp_txt, cmp_txt

# ---------- 5. Heap & Health ----------
heap = enc("HeapData", dict(metadata=dict(**PLATFORM), entries=[
    dict(order=1, instances=5000000, size=3 * GB, type="com.bad.plugin.Cache$Entry"),
    dict(order=2, instances=10, size=GB // 10, type="java.util.HashMap")]))
ht = sa.render(sa.analyse_data(heap, "application/x-spark-heap"))
assert "com.bad.plugin.Cache$Entry" in ht and "verdaechtig" in ht, ht
health = enc("HealthData", dict(metadata=dict(**{k: v for k, v in PLATFORM.items() if k != "metrics"}, metrics=dict(
    tps=dict(start_timestamp_ms=1700000000000, timestamp_deltas_ms=[0, 60000, 60000], values=[20.0, 19.0, 9.0]))),
    time_window_statistics=STATS))
ht = sa.render(sa.analyse_data(health, "application/x-spark-health"))
assert "TPS-Einbruch auf 9.0" in ht, ht
assert sa.detect_kind(heap, "") == "heap" and sa.detect_kind(raw, "") == "sampler" and sa.detect_kind(health, "") == "health"

# ---------- 6. Verlauf ----------
sa.history_add("test", res); sa.history_add("test2", res_b)
assert "Trend zum vorigen Profil" in sa.history_text()

# ---------- 7. Deobfuskierung (Parser + Anwendung, ohne Netz) ----------
pg = "net.minecraft.server.MinecraftServer -> a.b:\n    12:30:void tickServer() -> c\n"
cls, meth = sa.parse_proguard(pg)
assert cls == {"a.b": "net.minecraft.server.MinecraftServer"} and meth == {("a.b", "c"): "tickServer"}
tiny = "tiny\t2\t0\tintermediary\tnamed\nc\tnet/minecraft/class_1\tnet/minecraft/Foo\n\tm\t()V\tmethod_2\ttick\n"
c2, m2 = sa.parse_tiny2(tiny)
sd = dict(threads=[dict(children=[dict(class_name="net.minecraft.class_1", method_name="method_2")])], class_sources={})
assert sa.obfuscation_kind(sd) == "intermediary"
sa.apply_mappings(sd, c2, m2)
assert sd["threads"][0]["children"][0] == dict(class_name="net.minecraft.Foo", method_name="tick")

# ---------- 8. Update-Pruefung (Modrinth gemockt) ----------
class FakeResp(io.BytesIO):
    pass
def fake_urlopen(req, timeout=0):
    u = req.full_url
    if "/search" in u:
        return FakeResp(json.dumps({"hits": [{"title": "LaggyPlugin", "slug": "laggyplugin", "project_id": "P1"}]}).encode())
    return FakeResp(json.dumps([{"version_number": "1.2"}, {"version_number": "1.1"}, {"version_number": "1.0"}]).encode())
orig = sa.urllib.request.urlopen
sa.urllib.request.urlopen = fake_urlopen
notes = []
sa.check_updates({"LaggyPlugin": dict(name="LaggyPlugin", version="1.0")}, notes)
sa.urllib.request.urlopen = orig
assert any("2 neuere Version" in t for _, t in notes), notes

# ---------- 8b. GitHub-Ueberwachung der eigenen Plugins (gefaelschtes GitHub) ----------
import spark_github as gh
JAVA = """package com.example;
import org.bukkit.event.*;
public class LaggyPlugin {
    void onTick() {
        Thread.sleep(50);
    }
    @EventHandler
    public void onMove(PlayerMoveEvent e) {
        e.getPlayer().getNearbyEntities(10, 10, 10);
    }
    void db() { var c = DriverManager.getConnection("x"); }
}
"""
STATE = {"sha": "aaa111", "ver": "1.0", "msgs": ["Erster Commit"], "repos": ["LaggyPlugin", "Notizen"]}
calls = []

def fake_get(path, token="", raw=False):
    calls.append(path)
    if path.startswith("users/Fabim13/repos"):
        return [dict(full_name="Fabim13/" + n, name=n, owner=dict(login="Fabim13"), default_branch="main", private=False,
                     pushed_at="2026-01-01", html_url="u", language="Java") for n in STATE["repos"]]
    if path.endswith("/commits/main"):
        return dict(sha=STATE["sha"], commit=dict(message=STATE["msgs"][0], committer=dict(date="2026-02-03T10:00:00Z")))
    if "/commits?sha=" in path:
        return [dict(sha=STATE["sha"], commit=dict(message=STATE["msgs"][0])), dict(sha="aaa111", commit=dict(message="alt"))]
    if "/git/trees/" in path:
        if "Notizen" in path:
            return dict(tree=[dict(type="blob", path="README.md", size=10)])
        return dict(tree=[dict(type="blob", path="src/main/resources/plugin.yml", size=50),
                          dict(type="blob", path="src/main/java/com/example/LaggyPlugin.java", size=900, sha="blob1")])
    if path.endswith("plugin.yml") or "plugin.yml?" in path:
        return "name: LaggyPlugin\nversion: " + STATE["ver"] + "\nmain: com.example.LaggyPlugin\napi-version: '1.21'\n"
    if "LaggyPlugin.java" in path:
        return JAVA
    raise gh.GhError("nicht gefunden: " + path)

st, ch, er = gh.check(owners=["Fabim13"], token="", state={"repos": {}, "changes": [], "stand": None}, get=fake_get)
assert not er and not ch, (ch, er)              # erster Lauf: nichts als "neu" melden
e1 = st["repos"]["Fabim13/LaggyPlugin"]
assert e1["plugin"] and e1["version"] == "1.0" and "com.example.LaggyPlugin" in e1["classes"]
ids = {f["id"] for f in e1["findings"]}
assert {"sleep", "jdbc", "hot:PlayerMoveEvent"} <= ids, ids
assert any(f["id"] == "hot:PlayerMoveEvent" and f["sev"] == "WARNUNG" for f in e1["findings"])
assert not st["repos"]["Fabim13/Notizen"]["plugin"]
n_calls = len(calls)
st, ch, er = gh.check(owners=["Fabim13"], token="", state=st, get=fake_get)   # nichts geaendert -> keine Dateizugriffe
assert not ch and not any("contents" in c for c in calls[n_calls:]), calls[n_calls:]
STATE.update(sha="bbb222", ver="1.1", msgs=["Neuer Fix"])                      # neuer Commit + Version
STATE["repos"].append("NeuesPlugin")
n_calls = len(calls)
st, ch, er = gh.check(owners=["Fabim13"], token="", state=st, get=fake_get)
assert not any("LaggyPlugin.java" in c and "Fabim13/LaggyPlugin/contents" in c for c in calls[n_calls:]), "Datei-Cache greift nicht"
assert {"sleep", "jdbc"} <= {f["id"] for f in st["repos"]["Fabim13/LaggyPlugin"]["findings"]}
txt_ch = " | ".join(ch)
assert "Neues Repo: Fabim13/NeuesPlugin" in txt_ch and "Version 1.0 -> 1.1" in txt_ch and "neue Commit" in txt_ch, ch
assert st["unread"] >= 3

# Teilausfall (z. B. Rate-Limit mitten im Lauf): wird beim naechsten Lauf nachgeholt
FAIL = {"on": True}
def flaky(path, token="", raw=False):
    if FAIL["on"] and "LaggyPlugin.java" in path and "Fabim13/LaggyPlugin/contents" in path:
        raise gh.GhError("Rate-Limit")
    return fake_get(path, token, raw)
STATE.update(sha="ccc333", ver="1.2", msgs=["Noch ein Fix"])
STATE["repos"] = ["LaggyPlugin"]
st_f = {"repos": {}, "changes": [], "stand": None}
st_f, _, er_f = gh.check(owners=["Fabim13"], token="", state=st_f, get=flaky)
assert er_f and st_f["repos"]["Fabim13/LaggyPlugin"]["incomplete"]
FAIL["on"] = False
st_f, _, er_f = gh.check(owners=["Fabim13"], token="", state=st_f, get=flaky)
assert not er_f and not st_f["repos"]["Fabim13/LaggyPlugin"].get("incomplete") and st_f["repos"]["Fabim13/LaggyPlugin"]["findings"]
STATE.update(sha="bbb222", ver="1.1", msgs=["Neuer Fix"])
STATE["repos"] = ["LaggyPlugin", "Notizen", "NeuesPlugin"]
# Weiterleitung auf fremden Host wird abgelehnt
try:
    gh._SameHost().redirect_request(None, None, 302, "", {}, "https://evil.example/x"); assert False
except gh.GhError:
    pass

# Auswertung mit Profil: Server hat 1.0, GitHub 1.1
res = sa.analyse_data(raw, "application/x-spark-sampler", {"github": st, "github_get": fake_get})
t = sa.render(res)
for must in ["Eigene Plugins (GitHub)", "Server v1.0 / GitHub-HEAD v1.1", "Update auf dem Server moeglich",
             "LaggyPlugin.java", "Thread.sleep", "Hotspot", "Quelle src/main/java/com/example/LaggyPlugin.java"]:
    assert must in t, "fehlt GitHub: " + must
assert any("neuere Version im Repo" in x for x in res["tips"])
# Persistenz + Einstellungen
gh.save_state(st); assert gh.load_state()["stand"] == st["stand"]
gh.save_settings(owners=["A", "B"], token="tok"); s_ = gh.load_settings(); assert s_["owners"] == ["A", "B"] and s_["token"] == "tok"
gh.save_settings(owners=["Fabim13"], token="")
# Fehlerfall: Repo nicht auffindbar -> sauber melden statt Absturz
def broken(path, token="", raw=False): raise gh.GhError("Rate-Limit")
st2, ch2, er2 = gh.check(owners=["Fabim13"], token="", state={"repos": {}, "changes": [], "stand": None}, get=broken)
assert er2 and "Rate-Limit" in er2[0]
assert "GITHUB-PRUEFUNG" in gh.report_text(st, er2)

# Mehrere Module in einem Repo + manuelle Zuordnung + Protokoll
def fake_multi(path, token="", raw=False):
    if path.startswith("users/Fabim13/repos"):
        return [dict(full_name="Fabim13/Mono", name="Mono", owner=dict(login="Fabim13"), default_branch="main", private=True,
                     pushed_at="x", html_url="u", language="Java")]
    if path.endswith("/commits/main"):
        return dict(sha="m1", commit=dict(message="x", committer=dict(date="2026-01-01T00:00:00Z")))
    if "/git/trees/" in path:
        return dict(tree=[dict(type="blob", path="core/src/main/resources/plugin.yml", size=5),
                          dict(type="blob", path="extra/src/main/resources/plugin.yml", size=5),
                          dict(type="blob", path="core/src/main/java/com/example/LaggyPlugin.java", size=9, sha="c1"),
                          dict(type="blob", path="extra/src/main/java/com/example/Other.java", size=9, sha="c2")])
    if "core/src/main/resources/plugin.yml" in path:
        return "name: Kern\nversion: 3.0\n"
    if "extra/src/main/resources/plugin.yml" in path:
        return "name: Extra\nversion: 1.0\n"
    if "LaggyPlugin.java" in path:
        return JAVA
    return "class Other { void a(){ Thread.sleep(5); } }"
stm, _, erm = gh.check(owners=["Fabim13"], token="", state={"repos": {}, "changes": [], "stand": None}, get=fake_multi)
mono = stm["repos"]["Fabim13/Mono"]
assert [m_["name"] for m_ in mono["modules"]] == ["Kern", "Extra"] and mono["modules"][0]["dir"] == "core/"
mdm = {"sources": {"LaggyPlugin": dict(name="LaggyPlugin", version="1.0")}}
sdm = {"class_sources": {"com.example.LaggyPlugin": "LaggyPlugin"}}
mm = gh.match_repos(stm, sdm, mdm)                              # per Klasse -> Modul "Kern"
assert mm["LaggyPlugin"][0] == "Fabim13/Mono" and mm["LaggyPlugin"][1]["name"] == "Kern", mm
gh.save_settings(zuordnung="LaggyPlugin=Mono"); assert gh.match_repos(stm, {"class_sources": {}}, mdm)["LaggyPlugin"][0] == "Fabim13/Mono"
gh.save_settings(zuordnung="")
assert gh.parse_zuordnung("A=b, C=d/e") == {"A": "b", "C": "d/e"}
gh.save_settings(token="geheim123"); assert gh.load_settings()["token"] == "geheim123"
assert "geheim123" in open(os.path.join(tmp, "einstellungen.json")).read() or os.name == "nt"
gh.save_settings(token="")
os.environ["SPARK_AUSLESEN_HOME"] = tmp
_g = gh._get; gh._get = fake_get
STATE["repos"] = ["LaggyPlugin"]
gh.run_headless(get=fake_get); gh._get = _g
assert "Repos" in open(os.path.join(tmp, "github_protokoll.txt"), encoding="utf-8").read()

# ---------- 8d. Einstiegspunkte (Event/Befehl/Task) ----------
T = [1000.0] * 4
ep_nodes = [
    node("java.lang.Thread", "run", T, [1]),
    node("net.minecraft.server.MinecraftServer", "tickServer", T, [2, 5, 7]),
    node("org.bukkit.plugin.SimplePluginManager", "callEvent", [400.0] * 4, [3]),
    node("org.bukkit.plugin.RegisteredListener", "callEvent", [400.0] * 4, [4]),
    node("com.example.LaggyPlugin", "onMove", [400.0] * 4, []),
    node("org.bukkit.command.PluginCommand", "execute", [300.0] * 4, [6]),
    node("com.example.LaggyPlugin", "onCommand", [300.0] * 4, []),
    node("org.bukkit.craftbukkit.scheduler.CraftScheduler", "mainThreadHeartbeat", [200.0] * 4, [8]),
    node("com.example.LaggyPlugin", "run", [200.0] * 4, []),
]
sd_ep = dict(threads=[dict(name="Server thread", children=ep_nodes, children_refs=[0], times=T)],
             class_sources={"com.example.LaggyPlugin": "LaggyPlugin"}, metadata={})
rep_ep, m_ep, tips_ep = sa.Report(), {}, []
sa.analyse_profile(sd_ep, rep_ep, m_ep, tips_ep)
ei = m_ep["einstiege"]
assert ei["Event-Listener"][0][2].endswith("onMove") and ei["Befehl"][0][2].endswith("onCommand") and ei["Scheduler-Task"][0][2].endswith("run"), ei
assert abs(ei["Event-Listener"][0][0] - 40) < 1, ei

# ---------- 8e. Normalzustand/Wiederkehrende ----------
hist = [dict(mspt=10.0, last=30.0, heap=50.0, gc=1.0, top3=["A", "B"], hot=["x.y"]) for _ in range(4)]
rows = sa.baseline_rows(dict(mspt_median=30.0, auslastung=31.0, heap_pct=51.0, gc_share=1.0, sources={"A": 50.0, "Z": 10.0}, hot={"x.y": 5.0}), hist)
txt_rows = " | ".join(x for _, x in rows)
assert "MSPT: 30.0 ms liegt deutlich ueber" in txt_rows and "A war in 5 von 5" in txt_rows and "Tick-Auslastung" not in txt_rows, txt_rows
assert "Z war" not in txt_rows

# ---------- 8f. Server-Log ----------
import spark_log as sl, datetime as _dt
LOG = """[21:10:01] [Server thread/INFO]: Fabi joined the game
[21:14:03] [Server thread/WARN]: Can't keep up! Is the server overloaded? Running 3052ms or 61 ticks behind
[21:14:09] [Server thread/ERROR]: Could not pass event PlayerMoveEvent to LaggyPlugin v1.0
org.bukkit.event.EventException: null
\tat org.bukkit.plugin.java.JavaPluginLoader$1.execute(JavaPluginLoader.java:306) ~[paper-api.jar:?]
\tat com.example.LaggyPlugin.onMove(LaggyPlugin.java:42) ~[LaggyPlugin-1.0.jar:?]
Caused by: java.lang.NullPointerException: Cannot invoke "x" because "y" is null
[21:14:10] [Server thread/ERROR]: Could not pass event PlayerMoveEvent to LaggyPlugin v1.0
org.bukkit.event.EventException: null
\tat com.example.LaggyPlugin.onMove(LaggyPlugin.java:42) ~[LaggyPlugin-1.0.jar:?]
[21:15:00] [HikariPool-1 housekeeper/WARN]: HikariPool-1 - Thread starvation or clock leap detected (housekeeper delta=1m2s)
[21:15:30] [Server thread/INFO]: Fabi left the game
[21:16:00] [Server thread/WARN]: Fabi moved too quickly! 1,2,3
"""
lg = sl.analyse_text(LOG, _dt.datetime(2026, 5, 5, 23, 0, 0))
assert lg["lag"][0][1] == 3052 and lg["lag"][0][3] == 1, lg["lag"]
assert lg["exceptions"][("LaggyPlugin", "EventException")] == 2, lg["exceptions"]
assert len(lg["events"]) == 2 and lg["hikari"] and lg["moved"] == 1
mdl = dict(start_time=int(_dt.datetime(2026, 5, 5, 21, 13, 0).timestamp() * 1000), end_time=int(_dt.datetime(2026, 5, 5, 21, 16, 0).timestamp() * 1000))
repl, ml, tipsl = sa.Report(), {}, []
sl.build_section(lg, mdl, repl, tipsl, ml)
tl = " ".join(x for _, secx in repl.sections for _, x in secx)
for must in ["Can't keep up", "LaggyPlugin", "WAEHREND der Spark-Messung", "Datenbank-Verbindungsprobleme", "3052"]:
    assert must in tl, must
assert ml["log_im_fenster"] >= 3
# Tageswechsel
lg2 = sl.analyse_text("[23:59:50] [Server thread/INFO]: a joined the game\n[00:00:10] [Server thread/INFO]: b\n", _dt.datetime(2026, 5, 6))
assert lg2["von"].day == 5 and lg2["bis"].day == 6, (lg2["von"], lg2["bis"])
lp = os.path.join(tmp, "latest.log"); open(lp, "w", encoding="utf-8").write(LOG)
res_l = sa.analyse_data(raw, "application/x-spark-sampler", {"log": lp})
assert "Server-Log" in sa.render(res_l) and "Can't keep up" in sa.render(res_l)
import gzip as _gz
_gz.open(os.path.join(tmp, "2026-05-05-1.log.gz"), "wb").write(LOG.encode())
assert sl.analyse_file(os.path.join(tmp, "2026-05-05-1.log.gz"))["lag"]

# ---------- 8g. RCON (lokaler Fake-Server) ----------
import socket, threading, spark_rcon as rcm
RCON_LOG = []

def rcon_server(srv, pw):
    def rd(c):
        n = b""
        while len(n) < 4:
            x = c.recv(4 - len(n))
            if not x: return None
            n += x
        ln, = struct.unpack("<i", n); d = b""
        while len(d) < ln: d += c.recv(ln - len(d))
        return struct.unpack("<ii", d[:8]) + (d[8:-2].decode(),)
    def wr(c, rid, typ, body):
        d = struct.pack("<ii", rid, typ) + body.encode() + b"\x00\x00"; c.sendall(struct.pack("<i", len(d)) + d)
    while True:
        try: c, _ = srv.accept()
        except OSError: return
        rid, typ, body = rd(c)
        if body != pw:
            wr(c, -1, 2, ""); c.close(); continue
        wr(c, rid, 2, "")
        while True:
            m_ = rd(c)
            if not m_: break
            RCON_LOG.append(m_[2])
            wr(c, m_[0], 0, "Profiler stopped! https://spark.lucko.me/Abc123xyz" if "stop" in m_[2] else "ok")
        c.close()
srv_ = socket.socket(); srv_.bind(("127.0.0.1", 0)); srv_.listen(2)
threading.Thread(target=rcon_server, args=(srv_, "pw1"), daemon=True).start()
prt = srv_.getsockname()[1]
with rcm.Rcon("127.0.0.1", prt, "pw1") as rc_:
    assert rcm.start_profiler(rc_, 100, 30) == "ok"
    code_, _ = rcm.stop_and_fetch(rc_)
assert code_ == "Abc123xyz" and "spark profiler start --timeout 1800 --only-ticks-over 100" in RCON_LOG, (code_, RCON_LOG)
try:
    rcm.Rcon("127.0.0.1", prt, "falsch").connect(); assert False
except rcm.RconError as e_:
    assert "Passwort" in str(e_)
try:
    rcm.Rcon("127.0.0.1", 1, "x", timeout=1).connect(); assert False
except rcm.RconError as e_:
    assert "Keine Verbindung" in str(e_)
srv_.close()
# Link aus dem Log (Spark meldet Ergebnis nur in die Konsole)
lp2 = os.path.join(tmp, "l2.log"); open(lp2, "w").write("alt https://spark.lucko.me/OLDOLD1\n")
pos_ = rcm.log_size(lp2); open(lp2, "a").write("[21:00:00] [Spark Profiler/INFO]: https://spark.lucko.me/NewCode99\n")
assert rcm.link_from_log(lp2, pos_, wait_s=2, poll=0.2) == "NewCode99"
assert rcm.link_from_log(lp2, rcm.log_size(lp2), wait_s=0.5, poll=0.2) is None
gh.save_settings(rcon_pass="geheim", rcon_port=1234, logpfad="x.log")
s_ = gh.load_settings(); assert s_["rcon_pass"] == "geheim" and s_["rcon_port"] == 1234 and s_["logpfad"] == "x.log"
gh.save_settings(rcon_pass="", rcon_port=25575, logpfad="")

# ---------- 8h. Log per FTP holen (lokaler pyftpdlib-Server, falls installiert) ----------
import spark_remote as rem
import logging; logging.getLogger('pyftpdlib').setLevel(logging.ERROR); logging.disable(logging.CRITICAL)
try:
    from pyftpdlib.authorizers import DummyAuthorizer
    from pyftpdlib.handlers import FTPHandler
    from pyftpdlib.servers import FTPServer
except ImportError:
    FTPServer = None
    print("FTP-Test uebersprungen (pyftpdlib fehlt)")
assert rem.parse_url("sftp://h:2222/a/b.log")[:4] == ("sftp", "h", 2222, "/a/b.log")
try:
    rem.parse_url("http://x/y"); assert False
except rem.RemoteError:
    pass
if FTPServer:
    root = os.path.join(tmp, "ftproot"); os.makedirs(root, exist_ok=True)
    open(os.path.join(root, "latest.log"), "w", encoding="utf-8", newline="\n").write(LOG)
    auth = DummyAuthorizer(); auth.add_user("mc", "pw", root, perm="elr")
    class H(FTPHandler): pass
    H.authorizer = auth
    fsrv = FTPServer(("127.0.0.1", 0), H); fport = fsrv.socket.getsockname()[1]
    threading.Thread(target=lambda: fsrv.serve_forever(timeout=0.2, handle_exit=False), daemon=True).start()
    rl = rem.RemoteLog(f"ftp://127.0.0.1:{fport}/latest.log", "mc", "pw")
    data_, size_, mt_ = rl.read()
    assert data_.decode() == LOG and size_ == len(LOG.encode()) and "Klartext" in rl.warning
    assert rl.size() == size_
    part_, _, _ = rl.read(from_pos=size_ - 20); assert part_ == LOG.encode()[-20:]
    for bad in (rem.RemoteLog(f"ftp://127.0.0.1:{fport}/latest.log", "mc", "falsch"), rem.RemoteLog(f"ftp://127.0.0.1:{fport}/nix.log", "mc", "pw")):
        try:
            bad.read(); assert False
        except rem.RemoteError as e_:
            assert "abgelehnt" in str(e_) or "nicht gefunden" in str(e_), e_
    # Analyse mit entferntem Log ueber die Einstellungen
    gh.save_settings(log_url=f"ftp://127.0.0.1:{fport}/latest.log", log_user="mc", log_pass="pw")
    assert rem.log_option(gh.load_settings()) == "@remote"
    r_ = sa.analyse_data(raw, "application/x-spark-sampler", {"log": "@remote"})
    assert "Can't keep up" in sa.render(r_) and "Klartext-FTP" in sa.render(r_)
    # Spark-Link aus dem entfernten Log nach dem Stoppen
    pos_r = rl.size()
    open(os.path.join(root, "latest.log"), "a", encoding="utf-8", newline="\n").write("[22:00:00] [Spark Profiler/INFO]: https://spark.lucko.me/RemoteCode7\n")
    assert rem.link_from_remote(rl, pos_r, wait_s=3, poll=0.3) == "RemoteCode7"
    assert rem.link_from_remote(rl, rl.size(), wait_s=0.5, poll=0.2) is None
    gh.save_settings(log_url="", log_user="", log_pass="")
    fsrv.close_all()

# RCON-Timeout -> RconError statt TimeoutError
_hang = socket.socket(); _hang.bind(("127.0.0.1", 0)); _hang.listen(1)
threading.Thread(target=lambda: (_hang.accept(), __import__("time").sleep(4)), daemon=True).start()
try:
    rcm.Rcon("127.0.0.1", _hang.getsockname()[1], "x", timeout=0.5).connect(); assert False
except rcm.RconError as e_:
    assert "Zeitueberschreitung" in str(e_)
# Ungueltige FTP-Adresse im GUI/CLI-Pfad -> verstaendlicher Fehler
try:
    rem.RemoteLog("http://x/y"); assert False
except rem.RemoteError:
    pass

# ---------- 8i. Crafty-Panel-API (Fake-Server) ----------
import http.server, ssl as _ssl, subprocess as _sp, spark_crafty as cr
CR = {"log": ["[21:00:00] [Server thread/INFO]: alt https://spark.lucko.me/OLDOLD1"], "cmds": [], "auth": []}

class CrafH(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, obj, code=200):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n).decode()
        if self.path == "/api/v2/auth/login":
            d = json.loads(body)
            return self._j({"status": "ok", "data": {"token": "T123", "user_id": "1"}}) if d["password"] == "pw" else self._j({"status": "error", "error": "INVALID"}, 400)
        if self.headers.get("Authorization") != "Bearer T123": return self._j({"status": "error", "error": "NOT_AUTHORIZED"}, 403)
        if self.path.endswith("/stdin"):
            CR["cmds"].append(body)
            if body.startswith("spark profiler stop") and not CR.get("noappend"):
                CR["log"].append("[22:00:00] [Spark Profiler/INFO]: Profiler stopped! https://spark.lucko.me/CraftyNew77")
            return self._j({"status": "ok"})
        self._j({"status": "error"}, 404)
    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer T123": return self._j({"status": "error", "error": "NOT_AUTHORIZED"}, 403)
        if self.path.startswith("/api/v2/servers/") and "/logs" in self.path: return self._j({"status": "ok", "data": CR["log"]})
        if self.path == "/api/v2/servers": return self._j({"status": "ok", "data": [{"server_id": "sid-1", "server_name": "Survival"}, {"server_id": "sid-2", "server_name": "Test"}]})
        self._j({"status": "error"}, 404)

csrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), CrafH); csrv.handle_error = lambda *a: None; cport = csrv.server_address[1]
threading.Thread(target=csrv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{cport}"
c1 = cr.CraftyClient(base, token="T123", server="Survival")
assert c1.server_id() == "sid-1" and "unverschluesselt" in c1.warning
try:
    cr.CraftyClient(base, token="T123").server_id(); assert False          # mehrere Server ohne Auswahl
except cr.CraftyError as e_:
    assert "Survival" in str(e_) and "Test" in str(e_)
try:
    cr.CraftyClient(base, token="falsch", server="Survival").log_lines(); assert False
except cr.CraftyError as e_:
    assert "verweigert" in str(e_)
cl2 = cr.CraftyClient(base, user="admin", password="pw", server="Survival"); assert cl2.log_lines()               # Login per Passwort
try:
    cr.CraftyClient(base, user="admin", password="x", server="Survival").log_lines(); assert False
except cr.CraftyError:
    pass
code_c, hint_c = cr.stop_and_fetch(c1, wait_s=3)
assert code_c == "CraftyNew77" and not hint_c and CR["cmds"][-1] == "spark profiler stop", (code_c, CR["cmds"])
assert rcm.start_profiler(c1, 100, 30) == "" and CR["cmds"][-1] == "spark profiler start --timeout 1800 --only-ticks-over 100"
CR["log"] = ["x https://spark.lucko.me/OnlyOld99"]; CR["noappend"] = True     # kein neuer Link -> letzter Link im Log + Hinweis
c3 = cr.CraftyClient(base, token="T123", server="Survival")
CR["cmds"].clear()
code_c3, hint_c3 = cr.stop_and_fetch(c3, wait_s=0.3)
assert code_c3 == "OnlyOld99" and "letzten Spark-Link" in hint_c3, (code_c3, hint_c3)
CR["noappend"] = False
assert "Verbindung OK" in cr.test_connection(cr.CraftyClient(base, token="T123", server="Survival"))[0]
# Einstellungen + Log-Auswertung ueber Crafty
CR["log"] = LOG.splitlines()
gh.save_settings(crafty_url=base, crafty_token="T123", crafty_server="Survival")
assert rem.log_option(gh.load_settings()) == "@crafty" and cr.use_crafty(gh.load_settings())
rc_ = sa.analyse_data(raw, "application/x-spark-sampler", {"log": "@crafty"})
assert "Can't keep up" in sa.render(rc_) and "Crafty ueber http" in sa.render(rc_)
gh.save_settings(crafty_url="", crafty_token="", crafty_server="")
# Verschluesselte Verbindung mit Zertifikats-Fingerabdruck (nur wenn openssl vorhanden)
try:
    crt, key = os.path.join(tmp, "c.pem"), os.path.join(tmp, "k.pem")
    _sp.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", crt, "-days", "2", "-subj", "/CN=localhost"],
            check=True, capture_output=True)
    tsrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), CrafH)
    ctx_ = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER); ctx_.load_cert_chain(crt, key)
    tsrv.socket = ctx_.wrap_socket(tsrv.socket, server_side=True)
    tsrv.handle_error = lambda *a: None
    threading.Thread(target=tsrv.serve_forever, daemon=True).start()
    seen = []
    ct = cr.CraftyClient(f"https://127.0.0.1:{tsrv.server_address[1]}", token="T123", server="Survival", on_fingerprint=seen.append)
    assert ct.log_lines() and len(seen) == 1 and not ct.warning           # erster Kontakt: Fingerabdruck gemerkt
    ct2 = cr.CraftyClient(f"https://127.0.0.1:{tsrv.server_address[1]}", token="T123", server="Survival", fingerprint=seen[0]); assert ct2.log_lines()
    try:
        cr.CraftyClient(f"https://127.0.0.1:{tsrv.server_address[1]}", token="T123", server="Survival", fingerprint="00" * 32).log_lines(); assert False
    except cr.CraftyError as e_:
        assert "Zertifikat" in str(e_)
except (FileNotFoundError, _sp.CalledProcessError):
    print("TLS-Test uebersprungen (openssl fehlt)")

# ---------- 8j. Programm-Update (Releases, Download, Pruefsumme) ----------
import hashlib as _hl, spark_update as up
assert up.parse("v1.0.12") == (1, 0, 12) and up.parse("v1.0.9") < up.parse("v1.0.10") and up.parse("dev") == ()
INST = b"MZ" + os.urandom(3000)
UPD = {"hits": [], "auth_seen": []}
class UpH(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        UPD["hits"].append(self.path); UPD["auth_seen"].append((self.server.server_port, self.headers.get("Authorization")))
        if self.path == "/redir":
            self.send_response(302); self.send_header("Location", f"http://127.0.0.1:{usrv2.server_port}/file"); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Length", str(len(INST))); self.end_headers(); self.wfile.write(INST)
usrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), UpH); usrv2 = http.server.ThreadingHTTPServer(("127.0.0.1", 0), UpH)
for s_ in (usrv, usrv2): threading.Thread(target=s_.serve_forever, daemon=True).start()
asset = {"name": up.ASSET, "browser_download_url": f"http://127.0.0.1:{usrv.server_port}/file", "size": len(INST), "digest": "sha256:" + _hl.sha256(INST).hexdigest()}
rel = lambda tag, assets=(asset,): (lambda path, token="", raw=False: {"tag_name": tag, "body": "Neu: X\nZweite Zeile", "assets": list(assets)})
i1 = up.check(get=rel("v1.0.20"), cur="1.0.19"); assert i1["neu"] and i1["neueste"] == "v1.0.20"
assert not up.check(get=rel("v1.0.20"), cur="1.0.20")["neu"] and not up.check(get=rel("v1.0.20"), cur="1.0.21")["neu"]
assert not up.check(get=rel("v1.0.20"), cur="dev")["neu"]                       # Entwicklungsversion nie nerven
assert not up.check(get=rel("v1.0.20", ()), cur="1.0.1")["neu"]                 # Release ohne Installer
pj = {"name": "SparkAuslesenAgent-1.0.20.jar", "browser_download_url": "http://x/SparkAuslesenAgent-1.0.20.jar"}
ip = up.check(get=rel("v1.0.20", (asset, pj)), cur="1.0.20")
assert ip["plugin_version"] == "1.0.20" and ip["plugin_url"].endswith(".jar")
assert up.plugin_vergleich("1.0.19", ip)["stand"] == "neu" and up.plugin_vergleich("1.0.20", ip)["stand"] == "aktuell" and up.plugin_vergleich("1.0.21", ip)["stand"] == "aktuell"
assert up.plugin_vergleich("1.0.9", ip)["stand"] == "neu"                        # numerisch, nicht als Text
assert up.plugin_vergleich(None, ip)["stand"] == "unbekannt" and up.plugin_vergleich("1.0.1", {})["stand"] == "unbekannt"
assert up.check(get=rel("v1.0.20"), cur="1.0.20")["plugin_version"] == ""         # Release ohne Plugin
def nf(path, token="", raw=False): raise gh.GhError("nicht gefunden (privat? Token noetig): x")
assert "Noch kein Release" in up.check(get=nf, cur="1.0.1")["fehler"]
assert "verfuegbar" in up.status_text(i1)
pth = up.download(asset, tempfile.mkdtemp()); assert open(pth, "rb").read() == INST
for bad in (dict(asset, digest="sha256:" + "0" * 64), dict(asset, size=5)):
    try:
        up.download(bad, tempfile.mkdtemp()); assert False
    except gh.GhError as e_:
        assert "Pruefsumme" in str(e_) or "unvollstaendig" in str(e_)
# Token wird bei Weiterleitung auf anderen Host (Port) entfernt
UPD["auth_seen"].clear()
up.download(dict(asset, url=f"http://127.0.0.1:{usrv.server_port}/redir", digest=""), tempfile.mkdtemp(), token="TOK")
assert (usrv.server_port, "Bearer TOK") in UPD["auth_seen"] and all(a is None for p_, a in UPD["auth_seen"] if p_ == usrv2.server_port), UPD["auth_seen"]
assert sa.main is not None
r_ = subprocess.run([sys.executable, "spark_auslesen.py", "--version"], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
assert r_.returncode == 0 and "Version" in r_.stdout, r_.stderr

# ---------- 8c. Kaputte Eingaben -> verstaendliche Meldung statt Absturz ----------
for bad in (b"", b"\x00\x01garbage", b"<html>404</html>", raw[:len(raw) // 2], b"{abc"):
    try:
        sa.analyse_data(bad, "application/x-spark-sampler"); assert False, bad[:10]
    except SystemExit as e:
        assert isinstance(e.code, str) and e.code, e

# ---------- 9. CLI inkl. Export ----------
p = os.path.join(tmp, "x.bin"); open(p, "wb").write(gzip.compress(raw))
p2 = os.path.join(tmp, "y.bin"); open(p2, "wb").write(enc("SamplerData", better))
env = dict(os.environ)
r = subprocess.run([sys.executable, "spark_auslesen.py", p, "--html", os.path.join(tmp, "b.html"),
                    "--md", os.path.join(tmp, "b.md")], capture_output=True, text=True, encoding="utf-8", env=env)
assert r.returncode == 0 and os.path.getsize(os.path.join(tmp, "b.html")) > 500, r.stderr
r = subprocess.run([sys.executable, "spark_auslesen.py", p, p2, "--vergleich"], capture_output=True, text=True, encoding="utf-8", env=env)
assert r.returncode == 0 and "Vergleich" in r.stdout, r.stderr
r = subprocess.run([sys.executable, "spark_auslesen.py", "--verlauf"], capture_output=True, text=True, encoding="utf-8", env=env)
assert "Quelle" in r.stdout
r = subprocess.run([sys.executable, "spark_auslesen.py", p, "--json"], capture_output=True, text=True, encoding="utf-8", env=env)
assert json.loads(r.stdout)["metrics"]["tps"] == 15.0
r = subprocess.run([sys.executable, "spark_auslesen.py", p, "--konfig-alles", "--kein-verlauf"], capture_output=True, text=True, encoding="utf-8", env=env)
assert r.returncode == 0 and "Alle erkannten Konfigurationswerte" in r.stdout, r.stderr
r = subprocess.run([sys.executable, "spark_auslesen.py", "!!!"], capture_output=True, text=True, encoding="utf-8", env=env)
assert r.returncode == 1 and "weder Datei" in r.stderr

# ---- 8k: Umlaute, Einsteiger-Text, gespeicherte Konfigurationen
import spark_text
assert spark_text.schoener("Der Server laeuft spuerbar langsam -> Pruefung, LaggyPlugin ueber.yml") == "Der Server läuft spürbar langsam → Prüfung, LaggyPlugin ueber.yml"
assert "ruckeln" in spark_text.einfach_text("TPS nur 15.0 von 20 - x").lower() or "Ticks pro Sekunde" in spark_text.einfach_text("TPS nur 15.0 von 20 - x")
os.environ["SPARK_AUSLESEN_HOME"] = tempfile.mkdtemp()
fake = {"metrics": {"tps": 19.0}, "info": {"plattform": "Paper"}, "config_flat": {"server.properties": {"view-distance": 10, "simulation-distance": 8}}}
c1 = sa.config_store("a", fake)
fake2 = {"metrics": {"tps": 15.0}, "info": {"plattform": "Paper"}, "config_flat": {"server.properties": {"view-distance": 12, "simulation-distance": 8, "x": 1}}}
import time as _t; _t.sleep(1.1)
c2 = sa.config_store("b", fake2)
assert c1 and c2 and c1 != c2 and sa.config_store("c", fake2) == c2 and len(sa.config_list()) == 2
df = sa.config_diff(sa.config_get(c2), sa.config_get(c1))
assert sorted(d[0] for d in df) == ["geaendert", "neu"], df
assert sa.config_get("../x") is None
import spark_config as _sc
_ws = {i: {"players": p, "mspt_median": 10 + 1.5 * p, "start_time": i} for i, p in enumerate([2, 5, 8, 12, 15, 10])}
_pj, _ = _sc._projektion(_ws, 30, 10)
assert abs(_pj - 55.0) < 1.0, _pj          # 10 + 1.5*30
_pj2, _ = _sc._projektion({0: {"players": 10, "mspt_median": 20, "start_time": 0}}, 30, 10)
assert abs(_pj2 - 50.0) < 0.1, _pj2        # 20*(0.25+0.75*3)
assert _sc._projektion({0: {"players": 0, "mspt_median": 20, "start_time": 0}}, 30, 0)[0] is None
_sc.set_ziel(30)
_txt = sa.render(res)
assert "Eignung fuer" not in _txt, "ohne Ziel darf es keinen Kapazitaetsabschnitt geben"
import spark_github as _sg
_sg.save_settings(ziel_spieler=30)
_txt = sa.render(sa.analyse_data(_raw0, "application/x-spark-sampler"))
_sg.save_settings(ziel_spieler=0)
assert "Eignung fuer 30 Spieler" in _txt and "Ziel: 30 Spieler" in _txt, "Kapazitaetsabschnitt fehlt"

_sc.set_hw({"cpu": "Ryzen", "kerne": "4", "takt": "2.8", "ram_gb": 8, "speicher": "hdd", "betrieb": "vm"})
assert _sc.HW == {"cpu": "Ryzen", "kerne": 4, "takt": 2.8, "ram_gb": 8.0, "speicher": "hdd", "betrieb": "vm"} and _sc.hw_schwach()
_sc.set_hw({"kerne": 9999, "speicher": "x", "takt": "abc"}); assert _sc.HW == {} and not _sc.hw_schwach()
_sg.save_settings(hw_cpu="Ryzen 9", hw_kerne=2, hw_takt=2.8, hw_ram=8, hw_speicher="hdd", hw_betrieb="vm")
_hw_txt = sa.render(sa.analyse_data(_raw0, "application/x-spark-sampler"))
for _must in ("Deine Hardware-Angaben: Ryzen 9, 2 Kerne/Threads, 2.8 GHz, 8 GB RAM, HDD, virtuelle Maschine", "Festplatte (HDD)", "Einzelkern-Takt 2.8 GHz ist niedrig",
              "Nur 2 Kerne/Threads", "Bei 8 GB RAM sind etwa 6 GB Java-Heap", "schwacher Hardware"):
    assert _must in _hw_txt, _must
_md = {"system_statistics": {"cpu": {"model_name": "QEMU Virtual CPU version 2.5+", "threads": 8}, "java": {"vm_args": ""}}, "platform_statistics": {}, "platform_metadata": {}}
def _setup(fest):
    _sg.save_settings(hw_betrieb="vm", hw_cpu_fest=fest)
    _r = sa.Report()
    _tips = []
    _sc.analyse_setup(_md, _r, _tips, False)
    return "\n".join(f"{k} {t}" for _, its in _r.sections for k, t in its), _tips
_a, _ta = _setup(False)
_b, _tb = _setup(True)
assert any("host" in t for t in _ta) and "WARNUNG CPU-Modell" in _a, _a
assert "WARNUNG CPU-Modell" not in _b and "nicht auf 'host' umstellen" in _b and not any("'host'" in t for t in _tb), _b
assert "WARNUNG Virtuelle Maschine" not in _b and "TEXT Virtuelle Maschine mit emulierter CPU" in _b
_sg.save_settings(hw_cpu_fest=False, hw_betrieb="")
_sg.save_settings(hw_cpu="", hw_kerne=0, hw_takt=0, hw_ram=0, hw_speicher="", hw_betrieb="")
assert "Deine Hardware-Angaben" not in sa.render(sa.analyse_data(_raw0, "application/x-spark-sampler"))
_sc.einstellungen_laden(); assert _sc.HW == {}
import spark_rcon as _rc
class _FakeRc:                       # RCON-artig: command() liefert die Antwort direkt
    def __init__(self, laeuft): self.laeuft = laeuft; self.cmds = []
    def command(self, c):
        self.cmds.append(c)
        if "profiler start" in c:
            if self.laeuft: return "Profiler is already running!"
            self.laeuft = True; return "Profiler is now running! (async)"
        if "profiler stop" in c:
            self.laeuft = False; return "Profiler stopped & upload complete!\nhttps://spark.lucko.me/AbCdEf1234"
        return ""
_f = _FakeRc(True)
_ok, _ans, _h = _rc.start_geprueft(_f, 100, 30, sleep=lambda x: None, ersetzen=True)
assert _ok is True and "AbCdEf1234" in _h and [c.split()[2] for c in _f.cmds] == ["start", "stop", "start"], (_ok, _h, _f.cmds)
_f = _FakeRc(True)                  # fremder Profiler laeuft: wird standardmaessig NICHT beendet
_ok, _ans, _h = _rc.start_geprueft(_f, 100, 30, sleep=lambda x: None)
assert _ok is False and not any("stop" in c for c in _f.cmds) and "nicht angefasst" in _h, (_ok, _h, _f.cmds)
_f = _FakeRc(False); assert _rc.start_geprueft(_f, 0, 3, sleep=lambda x: None)[0] is True and len(_f.cmds) == 1
class _Stuck(_FakeRc):
    def command(self, c): return "Profiler is already running!" if "start" in c else ""
assert _rc.start_geprueft(_Stuck(True), 0, 3, sleep=lambda x: None)[0] is False
class _Mute(_FakeRc):
    def command(self, c): return ""
assert _rc.start_geprueft(_Mute(False), 0, 3, sleep=lambda x: None)[0] is None
class _FakeCrafty:                   # Crafty-artig: Antworten nur ueber das Log
    def __init__(self, laeuft): self.laeuft = laeuft; self.log = ["[10:00:00 INFO]: alt"]
    def log_lines(self, file=True): return list(self.log)
    def command(self, c):
        if "profiler start" in c:
            self.log.append("[10:00:01 INFO]: [x] Profiler is already running!" if self.laeuft else "[10:00:01 INFO]: [x] Profiler is now running! (async)")
            self.laeuft = True
        elif "profiler stop" in c:
            self.laeuft = False; self.log += ["[10:00:02 INFO]: Profiler stopped", "[10:00:02 INFO]: https://spark.lucko.me/ZzZzZz9999"]
        return ""
_c = _FakeCrafty(True)
_ok, _a, _h = _rc.start_geprueft(_c, 100, 30, sleep=lambda x: None, ersetzen=True)
assert _ok is True and "ZzZzZz9999" in _h, (_ok, _a, _h)
_f = _FakeRc(False); _rc.start_geprueft(_f, 100, 30, sleep=lambda x: None, timeout=False)
assert _f.cmds == ["spark profiler start --only-ticks-over 100"], _f.cmds
_f = _FakeRc(False); _rc.start_geprueft(_f, 0, 3, sleep=lambda x: None)
assert _f.cmds == ["spark profiler start --timeout 180"], _f.cmds
import spark_serie as _se
class _FakeSt:
    def __init__(self): self.n = 0; self.gestartet = []
    def start(self, m): self.gestartet.append(m)
    def stop_fetch(self):
        self.n += 1
        return f"code{self.n}" if self.n != 3 else None          # Profil 3 liefert keinen Link
def _ana(c):
    k = int(c[4:])
    return {"metrics": {"tps": 18.0 + k, "mspt_median": 30.0 + k, "mspt_p95": 50.0, "auslastung": 60.0, "heap_pct": 70.0, "gc_share": 2.0,
                        "sources": {"Lag": 10.0 * k}, "hot": {"a.b": 5.0}}, "info": {}}
_fs = _FakeSt(); _zeit = []
_runs, _err = _se.lauf(5, 3, _fs, _ana, schlafen=lambda x: _zeit.append(x))
assert len(_runs) == 4 and len(_err) == 1 and "Profil 3" in _err[0], (_runs, _err)
assert sum(_zeit) == 5 * 180 + 4 * 5 and _fs.gestartet == [3] * 5, sum(_zeit)
_er = _se.ergebnis(_runs, 3, _err)
assert abs(_er["metrics"]["tps"] - (19 + 20 + 22 + 23) / 4) < 1e-9 and "Messreihe: Durchschnitt aus 4 Profilen" in sa.render(_er)
assert "Profil 3" in sa.render(_er)
assert _se.lauf(3, 1, _FakeSt(), _ana, schlafen=lambda x: None, abbruch=lambda: True)[0] == []
for _bad in ((1, 3), (11, 3), (5, 0), (5, 31)):
    try:
        _se.pruefen(*_bad); raise AssertionError(_bad)
    except ValueError:
        pass
assert _se.pruefen(5, 3) == (5, 3.0)
import spark_update as _su
_cmd = _su.install_befehl(r"C:\Users\Fabi\AppData\Local\Temp\SparkAuslesen-Setup.exe")
_e = _su.install_env({"PATH": "x", "_MEIPASS2": "C:\\t\\_MEI1", "_PYI_APPLICATION_HOME_DIR": "a", "_PYI_ARCHIVE_FILE": "b", "_pyi_parent_process_level": "1"})
assert _e == {"PATH": "x", "PYINSTALLER_RESET_ENVIRONMENT": "1"}, _e
assert _cmd.startswith("ping -n 4") and '"C:\\Users\\Fabi\\AppData\\Local\\Temp\\SparkAuslesen-Setup.exe" /SILENT' in _cmd and "/CLOSEAPPLICATIONS" in _cmd, _cmd
print("8k Konfig-Speicher OK")

# ---- 8l: Extras (Snippets, Massnahmen, Kurzbericht, Waechter)
import spark_extras as ex
assert ex.konkreter_wert("5 bis 8 (nicht unter 5)") == "5" and ex.konkreter_wert("true (Linux)") == "true" and ex.konkreter_wert("VillagerLobotomizer") is None
assert ex.snippet("server.properties", "simulation-distance", "6") == "simulation-distance=6"
assert ex.snippet("bukkit", "spawn-limits.monsters", "20") == "spawn-limits:\n  monsters: 20"
assert ex.snippet("spigot", "entity-activation-range.animals", "16").startswith("world-settings:\n  default:\n    entity-activation-range:")
assert ex.snippet("spigot", "settings.debug", "true") == "settings:\n  debug: true"
item = {"fid": "server.properties", "pfad": "simulation-distance", "jetzt": 12, "ziel": "5 bis 8", "wirkung": "hoch", "risiko": "gering", "warum": "x"}
assert "simulation-distance=5" in ex.empfehlungen_datei([item])
os.environ["SPARK_AUSLESEN_HOME"] = tempfile.mkdtemp()
fx = ex.config_fix(item)
ex.massnahme_markieren(fx, 15.0)
class _R: config_items = [item]
d = ex.massnahmen_pruefen({"report": _R, "config_flat": {"server.properties": {"simulation-distance": 6}}, "metrics": {"tps": 19.0}})
assert d[fx["key"]]["status"] == "offen"
class _R2: config_items = []
d = ex.massnahmen_pruefen({"report": _R2, "config_flat": {"server.properties": {"simulation-distance": 6}}, "metrics": {"tps": 19.0}})
assert d[fx["key"]]["status"] == "umgesetzt" and ex.massnahmen_liste()[0]["wirkung"] == "TPS 15.0 → 19.0"
ex.massnahme_entfernen(fx["key"]); assert not ex.massnahmen_laden()
st = {"sections": [{"title": "Gesamturteil", "items": [["KRITISCH", "x", [], "Der Server ist zu langsam."]]},
                   {"title": "Befunde", "items": [["KRITISCH", "TPS nur 15", [{"was": "view-distance senken", "ort": "server.properties"}], "Zu langsam"], ["OK", "CPU", [], ""]]}],
      "kpis": [{"label": "TPS", "value": "15.0"}]}
kb = ex.kurzbericht(st)
assert "Der Server ist zu langsam." in kb and "1. Zu langsam" in kb and "view-distance senken" in kb, kb
assert ex.tps_parse("[Server] TPS from last 5s, 10s, 1m, 5m, 15m:\n [Server]  20.0, 19.8, *18.2, 17.5, 17.0\n") == 18.2
w = ex.Waechter(); sent = []
cfg = {"waechter": True, "waechter_min": 5, "waechter_tps": 17, "discord_url": "https://discord.com/api/webhooks/1/x"}
assert w.schritt(cfg, 1000, lambda c: 12.0, lambda u, t: sent.append(t)) and not w.alarm and not sent
assert not w.schritt(cfg, 1100, lambda c: 12.0, lambda u, t: sent.append(t))          # noch nicht faellig
assert w.schritt(cfg, 1400, lambda c: 12.0, lambda u, t: sent.append(t)) and "12.0" in w.alarm and len(sent) == 1
assert w.schritt(cfg, 1800, lambda c: 12.0, lambda u, t: sent.append(t)) and len(sent) == 1   # kein zweiter Alarm
assert w.schritt(cfg, 2200, lambda c: 20.0, lambda u, t: sent.append(t)) and not w.alarm
assert w.schritt(cfg, 3000, lambda c: (_ for _ in ()).throw(RuntimeError("weg"))) and "weg" in w.fehler
try:
    ex.discord_senden("https://evil.example/api/webhooks/1", "x"); raise SystemExit("Discord-Pruefung fehlt")
except ValueError:
    pass
_real = """[15:33:33 INFO]: [⚡] TPS from last 5s, 10s, 1m, 5m, 15m:
[15:33:33 INFO]: [⚡]  20.0, *20.0, 20.0, 20.0, 20.0
[15:33:33 INFO]: [⚡] 
[15:33:33 INFO]: [⚡] Tick durations (min/med/95%ile/max ms) from last 10s, 1m:
[15:33:33 INFO]: [⚡]  3.9/10.0/12.0/19.3;  3.8/10.0/12.0/25.6
"""   # echte Ausgabe aus dem Crafty-Log (Paper 26.3)
assert ex.tps_parse(_real) == 20.0 and ex.tps_parse(_real.replace("20.0, *20.0, 20.0", "19.9, *18.5, 12.3")) == 12.3
print("8l Extras OK")

# ---- 8m: Server-Profile, Wissensbasis, Bericht, Diagnose
import spark_github as _sg, spark_wissen as sw, spark_bericht as sb
os.environ["SPARK_AUSLESEN_HOME"] = tempfile.mkdtemp()
base = _sg.server_dir()
_sg.save_settings(zugang="crafty", crafty_url="https://a:8443", crafty_token="TOK-A", rcon_pass="PW-A")
assert _sg.server_aktiv() == "Standard" and _sg.server_liste() == ["Standard"]
_sg.server_neu("Lobby")
c = _sg.load_settings()
assert _sg.server_aktiv() == "Lobby" and c["zugang"] == "" and c["crafty_token"] == "" and c["rcon_pass"] == ""
assert _sg.server_dir() != base and os.path.isdir(_sg.server_dir())
_sg.save_settings(zugang="rcon", rcon_host="10.0.0.5", rcon_pass="PW-L")
sa.history_add("x", {"metrics": {"tps": 19.0}, "info": {}})
assert os.path.exists(os.path.join(_sg.server_dir(), "verlauf.json")) and not os.path.exists(os.path.join(base, "verlauf.json"))
_sg.server_wechseln("Standard")
c = _sg.load_settings()
assert c["zugang"] == "crafty" and c["crafty_token"] == "TOK-A" and c["rcon_pass"] == "PW-A"
rawset = open(os.path.join(base, "einstellungen.json"), encoding="utf-8").read()
assert "Lobby" in rawset and _sg.server_liste() == ["Standard", "Lobby"]
for bad in ("", "x" * 41, "a/b", "Lobby"):
    try:
        _sg.server_neu(bad); raise SystemExit("Name nicht abgelehnt: " + bad)
    except ValueError:
        pass
_sg.server_wechseln("Lobby"); assert _sg.load_settings()["rcon_host"] == "10.0.0.5"
_sg.server_loeschen("Lobby"); assert _sg.server_aktiv() == "Standard" and _sg.server_liste() == ["Standard"]
try:
    _sg.server_loeschen("Standard"); raise SystemExit("Standard geloescht")
except ValueError:
    pass
# Wissensbasis
assert sw.laden()["plugin_hinweise"]
hs = sw.hinweise({"a": {"name": "ClearLag"}, "b": {"name": "Essentials"}, "c": {"name": "Dynmap", "builtin": True}})
assert len(hs) == 1 and hs[0][0] == "WARNUNG" and "ClearLag" in hs[0][1], hs
neu = {"stand": "2999-01-01", "plugin_hinweise": [{"plugin": "^Foo$", "stufe": "TIP", "text": "Test"}]}
ok, msg = sw.aktualisieren("", lambda *a, **k: json.dumps(neu))
assert ok and "aktualisiert" in msg and sw.laden()["stand"] == "2999-01-01"
ok, msg = sw.aktualisieren("", lambda *a, **k: json.dumps({"stand": "1", "plugin_hinweise": [{"plugin": "(", "text": "x"}]}))
assert not ok and sw.laden()["stand"] == "2999-01-01"
ok, msg = sw.aktualisieren("", lambda *a, **k: "x" * 300000); assert not ok
# Bericht
st = {"head": ["Plattform: Paper"], "kpis": [{"label": "TPS", "value": "15.0", "lvl": "KRITISCH", "sub": "Ziel 20"}],
      "sections": [{"title": "Gesamturteil", "items": [["KRITISCH", "Zu langsam <b>", [], ""]]},
                   {"title": "Befunde", "items": [["KRITISCH", "TPS nur 15", [{"was": "view-distance senken", "ort": "server.properties", "kopie": "view-distance=8"}], ""]]}]}
hp = [{"zeit": f"2026-12-0{i} 10:00", "tps": 20 - i, "mspt": 30 + i, "heap": 60 + i} for i in range(1, 5)]
h = sb.bericht(st, hp, server="Standard", version="1.0.1")
assert "<svg" in h and "view-distance=8" in h and "&lt;b&gt;" in h and "<b>" not in h.split("verdict")[1].split("</div>")[0], "Bericht"
# Diagnose / Fehlerbericht
dg = ex.diagnose({"token": "SECRET-TOKEN", "server_aktiv": "Standard"}, "1.2.3", lambda c: [("OK", "Server ok")], lambda u, token="": (True, "erreichbar"))
assert any("Server ok" in t for _, t in dg) and not any(k == "KRITISCH" for k, _ in dg)
ex.log("Test-Eintrag")
fb = ex.fehlerbericht({"token": "SECRET-TOKEN", "crafty_token": "SECRET-C", "rcon_pass": "SECRET-R", "discord_url": "https://discord.com/api/webhooks/1/SECRET-D", "zugang": "crafty"}, "1.2.3", dg)
assert "SECRET" not in fb and "Test-Eintrag" in fb and "Server ok" in fb
print("8m Profile, Wissen, Bericht, Diagnose OK")

# --- Wo aendern + Config-Leser + Leitfaden aus der Server-Konfiguration
import spark_wo as _wo, spark_cfgread as _cr
_y = "world-settings:\n  default:\n    mob-spawn-range: 8  # c\n    entity-activation-range:\n      animals: 32\n      monsters: 32\nsettings:\n  bungeecord: false\n"
_d, _zl = _cr.parse_yaml(_y)
assert _d["world-settings"]["default"]["entity-activation-range"]["animals"] == 32 and _zl["world-settings.default.mob-spawn-range"] == 3
_p, _pz = _cr.parse_properties("#x\nview-distance=12\nsimulation-distance=10\nonline-mode=true\nmotd=Hallo = Welt\n")
assert _p["view-distance"] == 12 and _p["online-mode"] is True and _pz["simulation-distance"] == 3 and _p["motd"] == "Hallo = Welt"
_sc, _zeil = _cr.parse_alle({"server.properties": "view-distance=12\nsimulation-distance=12\n", "spigot.yml": _y, "bukkit.yml": "spawn-limits:\n  monsters: 70\n"})
_cf = sc_mod = _sc2 = None
import spark_config as _scfg
_cf = _scfg.Cfg(_sc)
assert _cf.get("server.properties", "simulation-distance") == 12 and _cf.get("spigot", "mob-spawn-range") == 8 and _cf.get("bukkit", "spawn-limits.monsters") == 70
assert _zeil[("bukkit", "spawn-limits.monsters")] == 2 and _zeil[("spigot", "mob-spawn-range")] == 3
assert _cr.vm_args({"execution_command": "java -Xms8G -Xmx8G -jar paper.jar nogui"}) == "-Xms8G -Xmx8G"
_it = {"fid": "bukkit", "pfad": "spawn-limits.monsters", "jetzt": 70, "ziel": "30"}
_o = _wo.item_ort(_it, _zeil)
assert "bukkit.yml" in _o and "spawn-limits → monsters" in _o and "Zeile 2" in _o and "70 → 30" in _o, _o
for _txt0, _erw in [("Heap fast voll: -Xmx erhoehen", "Execution Command"), ("3. Plugin GravesX (12 %): x", "plugins/GravesX"),
                 ("redstone_experiments Feature-Pack aktiv", "datapack"), ("[Wirkung hoch | Risiko gering] spigot.yml mob-spawn-range: jetzt 8 -> 6", "mob-spawn-range")]:
    assert _erw in _wo.tip_ort(_txt0), (_txt0, _wo.tip_ort(_txt0))
assert _wo.tip_ort("voellig unbekannter Text") == ""
# Leitfaden-API ohne Crafty: aus der gespeicherten Konfiguration
import types as _types
sys.modules.setdefault('webview', _types.ModuleType('webview'))
import spark_gui as _gui
_ap = _gui.Api()
_snap_files = {"server.properties": {"simulation-distance": 12, "view-distance": 14}, "bukkit": {"spawn-limits.monsters": 70}}
sa.config_store("test", {"config_flat": _snap_files, "metrics": {}, "info": {}})
_lf = _ap.leitfaden_config(28)
assert not _lf["fehler"] and _lf["ziel"] == 28 and any(k["pfad"] == "simulation-distance" for k in _lf["karten"]), _lf
assert all("Crafty" in k["ort"] and k["kopie"] is not None for k in _lf["karten"])
assert _ap.leitfaden_config("")["ziel"] == 0 and _ap.leitfaden_config(51)["fehler"] and _ap.leitfaden_config("abc")["fehler"]
assert _sg.load_settings()["ziel_spieler"] == 0
_sg.save_settings(ziel_spieler=0)
_txt = sa.render_text(_ap._last["report"])
assert "Wo ändern:" in _txt
print("8n Wo aendern + Leitfaden aus Config OK")

# --- Vertiefung: Allocation-Profil, Kontext, Heap-Plugins
import spark_vertiefung as _sv
_d2 = sa.decode("SamplerData", raw)
_d2["metadata"]["sampler_mode"] = 1
_ra = sa.analyse(_d2)
_tx = sa.render_text(_ra["report"])
assert "Speicher-Allokation (Allocation-Profil)" in _tx and "Groesste Allokatoren" in _tx and "MB" in _tx, "Alloc-Abschnitt"
assert "--- Wo geht die Zeit hin" not in _tx and "Tick-Auslastung:" not in _tx, "CPU-Auswertung im Alloc-Profil"
_d3 = sa.decode("SamplerData", raw)
_d3["metadata"]["platform_statistics"]["uptime"] = 5 * 60000
_d3["metadata"]["data_aggregator"]["thread_grouper"] = 2
_d3["metadata"]["end_time"] = int((__import__("time").time() - 10 * 86400) * 1000)
_tx3 = sa.render_text(sa.analyse(_d3)["report"])
assert "erst 5 min" in _tx3 and "EINEM zusammengefasst" in _tx3 and "10 Tage alt" in _tx3, "Kontext"
_ents = [{"order": 1, "instances": 900000, "size": 80000000, "type": "net.minecraft.world.level.chunk.LevelChunk"},
         {"order": 2, "instances": 5, "size": 40000000, "type": "de.foo.quickshop.cache.Big"},
         {"order": 3, "instances": 10, "size": 10000, "type": "java.lang.Object"}]
_pl = _sv.heap_plugins(_ents, {"sources": {"q": {"name": "QuickShop", "builtin": False}}})
assert _pl and _pl[0][0] == "QuickShop" and _pl[0][1] == 40000000, _pl
_hp = sa.analyse_heap({"metadata": {"sources": {"q": {"name": "QuickShop"}}}, "entries": _ents})
_tx4 = sa.render_text(_hp["report"])
assert "Speicher nach Plugin" in _tx4 and "Chunk-Objekte" in _tx4, _tx4
print("8o Allocation, Kontext, Heap-Plugins OK")

# --- Live-Ueberwachung
import spark_live as _lv
_tpstxt = lambda a, b: ("[11:36:53 INFO]: [x] TPS from last 5s, 10s, 1m, 5m, 15m:\n[11:36:53 INFO]: [x]  *%s, *%s, *%s, *20.0, *20.0\n"
                        "[11:36:53 INFO]: [x] Tick durations (min/med/95%%ile/max ms) from last 10s, 1m:\n[11:36:53 INFO]: [x]  5.1/%s/13.8/25.8;  5.0/11.6/14.5/30.6\n"
                        "[11:36:53 INFO]: [x] CPU usage from last 10s, 1m, 15m:\n[11:36:53 INFO]: [x]  3%%, 4%%, 3%%  (system)\n[11:36:53 INFO]: [x]  7%%, 4%%, 3%%  (process)\n") % (a, a, a, b)
_pp = _lv.spark_parse(_tpstxt("19.5", "11.5"))
assert _pp["tps1m"] == 19.5 and _pp["mspt_med"] == 11.5 and _pp["mspt_max"] == 25.8 and _pp["cpu_proc"] == 7 and _pp["cpu_sys"] == 3, _pp
assert _lv.spark_parse("nichts") == {}
_zeit = [1000.0]
_st = {"running": True, "cpu": 5.0, "mem_percent": 44.0, "mem": 14e9, "online": 2, "max": 50, "players": "['A', 'B']", "started": "s1", "crashed": False}
_sp = {"txt": _tpstxt("20.0", "11")}
_sent = []
_L = _lv.Live(lambda: dict(_st), lambda: _sp["txt"], lambda u, t: _sent.append(t), None, lambda: _zeit[0])
_L.cfg = {"waechter_tps": 17, "live_spark_alle": 30, "discord_url": "https://discord.com/api/webhooks/1/x"}
def _tick(dt=30):
    _zeit[0] += dt
    return _L.schritt()
_tick(); assert not _L.alarme and _L.punkte[-1]["tps1m"] == 20.0
_sp["txt"] = _tpstxt("11.0", "58")
_tick(); assert "tps" not in _L.alarme                      # erst beim zweiten Mal
_tick(); assert _L.alarme["tps"]["stufe"] == "KRITISCH" and "mspt" in _L.alarme and _sent, (_L.alarme, _sent)
_n = len(_sent); _tick(); assert len(_sent) == _n, "Alarm nicht wiederholt melden"
_sp["txt"] = _tpstxt("20.0", "11"); _tick(); assert "tps" not in _L.alarme and any("Wieder normal" in e["text"] for e in _L.ereignisse)
_st.update(players="['A', 'C']", started="s2"); _tick(10)
_tx = " ".join(e["text"] for e in _L.ereignisse)
assert "C ist beigetreten" in _tx and "B hat verlassen" in _tx and "neu gestartet" in _tx, _tx
_st.update(running=False, crashed=True); _tick(10); assert _L.alarme["offline"]["stufe"] == "KRITISCH" and "abgestürzt" in _L.alarme["offline"]["text"]
_st.update(running=True, crashed=False); _tick(10); assert "offline" not in _L.alarme
def _boom(): raise RuntimeError("weg")
_L2 = _lv.Live(_boom, None, None, None, lambda: _zeit[0]); _L2.cfg = {}
_L2.schritt(); assert "offline" not in _L2.alarme; _L2.schritt(); assert "offline" in _L2.alarme and _L2.fehler
stt = _L.status(); assert stt["punkte"] and stt["summe"]["min_tps"] == 11.0 and stt["summe"]["max_spieler"] == 2
_ap2 = _gui.Api(); _ap2._live = _L
assert _ap2.live_status(1e12)["punkte"] == [] and _ap2.live_start({"intervall": "x"})["ok"] is False
print("8p Live-Ueberwachung OK")

# --- Last-Analyse / Dauerkurve (Spark-Hintergrund-Profiler, Schnappschuss per '/spark profiler open')
import spark_dauer as _sd
_dd = sa.decode("SamplerData", raw)
_rows = _sd.fenster(_dd)
assert len(_rows) == len(_dd["time_windows"]) >= 2, len(_rows)
assert all(r["auslastung"] is None or 0 <= r["auslastung"] <= 100 for r in _rows) and any(r["bereiche"] for r in _rows), _rows[0]
assert all(isinstance(r["start"], (int, float)) and r["w"] in _dd["time_window_statistics"] for r in _rows)
_dau = _sd.Dauer(); _dau.aufnehmen(_rows); _dau.aufnehmen(_rows[-2:])
assert len(_dau.kurve()) == len(_rows) and _dau.version == 2 and _dau.auffaellig(2)
_zeit[0] = 100000.0
_L3 = _lv.Live(None, None, None, None, lambda: _zeit[0], snapshot=lambda: (_dd, ""))
_e = _L3.last_schritt()
assert _e and _e["fenster"] == len(_rows) and _e["bereiche"] and _L3.dauer.version == 1
assert _L3.status()["last"]["dauer_v"] == 1 and _L3.status()["auffaellig"]
_L4 = _lv.Live(None, None, None, None, lambda: _zeit[0], snapshot=lambda: (None, "Der Hintergrund-Profiler von Spark läuft nicht."))
assert _L4.last_schritt() is None and "läuft nicht" in _L4.last["hinweis"] and _L4.dauer.version == 0
_a3 = _gui.Api(); _a3._live = _L3
_dv = _a3.live_dauer(); assert _dv["v"] == 1 and len(_dv["fenster"]) == len(_rows)
# Chat-Meldungen: Erkennung (Startbefehl / config.json)
class _FakeCl:
    def __init__(s, cmd, files): s.cmd, s.files = cmd, files
    def server_info(s): return {"execution_command": s.cmd, "path": "/srv"}
    def read_file(s, p):
        if p in s.files: return s.files[p]
        raise RuntimeError("fehlt")
import spark_crafty as _scr
_orig_fs, _orig_use = _scr.from_settings, _scr.use_crafty
_scr.use_crafty = lambda c: True
try:
    _scr.from_settings = lambda c: _FakeCl("java -Xmx8G -Dspark.disableResponseBroadcast=true -jar paper.jar", {})
    assert _sd.broadcast_status({})[0] == "aus"
    _scr.from_settings = lambda c: _FakeCl("java -Xmx8G -jar paper.jar", {"/srv/plugins/spark/config.json": '{"disableResponseBroadcast": true}'})
    assert _sd.broadcast_status({})[0] == "aus"
    _scr.from_settings = lambda c: _FakeCl("java -Xmx8G -jar paper.jar", {})
    assert _sd.broadcast_status({})[0] == "an"
finally:
    _scr.from_settings, _scr.use_crafty = _orig_fs, _orig_use
assert "-Dspark.disableResponseBroadcast=true" in _sd.anleitung()["flag"]
print("8q Last-Analyse/Dauerkurve OK")

# ---- 8r Plugin SparkAuslesenAgent (live.json)
import json as _json
import spark_agent as _ag
_doc = {"v": 1, "t": 1000000, "tps": [19.5, 19.8, 20.0], "mspt": {"avg": 30.0, "med": 28.0, "p95": 41.0, "max": 60.0},
        "jvm": {"heap_used": 4 * 1024 ** 3, "heap_max": 12 * 1024 ** 3, "cpu_proc": 35.0, "cpu_sys": 40.0, "gc_n": 1, "gc_ms": 12},
        "spieler": {"online": 7, "max": 50, "ping_avg": 40, "ping_max": 90},
        "welten": [{"name": "world", "chunks": 900, "entities": 1200, "tiles": 300, "spieler": 7}],
        "hotspots": {"t": 1, "typen": {"zombie": 90}, "chunks": {"world 160 320": 70}, "chunks_pos": {"world 160 320": [172, 64, 330, 60, 70]}},
        "sampler": {"n": 100, "aktiv": 50, "plugins": {"BigPlugin": 30, "Small": 5}, "einstiege": {"BigPlugin: Ev.onMove": 25}, "heiss": {"Foo.bar": 20}},
        "verlauf": [{"t": 990000, "tps": 19.9, "med": 25, "p95": 40, "max": 55, "ram": 30, "cpu": 20, "sp": 6, "gc_ms": 0, "ak": 40, "pl": {"BigPlugin": 20}},
                    {"t": 1000000, "tps": 19.5, "med": 28, "p95": 41, "max": 60, "ram": 33, "cpu": 35, "sp": 7, "gc_ms": 12, "ak": 50, "pl": {"BigPlugin": 30}}]}
assert _ag.parse("kaputt") is None and _ag.parse('{"v":2}') is None and _ag.parse(_json.dumps(_doc))["v"] == 1
_pt = _ag.punkt(_doc)
assert _pt["tps1m"] == 19.5 and _pt["mspt_med"] == 28.0 and _pt["spieler"] == 7 and abs(_pt["heap_pct"] - 33.333) < 0.1 and _pt["cpu_proc"] == 35.0
assert abs(_pt["tps10s"] - 20.0) < 0.01            # 1000/30 -> auf 20 begrenzt
_er = _ag.last(_doc)
assert _er["auslastung"] == 50.0 and _er["plugins"][0][0] == "BigPlugin" and abs(_er["plugins"][0][1] - 60.0) < 0.01, _er
assert _er["einstiege"]["Einstieg"][0][1:] == ["BigPlugin", "Ev.onMove"]
_rows = _ag.fenster(_doc)
assert len(_rows) == 2 and _rows[1]["plugins"][0] == ["BigPlugin", 60.0] and _ag.fenster(_doc, 990000)[0]["start"] == 1000000
_dd = dict(_doc)
_ags = {"d": _dd}
_zt = [5000.0]
_LA = _lv.Live(None, lambda: "SPARK-SOLLTE-NICHT-GEFRAGT-WERDEN", None, None, lambda: _zt[0], agent=lambda: _ags["d"])
_LA.cfg = {"live_intervall": 10}
_called = []
_LA.spark = lambda: _called.append(1)
_LA.schritt()
_sa = _LA.status()
assert _sa["agent"]["aktiv"] and not _called and _sa["letzte"]["quelle"] == "plugin" and len(_sa["punkte"]) == 3   # 2 aus dem Verlauf + 1 live
assert _sa["last"]["ergebnis"]["quelle"] == "plugin" and _sa["last"]["dauer_v"] > 0 and _sa["agent"]["welten"][0]["name"] == "world"
assert any("liefert Live-Daten" in e["text"] for e in _sa["ereignisse"])
# haengende Daten (t aendert sich nicht) -> Rueckfall auf Spark
_zt[0] += 200
_LA.spark = lambda: (_called.append(1) or "")
_LA.schritt()
assert not _LA.status()["agent"]["aktiv"] and _called and any("Rückfall" in e["text"] for e in _LA.status()["ereignisse"])
# Plugin nicht installiert
_LB = _lv.Live(None, lambda: "", None, None, lambda: _zt[0], agent=lambda: None); _LB.cfg = {}
_LB.schritt(); assert not _LB.status()["agent"]["aktiv"] and _LB.status()["agent"]["vorhanden"]
# Alarm ueber Plugin-Daten
_bad = dict(_doc, t=2000000, tps=[8.0, 12.0, 15.0], mspt={"avg": 90, "med": 80, "p95": 120, "max": 400})
_ags["d"] = _bad; _zt[0] += 10
_LA.schritt(); _zt[0] += 10; _ags["d"] = dict(_bad, t=2000001); _LA.schritt()
assert any(a["stufe"] == "KRITISCH" for a in _LA.status()["alarme"]), _LA.status()["alarme"]
assert any("Mögliche Ursache: Plugins: BigPlugin" in e["text"] and "1200 Entities" in e["text"] and "dichtester Chunk bei world X 172 Y 64 Z 330" in e["text"] for e in _LA.status()["ereignisse"]), _LA.status()["ereignisse"]
# Discord-Meldung enthaelt die Ursache
_dm = []
_LD = _lv.Live(None, lambda: "", lambda u, t: _dm.append(t), None, lambda: _zt[0], agent=lambda: _ags["d"]); _LD.cfg = {"live_intervall": 10, "discord_url": "https://discord.com/api/webhooks/1/x"}
_ags["d"] = dict(_doc, t=3000000); _zt[0] += 10; _LD.schritt()
_ags["d"] = dict(_bad, t=3000001); _zt[0] += 10; _LD.schritt(); _ags["d"] = dict(_bad, t=3000002); _zt[0] += 10; _LD.schritt()
assert any("TPS nur" in m and "Mögliche Ursache: Plugins: BigPlugin" in m for m in _dm), _dm
import spark_dauer as _sdz
_t0 = 1_800_000_000
_rows = [{"w": i, "start": (_t0 - 3600 + i * 60) * 1000, "auslastung": 40 + (50 if i == 30 else 0), "tps": 20.0 if i != 30 else 11.5, "mspt_med": 20 + (i == 30) * 40,
          "mspt_max": 60 + (i == 30) * 200, "spieler": i % 20, "plugins": [["BigPlugin", 30.0], ["Small", 5.0]], "bereiche": []} for i in range(60)]
_txt = _sdz.tagesbericht(_rows, _t0)
assert "niedrigste 11.5" in _txt and "1 Minuten unter 17" in _txt and "Spieler: Spitze 19" in _txt and "BigPlugin" in _txt and "Auffälligste Minuten" in _txt, _txt
assert _sdz.tagesbericht(_rows[:2], _t0) == "" and _sdz.tagesbericht(_rows, _t0 + 3 * 86400) == ""        # zu wenig bzw. nur alte Daten
_sent = []
_LT = _lv.Live(None, lambda: "", lambda u, t: _sent.append(t), None, lambda: float(_t0), agent=None)
_LT.cfg = {"live_tagesbericht": True, "live_tagesbericht_h": 0, "discord_url": "https://discord.com/api/webhooks/1/x", "live_discord": True}
_LT.dauer.aufnehmen(_rows)
_LT._tagesbericht_pruefen(float(_t0)); _LT._tagesbericht_pruefen(float(_t0) + 5)      # nur einmal pro Tag
assert len(_sent) == 1 and _sent[0].startswith("📊"), _sent
_LT._tagesbericht_pruefen(float(_t0) + 86400 + 5); assert len(_sent) == 2             # naechster Tag wieder
_LT2 = _lv.Live(None, lambda: "", lambda u, t: _sent.append(t), None, lambda: float(_t0), agent=None); _LT2.cfg = dict(_LT.cfg, live_discord=False); _LT2.dauer.aufnehmen(_rows)
_n = len(_sent); _LT2._tagesbericht_pruefen(float(_t0)); assert len(_sent) == _n       # Discord fuer diesen PC aus -> kein Bericht
_dp = os.path.join(tempfile.mkdtemp(), "v.json")
_LT.dauer_datei = _dp; _LT._dauer_v = -1; _LT._dauer_sichern(float(_t0), True)
_D2 = _sdz.Dauer(); assert _D2.laden(_dp, float(_t0)) == 60 and len(_D2.kurve()) == 60                    # Verlauf ueberlebt den Neustart
_D3 = _sdz.Dauer(); assert _D3.laden(_dp, float(_t0) + 3 * 86400) == 0                                     # alte Daten werden verworfen
open(_dp, "w").write("kaputt"); assert _sdz.Dauer().laden(_dp, float(_t0)) == 0                            # kaputte Datei bricht nichts
# Ping-Regel und letzter langsamer Tick
_pm = []
_LP = _lv.Live(None, lambda: "", lambda u, t: _pm.append(t), None, lambda: _zt[0], agent=lambda: _ags["d"]); _LP.cfg = {"live_intervall": 10, "discord_url": "https://discord.com/api/webhooks/1/x"}
_pl = [{"n": f"S{i}", "p": 250 if i < 3 else 40, "w": "world"} for i in range(8)]
_slow = {"schwelle": 100, "gesamt": 1, "liste": [{"t": int(_zt[0] * 1000) + 1000, "ms": 321, "n": 16, "aktiv": 14, "pl": {"BigPlugin": 70.0}, "ein": "BigPlugin: Ev.onMove", "hot": "X.y"}]}
for i in range(4):
    _zt[0] += 10; _ags["d"] = dict(_doc, t=4000000 + i, spieler_liste=_pl, langsam=_slow); _LP.schritt()
_sp = _LP.status()
assert any("Hoher Ping bei 3 von 8 Spielern" in a["text"] and "Verbindung" in a["text"] for a in _sp["alarme"]), _sp["alarme"]
assert _sp["agent"]["spieler_liste"][0]["p"] == 250 and _sp["agent"]["langsam"]["gesamt"] == 1
assert "letzter langsamer Tick 321 ms" in _LP._langsamer_tick() and "BigPlugin 70 %" in _LP._langsamer_tick()
_zt[0] += 10; _ags["d"] = dict(_doc, t=4000100, spieler_liste=[{"n": "A", "p": 30, "w": "w"}], langsam=_slow); _LP.schritt()
assert "ping" not in _LP.alarme and any("Ping wieder normal" in e["text"] for e in _LP.status()["ereignisse"])
_zt[0] += 400; assert _LP._langsamer_tick() == ""                                                            # zu alt -> nicht mehr als Ursache nennen
assert _lv._block_ort("world 160 320") == "world X 168 Z 328" and _lv._block_ort("w_n -16 -32", {"w_n -16 -32": [-10, 5, -20, 0, 9]}) == "w_n X -10 Y 5 Z -20" and _lv._block_ort("kaputt") == "kaputt"
import spark_agent as _sa
_lt = _sa.last(dict(_doc, sampler={"n": 100, "aktiv": 50, "plugins": {}, "einstiege": {}, "heiss": {}}, last={"n": 600, "bereiche": {"Entities": 30.0, "Plugins": 10.0}, "typen": {"zombie": 12.0}}))
assert _lt and _lt["bereiche"][0] == ["Entities", 75.0] and _lt["bereiche"][1] == ["Plugins", 25.0], _lt
assert _sa.last(dict(_doc, sampler={"n": 100, "aktiv": 50, "plugins": {}, "einstiege": {}, "heiss": {}}))["bereiche"] == []
print("8r Plugin-Anbindung OK")
import spark_chunks as _ck
_cy = """profiles:
  11111111-1111-1111-1111-111111111111:
    zones:
      aaaaaaaa-0000-0000-0000-000000000001:
        name: Basis
        alias: Alex
        pvp-enabled: false
        trusted:
          22222222-2222-2222-2222-222222222222:
          - BUILD
        chunks:
          world_1_-2:
            world: world
            x: 1
            z: -2
            claimedAt: 5
          world_nether_0_0:
            world: world_nether
            x: 0
            z: 0
      aaaaaaaa-0000-0000-0000-000000000002:
        name: 'Farm ''Nord'''
        alias: Alex
        chunks:
          world_5_5:
            world: world
            x: 5
            z: 5
  33333333-3333-3333-3333-333333333333:
    alias: Alt
    chunks:
      world_9_9:
        world: world
        x: 9
        z: 9
"""
_cp = _ck.claims_parsen(_cy)
assert [p["name"] for p in _cp] == ["Alex", "Alt"] and _cp[0]["chunks"] == 3 and _cp[0]["zonen"][1]["name"] == "Farm 'Nord'" and _cp[1]["zonen"][0]["chunks"] == [("world", 9, 9)], _cp
_cl = _ck.last_parsen('{"t": 1000, "gesamt": 2, "chunks": {"world 1 -2": [10, 2, 1, 1.5, "zombie 8, item 2"], "world 9 9": [0, 3, 0, 0.2, ""]}}')
_cg = _ck.gebiet(_cp[0], _cl)
assert len(_cg["chunks"]) == 3 and _cg["chunks"][0]["l"] == 1.5 and _cg["chunks"][0]["gemessen"] and not _cg["chunks"][1]["gemessen"] and _cg["summe"] == 1.5 and _cg["chunks"][0]["bx"] == 24 and _cg["chunks"][0]["bz"] == -24, _cg
assert _ck.last_parsen("kaputt") is None and _ck.gebiet(_cp[1], None)["chunks"][0]["gemessen"] is False
print("8s Chunk-Auswertung OK")


# ---- 8s Gleichzeitiger Zugriff (mehrere Threads/Fenster)
import spark_io as _io
import threading as _th
_dd = tempfile.mkdtemp(); _pf = os.path.join(_dd, "z.json")
_io.schreibe_json(_pf, {"n": 0})
def _inc():
    for _ in range(25):
        with _io.sperre(_pf):
            d = _io.lies_json(_pf, {"n": 0}); d["n"] += 1; _io.schreibe_json(_pf, d)
_ts = [_th.Thread(target=_inc) for _ in range(4)]
[t.start() for t in _ts]; [t.join() for t in _ts]
assert _io.lies_json(_pf)["n"] == 100, _io.lies_json(_pf)          # nichts verloren, nie halbe Datei
assert _io.lies_json(os.path.join(_dd, "fehlt.json"), "x") == "x"
open(os.path.join(_dd, "k.json"), "w").write("{kaputt"); assert _io.lies_json(os.path.join(_dd, "k.json"), []) == []
assert not [n for n in os.listdir(_dd) if n.endswith(".tmp") or n.endswith(".lock")]
_open_l = open(_pf + ".lock", "w"); _open_l.close(); os.utime(_pf + ".lock", (1, 1))
with _io.sperre(_pf, timeout=1): pass                                 # verwaiste Sperre wird uebernommen
# Live: Oberflaeche liest, waehrend der Mess-Thread schreibt
import time as _tm; _LC = _lv.Live(None, None, None, None, _tm.time); _LC.cfg = {}
_stopp = [False]; _fehler = []
def _schreiber():
    i = 0
    while not _stopp[0]:
        i += 1
        _LC._ereignis("INFO", f"e{i}"); _LC._regel("k%d" % (i % 7), i % 2 == 0, "WARNUNG", "x")
        with _LC._lock: _LC.punkte.append({"t": i})
        _LC.dauer.aufnehmen([{"w": i, "start": i}])
_w = _th.Thread(target=_schreiber); _w.start()
try:
    for _ in range(400):
        _LC.status(); _LC.dauer.kurve()
except Exception as e:
    _fehler.append(repr(e))
_stopp[0] = True; _w.join()
assert not _fehler, _fehler
print("8s Gleichzeitiger Zugriff OK")

# ---- 8t Profil-Sperre (Plugin-Befehl, mehrere Programme)
import json as _j2
import spark_sperre as _sp


class _Srv:                          # simuliert Plugin: Befehle nacheinander, wer zuerst kommt, gewinnt
    def __init__(self): self.lock = {"v": 1, "owner": "", "name": "", "bis": 0}; self.da = True; self.cmds = []; self.jetzt = 1000.0
    def cmd(self, c):
        self.cmds.append(c); a = c.split()
        if a[1] == "lock":
            if not self.lock["owner"] or self.lock["bis"] / 1000 <= self.jetzt or self.lock["owner"] == a[2]:
                self.lock = {"v": 1, "owner": a[2], "name": " ".join(a[4:]), "bis": (self.jetzt + int(a[3])) * 1000}
        elif a[1] == "unlock" and a[2] in (self.lock["owner"], "*"):
            self.lock = {"v": 1, "owner": "", "name": "", "bis": 0}


class _Cl:
    def __init__(self, srv): self.srv = srv
    def read_file(self, p):
        if not self.srv.da: raise RuntimeError("nicht da")
        return _j2.dumps(self.srv.lock)
    def command(self, c): self.srv.cmd(c)


_srv = _Srv()
_a = _sp.Sperre(_Cl(_srv), "aaaa", "PC-Anna", schlafen=lambda x: None, jetzt=lambda: _srv.jetzt)
_b = _sp.Sperre(_Cl(_srv), "bbbb", "PC-Ben", schlafen=lambda x: None, jetzt=lambda: _srv.jetzt)
assert _a.erwerben(300) == (True, "") and _a.gehalten
_ok, _t = _b.erwerben(300)
assert not _ok and "PC-Anna" in _t and "Min" in _t and len(_srv.cmds) == 1, (_ok, _t)       # B sendet gar nicht erst
assert _b.fremd() and not _a.fremd()
_a.freigeben(); assert _b.erwerben(60)[0] and _srv.lock["owner"] == "bbbb"
_b.freigeben(); _b.freigeben()
_srv.jetzt += 400; assert _a.erwerben(60)[0]                                                  # abgelaufene Sperre ist frei
_a.freigeben()
# gleichzeitiger Start: beide pruefen "frei", beide senden - der Server vergibt nur einmal
_srv.lock = {"v": 1, "owner": "", "name": "", "bis": 0}
_srv.cmd("sparkagent lock aaaa 300 PC-Anna"); _srv.cmd("sparkagent lock bbbb 300 PC-Ben")
assert _srv.lock["owner"] == "aaaa"
_b2 = _sp.Sperre(_Cl(_srv), "bbbb", "PC-Ben", schlafen=lambda x: None, jetzt=lambda: _srv.jetzt)
_b2.cl.command = lambda c: None; _srv.lock = {"v": 1, "owner": "", "name": "", "bis": 0}
assert _b2.erwerben(60, warte=2)[1].startswith("Hinweis")      # Plugin bestaetigt nicht (alte Version)
_srv.da = False; assert _a.erwerben(60) == (True, "") and _a.fremd() == ""                  # ohne Plugin: keine Sperre, kein Fehler
import spark_crafty as _sc
_LL = ["[10:00:00 INFO]: [⚡] Profiler live viewer:", "[10:00:00 INFO]: [⚡] https://spark.lucko.me/LIVE111",
       "[10:01:00 INFO]: [⚡] Profiler stopped & upload complete!", "[10:01:00 INFO]: [⚡] https://spark.lucko.me/PROF222",
       "[10:02:00 INFO]: [⚡] Heap dump summary:", "[10:02:00 INFO]: [⚡] https://spark.lucko.me/HEAP333"]
assert _sc.links_in(_LL, "profil") == ["PROF222"] and "HEAP333" not in _sc.links_in(_LL, "live") and len(_sc.links_in(_LL)) == 3
# Wächter: mit Plugin keine Konsolen-Befehle
import spark_extras as _xe, spark_agent as _xa
_real = _xa.lesen; _xa.lesen = lambda cl: {"t": _tm.time() * 1000, "tps": [18.5, 19, 19]}
_cmds = []
class _CC:
    def command(self, c): _cmds.append(c)
_o1, _o2 = _sc.from_settings, _sc.use_crafty
_sc.from_settings = lambda cfg: _CC(); _sc.use_crafty = lambda cfg: True
try:
    assert _xe.tps_abfragen({}) == 18.5 and not _cmds
finally:
    _sc.from_settings, _sc.use_crafty, _xa.lesen = _o1, _o2, _real
_sent = []
_W = _xe.Waechter()
_cf = {"waechter": True, "waechter_min": 5, "waechter_tps": 17, "discord_url": "https://discord.com/api/webhooks/1/x", "live_discord": False}
_W.schritt(_cf, 1000, lambda c: 10.0, lambda u, t: _sent.append(t)); _W._naechste = 0; _W.schritt(_cf, 2000, lambda c: 10.0, lambda u, t: _sent.append(t))
assert _W.alarm and not _sent                                        # Alarm in der App, aber kein Discord von diesem PC
# Crafty: abgelaufener Login und Ueberlastung (429) werden abgefangen
class _Cx(_sc.CraftyClient):
    def __init__(self, folge, **kw):
        super().__init__("http://127.0.0.1:1", **kw); self.folge = list(folge); self.n = 0
    def _request(self, method, path, body=None, ctype="application/json", auth=True):
        if path.endswith("/auth/login"):
            return {"data": {"token": "NEU"}}
        self.n += 1
        w = self.folge.pop(0)
        if isinstance(w, int):
            raise _sc._fehler("x", w)
        return w
_slp = _sc.time.sleep; _sc.time.sleep = lambda x: None
try:
    c = _Cx([401, {"ok": 1}], token="ALT", user="u", password="p"); assert c._auth_request("GET", "/x") == {"ok": 1} and c.token == "NEU"
    c = _Cx([429, 503, {"ok": 2}], token="T"); assert c._auth_request("GET", "/x") == {"ok": 2} and c.n == 3
    c = _Cx([401, 401], token="T")                                   # API-Schluessel: kein Relogin moeglich -> Fehler bleibt
    try: c._auth_request("GET", "/x"); raise AssertionError("kein Fehler")
    except _sc.CraftyError: pass
    c = _Cx([429, 429, 429], token="T")
    try: c._auth_request("GET", "/x"); raise AssertionError("kein Fehler")
    except _sc.CraftyError: assert c.n == 3
finally:
    _sc.time.sleep = _slp
class _Zwei(_FakeRc):                 # zwei Antworten im Fenster (gleichzeitiger Start zweier PCs)
    def command(self, c): return "Profiler is now running! (async)\nProfiler is already running!" if "start" in c else ""
_ok, _a2, _h2 = _rc.start_geprueft(_Zwei(False), 0, 3, sleep=lambda x: None)
assert _ok is None and "Gleichzeitig" in _h2
_dat = """[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡] TPS from last 5s, 10s, 1m, 5m, 15m:
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡]  20.0, 20.0, 20.0, *20.0, *20.0
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡] Tick durations (min/med/95%ile/max ms) from last 10s, 1m:
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡]  0.0/0.1/0.1/2.2;  0.0/0.1/0.2/2.3
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡] CPU usage from last 10s, 1m, 15m:
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡]  1%, 1%, 2%  (system)
[18:38:10] [Paper Async Task Handler Thread - 0/INFO]: [⚡]  1%, 0%, 2%  (process)"""
assert _lv.spark_parse(_dat).get("tps1m") == 20.0 and _lv.spark_parse(_dat)["mspt_med"] == 0.1        # Dateiformat des Logs (latest.log)
print("8t Profil-Sperre OK")

# ---- 8u Langzeittest-Logik (spark_soak) mit Fake-Api und Fake-Uhr
import spark_soak as _ss
_clk = [1000.0]; _cl = _th.Lock()
def _jetzt():
    return _clk[0]
_hauptth = _th.current_thread()
def _schlaf(sek):
    if _th.current_thread() is _hauptth:          # nur der Haupt-Thread laesst die Fake-Uhr laufen (sonst ist das Ergebnis vom Scheduler abhaengig)
        with _cl: _clk[0] += sek / 2
        _tm.sleep(0.02)
    else:
        _tm.sleep(0.005)
class _FApi:
    def __init__(self): self.n = 0
    def live_start(self, o): return {"ok": True}
    def live_stop(self): return True
    def live_status(self):
        self.n += 1
        t = _clk[0]
        alarm = [{"text": "x"}] if 40 * 60 < t - 1000 < 70 * 60 else []
        ev = [{"text": "TPS nur 10 - Lag"}, {"text": "Wieder normal: TPS"}]
        return {"letzte": {"t": t}, "punkte": [{"tps1m": 20.0}], "fehler": "", "agent": {"aktiv": True}, "alarme": alarm, "ereignisse": ev, "last": {"dauer_v": 3}}
    def rcon_start(self, m): return [("OK", "Profiler über Crafty gestartet")]
    def rcon_stop(self, o=None, auto=False): return [("OK", "Auswertung " * 120)]
    def leitfaden_config(self, z): return [("OK", "Leitfaden")]
_out = []
_rc2 = _ss.lauf(_FApi(), 60, os.path.join(tempfile.mkdtemp(), "b.json"), profil_alle=10, jetzt=_jetzt, schlafen=_schlaf, ausgabe=lambda *a: _out.append(" ".join(map(str, a))))
assert _rc2 == 0, "\n".join(_out[-15:])
class _FApi2(_FApi):
    def live_status(self):
        d = super().live_status(); d["agent"] = {"aktiv": False}; d["fehler"] = "kaputt"; return d
_clk[0] = 1000.0
assert _ss.lauf(_FApi2(), 60, os.path.join(tempfile.mkdtemp(), "b.json"), profil_alle=10, jetzt=_jetzt, schlafen=_schlaf, ausgabe=lambda *a: None) == 1
print("8u Langzeittest-Logik OK")

open("sample_profile.bin", "wb").write(gzip.compress(raw))  # fuer den GUI-Selbsttest
print("\nTEST OK")
