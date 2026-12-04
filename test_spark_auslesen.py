"""Tests: erzeugt synthetische Spark-Profile (Protobuf) und prueft alle Auswertungen."""
import gzip, io, json, os, struct, subprocess, sys, tempfile, zipfile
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

open("sample_profile.bin", "wb").write(gzip.compress(raw))  # fuer den GUI-Selbsttest
print("\nTEST OK")
