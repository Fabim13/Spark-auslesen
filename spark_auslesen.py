#!/usr/bin/env python3
"""Spark-Profil-Auslesen: liest ein Minecraft-Spark-Profil und zeigt, was los ist.

Benutzung:
    python3 spark_auslesen.py https://spark.lucko.me/AbC123
    python3 spark_auslesen.py AbC123
    python3 spark_auslesen.py profil.sparkprofile     (lokale Rohdatei)
    python3 spark_auslesen.py AbC123 --json            (Ergebnis als JSON)

Keine externen Abhaengigkeiten: das Protobuf-Format von spark wird selbst
dekodiert (Schema: lucko/spark, spark-common/src/main/proto/spark/*.proto).
"""
import argparse
import gzip
import json
import re
import struct
import sys
import urllib.request
from collections import defaultdict

USERCONTENT = "https://spark-usercontent.lucko.me/"

# ---------------------------------------------------------------------------
# Protobuf-Dekoder (schemagesteuert)
# Typen: int, double, str, bytes, bool, msg:<Name>, map:<keytyp>:<valtyp>
# Feld: nummer -> (name, typ, repeated)
# ---------------------------------------------------------------------------
S = {
    "SamplerData": {
        1: ("metadata", "msg:SamplerMetadata", False),
        2: ("threads", "msg:ThreadNode", True),
        3: ("class_sources", "map:str:str", False),
        4: ("method_sources", "map:str:str", False),
        5: ("line_sources", "map:str:str", False),
        6: ("time_windows", "int", True),
        7: ("time_window_statistics", "map:int:msg:WindowStatistics", False),
    },
    "SamplerMetadata": {
        1: ("creator", "msg:CommandSender", False),
        2: ("start_time", "int", False),
        3: ("interval", "int", False),
        4: ("thread_dumper", "msg:ThreadDumper", False),
        5: ("data_aggregator", "msg:DataAggregator", False),
        6: ("comment", "str", False),
        7: ("platform_metadata", "msg:PlatformMetadata", False),
        8: ("platform_statistics", "msg:PlatformStatistics", False),
        9: ("system_statistics", "msg:SystemStatistics", False),
        10: ("server_configurations", "map:str:str", False),
        11: ("end_time", "int", False),
        12: ("number_of_ticks", "int", False),
        13: ("sources", "map:str:msg:PluginOrMod", False),
        14: ("extra_platform_metadata", "map:str:str", False),
        15: ("sampler_mode", "int", False),
        16: ("sampler_engine", "int", False),
        17: ("sampler_engine_version", "str", False),
    },
    "ThreadDumper": {1: ("type", "int", False)},
    "DataAggregator": {1: ("type", "int", False), 2: ("thread_grouper", "int", False)},
    "CommandSender": {1: ("type", "int", False), 2: ("name", "str", False)},
    "PluginOrMod": {1: ("name", "str", False), 2: ("version", "str", False),
                    3: ("author", "str", False), 5: ("builtin", "bool", False)},
    "ThreadNode": {
        1: ("name", "str", False),
        3: ("children", "msg:StackTraceNode", True),
        4: ("times", "double", True),
        5: ("children_refs", "int", True),
    },
    "StackTraceNode": {
        3: ("class_name", "str", False),
        4: ("method_name", "str", False),
        5: ("parent_line_number", "int", False),
        6: ("line_number", "int", False),
        7: ("method_desc", "str", False),
        8: ("times", "double", True),
        9: ("children_refs", "int", True),
    },
    "PlatformMetadata": {
        1: ("type", "int", False), 2: ("name", "str", False),
        3: ("version", "str", False), 4: ("minecraft_version", "str", False),
        8: ("brand", "str", False), 9: ("spark_version", "str", False),
    },
    "SystemStatistics": {
        1: ("cpu", "msg:Cpu", False), 2: ("memory", "msg:SysMemory", False),
        3: ("gc", "map:str:msg:Gc", False), 4: ("disk", "msg:Pool", False),
        5: ("os", "msg:Os", False), 6: ("java", "msg:Java", False),
        7: ("uptime", "int", False),
    },
    "Cpu": {1: ("threads", "int", False), 2: ("process_usage", "msg:Usage", False),
            3: ("system_usage", "msg:Usage", False), 4: ("model_name", "str", False)},
    "Usage": {1: ("last1m", "double", False), 2: ("last15m", "double", False)},
    "SysMemory": {1: ("physical", "msg:Pool", False), 2: ("swap", "msg:Pool", False)},
    "Pool": {1: ("used", "int", False), 2: ("total", "int", False)},
    "Gc": {1: ("total", "int", False), 2: ("avg_time", "double", False),
           3: ("avg_frequency", "double", False)},
    "Os": {1: ("arch", "str", False), 2: ("name", "str", False), 3: ("version", "str", False)},
    "Java": {1: ("vendor", "str", False), 2: ("version", "str", False),
             3: ("vendor_version", "str", False), 4: ("vm_args", "str", False)},
    "PlatformStatistics": {
        1: ("memory", "msg:PlatMemory", False), 2: ("gc", "map:str:msg:Gc", False),
        3: ("uptime", "int", False), 4: ("tps", "msg:Tps", False),
        5: ("mspt", "msg:Mspt", False), 6: ("ping", "msg:Ping", False),
        7: ("player_count", "int", False), 8: ("world", "msg:WorldStats", False),
    },
    "PlatMemory": {1: ("heap", "msg:MemUsage", False), 2: ("non_heap", "msg:MemUsage", False)},
    "MemUsage": {1: ("used", "int", False), 2: ("committed", "int", False),
                 3: ("init", "int", False), 4: ("max", "int", False)},
    "Tps": {1: ("last1m", "double", False), 2: ("last5m", "double", False),
            3: ("last15m", "double", False), 4: ("game_target_tps", "int", False)},
    "Mspt": {1: ("last1m", "msg:Avg", False), 2: ("last5m", "msg:Avg", False),
             3: ("game_max_ideal_mspt", "int", False)},
    "Ping": {1: ("last15m", "msg:Avg", False)},
    "Avg": {1: ("mean", "double", False), 2: ("max", "double", False),
            3: ("min", "double", False), 4: ("median", "double", False),
            5: ("percentile95", "double", False)},
    "WorldStats": {1: ("total_entities", "int", False),
                   2: ("entity_counts", "map:str:int", False)},
    "WindowStatistics": {
        1: ("ticks", "int", False), 2: ("cpu_process", "double", False),
        3: ("cpu_system", "double", False), 4: ("tps", "double", False),
        5: ("mspt_median", "double", False), 6: ("mspt_max", "double", False),
        7: ("players", "int", False), 8: ("entities", "int", False),
        9: ("tile_entities", "int", False), 10: ("chunks", "int", False),
    },
    # Heap/Health nur grob, damit eine verstaendliche Meldung kommt
    "HealthData": {
        1: ("metadata", "msg:HealthMetadata", False),
        2: ("time_window_statistics", "map:int:msg:WindowStatistics", False),
    },
    "HealthMetadata": {
        1: ("creator", "msg:CommandSender", False),
        2: ("platform_metadata", "msg:PlatformMetadata", False),
        3: ("platform_statistics", "msg:PlatformStatistics", False),
        4: ("system_statistics", "msg:SystemStatistics", False),
    },
}


def _varint(buf, pos):
    result = shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def _signed64(v):
    return v - (1 << 64) if v >= (1 << 63) else v


def _scalar(kind, wire, val):
    """val: int (varint/fixed) oder bytes (len-delimited)."""
    if kind == "double":
        return struct.unpack("<d", val)[0] if wire == 1 else float(val)
    if kind == "int":
        return _signed64(val)
    if kind == "bool":
        return bool(val)
    if kind == "str":
        return val.decode("utf-8", "replace")
    if kind == "bytes":
        return val
    raise ValueError(kind)


def _iter_fields(buf):
    pos, n = 0, len(buf)
    while pos < n:
        tag, pos = _varint(buf, pos)
        num, wire = tag >> 3, tag & 7
        if wire == 0:
            val, pos = _varint(buf, pos)
        elif wire == 1:
            val, pos = buf[pos:pos + 8], pos + 8
        elif wire == 5:
            val, pos = buf[pos:pos + 4], pos + 4
        elif wire == 2:
            ln, pos = _varint(buf, pos)
            val, pos = buf[pos:pos + ln], pos + ln
        else:
            raise ValueError(f"Unbekannter Wire-Type {wire}")
        yield num, wire, val


def _decode_packed(kind, data):
    out, pos = [], 0
    if kind == "double":
        return list(struct.unpack(f"<{len(data) // 8}d", data))
    while pos < len(data):
        v, pos = _varint(data, pos)
        out.append(_signed64(v))
    return out


def decode(name, buf):
    schema = S[name]
    obj = {}
    for fno, (fname, ftype, rep) in schema.items():
        if rep:
            obj[fname] = []
        elif ftype.startswith("map:"):
            obj[fname] = {}
    for num, wire, val in _iter_fields(buf):
        if num not in schema:
            continue
        fname, ftype, rep = schema[num]
        if ftype.startswith("msg:"):
            v = decode(ftype[4:], val)
            if rep:
                obj[fname].append(v)
            else:
                obj[fname] = v
        elif ftype.startswith("map:"):
            _, kt, vt = ftype.split(":", 2)
            k = v = None
            for n2, w2, x in _iter_fields(val):
                if n2 == 1:
                    k = _scalar(kt, w2, x)
                elif n2 == 2:
                    v = decode(vt[4:], x) if vt.startswith("msg:") else _scalar(vt, w2, x)
            if v is None:
                v = {} if vt.startswith("msg:") else ("" if vt == "str" else 0)
            obj[fname][k] = v
        elif rep:
            if wire == 2 and ftype in ("int", "double"):
                obj[fname].extend(_decode_packed(ftype, val))
            else:
                obj[fname].append(_scalar(ftype, wire, val))
        else:
            obj[fname] = _scalar(ftype, wire, val)
    return obj


# ---------------------------------------------------------------------------
# Laden
# ---------------------------------------------------------------------------
def extract_code(arg):
    m = re.search(r"spark\.lucko\.me/([A-Za-z0-9]+)", arg)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9]{6,20}", arg):
        return arg
    return None


def load(arg):
    """Gibt (rohbytes, content_type) zurueck."""
    import os
    if os.path.isfile(arg):
        with open(arg, "rb") as f:
            data = f.read()
        ctype = "application/x-spark-sampler"
    else:
        code = extract_code(arg)
        if not code:
            sys.exit(f"'{arg}' ist weder Datei noch Spark-Link/Code.")
        req = urllib.request.Request(USERCONTENT + code,
                                     headers={"User-Agent": "spark-auslesen/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
        except Exception as e:
            sys.exit(f"Download fehlgeschlagen: {e}")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data, ctype


# ---------------------------------------------------------------------------
# Analyse
# ---------------------------------------------------------------------------
def node_total(n):
    return sum(n["times"])


def walk(thread):
    """Liefert (node, tiefe, vorfahren-liste) fuer alle Knoten eines Threads."""
    nodes = thread["children"]
    stack = [(nodes[i], [], ) for i in reversed(thread["children_refs"]) if i < len(nodes)]
    while stack:
        n, anc = stack.pop()
        yield n, anc
        path = anc + [n]
        for i in reversed(n["children_refs"]):
            if i < len(nodes):
                stack.append((nodes[i], path))


def thread_total(thread):
    nodes = thread["children"]
    return sum(node_total(nodes[i]) for i in thread["children_refs"] if i < len(nodes))


def main_thread(threads):
    for pref in ("Server thread", "Render thread", "main", "Main Thread"):
        for t in threads:
            if t["name"] == pref:
                return t
    return max(threads, key=thread_total) if threads else None


def analyse_thread(thread, class_sources):
    nodes = thread["children"]
    total = thread_total(thread)
    self_time = defaultdict(float)
    source_time = defaultdict(float)
    for n, anc in walk(thread):
        kids = sum(node_total(nodes[i]) for i in n["children_refs"] if i < len(nodes))
        key = f'{n["class_name"]}.{n["method_name"]}'
        self_time[key] += max(node_total(n) - kids, 0)
        src = class_sources.get(n["class_name"])
        if src and not any(class_sources.get(a["class_name"]) == src for a in anc):
            source_time[src] += node_total(n)
    return total, self_time, source_time


HINTS = [
    (r"(?i)hopper", "Hopper: Anzahl reduzieren, Hopper-Ketten/Item-Filter vermeiden, "
                "Paper: hopper.disable-move-event / Cooldown erhoehen."),
    (r"(entity|Entity).*(tick|Tick|collid|Collid|move)|EntityCollision|pushEntities",
     "Entities: Mob-/Item-Farmen begrenzen, entity-activation-range & mob-spawn-limits senken, "
     "alte Items/Tiere cullen."),
    (r"[Cc]hunk(Map|Holder|Provider|Loading|Gen|Status|Serializer)|generateChunk|ChunkGenerator|"
     r"worldgen|WorldGen",
     "Chunk-Laden/-Generieren: Welt vorgenerieren (Chunky), view-/simulation-distance senken."),
    (r"[Ll]ight(Engine|ing)|LevelLightEngine", "Licht-Updates: grosse Bau-/Sprengaktionen oder Lichtquellen-Spam pruefen."),
    (r"[Rr]edstone|Observer|Piston", "Redstone/Pistons: Clocks und grosse Redstone-Maschinen pruefen."),
    (r"[Pp]athfind|Navigation|Goal(Selector)?", "KI/Pathfinding: Mob-Anzahl und Despawn-Regeln pruefen."),
    (r"[Ss]pawn(er|Placement|Group)|NaturalSpawner", "Mob-Spawning: spawn-limits, Spawner und Mobfarmen pruefen."),
    (r"[Ss]ave|[Ww]riteNbt|Serializ|Region.*[Ww]rite|RegionFile",
     "Speichern/IO: Autosave-Intervall erhoehen, schnelle SSD nutzen, Backups ausserhalb der Spitzenzeit."),
    (r"[Pp]acket|Network|Connection\.|Netty", "Netzwerk: Anti-Cheat/Packet-Plugins pruefen, Spielerzahl vs. Bandbreite."),
    (r"Thread\.sleep|LockSupport\.park|Object\.wait|Unsafe\.park",
     "Wartezeit (sleep/park) - das ist meist Leerlauf und kein Problem."),
]


def fmt_mem(b):
    return f"{b / 1024 ** 3:.2f} GB" if b >= 1024 ** 3 else f"{b / 1024 ** 2:.0f} MB"


def pct(a, b):
    return 100.0 * a / b if b else 0.0


def build_report(data, ctype):
    if "health" in ctype:
        d = decode("HealthData", data)
        md = d["metadata"] or {}
        return {"typ": "health", "metadata": md, "samplerdata": None}
    if "heap" in ctype:
        sys.exit("Das ist ein Heap-Dump (application/x-spark-heap). Dieses Tool wertet "
                 "Sampler-Profile aus (/spark profiler).")
    sd = decode("SamplerData", data)
    return {"typ": "sampler", "data": sd}


def analyse(sd):
    md = sd.get("metadata") or {}
    res = {"findings": [], "tips": []}
    f, t = res["findings"], res["tips"]
    plat = md.get("platform_metadata") or {}
    ps = md.get("platform_statistics") or {}
    ss = md.get("system_statistics") or {}
    cfg = md.get("server_configurations") or {}

    res["info"] = {
        "plattform": f'{plat.get("name", "?")} {plat.get("version", "")}'.strip(),
        "minecraft": plat.get("minecraft_version", ""),
        "spark": plat.get("spark_version", ""),
        "kommentar": md.get("comment", ""),
        "dauer_s": max((md.get("end_time", 0) - md.get("start_time", 0)) / 1000, 0),
        "intervall_ms": (md.get("interval", 0) or 0) / 1000,
        "ticks": md.get("number_of_ticks", 0),
        "spieler": ps.get("player_count", 0),
        "ersteller": (md.get("creator") or {}).get("name", ""),
    }

    # --- Gesundheit: TPS / MSPT ---
    tps = ps.get("tps")
    if tps:
        target = tps.get("game_target_tps") or 20
        v = tps["last5m"] or tps["last1m"]
        if v and v < target - 2:
            f.append(("KRITISCH", f"TPS nur {v:.1f} von {target} - der Server laeuft spuerbar zu langsam."))
        elif v and v < target - 0.5:
            f.append(("WARNUNG", f"TPS leicht unter Soll: {v:.1f} / {target}."))
        else:
            f.append(("OK", f"TPS ok: {v:.1f} / {target}."))
    mspt = ps.get("mspt")
    if mspt:
        m = mspt.get("last5m") or mspt.get("last1m") or {}
        med, p95, mx = m.get("median", 0), m.get("percentile95", 0), m.get("max", 0)
        if med > 50:
            f.append(("KRITISCH", f"MSPT Median {med:.1f} ms > 50 ms - Ticks dauern laenger als erlaubt."))
        elif p95 > 50:
            f.append(("WARNUNG", f"MSPT 95%: {p95:.1f} ms (Median {med:.1f}) - es gibt Lag-Spitzen (max {mx:.0f} ms)."))
        elif med:
            f.append(("OK", f"MSPT ok: Median {med:.1f} ms, 95% {p95:.1f} ms."))

    # --- Speicher / GC ---
    heap = (ps.get("memory") or {}).get("heap")
    if heap and heap.get("max"):
        used, mx = heap["used"], heap["max"]
        p = pct(used, mx)
        msg = f"Heap {fmt_mem(used)} von {fmt_mem(mx)} ({p:.0f}%)."
        if p > 90:
            f.append(("KRITISCH", msg + " Fast voll -> haeufiges GC / Out-of-Memory-Gefahr."))
            t.append("Mehr RAM zuweisen (-Xmx) oder Speicherfresser (Plugins/Mods, Chunks, Entities) reduzieren.")
        elif p > 80:
            f.append(("WARNUNG", msg))
        else:
            f.append(("OK", msg))
    for gname, g in (ps.get("gc") or {}).items():
        if g.get("total") and g.get("avg_time", 0) > 100:
            f.append(("WARNUNG", f'GC "{gname}": durchschnittlich {g["avg_time"]:.0f} ms pro Lauf '
                                 f'({g["total"]}x) - lange Pausen verursachen Lag.'))
            t.append("Aikar's Flags / ZGC bzw. G1 sauber konfigurieren; Heap nicht zu gross waehlen.")

    # --- CPU / System ---
    cpu = ss.get("cpu") or {}
    pu = (cpu.get("process_usage") or {}).get("last1m", 0)
    su = (cpu.get("system_usage") or {}).get("last1m", 0)
    if pu or su:
        msg = f'CPU: Prozess {pu * 100:.0f}%, System {su * 100:.0f}% ({cpu.get("threads", "?")} Threads, ' \
              f'{cpu.get("model_name", "?")}).'
        f.append(("WARNUNG" if su > 0.9 else "OK", msg + (" System ist ausgelastet." if su > 0.9 else "")))
    sysmem = (ss.get("memory") or {}).get("physical")
    if sysmem and sysmem.get("total") and pct(sysmem["used"], sysmem["total"]) > 95:
        f.append(("WARNUNG", f'System-RAM fast voll ({fmt_mem(sysmem["used"])} / {fmt_mem(sysmem["total"])}).'))
    java = ss.get("java") or {}
    jv = java.get("version", "")
    jm = re.match(r"(\d+)", jv.replace("1.", "", 1) if jv.startswith("1.") else jv)
    if jm and int(jm.group(1)) < 17:
        f.append(("WARNUNG", f"Veraltete Java-Version ({jv}). Aktuelle Minecraft-Versionen brauchen Java 17/21."))
    vm = java.get("vm_args", "")
    if vm:
        xms = re.search(r"-Xms(\S+)", vm)
        xmx = re.search(r"-Xmx(\S+)", vm)
        if xms and xmx and xms.group(1).lower() != xmx.group(1).lower():
            t.append(f"-Xms ({xms.group(1)}) und -Xmx ({xmx.group(1)}) auf denselben Wert setzen.")
        if "UseG1GC" not in vm and "UseZGC" not in vm and "UseShenandoah" not in vm:
            t.append("Keine expliziten GC-Flags gefunden - bewaehrte Startparameter (z. B. Aikar's Flags) nutzen.")

    # --- Welt ---
    world = ps.get("world") or {}
    if world.get("total_entities", 0) > 8000:
        top = sorted(world["entity_counts"].items(), key=lambda kv: -kv[1])[:3]
        f.append(("WARNUNG", f'{world["total_entities"]} Entities geladen (Top: '
                             + ", ".join(f"{k}={v}" for k, v in top) + ")."))
        t.append("Entity-Limits setzen (spawn-limits, per-chunk-Limits), Farmen/Tierzuchten begrenzen.")
    for fname, raw in cfg.items():
        try:
            c = json.loads(raw)
        except Exception:
            continue
        if isinstance(c, dict):
            vd = c.get("view-distance")
            sd_ = c.get("simulation-distance")
            if isinstance(vd, (int, float)) and vd > 10:
                t.append(f"view-distance ist {vd} ({fname}) - 8-10 spart viel CPU/Bandbreite.")
            if isinstance(sd_, (int, float)) and sd_ > 8:
                t.append(f"simulation-distance ist {sd_} ({fname}) - 5-8 reicht meist.")

    # --- Profil: wo geht die Zeit hin? ---
    threads = sd["threads"]
    mt = main_thread(threads)
    res["hot"] = []
    res["quellen"] = []
    res["threads"] = sorted(((th["name"], thread_total(th)) for th in threads),
                            key=lambda x: -x[1])[:6]
    if mt:
        res["hauptthread"] = mt["name"]
        total, self_time, source_time = analyse_thread(mt, sd["class_sources"])
        ignore = re.compile(r"Thread\.sleep|park|\.wait$|Unsafe\.|Object\.wait|epollWait|poll$")
        hot = sorted(((k, v) for k, v in self_time.items() if not ignore.search(k)),
                     key=lambda kv: -kv[1])[:12]
        res["hot"] = [(k, v, pct(v, total)) for k, v in hot]
        res["quellen"] = [(k, v, pct(v, total)) for k, v in
                          sorted(source_time.items(), key=lambda kv: -kv[1])[:10]]
        for src, v, p in res["quellen"]:
            if p > 15 and src.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit"):
                f.append(("WARNUNG", f'"{src}" verbraucht {p:.0f}% der {mt["name"]}-Zeit - '
                                     "dort zuerst ansetzen (Config pruefen / updaten / ersetzen)."))
        seen = set()
        for k, v, p in res["hot"][:8]:
            for pat, tip in HINTS:
                if re.search(pat, k) and tip not in seen and p >= 1.5:
                    seen.add(tip)
                    t.append(f"{k} ({p:.1f}%): {tip}")
                    break
    return res


def render(res, sd):
    out = []
    w = out.append
    i = res["info"]
    w("=" * 70)
    w(" SPARK-PROFIL AUSWERTUNG")
    w("=" * 70)
    w(f'Plattform : {i["plattform"]}  (MC {i["minecraft"]}, spark {i["spark"]})')
    w(f'Dauer     : {i["dauer_s"] / 60:.1f} min, Intervall {i["intervall_ms"]:g} ms, '
      f'{i["ticks"]} Ticks, {i["spieler"]} Spieler')
    if i["ersteller"]:
        w(f'Ersteller : {i["ersteller"]}')
    if i["kommentar"]:
        w(f'Kommentar : {i["kommentar"]}')

    w("\n--- BEFUNDE (Ist-Zustand) ---")
    order = {"KRITISCH": 0, "WARNUNG": 1, "OK": 2}
    for lvl, msg in sorted(res["findings"], key=lambda x: order[x[0]]):
        w(f"[{lvl:8}] {msg}")
    if not res["findings"]:
        w("(keine Plattformdaten im Profil)")

    if res.get("hauptthread"):
        w(f'\n--- WO GEHT DIE ZEIT HIN? (Thread "{res["hauptthread"]}") ---')
        if res["quellen"]:
            w("Nach Plugin/Mod:")
            for k, v, p in res["quellen"]:
                w(f"  {p:5.1f}%  {k}")
        w("Heisseste Methoden (Eigenzeit):")
        for k, v, p in res["hot"]:
            w(f"  {p:5.1f}%  {k}")
        w("Threads nach Gesamtzeit:")
        for n, v in res["threads"]:
            w(f"  {v / 1000:9.1f} s  {n}")

    w("\n--- EMPFEHLUNGEN (Soll-Zustand) ---")
    if res["tips"]:
        for tip in dict.fromkeys(res["tips"]):
            w(f"* {tip}")
    else:
        w("* Keine auffaelligen Probleme gefunden.")
    return "\n".join(out)


def render_health(rep):
    md = rep["metadata"]
    return ("Health-Report erkannt. Plattform: "
            f'{(md.get("platform_metadata") or {}).get("name", "?")}\n'
            "Fuer eine Detailauswertung bitte ein Sampler-Profil (/spark profiler) verwenden.")


def main():
    ap = argparse.ArgumentParser(description="Minecraft-Spark-Profil auslesen")
    ap.add_argument("profil", help="Spark-Link, Code oder lokale Datei")
    ap.add_argument("--json", action="store_true", help="Ergebnis als JSON ausgeben")
    a = ap.parse_args()
    data, ctype = load(a.profil)
    rep = build_report(data, ctype)
    if rep["typ"] == "health":
        print(render_health(rep))
        return
    res = analyse(rep["data"])
    if a.json:
        print(json.dumps(res, indent=2, ensure_ascii=False, default=str))
    else:
        print(render(res, rep["data"]))


if __name__ == "__main__":
    main()
