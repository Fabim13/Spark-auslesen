"""Test: erzeugt ein synthetisches Spark-Profil (Protobuf) und wertet es aus."""
import gzip, struct, subprocess, sys, tempfile, os
import spark_auslesen as sa

def vi(n):
    n &= (1 << 64) - 1
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        if n: out.append(b | 0x80)
        else: out.append(b); return bytes(out)

def enc(name, obj):
    out = bytearray()
    for fno, (fname, ft, rep) in sa.S[name].items():
        v = obj.get(fname)
        if v in (None, "", 0, [], {}) and not isinstance(v, bool): continue
        vals = v if rep else [v]
        if ft.startswith("map:"):
            _, kt, vt = ft.split(":", 2)
            for k, x in v.items():
                e = field(1, kt, k) + (b"" if x is None else field(2, vt, x))
                out += vi(fno << 3 | 2) + vi(len(e)) + e
            continue
        if rep and ft in ("int", "double"):
            body = b"".join(struct.pack("<d", x) if ft == "double" else vi(x) for x in vals)
            out += vi(fno << 3 | 2) + vi(len(body)) + body
            continue
        for x in vals: out += field(fno, ft, x)
    return bytes(out)

def field(fno, ft, x):
    if ft == "double": return vi(fno << 3 | 1) + struct.pack("<d", x)
    if ft in ("int", "bool"): return vi(fno << 3) + vi(int(x))
    if ft == "str":
        b = x.encode(); return vi(fno << 3 | 2) + vi(len(b)) + b
    b = enc(ft[4:], x); return vi(fno << 3 | 2) + vi(len(b)) + b

def node(cls, m, times, refs=()):
    return dict(class_name=cls, method_name=m, times=times, children_refs=list(refs))

nodes = [
    node("net.minecraft.server.MinecraftServer", "tickServer", [1000.0, 1000.0], [1, 2]),
    node("com.example.LaggyPlugin", "onTick", [700.0, 600.0]),
    node("net.minecraft.world.level.entity.EntityTickList", "tickEntities", [200.0, 300.0], [3]),
    node("net.minecraft.world.level.block.entity.HopperBlockEntity", "pushItemsTick", [150.0, 250.0]),
]
GB = 1024 ** 3
profile = dict(
    metadata=dict(creator=dict(name="Admin"), start_time=1000, end_time=601000, interval=4000,
        comment="Test", number_of_ticks=12000,
        platform_metadata=dict(name="Paper", version="git-Paper-1", minecraft_version="1.21", spark_version="1.10"),
        platform_statistics=dict(
            tps=dict(last1m=14.2, last5m=15.0, last15m=16.0, game_target_tps=20),
            mspt=dict(last5m=dict(median=62.0, percentile95=90.0, max=300.0)),
            memory=dict(heap=dict(used=int(7.5 * GB), max=8 * GB)), player_count=30,
            world=dict(total_entities=12000, entity_counts={"minecraft:zombie": 9000, "minecraft:item": 3000})),
        system_statistics=dict(cpu=dict(threads=8, system_usage=dict(last1m=0.5), model_name="X"),
            java=dict(version="1.8.0_300", vm_args="-Xms2G -Xmx8G"))),
    threads=[dict(name="Server thread", children=nodes, children_refs=[0], times=[2000.0, 2000.0])],
    class_sources={"com.example.LaggyPlugin": "LaggyPlugin"},
    time_windows=[1, 2],
)
raw = enc("SamplerData", profile)
# Roundtrip
d = sa.decode("SamplerData", raw)
assert d["threads"][0]["children"][1]["times"] == [700.0, 600.0]
assert d["metadata"]["platform_statistics"]["tps"]["last5m"] == 15.0
with tempfile.TemporaryDirectory() as td:
    p = os.path.join(td, "x.bin")
    open(p, "wb").write(gzip.compress(raw))
    r = subprocess.run([sys.executable, "spark_auslesen.py", p], capture_output=True, text=True)
    print(r.stdout, r.stderr)
    assert "LaggyPlugin" in r.stdout and "KRITISCH" in r.stdout and "Hopper" in r.stdout
    r = subprocess.run([sys.executable, "spark_auslesen.py", p, "--json"], capture_output=True, text=True)
    assert r.returncode == 0
open("sample_profile.bin", "wb").write(gzip.compress(raw))  # fuer den GUI-Selbsttest
print("TEST OK")
