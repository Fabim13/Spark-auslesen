#!/usr/bin/env python3
"""Spark-Profil-Auslesen: liest ein Minecraft-Spark-Profil und zeigt, was los ist und was sein soll.

    python3 spark_auslesen.py https://spark.lucko.me/AbC123
    python3 spark_auslesen.py AbC123 --html bericht.html --md bericht.md
    python3 spark_auslesen.py vorher.bin nachher.bin --vergleich
    python3 spark_auslesen.py AbC123 --updates --deobf
    python3 spark_auslesen.py --verlauf

Keine externen Abhaengigkeiten: das Protobuf-Format von spark wird selbst dekodiert
(Schema: lucko/spark, spark-common/src/main/proto/spark/*.proto).
"""
import argparse
import gzip
import html as htmllib
import io
import json
import math
import os
import re
import struct
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections import Counter, defaultdict

import spark_config
import spark_detail

USERCONTENT = "https://spark-usercontent.lucko.me/"
UA = {"User-Agent": "spark-auslesen/2.0"}

# ===========================================================================
# 1. Protobuf-Dekoder (schemagesteuert)
#    Typen: int, double, str, bytes, bool, msg:<Name>, map:<key>:<value>
# ===========================================================================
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
        1: ("creator", "msg:CommandSender", False), 2: ("start_time", "int", False),
        3: ("interval", "int", False), 4: ("thread_dumper", "msg:ThreadDumper", False),
        5: ("data_aggregator", "msg:DataAggregator", False), 6: ("comment", "str", False),
        7: ("platform_metadata", "msg:PlatformMetadata", False),
        8: ("platform_statistics", "msg:PlatformStatistics", False),
        9: ("system_statistics", "msg:SystemStatistics", False),
        10: ("server_configurations", "map:str:str", False), 11: ("end_time", "int", False),
        12: ("number_of_ticks", "int", False), 13: ("sources", "map:str:msg:PluginOrMod", False),
        14: ("extra_platform_metadata", "map:str:str", False), 15: ("sampler_mode", "int", False),
        16: ("sampler_engine", "int", False), 17: ("sampler_engine_version", "str", False),
        18: ("metrics", "msg:Metrics", False),
    },
    "ThreadDumper": {1: ("type", "int", False), 2: ("ids", "int", True), 3: ("patterns", "str", True)},
    "DataAggregator": {1: ("type", "int", False), 2: ("thread_grouper", "int", False),
                       3: ("tick_length_threshold", "int", False),
                       4: ("number_of_included_ticks", "int", False)},
    "CommandSender": {1: ("type", "int", False), 2: ("name", "str", False)},
    "PluginOrMod": {1: ("name", "str", False), 2: ("version", "str", False),
                    3: ("author", "str", False), 4: ("description", "str", False),
                    5: ("builtin", "bool", False)},
    "ThreadNode": {1: ("name", "str", False), 3: ("children", "msg:StackTraceNode", True),
                   4: ("times", "double", True), 5: ("children_refs", "int", True)},
    "StackTraceNode": {3: ("class_name", "str", False), 4: ("method_name", "str", False),
                       5: ("parent_line_number", "int", False), 6: ("line_number", "int", False),
                       7: ("method_desc", "str", False), 8: ("times", "double", True),
                       9: ("children_refs", "int", True)},
    "PlatformMetadata": {1: ("type", "int", False), 2: ("name", "str", False),
                         3: ("version", "str", False), 4: ("minecraft_version", "str", False),
                         8: ("brand", "str", False), 9: ("spark_version", "str", False)},
    "SystemStatistics": {1: ("cpu", "msg:Cpu", False), 2: ("memory", "msg:SysMemory", False),
                         3: ("gc", "map:str:msg:Gc", False), 4: ("disk", "msg:Pool", False),
                         5: ("os", "msg:Os", False), 6: ("java", "msg:Java", False),
                         7: ("uptime", "int", False), 8: ("net", "map:str:msg:NetIf", False),
                         9: ("jvm", "msg:Jvm", False)},
    "NetIf": {1: ("rx_bytes_per_second", "msg:Avg", False), 2: ("tx_bytes_per_second", "msg:Avg", False),
              3: ("rx_packets_per_second", "msg:Avg", False), 4: ("tx_packets_per_second", "msg:Avg", False)},
    "Jvm": {1: ("name", "str", False), 2: ("vendor", "str", False), 3: ("version", "str", False)},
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
    "PlatformStatistics": {1: ("memory", "msg:PlatMemory", False), 2: ("gc", "map:str:msg:Gc", False),
                           3: ("uptime", "int", False), 4: ("tps", "msg:Tps", False),
                           5: ("mspt", "msg:Mspt", False), 6: ("ping", "msg:Ping", False),
                           7: ("player_count", "int", False), 8: ("world", "msg:WorldStats", False),
                           9: ("online_mode", "int", False)},
    "PlatMemory": {1: ("heap", "msg:MemUsage", False), 2: ("non_heap", "msg:MemUsage", False),
                   3: ("pools", "msg:MemPool", True), 4: ("alloc_bps_last1m", "msg:Avg", False),
                   5: ("alloc_bps_last5m", "msg:Avg", False), 6: ("alloc_bps_last15m", "msg:Avg", False)},
    "MemPool": {1: ("name", "str", False), 2: ("usage", "msg:MemUsage", False),
                3: ("collection_usage", "msg:MemUsage", False)},
    "MemUsage": {1: ("used", "int", False), 2: ("committed", "int", False),
                 3: ("init", "int", False), 4: ("max", "int", False)},
    "Tps": {1: ("last1m", "double", False), 2: ("last5m", "double", False),
            3: ("last15m", "double", False), 4: ("game_target_tps", "int", False)},
    "Mspt": {1: ("last1m", "msg:Avg", False), 2: ("last5m", "msg:Avg", False),
             3: ("game_max_ideal_mspt", "int", False)},
    "Ping": {1: ("last15m", "msg:Avg", False)},
    "Avg": {1: ("mean", "double", False), 2: ("max", "double", False), 3: ("min", "double", False),
            4: ("median", "double", False), 5: ("percentile95", "double", False)},
    "WorldStats": {1: ("total_entities", "int", False), 2: ("entity_counts", "map:str:int", False),
                   3: ("worlds", "msg:World", True), 4: ("game_rules", "msg:GameRule", True),
                   5: ("data_packs", "msg:DataPack", True)},
    "GameRule": {1: ("name", "str", False), 2: ("default_value", "str", False),
                 3: ("world_values", "map:str:str", False)},
    "DataPack": {1: ("name", "str", False), 2: ("description", "str", False),
                 3: ("source", "str", False), 4: ("builtin", "bool", False)},
    "World": {1: ("name", "str", False), 2: ("total_entities", "int", False),
              3: ("regions", "msg:Region", True)},
    "Region": {1: ("total_entities", "int", False), 2: ("chunks", "msg:Chunk", True)},
    "Chunk": {1: ("x", "int", False), 2: ("z", "int", False), 3: ("total_entities", "int", False),
              4: ("entity_counts", "map:str:int", False)},
    "WindowStatistics": {1: ("ticks", "int", False), 2: ("cpu_process", "double", False),
                         3: ("cpu_system", "double", False), 4: ("tps", "double", False),
                         5: ("mspt_median", "double", False), 6: ("mspt_max", "double", False),
                         7: ("players", "int", False), 8: ("entities", "int", False),
                         9: ("tile_entities", "int", False), 10: ("chunks", "int", False),
                         11: ("start_time", "int", False), 12: ("end_time", "int", False),
                         13: ("duration", "int", False)},
    "DoubleSeries": {1: ("start_timestamp_ms", "int", False), 2: ("timestamp_deltas_ms", "int", True),
                     3: ("values", "double", True)},
    "AvgSeries": {1: ("start_timestamp_ms", "int", False), 2: ("timestamp_deltas_ms", "int", True),
                  3: ("values", "msg:Avg", True)},
    "MemSeries": {1: ("start_timestamp_ms", "int", False), 2: ("timestamp_deltas_ms", "int", True),
                  3: ("values", "msg:MemUsage", True)},
    "WorldSeries": {1: ("start_timestamp_ms", "int", False), 2: ("timestamp_deltas_ms", "int", True),
                    3: ("values", "msg:WorldInfoV", True)},
    "WorldInfoV": {1: ("players", "int", False), 2: ("entities", "int", False),
                   3: ("tile_entities", "int", False), 4: ("chunks", "int", False)},
    "Metrics": {1: ("tps", "msg:DoubleSeries", False), 2: ("tick_duration", "msg:AvgSeries", False),
                3: ("cpu_usage_process", "msg:DoubleSeries", False), 4: ("cpu_usage_system", "msg:DoubleSeries", False),
                5: ("memory_usage_heap", "msg:MemSeries", False), 6: ("memory_usage_non_heap", "msg:MemSeries", False),
                7: ("memory_allocation", "msg:DoubleSeries", False), 8: ("world_info", "msg:WorldSeries", False),
                9: ("player_ping", "msg:AvgSeries", False)},
    # Health-Report und Heap-Summary teilen sich die Metadaten-Struktur
    "HealthData": {1: ("metadata", "msg:HealthMetadata", False),
                   2: ("time_window_statistics", "map:int:msg:WindowStatistics", False)},
    "HealthMetadata": {1: ("creator", "msg:CommandSender", False),
                       2: ("platform_metadata", "msg:PlatformMetadata", False),
                       3: ("platform_statistics", "msg:PlatformStatistics", False),
                       4: ("system_statistics", "msg:SystemStatistics", False),
                       5: ("generated_time", "int", False),
                       6: ("server_configurations", "map:str:str", False),
                       7: ("sources", "map:str:msg:PluginOrMod", False),
                       8: ("extra_platform_metadata", "map:str:str", False),
                       9: ("metrics", "msg:Metrics", False)},
    "HeapData": {1: ("metadata", "msg:HealthMetadata", False), 2: ("entries", "msg:HeapEntry", True)},
    "HeapEntry": {1: ("order", "int", False), 2: ("instances", "int", False),
                  3: ("size", "int", False), 4: ("type", "str", False)},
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
    if kind == "double":
        return struct.unpack("<d", val)[0] if wire == 1 else float(val)
    if kind == "int":
        return _signed64(val)
    if kind == "bool":
        return bool(val)
    if kind == "str":
        return val.decode("utf-8", "replace")
    return val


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
    if kind == "double":
        return list(struct.unpack(f"<{len(data) // 8}d", data))
    out, pos = [], 0
    while pos < len(data):
        v, pos = _varint(data, pos)
        out.append(_signed64(v))
    return out


_DEFAULTS = {"int": 0, "double": 0.0, "str": "", "bool": False, "bytes": b""}


def decode(name, buf):
    schema = S[name]
    obj = {}
    for _, (fname, ftype, rep) in schema.items():
        if rep:
            obj[fname] = []
        elif ftype.startswith("map:"):
            obj[fname] = {}
        elif not ftype.startswith("msg:"):
            obj[fname] = _DEFAULTS.get(ftype)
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


# ---- JSON-Variante (spark ...?raw=1&full=true bzw. spark2json) -> gleiche Struktur wie decode() ----
_JSON_ALIAS = {"platform_metadata": "platform", "creator": "user", "builtin": "builtIn"}


def _camel(name):
    p = name.split("_")
    return p[0] + "".join(x.title() for x in p[1:])


def from_json(name, obj):
    """Wandelt spark-JSON (camelCase) schemagesteuert in die dekodierte Struktur um."""
    out = {}
    obj = obj or {}
    for _, (fname, ftype, rep) in S[name].items():
        key = next((k for k in (_camel(fname), fname, _JSON_ALIAS.get(fname)) if k and k in obj), None)
        val = obj.get(key) if key else None
        if ftype.startswith("msg:"):
            sub = ftype[4:]
            out[fname] = ([from_json(sub, v) for v in val or []] if rep else (from_json(sub, val) if val else None))
            if out[fname] is None:
                out.pop(fname)
        elif ftype.startswith("map:"):
            _, kt, vt = ftype.split(":", 2)
            conv = (lambda v: from_json(vt[4:], v)) if vt.startswith("msg:") else (lambda v: v)
            out[fname] = {(int(k) if kt == "int" else k): conv(v) for k, v in (val or {}).items()}
        elif rep:
            out[fname] = list(val or [])
        else:
            out[fname] = val if val is not None else _DEFAULTS.get(ftype)
    return out


JSON_KINDS = {"sampler": "SamplerData", "heap": "HeapData", "health": "HealthData"}


# ===========================================================================
# 2. Laden, Verlauf, Datenverzeichnis
# ===========================================================================
def data_dir():
    base = os.environ.get("SPARK_AUSLESEN_HOME") or os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "SparkAuslesen")
    os.makedirs(base, exist_ok=True)
    return base


def extract_code(arg):
    m = re.search(r"spark\.lucko\.me/([A-Za-z0-9]+)", arg)
    if m:
        return m.group(1)
    return arg if re.fullmatch(r"[A-Za-z0-9]{6,20}", arg) else None


def load(arg):
    """-> (rohbytes, content_type)"""
    if os.path.isfile(arg):
        with open(arg, "rb") as f:
            data = f.read()
        ctype = ""
    else:
        code = extract_code(arg)
        if not code:
            raise SystemExit(f"'{arg}' ist weder Datei noch Spark-Link/Code.")
        try:
            with urllib.request.urlopen(urllib.request.Request(USERCONTENT + code, headers=UA), timeout=60) as r:
                data, ctype = r.read(), r.headers.get("Content-Type", "")
        except Exception as e:
            try:  # Ausweichweg: JSON-Endpunkt der Spark-Seite (kann gross sein)
                with urllib.request.urlopen(urllib.request.Request(
                        f"https://spark.lucko.me/{code}?raw=1&full=true", headers=UA), timeout=120) as r:
                    data, ctype = r.read(), "application/json"
            except Exception:
                raise SystemExit(f"Download fehlgeschlagen: {e}")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data, ctype


def detect_kind(data, ctype):
    """Content-Type oder (bei lokalen Dateien) Probe-Dekodierung."""
    for k in ("sampler", "heap", "health"):
        if k in ctype:
            return k
    best = None
    for k, name in (("sampler", "SamplerData"), ("heap", "HeapData"), ("health", "HealthData")):
        try:
            d = decode(name, data)
        except Exception:
            continue
        md = d.get("metadata") or {}
        score = bool(md) + bool((md.get("platform_metadata") or {}).get("name")) \
            + (k == "sampler" and bool(d.get("threads"))) + (k == "heap" and bool(d.get("entries")))
        if best is None or score > best[0]:
            best = (score, k)
    return best[1] if best else "sampler"


def history_path():
    import spark_github
    return os.path.join(spark_github.server_dir(), "verlauf.json")


def history_load():
    try:
        with open(history_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def history_add(quelle, res):
    m = res.get("metrics", {})
    h = history_load()
    h.append({"zeit": time.strftime("%Y-%m-%d %H:%M"), "quelle": quelle, "typ": res.get("typ"),
              "plattform": res.get("info", {}).get("plattform", ""),
              "tps": m.get("tps"), "mspt": m.get("mspt_median"), "heap": m.get("heap_pct"),
              "last": m.get("auslastung"), "top": m.get("top_source"),
              "gc": m.get("gc_share"),
              "top3": [k for k, _ in sorted((m.get("sources") or {}).items(), key=lambda kv: -kv[1])[:3]],
              "hot": [k for k, _ in sorted((m.get("hot") or {}).items(), key=lambda kv: -kv[1])[:5]]})
    with open(history_path(), "w", encoding="utf-8") as f:
        json.dump(h[-200:], f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------------------
# Gespeicherte Server-Konfigurationen (letzte ausgelesene Profile)
# ---------------------------------------------------------------------------
def config_dir():
    import spark_github
    d = os.path.join(spark_github.server_dir(), "konfigs")
    os.makedirs(d, exist_ok=True)
    return d


def config_store(quelle, res, keep=30):
    """Speichert die Konfiguration des ausgewerteten Profils (nur wenn sie sich zur letzten gespeicherten unterscheidet)."""
    flat = res.get("config_flat")
    if not flat:
        return None
    last = config_list()
    if last:
        prev = config_get(last[0]["id"])
        if prev and prev.get("files") == flat:
            prev["zeit"] = time.strftime("%Y-%m-%d %H:%M")
            prev["quelle"] = str(quelle)[:200]
            with open(os.path.join(config_dir(), last[0]["id"] + ".json"), "w", encoding="utf-8") as f:
                json.dump(prev, f, ensure_ascii=False)
            return last[0]["id"]
    m = res.get("metrics", {})
    cid = time.strftime("%Y%m%d-%H%M%S")
    data = {"id": cid, "zeit": time.strftime("%Y-%m-%d %H:%M"), "quelle": str(quelle)[:200],
            "plattform": res.get("info", {}).get("plattform", ""), "tps": m.get("tps"), "mspt": m.get("mspt_median"),
            "files": flat}
    with open(os.path.join(config_dir(), cid + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    for old in config_list()[keep:]:
        try:
            os.remove(os.path.join(config_dir(), old["id"] + ".json"))
        except OSError:
            pass
    return cid


def config_list():
    """Neueste zuerst: [{id, zeit, quelle, plattform, tps, anzahl}]"""
    out = []
    try:
        names = sorted(n for n in os.listdir(config_dir()) if n.endswith(".json"))
    except OSError:
        return out
    for n in reversed(names):
        try:
            with open(os.path.join(config_dir(), n), encoding="utf-8") as f:
                d = json.load(f)
            out.append({"id": d["id"], "zeit": d.get("zeit", ""), "quelle": d.get("quelle", ""), "plattform": d.get("plattform", ""),
                        "tps": d.get("tps"), "anzahl": sum(len(v) for v in d.get("files", {}).values())})
        except Exception:
            continue
    return out


def config_get(cid):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}", str(cid)):
        return None
    try:
        with open(os.path.join(config_dir(), cid + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def config_diff(neu, alt):
    """Unterschiede zweier gespeicherter Konfigurationen: [(art, datei, pfad, alt, neu)]"""
    out = []
    a, b = (alt or {}).get("files", {}), (neu or {}).get("files", {})
    for fid in sorted(set(a) | set(b)):
        fa, fb = a.get(fid, {}), b.get(fid, {})
        for p in sorted(set(fa) | set(fb)):
            if p not in fa:
                out.append(("neu", fid, p, None, fb[p]))
            elif p not in fb:
                out.append(("entfernt", fid, p, fa[p], None))
            elif fa[p] != fb[p]:
                out.append(("geaendert", fid, p, fa[p], fb[p]))
    return out


def baseline_rows(m, hist):
    """Vergleich mit dem eigenen Normalzustand (Median der bisherigen Profile) und wiederkehrende Verursacher."""
    import statistics
    rows = []
    for key, label, cur, unit, thr in (("mspt", "MSPT", m.get("mspt_median"), " ms", 5), ("last", "Tick-Auslastung", m.get("auslastung"), "%", 10),
                                       ("heap", "Heap", m.get("heap_pct"), "%", 10), ("gc", "GC-Anteil", m.get("gc_share"), "%", 2)):
        vals = [e[key] for e in hist if e.get(key) is not None]
        if cur is None or len(vals) < 3:
            continue
        med = statistics.median(vals)
        if cur > med * 1.4 and cur - med > thr:
            rows.append(("WARNUNG", f"{label}: {cur:.1f}{unit} liegt deutlich ueber deinem ueblichen Wert ({med:.1f}{unit}, Median von {len(vals)} Profilen) - heute stimmt etwas nicht."))
        elif cur < med * 0.7 and med - cur > thr:
            rows.append(("OK", f"{label}: {cur:.1f}{unit} liegt klar unter deinem ueblichen Wert ({med:.1f}{unit})."))
    n = len(hist) + 1
    for field, label in (("top3", "Plugin"), ("hot", "Methode")):
        cnt = Counter(x for e in hist for x in (e.get(field) or []))
        cur = list((m.get("sources") or {}) if field == "top3" else (m.get("hot") or {}))[:3 if field == "top3" else 5]
        cnt.update(cur)
        rec = [(c, k) for k, c in cnt.most_common(4) if c >= 3 and k in cur]
        for c, k in rec:
            rows.append(("TEXT", f"Wiederkehrend ({label}): {k} war in {c} von {n} Profilen unter den groessten Verbrauchern - dauerhafter Verursacher, kein Zufall."))
    return rows


def add_trend(res):
    """Fuegt einen Abschnitt 'Entwicklung' hinzu: Vergleich mit dem letzten Verlaufs-Eintrag derselben Plattform."""
    try:
        if res.get("typ") != "sampler":
            return
        m, plat = res.get("metrics", {}), res.get("info", {}).get("plattform", "")
        prev = [e for e in history_load() if e.get("typ") == "sampler" and e.get("plattform") == plat]
        if not prev:
            return
        extra = baseline_rows(m, prev)
        if extra:
            res["report"].sections.insert(2 if len(res["report"].sections) > 2 else len(res["report"].sections),
                                          ("Normalzustand und wiederkehrende Funde", extra))
        p = prev[-1]
        rows = []
        for key, label, hi_bad, unit in (("last", "Tick-Auslastung", True, "%"), ("mspt", "MSPT", True, " ms"), ("tps", "TPS", False, ""), ("heap", "Heap", True, "%")):
            cur = {"last": m.get("auslastung"), "mspt": m.get("mspt_median"), "tps": m.get("tps"), "heap": m.get("heap_pct")}[key]
            old = p.get(key)
            if cur is None or old is None:
                continue
            d = cur - old
            if abs(d) < (0.5 if key != "tps" else 0.1):
                rows.append(("TEXT", f"{label}: {cur:.1f}{unit} (unveraendert gegenueber {p['zeit']})."))
            else:
                better = (d < 0) == hi_bad
                rows.append(("OK" if better else "WARNUNG", f"{label}: {old:.1f}{unit} -> {cur:.1f}{unit} ({d:+.1f}) seit {p['zeit']} - {'besser' if better else 'schlechter'}."))
        if rows:
            res["report"].sections.insert(2 if len(res["report"].sections) > 2 else len(res["report"].sections),
                                          ("Entwicklung seit dem letzten Profil", rows))
    except Exception:
        pass


def history_text():
    h = history_load()
    if not h:
        return "Noch keine ausgewerteten Profile im Verlauf."
    f = lambda v, p="{:.1f}": "-" if v is None else p.format(v)
    rows = ["Zeit              TPS    MSPT   Heap%  Last%  Top-Plugin         Quelle"]
    for e in h[-30:]:
        rows.append(f'{e["zeit"]}  {f(e["tps"]):>5}  {f(e["mspt"]):>5}  {f(e["heap"], "{:.0f}"):>5}  '
                    f'{f(e["last"], "{:.0f}"):>5}  {(e["top"] or "-")[:17]:<17}  {e["quelle"]}')
    if len(h) >= 2 and h[-1]["tps"] is not None and h[-2]["tps"] is not None:
        d = h[-1]["tps"] - h[-2]["tps"]
        rows.append(f"\nTrend zum vorigen Profil: TPS {d:+.1f}")
    return "\n".join(rows)


# ===========================================================================
# 3. Bericht-Struktur (ein Datenmodell, drei Ausgaben: Text, Markdown, HTML)
# ===========================================================================
LEVELS = {"KRITISCH": 0, "WARNUNG": 1, "OK": 2}


class _Items(list):
    """Abschnittsliste; merkt sich den letzten Befund, damit direkt danach erzeugte Empfehlungen ihm zugeordnet werden."""

    def __init__(self, rep):
        super().__init__()
        self._rep = rep

    def append(self, it):
        super().append(it)
        if it[0] in ("KRITISCH", "WARNUNG"):
            self._rep.last = it[1]


class Tips(list):
    def __init__(self, rep):
        super().__init__()
        self._rep = rep

    def append(self, t):
        super().append(t)
        r = self._rep
        if r.last and t != r.last and t not in r.fixes.setdefault(r.last, []):
            r.fixes[r.last].append(t)


class Report:
    def __init__(self):
        self.sections = []
        self.last = None        # letzter Befund (WARNUNG/KRITISCH) im aktuellen Abschnitt
        self.fixes = {}         # Befundtext -> [Empfehlungstexte]
        self.config_items = []  # Konfig-Empfehlungen (Datei, Pfad, jetzt, Ziel ...)

    def section(self, title):
        s = (title, _Items(self))
        self.last = None
        self.sections.append(s)
        return s[1]

    def levels(self):
        return [(k, t) for _, items in self.sections for k, t in items if k in LEVELS]


def wo_zeile(rep, text):
    """Kurzer Hinweis 'Wo aendern' fuer eine Empfehlung (leer, wenn unbekannt)."""
    import spark_wo
    return spark_wo.tip_ort(text, getattr(rep, "config_items", []), getattr(rep, "config_lines", None))


def render_text(rep, head=None):
    out = []
    if head:
        out += ["=" * 70, " SPARK-PROFIL AUSWERTUNG", "=" * 70] + head
    for title, items in rep.sections:
        if not items:
            continue
        out.append(f"\n--- {title} ---")
        lv = sorted([i for i in items if i[0] in LEVELS], key=lambda x: LEVELS[x[0]])
        rest = [i for i in items if i[0] not in LEVELS]
        lines_lv = [f"[{k:8}] {t}" for k, t in lv]
        lines_rest = []
        for k, t in rest:
            lines_rest.append(f"* {t}" if k == "TIP" else t)
            if k == "TIP" and not t.startswith("Keine auffaelligen") and (w := wo_zeile(rep, t)):
                lines_rest.append(f"    → Wo ändern: {w}")
        if title.startswith(("Zeitreihen", "Speicherbereiche", "Weitere Threads")):
            out += lines_rest + lines_lv  # Diagramme/Kontext zuerst, dann Bewertung
        else:
            out += lines_lv + lines_rest
    return "\n".join(out)


def render_md(rep, head=None):
    out = ["# Spark-Profil Auswertung", ""] + [f"- {h}" for h in (head or [])]
    ic = {"KRITISCH": "🔴", "WARNUNG": "🟠", "OK": "🟢"}
    for title, items in rep.sections:
        if not items:
            continue
        out += ["", f"## {title}", ""]
        tbl = [t for k, t in items if k == "TEXT"]
        for k, t in sorted([i for i in items if i[0] in LEVELS], key=lambda x: LEVELS[x[0]]):
            out.append(f"- {ic[k]} **{k}** {t}")
        for k, t in items:
            if k == "TIP":
                out.append(f"- {t}")
                if (w := wo_zeile(rep, t)) and not t.startswith("Keine auffaelligen"):
                    out.append(f"  - *Wo ändern:* {w}")
        if tbl:
            out += ["", "```"] + tbl + ["```"]
    return "\n".join(out) + "\n"


def render_html(rep, head=None):
    css = ("body{font:15px Segoe UI,sans-serif;max-width:960px;margin:2em auto;padding:0 1em;color:#222}"
           "h1{color:#b8860b}h2{border-bottom:2px solid #f5b324;padding-bottom:3px;margin-top:1.6em}"
           ".KRITISCH{color:#c0392b;font-weight:700}.WARNUNG{color:#b9770e;font-weight:700}"
           ".OK{color:#1e8449;font-weight:700}pre{background:#f4f4f4;padding:10px;overflow:auto}"
           "li{margin:3px 0}@media print{body{margin:0}}")
    o = [f"<!doctype html><meta charset=utf-8><title>Spark-Auswertung</title><style>{css}</style>",
         "<h1>Spark-Profil Auswertung</h1>"]
    if head:
        o.append("<ul>" + "".join(f"<li>{htmllib.escape(h)}</li>" for h in head) + "</ul>")
    for title, items in rep.sections:
        if not items:
            continue
        o.append(f"<h2>{htmllib.escape(title)}</h2><ul>")
        for k, t in sorted([i for i in items if i[0] in LEVELS], key=lambda x: LEVELS[x[0]]):
            o.append(f'<li><span class="{k}">{k}</span> {htmllib.escape(t)}</li>')
        for k, t in items:
            if k == "TIP":
                w = "" if t.startswith("Keine auffaelligen") else wo_zeile(rep, t)
                o.append(f"<li>{htmllib.escape(t)}" + (f"<br><i>Wo ändern:</i> {htmllib.escape(w)}" if w else "") + "</li>")
        o.append("</ul>")
        tbl = [t for k, t in items if k == "TEXT"]
        if tbl:
            o.append("<pre>" + htmllib.escape("\n".join(tbl)) + "</pre>")
    return "\n".join(o)


# ===========================================================================
# 4. Hilfsfunktionen
# ===========================================================================
def pct(a, b):
    return 100.0 * a / b if b else 0.0


def fmt_mem(b):
    return f"{b / 1024 ** 3:.2f} GB" if b >= 1024 ** 3 else f"{b / 1024 ** 2:.0f} MB"


def spark_line(vals):
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    bars = "▁▂▃▄▅▆▇█"
    return "".join(bars[0 if hi == lo else int((v - lo) / (hi - lo) * 7)] for v in vals)


def pearson(xs, ys):
    n = len(xs)
    if n < 4:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy) if sx and sy else 0.0


def fmt_time(ms):
    return time.strftime("%H:%M", time.gmtime(ms / 1000)) + " UTC" if ms else ""


def node_total(n):
    return sum(n["times"])


def walk(thread):
    """(node_index, node, ancestors[Knoten]) fuer alle Knoten eines Threads."""
    nodes = thread["children"]
    stack = [(i, []) for i in reversed(thread["children_refs"]) if i < len(nodes)]
    while stack:
        i, anc = stack.pop()
        n = nodes[i]
        yield i, n, anc
        path = anc + [n]
        for j in reversed(n["children_refs"]):
            if j < len(nodes):
                stack.append((j, path))


def iter_nodes(thread):
    """Alle Knoten eines Threads ohne Vorfahren-Liste (schnell)."""
    nodes = thread["children"]
    stack = [i for i in thread["children_refs"] if i < len(nodes)]
    while stack:
        n = nodes[stack.pop()]
        yield n
        stack.extend(j for j in n["children_refs"] if j < len(nodes))


_IDLE_MEMO = {}


def is_idle_key(key):
    r = _IDLE_MEMO.get(key)
    if r is None:
        r = _IDLE_MEMO[key] = bool(IDLE.search(key))
    return r


def walk_state(thread, cs, mask_fn=None, cat_fn=None):
    """Tiefensuche mit mitgefuehrtem Zustand statt Vorfahren-Listen (O(n) statt O(n*Tiefe)).
    Liefert (knoten, key, parent_key, idle_in_vorfahren, letzte_quelle, quellen_der_vorfahren, maske_der_vorfahren).
    mask_fn(key) -> Bitmaske der Muster, die dieser Knoten selbst erfuellt."""
    nodes = thread["children"]
    memo = {}
    cmemo = {}
    stack = [(i, None, False, None, frozenset(), 0, None) for i in reversed(thread["children_refs"]) if i < len(nodes)]
    while stack:
        i, pkey, idle_a, last_src, srcs, amask, lcat = stack.pop()
        n = nodes[i]
        key = f'{n["class_name"]}.{n["method_name"]}'
        if cat_fn:
            c = cmemo.get(key, 0)
            if c == 0:
                c = cmemo[key] = cat_fn(key)
            lcat = c or lcat
        yield n, key, pkey, idle_a, last_src, srcs, amask, lcat
        src = cs.get(n["class_name"])
        nsrcs = srcs | {src} if src and src not in srcs else srcs
        nlast = src or last_src
        nidle = idle_a or is_idle_key(key)
        if mask_fn:
            mk = memo.get(key)
            if mk is None:
                mk = memo[key] = mask_fn(key)
            nmask = amask | mk
        else:
            nmask = 0
        for j in reversed(n["children_refs"]):
            if j < len(nodes):
                stack.append((j, key, nidle, nlast, nsrcs, nmask, lcat))


def thread_total(thread):
    nodes = thread["children"]
    return sum(node_total(nodes[i]) for i in thread["children_refs"] if i < len(nodes))


def main_thread(threads):
    for pref in ("Server thread", "Render thread", "main", "Main Thread"):
        for t in threads:
            if t["name"] == pref:
                return t
    return max(threads, key=thread_total) if threads else None


def key_of(n):
    return f'{n["class_name"]}.{n["method_name"]}'


IDLE = re.compile(r"Thread\.sleep|\.park\w*$|Object\.wait\w*$|epollWait|Parker::park|PlatformEvent::park|"
                  r"ObjectMonitor::|pthread_cond|futex|__psynch|SpinPause")


# ===========================================================================
# 5. Deobfuskierung (Mojang-Mappings / Fabric-Yarn) - optional, braucht Internet
# ===========================================================================
def _cached_download(url, name):
    p = os.path.join(data_dir(), name)
    if not os.path.exists(p):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
            blob = r.read()
        with open(p, "wb") as f:
            f.write(blob)
    with open(p, "rb") as f:
        return f.read()


def parse_proguard(text):
    """Mojang client_mappings -> (klassen{obf:named}, methoden{(obfklasse,obfmethode):named})"""
    cls, meth, cur = {}, {}, None
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        if not line.startswith(" "):
            m = re.match(r"(\S+) -> (\S+):", line)
            if m:
                cur = m.group(2)
                cls[cur] = m.group(1)
        elif cur and "(" in line:
            m = re.match(r"\s+(?:\d+:\d+:)?\S+ (\w+)\(.*\) -> (\S+)", line)
            if m:
                meth[(cur, m.group(2))] = m.group(1)
    return cls, meth


def parse_tiny2(text):
    """Fabric tiny v2 (intermediary -> named) -> (klassen, methoden{(klasse,intermediary):named})"""
    cls, meth, cur = {}, {}, None
    for line in text.splitlines():
        parts = line.split("\t")
        if parts[0] == "c" and len(parts) >= 3:
            cur = parts[1].replace("/", ".")
            cls[cur] = (parts[2] or parts[1]).replace("/", ".")
        elif parts[0] == "" and len(parts) >= 5 and parts[1] == "m" and cur:
            meth[(cur, parts[3])] = parts[4] or parts[3]
    return cls, meth


def obfuscation_kind(sd):
    sample = [n for t in sd["threads"][:3] for n in t["children"][:400]]
    if any(re.match(r"class_\d+", n["class_name"].split(".")[-1]) or n["method_name"].startswith("method_")
           for n in sample):
        return "intermediary"
    mc = [n for n in sample if re.fullmatch(r"[a-z]{1,3}(\.[a-z]{1,3})*", n["class_name"])]
    return "mojang" if len(mc) > len(sample) * 0.3 and sample else None


def apply_mappings(sd, cls, meth):
    n_changed = 0
    for t in sd["threads"]:
        for n in t["children"]:
            old_c = n["class_name"]
            new_m = meth.get((old_c, n["method_name"]))
            if new_m:
                n["method_name"] = new_m
                n_changed += 1
            if old_c in cls:
                n["class_name"] = cls[old_c]
                n_changed += 1
    sd["class_sources"] = {cls.get(k, k): v for k, v in sd["class_sources"].items()}
    return n_changed


def deobfuscate(sd, notes):
    """Wendet Mappings an. Gibt Hinweise in notes[] zurueck. Fehler brechen die Auswertung nie ab."""
    kind = obfuscation_kind(sd)
    if not kind:
        return
    mc = ((sd["metadata"] or {}).get("platform_metadata") or {}).get("minecraft_version", "")
    try:
        if kind == "mojang":
            man = json.loads(_cached_download(
                "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json", "mojang_manifest.json"))
            v = next(x for x in man["versions"] if x["id"] == mc)
            vj = json.loads(_cached_download(v["url"], f"mojang_{mc}.json"))
            txt = _cached_download(vj["downloads"]["client_mappings"]["url"], f"mojang_{mc}.txt").decode()
            cls, meth = parse_proguard(txt)
        else:
            lst = json.loads(_cached_download(f"https://meta.fabricmc.net/v2/versions/yarn/{mc}", f"yarn_{mc}.json"))
            ver = lst[0]["version"]
            jar = _cached_download(
                f"https://maven.fabricmc.net/net/fabricmc/yarn/{ver}/yarn-{ver}-mergedv2.jar", f"yarn_{ver}.jar")
            with zipfile.ZipFile(io.BytesIO(jar)) as z:
                cls, meth = parse_tiny2(z.read("mappings/mappings.tiny").decode())
        notes.append(("INFO", f"Deobfuskierung ({kind}, MC {mc}): {apply_mappings(sd, cls, meth)} Namen ersetzt."))
    except Exception as e:
        notes.append(("WARNUNG", f"Namen sind verschleiert ({kind}), Mappings konnten nicht geladen werden: {e}"))


# ===========================================================================
# 6. Plugin-Update-Pruefung (Modrinth) - optional, braucht Internet
# ===========================================================================
def _norm_ver(v):
    return re.sub(r"^v", "", re.sub(r"[-+].*$", "", v.strip().lower()))


def check_updates(sources, notes):
    api = "https://api.modrinth.com/v2/"
    done = 0
    for key, s in sorted(sources.items()):
        if s.get("builtin") or not s.get("name") or done >= 15:
            continue
        done += 1
        try:
            q = urllib.parse.quote(s["name"])
            hits = json.load(urllib.request.urlopen(
                urllib.request.Request(f"{api}search?query={q}&limit=5", headers=UA), timeout=8))["hits"]
            hit = next((h for h in hits if h["title"].lower() == s["name"].lower()
                        or h["slug"] == s["name"].lower()), None)
            if not hit:
                continue
            vers = json.load(urllib.request.urlopen(
                urllib.request.Request(f'{api}project/{hit["project_id"]}/version', headers=UA), timeout=8))
            nums = [_norm_ver(v["version_number"]) for v in vers]
            mine = _norm_ver(s.get("version", ""))
            if mine in nums and nums.index(mine) > 0:
                notes.append(("WARNUNG", f'{s["name"]} {s["version"]}: {nums.index(mine)} neuere Version(en) auf '
                                         f'Modrinth, aktuell {vers[0]["version_number"]}.'))
            elif mine not in nums and nums:
                notes.append(("INFO", f'{s["name"]} {s["version"]}: neueste Modrinth-Version ist '
                                      f'{vers[0]["version_number"]} (Versionsvergleich unsicher).'))
        except Exception:
            continue
    if not any(k == "WARNUNG" for k, _ in notes):
        notes.append(("INFO", "Update-Pruefung (Modrinth): keine veralteten Plugins gefunden bzw. nicht gelistet."))


# ===========================================================================
# 7. Konfigurations-Regeln (Paper/Spigot/Bukkit/server.properties) -> konkrete Werte
# ===========================================================================
def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, obj


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _gt(limit):
    return lambda v: (_num(v) is not None and _num(v) > limit)


def _is(val):
    return lambda v: str(v).lower() == str(val).lower()


# ===========================================================================
# 8. Regeln fuer bekannte Problemmuster
# ===========================================================================
# (Name, Regex auf "Klasse.Methode", Schwelle % der aktiven Zeit, Hinweis)
PATTERN_RULES = [
    ("Datenbank (JDBC)", r"java\.sql|com\.mysql|org\.mariadb|org\.sqlite|org\.postgresql|HikariPool|com\.zaxxer", 2.0,
     "Synchrone Datenbankzugriffe auf dem Hauptthread - Abfragen asynchron ausfuehren (Scheduler/Async-Task) und Ergebnisse cachen."),
    ("Datei-Ein-/Ausgabe", r"java\.io\.File(Input|Output)Stream|java\.nio\.file\.Files|java\.io\.RandomAccessFile", 2.0,
     "Dateizugriffe auf dem Hauptthread - Lesen/Schreiben asynchron und gebuendelt erledigen."),
    ("Netzwerk-Aufrufe", r"java\.net\.(Socket|HttpURLConnection|URL)|java\.net\.http|okhttp3", 1.5,
     "Web-/Netzwerkanfragen blockieren den Tick - ausschliesslich asynchron ausfuehren."),
    ("WorldEdit/FAWE", r"com\.sk89q\.worldedit|com\.fastasyncworldedit", 8.0,
     "Grosse WorldEdit-Operationen - in kleinere Teile aufteilen oder FAWE mit Async-Platzierung nutzen."),
    ("Reflection", r"java\.lang\.reflect|jdk\.internal\.reflect", 4.0,
     "Viel Reflection im Tick - Plugin-Autor kontaktieren oder Alternativen suchen."),
    ("Logging", r"java\.util\.logging|org\.apache\.logging|org\.slf4j", 3.0,
     "Viel Zeit mit Logging - Debug-/Spam-Ausgaben in Plugins und Konsole reduzieren."),
    ("JSON-Serialisierung", r"com\.google\.gson|com\.fasterxml\.jackson", 3.0,
     "Viel JSON-Verarbeitung auf dem Hauptthread - cachen oder asynchron erledigen."),
    ("Chunks synchron laden", r"CraftWorld\.(getChunkAt|loadChunk)|World\.getChunkAt\(|Chunk\.load", 3.0,
     "Plugins laden Chunks synchron - getChunkAtAsync/PaperLib nutzen."),
    ("Entity-Suche", r"getNearbyEntities|getEntitiesWithinRadius|World\.getEntities|getLivingEntities", 3.0,
     "Haeufige Entity-Umkreissuchen - Suchradius und Frequenz im Plugin verringern."),
    ("Hopper", r"(?i)hopper", 8.0,
     "Hopper kosten viel - Anzahl reduzieren, Hopper-Ketten vermeiden; Paper: hopper.disable-move-event, Cooldown erhoehen."),
    ("Block-Entities", r"Level\.tickBlockEntities|TickingBlockEntity", 25.0,
     "Viele tickende Block-Entities (Hopper, Oefen, Truhen...) - Anzahl pro Chunk begrenzen."),
    ("Entity-Ticking", r"EntityTickList|tickNonPassenger|Mob\.(serverAiStep|aiStep)", 40.0,
     "Entities dominieren den Tick - Mob-Farmen begrenzen, entity-activation-range & spawn-limits senken."),
    ("Chunk-Laden/Generieren", r"ChunkMap\.|ChunkHolder|ChunkGenerator|generateChunk|[Ww]orldgen|ChunkStatus", 20.0,
     "Chunks laden/generieren kostet viel - Welt vorgenerieren (Chunky), view-/simulation-distance senken."),
    ("Licht-Engine", r"LightEngine|LevelLightEngine", 6.0,
     "Licht-Updates kosten viel - grosse Bau-/Sprengaktionen und Licht-Spam pruefen."),
    ("Redstone/Pistons", r"(?i)redstone|PistonBaseBlock|ObserverBlock", 10.0,
     "Redstone/Pistons kosten viel - Clocks und grosse Maschinen pruefen."),
    ("Mob-Spawning", r"NaturalSpawner|SpawnPlacements", 10.0,
     "Mob-Spawning kostet viel - spawn-limits, Spawner und Mobfarmen pruefen."),
    ("Speichern/IO", r"RegionFile|ChunkMap\.save|saveAllChunks|writeNbt", 10.0,
     "Speichern kostet viel - Autosave-Intervall erhoehen, SSD nutzen, Backups ausserhalb der Spitzenzeit."),
    ("Plugin-Scheduler", r"CraftScheduler\.mainThreadHeartbeat|BukkitScheduler", 10.0,
     "Viele Plugin-Tasks laufen synchron im Tick - Plugin-Tasks mit der Quellen-Liste eingrenzen."),
]

# Hinweise fuer die heissesten Methoden (Eigenzeit) - nur wenn der Server ueberhaupt belastet ist
HINTS = [
    (r"(?i)hopper", "Hopper: Anzahl reduzieren, Hopper-Ketten vermeiden; Paper: hopper.disable-move-event, Cooldown erhoehen."),
    (r"(?i)(entity|mob).*(tick|collid|push|move)|pushEntities|EntityCollision",
     "Entities: Mob-/Item-Farmen begrenzen, entity-activation-range & spawn-limits senken, alte Items/Tiere entfernen."),
    (r"[Cc]hunk(Map|Holder|Provider|Loading|Gen|Status|Serializer)|generateChunk|ChunkGenerator|[Ww]orldgen",
     "Chunks laden/generieren: Welt vorgenerieren (Chunky), view-/simulation-distance senken."),
    (r"[Ll]ight(Engine|ing)", "Licht-Updates: grosse Bau-/Sprengaktionen und Licht-Spam pruefen."),
    (r"[Rr]edstone|Observer|Piston", "Redstone/Pistons: Clocks und grosse Maschinen pruefen."),
    (r"[Pp]athfind|Navigation|GoalSelector", "KI/Pathfinding: Mob-Anzahl und Despawn-Regeln pruefen."),
    (r"[Ss]pawner|NaturalSpawner|SpawnPlacement", "Mob-Spawning: spawn-limits, Spawner und Mobfarmen pruefen."),
    (r"[Ww]riteNbt|Serializ|RegionFile|[Ss]aveAll|ChunkMap\.save",
     "Speichern/IO: Autosave-Intervall erhoehen, SSD nutzen, Backups ausserhalb der Spitzenzeit."),
    (r"[Pp]acket|Netty", "Netzwerk: Anti-Cheat/Packet-Plugins pruefen, Spielerzahl vs. Bandbreite."),
]
# Nur wenn der Name wirklich Minecraft-intern ist, sind diese Hinweise aussagekraeftig


# ===========================================================================
# 9. Analyse: Plattform / Metadaten (gilt fuer Sampler, Health und Heap)
# ===========================================================================
def analyse_platform(md, rep, m, tips):
    f = rep.section("Befunde (Ist-Zustand)")
    plat = md.get("platform_metadata") or {}
    ps = md.get("platform_statistics") or {}
    ss = md.get("system_statistics") or {}

    tps = ps.get("tps")
    if tps:
        target = tps.get("game_target_tps") or 20
        v = tps["last5m"] or tps["last1m"]
        m["tps"] = v
        if v and v < target - 2:
            f.append(("KRITISCH", f"TPS nur {v:.1f} von {target} - der Server laeuft spuerbar zu langsam."))
        elif v and v < target - 0.5:
            f.append(("WARNUNG", f"TPS leicht unter Soll: {v:.1f} / {target}."))
        elif v:
            f.append(("OK", f"TPS ok: {v:.1f} / {target}."))
    mspt = ps.get("mspt")
    if mspt:
        mm = mspt.get("last5m") or mspt.get("last1m") or {}
        med, p95, mx = mm.get("median", 0), mm.get("percentile95", 0), mm.get("max", 0)
        m.update(mspt_median=med, mspt_p95=p95, mspt_max=mx)
        if med > 50:
            f.append(("KRITISCH", f"MSPT Median {med:.1f} ms > 50 ms - Ticks dauern laenger als erlaubt."))
        elif p95 > 50:
            f.append(("WARNUNG", f"MSPT 95%: {p95:.1f} ms (Median {med:.1f}) - Lag-Spitzen (max {mx:.0f} ms)."))
        elif med:
            f.append(("OK", f"MSPT ok: Median {med:.1f} ms, 95% {p95:.1f} ms."))

    heap = (ps.get("memory") or {}).get("heap")
    if heap and heap.get("max"):
        p = pct(heap["used"], heap["max"])
        m["heap_pct"] = p
        msg = f'Heap {fmt_mem(heap["used"])} von {fmt_mem(heap["max"])} ({p:.0f}%).'
        if p > 90:
            f.append(("KRITISCH", msg + " Fast voll -> haeufiges GC / Out-of-Memory-Gefahr."))
            tips.append("Mehr RAM zuweisen (-Xmx) oder Speicherfresser (Plugins/Mods, Chunks, Entities) reduzieren.")
        elif p > 80:
            f.append(("WARNUNG", msg))
        else:
            f.append(("OK", msg))
    for gname, g in (ss.get("gc") or ps.get("gc") or {}).items():
        if not g.get("total"):
            continue
        share = pct(g.get("avg_time", 0), g.get("avg_frequency", 0))
        m.setdefault("gc_share", 0.0)
        m["gc_share"] += share
        txt = (f'GC "{gname}": {g["total"]}x, {g["avg_time"]:.0f} ms pro Lauf, alle {g["avg_frequency"] / 1000:.1f} s'
               f" -> {share:.1f}% der Zeit in Garbage Collection.")
        if share > 5 or g.get("avg_time", 0) > 150:
            f.append(("WARNUNG", txt))
            tips.append("GC-Last senken: bewaehrte Startparameter (Aikar's Flags/ZGC), Heap nicht ueberdimensionieren, "
                        "Speicherfresser reduzieren.")
        else:
            f.append(("OK", txt))

    cpu = ss.get("cpu") or {}
    pu = (cpu.get("process_usage") or {}).get("last1m", 0)
    su = (cpu.get("system_usage") or {}).get("last1m", 0)
    if pu or su:
        msg = (f'CPU: Prozess {pu * 100:.0f}%, System {su * 100:.0f}% ({cpu.get("threads", "?")} Threads, '
               f'{cpu.get("model_name", "?")}).')
        f.append(("WARNUNG", msg + " System ist ausgelastet - andere Programme/Server auf dem Host?") if su > 0.9
                 else ("OK", msg))
    sysmem = (ss.get("memory") or {}).get("physical")
    if sysmem and sysmem.get("total") and pct(sysmem["used"], sysmem["total"]) > 95:
        f.append(("WARNUNG", f'System-RAM fast voll ({fmt_mem(sysmem["used"])} / {fmt_mem(sysmem["total"])}).'))
    java = ss.get("java") or {}
    jv = java.get("version", "")
    jm = re.match(r"(\d+)", jv[2:] if jv.startswith("1.") else jv)
    if jm and int(jm.group(1)) < 17:
        f.append(("WARNUNG", f"Veraltete Java-Version ({jv}). Aktuelle Minecraft-Versionen brauchen Java 17/21."))
    vm = java.get("vm_args", "")
    if vm:
        xms, xmx = re.search(r"-Xms(\S+)", vm), re.search(r"-Xmx(\S+)", vm)
        if xms and xmx and xms.group(1).lower() != xmx.group(1).lower():
            tips.append(f"-Xms ({xms.group(1)}) und -Xmx ({xmx.group(1)}) auf denselben Wert setzen.")
        if not re.search(r"UseG1GC|UseZGC|UseShenandoah|UseParallelGC", vm):
            tips.append("Keine expliziten GC-Flags gefunden - bewaehrte Startparameter (z. B. Aikar's Flags) nutzen.")

    world = ps.get("world") or {}
    if world.get("total_entities", 0) > 8000:
        top = sorted(world["entity_counts"].items(), key=lambda kv: -kv[1])[:3]
        f.append(("WARNUNG", f'{world["total_entities"]} Entities geladen (Top: '
                             + ", ".join(f"{k}={v}" for k, v in top) + ")."))
        tips.append("Entity-Limits setzen (spawn-limits, per-chunk-Limits), Farmen/Tierzuchten begrenzen.")
    chunks = [(c["total_entities"], w["name"], c) for w in world.get("worlds", []) for r in w["regions"]
              for c in r["chunks"]]
    if chunks:
        h = rep.section("Entity-Hotspots (Chunks)")
        for n, wn, c in sorted(chunks, key=lambda x: -x[0])[:5]:
            top = max(c["entity_counts"].items(), key=lambda kv: kv[1])[0] if c["entity_counts"] else "?"
            h.append(("TEXT", f'{n:5} Entities  Welt {wn}  Chunk ({c["x"]}, {c["z"]})  '
                              f'Block ~ x={c["x"] * 16}, z={c["z"] * 16}  Haupttyp: {top}'))
        if chunks and max(chunks, key=lambda x: x[0])[0] > 200:
            tips.append("Chunks mit hunderten Entities (siehe Entity-Hotspots) aufraeumen oder Farm dort begrenzen.")

    return plat, ps


def config_section(md, rep, tips, healthy, window_stats=None):
    """Konfigurations-Analyse (Paper/Spigot/Bukkit/server.properties) - siehe spark_config.py."""
    spark_config.einstellungen_laden()
    full, _ = spark_config.analyse_config(md, rep, tips, healthy, window_stats)
    return full


def analyse_threads(sd, md, rep, tips, m, dur, main):
    """Weitere Threads (Netty, Chunk-Worker, Async-Tasks ...): Last, teuerste Methoden, Plugin-Zuordnung."""
    others = [t for t in sd["threads"] if t is not main]
    if not others:
        return
    cs = sd["class_sources"]
    dur_ms = max(dur * 1000, 1)
    sec = rep.section("Weitere Threads (Hintergrund-Arbeit)")
    rows = []
    for t in others:
        nodes = t["children"]
        tot = thread_total(t)
        if tot <= 0:
            continue
        idle, stats, srcs_t = 0.0, defaultdict(float), defaultdict(float)
        for n, key, pkey, idle_a, last_src, srcs, amask, lcat in walk_state(t, cs):
            if idle_a or is_idle_key(key):
                if not idle_a and is_idle_key(key):
                    idle += node_total(n)
                continue
            own_t = max(node_total(n) - sum(node_total(nodes[j]) for j in n["children_refs"] if j < len(nodes)), 0)
            stats[key] += own_t
            sr = cs.get(n["class_name"]) or last_src
            if sr:
                srcs_t[sr] += own_t
        active = max(tot - idle, 0)
        rows.append((active, t["name"], tot, idle, stats, srcs_t))
    rows.sort(key=lambda r: -r[0])
    if not rows:
        return
    sec.append(("TEXT", "Aktive Arbeit pro Thread-Gruppe (1,00 = ein Kern dauerhaft ausgelastet; ohne Leerlauf):"))
    for active, name, tot, idle, stats, srcs in rows[:10]:
        cores = active / dur_ms
        lvl = "WARNUNG" if cores > 0.8 else "TEXT"
        top = sorted(stats.items(), key=lambda kv: -kv[1])[:3]
        sec.append((lvl, f"  {cores:5.2f} Kerne  {name}"))
        for k, v in top:
            if v > 0:
                sec.append(("TEXT", f"            {pct(v, active):4.0f} %  {k}"))
        if srcs:
            sp = max(srcs.items(), key=lambda kv: kv[1])
            if pct(sp[1], active) > 20:
                sec.append(("TEXT", f"            Plugin/Mod: {sp[0]} ({pct(sp[1], active):.0f} % dieser Thread-Arbeit)"))
        nl = name.lower()
        if cores > 0.8 and re.search(r"netty|epoll|nio", nl):
            tips.append(f"Netty-Thread '{name}' ist nahezu voll ausgelastet - Netzwerk/Spieleranzahl/Paket-Last pruefen (Proxy, Via-Plugins, Packet-Limiter).")
        elif cores > 0.8 and re.search(r"chunk|worker|io", nl):
            tips.append(f"Hintergrund-Thread '{name}' ist ausgelastet - Chunk-Generierung/IO pruefen (Vorgenerierung mit Chunky, Weltgrenze, schnellere SSD).")
        elif cores > 0.8 and re.search(r"scheduler|async", nl):
            tips.append(f"Async-Thread '{name}' ist ausgelastet - asynchrone Plugin-Tasks (Datenbank, HTTP) pruefen.")
    return rows


def analyse_sampler_settings(md, dur, rep, sd):
    s = rep.section("Profil-Qualitaet (spark-Einstellungen)")
    interval = (md.get("interval") or 0) / 1000
    agg = md.get("data_aggregator") or {}
    td = md.get("thread_dumper") or {}
    if dur and dur < 30:
        s.append(("WARNUNG", f"Profil dauert nur {dur:.0f} s - unter ca. 30 s sind die Zahlen unzuverlaessig."))
    elif dur:
        s.append(("OK", f"Profildauer {dur / 60:.1f} min."))
    if interval and interval > 10:
        s.append(("WARNUNG", f"Sampling-Intervall {interval:g} ms ist grob - 4 ms (Standard) liefert genauere Werte."))
    if agg.get("type") == 1:
        thr = agg.get("tick_length_threshold") or 0
        s.append(("WARNUNG",
                  f"Ticked-Modus (nur Ticks > {thr / 1000:g} ms): Das Profil zeigt NUR laggy Ticks - "
                  "Prozente gelten fuer Lagspitzen, nicht fuer den Normalbetrieb."))
    if md.get("sampler_mode") == 1:
        s.append(("WARNUNG", "Allocation-Profil: Werte sind Speicherallokationen (nicht CPU-Zeit)."))
    elif md.get("sampler_mode") == 2:
        s.append(("WARNUNG", "Lock-Profil: Werte zeigen Wartezeit auf Locks, keine CPU-Last."))
    if td.get("type") == 1:
        s.append(("INFO", "Nur bestimmte Threads wurden aufgezeichnet - andere Threads fehlen im Profil."))
    if md.get("sampler_engine") == 1:
        s.append(("OK", "Async-Profiler-Engine (genauer als Java-Sampler)."))
    return s


def analyse_timeline(sd, md, rep, m, tips, main):
    tw, stats = sd["time_windows"], sd["time_window_statistics"]
    rows = [(w, stats[w]) for w in tw if w in stats]
    sec = rep.section("Zeitverlauf (pro Zeitfenster)")
    if len(rows) < 2:
        return
    mspt = [s["mspt_median"] for _, s in rows]
    tpsv = [s["tps"] for _, s in rows]
    sec.append(("TEXT", "MSPT-Median : " + spark_line(mspt) + f"  ({min(mspt):.0f}-{max(mspt):.0f} ms)"))
    sec.append(("TEXT", "TPS         : " + spark_line(tpsv) + f"  ({min(tpsv):.1f}-{max(tpsv):.1f})"))
    sec.append(("TEXT", "Spieler     : " + spark_line([s["players"] for _, s in rows])))
    sec.append(("TEXT", "Entities    : " + spark_line([s["entities"] for _, s in rows])))
    if len(rows) <= 30:
        sec.append(("TEXT", "Fenster   Zeit        Ticks   TPS  MSPT med/max  Spieler  Entities  Chunks"))
        for w, s in rows:
            sec.append(("TEXT", f'{w:6}   {fmt_time(s["start_time"]):<11} {s["ticks"]:5} {s["tps"]:5.1f}  '
                                f'{s["mspt_median"]:5.1f}/{s["mspt_max"]:<6.0f} {s["players"]:7} {s["entities"]:9} {s["chunks"]:7}'))
    spikes = [(w, s) for w, s in rows if s["mspt_max"] > 100]
    if spikes:
        worst = max(spikes, key=lambda x: x[1]["mspt_max"])
        sec.append(("WARNUNG", f"Lag-Spitzen: {len(spikes)} von {len(rows)} Zeitfenstern mit Ticks > 100 ms "
                               f'(schlimmster {worst[1]["mspt_max"]:.0f} ms um {fmt_time(worst[1]["start_time"]) or "Fenster " + str(worst[0])}).'))
    med_all = sorted(mspt)[len(mspt) // 2]
    bad = [(w, s) for w, s in rows if med_all and s["mspt_median"] > 1.8 * med_all]
    if bad:
        sec.append(("WARNUNG", f"{len(bad)} Fenster sind mehr als 1,8x langsamer als der Median "
                               f"({med_all:.1f} ms) - Last ist nicht gleichmaessig."))
    for name, vals, tip in (("Spielerzahl", [s["players"] for _, s in rows],
                             "Lag waechst mit der Spielerzahl - Spieler-bezogene Last (Chunks, Entities pro Spieler, Plugins) pruefen."),
                            ("Entity-Zahl", [s["entities"] for _, s in rows],
                             "Lag waechst mit der Entity-Zahl - Entity-Limits und Farmen begrenzen."),
                            ("Chunk-Zahl", [s["chunks"] for _, s in rows],
                             "Lag waechst mit geladenen Chunks - view-/simulation-distance senken.")):
        r = pearson(vals, mspt)
        if abs(r) >= 0.7 and r > 0:
            sec.append(("WARNUNG", f"Zusammenhang: MSPT folgt der {name} (Korrelation {r:.2f})."))
            tips.append(tip)
    # Was war im schlechtesten Fenster anders?
    if main and main["times"] and len(main["times"]) == len(tw):
        wi = max(range(len(rows)), key=lambda i: rows[i][1]["mspt_median"] + rows[i][1]["mspt_max"] / 100)
        widx = tw.index(rows[wi][0])
        top = window_hot(main, widx)
        base = window_hot(main, None)
        if top:
            sec.append(("TEXT", f"\nSchlechtestes Fenster {rows[wi][0]} ({fmt_time(rows[wi][1]['start_time'])}): "
                                "Hotspots dort vs. Durchschnitt"))
            for k, v in top:
                b = base.get(k, 0)
                sec.append(("TEXT", f"  {v:5.1f}%  (sonst {b:4.1f}%)  {k}"))
            m["worst_window"] = rows[wi][0]
    return sec


def window_hot(thread, widx, k=5):
    """Eigenzeit-Anteile je Methode (in %), fuer ein Fenster oder (widx=None) fuer alle -> top k Liste bzw. dict."""
    nodes = thread["children"]
    selfs = defaultdict(float)
    total = 0.0
    t = lambda x: x["times"][widx] if widx is not None and widx < len(x["times"]) else (
        0.0 if widx is not None else node_total(x))
    for n in iter_nodes(thread):
        kids = sum(t(nodes[j]) for j in n["children_refs"] if j < len(nodes))
        key = key_of(n)
        if is_idle_key(key):
            continue
        selfs[key] += max(t(n) - kids, 0)
    total = sum(selfs.values())
    res = {kk: pct(v, total) for kk, v in selfs.items()}
    if widx is None:
        return res
    return sorted(res.items(), key=lambda kv: -kv[1])[:k]


# ===========================================================================
# 10. Analyse: Profil (Hotspots, Quellen, Aufrufer, Regeln)
# ===========================================================================
# Tick-Anatomie: grobe Kategorien (Methode -> Bereich). Reihenfolge = Prioritaet (erste Uebereinstimmung gewinnt).
CATEGORIES = [
    ("Garbage Collection / JVM", r"G1|ZGC|Shenandoah|SafepointSynchronize|VM_|GC |Concurrent Mark|jdk\.internal\.misc\.Unsafe\.park"),
    ("Netzwerk / Pakete", r"net\.minecraft\.network|PacketListener|ServerGamePacketListenerImpl|ServerConnection|io\.netty|PacketEncoder|PacketDecoder|FriendlyByteBuf"),
    ("Redstone / Blockupdates", r"Redstone|Observer|Piston|NeighborUpdater|ChainRestrictedNeighborUpdater|updateNeighbo|BlockBehaviour\.(update|neighborChanged)|DiodeBlock|RepeaterBlock|Comparator"),
    ("Hopper / Container", r"[Hh]opper|Container.*(tick|transfer)|Dropper|Dispenser"),
    ("Block-Entities", r"BlockEntity|TileEntity|LevelChunk\\$.*Ticker|updateBlockEntityTicker|tickBlockEntities"),
    ("Mob-KI / Pathfinding", r"[Pp]athfind|PathNavigation|GoalSelector|Brain\.|Sensor|Behavior|MoveControl|LookControl|JumpControl|ai\.goal|Villager"),
    ("Mob-Spawning", r"NaturalSpawner|SpawnPlacement|BaseSpawner|[Ss]pawnerBlock|MobSpawn|PhantomSpawner|PatrolSpawner|CatSpawner|WanderingTraderSpawner"),
    ("Entities (Bewegung/Kollision/Tick)", r"EntityTickList|tickNonPassenger|Entity\.(tick|move|baseTick|push)|LivingEntity\.(tick|aiStep|travel|push)|EntityLookup|collid|pushEntities|ItemEntity"),
    ("Chunks laden/generieren", r"ChunkMap|ChunkHolder|ServerChunkCache|ChunkGenerator|ChunkStatus|NoiseBasedChunk|WorldGen|worldgen|ChunkTaskScheduler|Chunk(Load|Gen|Task)|PoiManager|StructureManager"),
    ("Licht", r"LightEngine|ThreadedLevelLightEngine|LightStorage|SkyLight|BlockLight"),
    ("Welt/Block-Ticks (Random, Flüssigkeit)", r"tickChunk|randomTick|ServerLevel\.tick|LevelTicks|tickFluid|tickBlock|FluidState|BlockTick|Fire|Crop|Grass|Leaves"),
    ("Speichern / Disk-IO", r"RegionFile|saveAll|ChunkSerializer|writeNbt|NbtIo|PlayerList\.save|ChunkStorage|IOWorker|saveChunk|FileChannel|Files\."),
    ("Befehle / Datapacks / Funktionen", r"Commands\.|CommandDispatcher|ServerFunctionManager|CommandFunction|ExecutionContext|CommandSourceStack"),
    ("Scheduler / Plugin-Tasks", r"CraftScheduler|CraftTask|BukkitRunnable|Scheduler|TaskScheduler|FoliaScheduler|CraftAsync"),
    ("Events (Plugins)", r"PluginManager\.callEvent|SimplePluginManager|RegisteredListener|EventExecutor|callEvent|fireEvent"),
    ("Spielerverwaltung / Chat", r"PlayerList|ServerPlayer\.|ChatMessage|PlayerChunkSender|ChunkSender|sendChunk|ClientboundLevelChunk"),
]
_CATS = [(n, re.compile(p)) for n, p in CATEGORIES]
CATEGORY_TIPS = {
    "Block-Entities": "Tile-Entities (Truhen, Trichter, Schilder, Spawner) reduzieren; Paper: hopper.cooldown-when-full, tick-rates (container-update/mob-spawner) pruefen.",
    "Hopper / Container": "Trichter-Ketten vermeiden, Paper: hopper.disable-move-event (Plugin-Kompatibilitaet pruefen), spigot.yml ticks-per.hopper-check erhoehen, hopper.ignore-occluding-blocks.",
    "Redstone / Blockupdates": "Redstone-Clocks/Observer-Ketten abschalten; Paper: misc.redstone-implementation=ALTERNATE_CURRENT testen.",
    "Mob-KI / Pathfinding": "Weniger Mobs/Villager (Limiter), entity-activation-range senken, Paper: update-pathfinding-on-block-update=false.",
    "Mob-Spawning": "spawn-limits und ticks-per.monster-spawns senken, mob-spawn-range an simulation-distance anpassen, per-player-mob-spawns aktivieren.",
    "Entities (Bewegung/Kollision/Tick)": "Entity-Zahl reduzieren (Farmen, Items), collisions.max-entity-collisions senken, Armorstand-Ticks/Kollisionen pruefen.",
    "Chunks laden/generieren": "Welt vorgenerieren (Chunky), Weltgrenze setzen, view-/simulation-distance senken, max-auto-save-chunks-per-tick pruefen.",
    "Licht": "Licht-Updates durch grosse Bau-/Sprengaktionen vermeiden; Chunks vorgenerieren.",
    "Welt/Block-Ticks (Random, Flüssigkeit)": "random_tick_speed pruefen, Paper tick-rates (grass-spread, dry-farmland) erhoehen, Fluessigkeits-/Feuerfarmen begrenzen.",
    "Speichern / Disk-IO": "Autosave seltener/gleichmaessiger (max-auto-save-chunks-per-tick), schnellere SSD, Backups in Randzeiten.",
    "Netzwerk / Pakete": "Anti-Cheat/Packet-Plugins pruefen, Proxy-Kompression (network-compression-threshold) und view-distance senken.",
    "Scheduler / Plugin-Tasks": "Plugin-Tasks mit kurzen Intervallen (Hologramme, Scoreboards, Auto-Nachrichten) vergroessern oder asynchron machen.",
    "Events (Plugins)": "Plugins mit vielen Event-Listenern (Schutz, Logging, Anti-Cheat) pruefen; unnoetige Plugins entfernen.",
    "Befehle / Datapacks / Funktionen": "Datapack-Funktionen mit tick-Tag und Befehlsblock-Uhren pruefen; max_command_forks/Kettenlaenge begrenzen.",
}


def categorize(key):
    """Ordnet eine Methode einem Bereich zu (oder None)."""
    for name, rx in _CATS:
        if rx.search(key):
            return name
    return None


def load_ok(m):
    """True, wenn der Server genug ausgelastet ist, dass Einzelposten relevant sind."""
    return (m.get("auslastung") or 0) >= 35


def analyse_profile(sd, rep, m, tips):
    threads = sd["threads"]
    mt = main_thread(threads)
    if not mt:
        return None
    cs = sd["class_sources"]
    nodes = mt["children"]
    total = thread_total(mt)
    idle = 0.0
    for n, key, pkey, idle_a, last_src, srcs, amask, lcat in walk_state(mt, cs):
        if not idle_a and is_idle_key(key):
            idle += node_total(n)
    work = max(total - idle, 0) or total
    m["auslastung"] = pct(work, total)
    m["main_total_ms"], m["main_active_ms"] = total, work

    stats = defaultdict(lambda: {"self": 0.0, "lines": Counter(), "callers": Counter(), "src": Counter()})
    src_time = defaultdict(float)
    pat_time = defaultdict(float)
    pat_rx = [(name, re.compile(pat)) for name, pat, _, _ in PATTERN_RULES]

    n_pat = len(pat_rx)
    EP = [("Event-Listener", re.compile(r"SimplePluginManager\.callEvent|RegisteredListener\.callEvent|EventExecutor\.execute|TimedEventExecutor")),
          ("Befehl", re.compile(r"PluginCommand\.execute|SimpleCommandMap\.dispatch|CraftServer\.dispatchCommand")),
          ("Scheduler-Task", re.compile(r"CraftScheduler\.mainThreadHeartbeat|CraftTask\.run|CraftScheduler\$|FoliaRunnable|BukkitRunnable\.run"))]
    handlers = defaultdict(lambda: defaultdict(float))

    def pat_mask(key):
        mk = sum(1 << k for k, (_, rx) in enumerate(pat_rx) if rx.search(key))
        return mk | sum(1 << (n_pat + j) for j, (_, rx) in enumerate(EP) if rx.search(key))

    cat_time = defaultdict(float)
    pframes = defaultdict(lambda: defaultdict(float))
    for n, key, pkey, idle_a, last_src, srcs, amask, lcat in walk_state(mt, cs, pat_mask, categorize):
        if idle_a or is_idle_key(key):
            continue
        tot = node_total(n)
        kids = sum(node_total(nodes[j]) for j in n["children_refs"] if j < len(nodes))
        self_t = max(tot - kids, 0)
        st = stats[key]
        st["self"] += self_t
        st["lines"][n["line_number"]] += self_t
        if pkey:
            st["callers"][pkey] += self_t
        if last_src:
            st["src"][last_src] += self_t
        src = cs.get(n["class_name"])
        if src and last_src is None:   # erster Plugin-Frame unterhalb eines Einstiegspunkts
            for j in (1, 2, 0):        # Befehl/Task haben Vorrang vor dem allgemeinen Event-Aufruf
                if amask >> (n_pat + j) & 1:
                    handlers[EP[j][0]][(src, key)] += tot
                    break
        if src and self_t > 0:
            pframes[src][(n["class_name"], n.get("method_name", ""), n["line_number"])] += self_t
        if src and src not in srcs:
            src_time[src] += tot
        own = pat_mask(key)
        new = own & ~amask
        if new:
            for k, (name, _) in enumerate(pat_rx):
                if new >> k & 1:
                    pat_time[name] += tot
        cat_time[lcat or "Sonstiges"] += self_t
    m["kategorien"] = {k: pct(v, work) for k, v in cat_time.items()}
    m["plugin_frames"] = {pl: [(pct(v, work), c, me, ln) for (c, me, ln), v in sorted(fr.items(), key=lambda kv: -kv[1])[:5]]
                          for pl, fr in pframes.items()}

    sec = rep.section(f'Wo geht die Zeit hin? (Thread "{mt["name"]}")')
    sec.append(("TEXT", f"Prozente beziehen sich auf die AKTIVE Zeit (Leerlauf/sleep {pct(idle, total):.0f}% abgezogen)."))
    if mt["name"] == "Server thread" and total:
        load = m["auslastung"]
        lvl = "KRITISCH" if load > 95 else "WARNUNG" if load > 70 else "OK"
        sec.append((lvl, f"Tick-Auslastung: {load:.0f}% der Zeit wird gearbeitet, {100 - load:.0f}% ist Leerlauf "
                         f"({'kein Puffer mehr' if load > 95 else 'wenig Reserve' if load > 70 else 'genug Reserve'})."))
    sources = sorted(((k, v, pct(v, work)) for k, v in src_time.items()), key=lambda x: -x[2])[:10]
    if sources:
        m["top_source"] = sources[0][0]
        m["sources"] = {k: p for k, _, p in sources}
        sec.append(("TEXT", "\nNach Plugin/Mod:"))
        meta = (sd["metadata"] or {}).get("sources") or {}
        for k, v, p in sources:
            ver = next((s["version"] for s in meta.values() if s.get("name") == k), "")
            sec.append(("TEXT", f"  {p:5.1f}%  {k} {ver}".rstrip()))
        for k, v, p in sources:
            if p > 15 and k.lower() not in ("minecraft", "java", "paper", "spigot", "bukkit", "fabric", "forge"):
                sec.append(("WARNUNG", f'"{k}" verbraucht {p:.0f}% der aktiven Zeit - dort zuerst ansetzen '
                                       "(Config pruefen, updaten, ersetzen)."))
    hot = [x for x in sorted(stats.items(), key=lambda kv: -kv[1]["self"]) if x[1]["self"] > 0][:12]
    m["hot"] = {k: pct(v["self"], work) for k, v in hot}
    sec.append(("TEXT", "\nHeisseste Methoden (Eigenzeit), Zeile, wer ruft sie auf:"))
    for k, v in hot:
        line = v["lines"].most_common(1)[0][0] if v["lines"] else 0
        caller = v["callers"].most_common(1)[0][0] if v["callers"] else "-"
        src = v["src"].most_common(1)[0][0] if v["src"] else ""
        sec.append(("TEXT", f'  {pct(v["self"], work):5.1f}%  {k}' + (f":{line}" if line > 0 else "")))
        sec.append(("TEXT", f'          <- {caller}' + (f"   [Plugin: {src}]" if src else "")))
    m["einstiege"] = {k: sorted(((pct(v, work), pl, me) for (pl, me), v in d.items()), reverse=True)[:8] for k, d in handlers.items()}
    if handlers:
        hs = rep.section("Einstiegspunkte der Plugins (Events, Befehle, Tasks)")
        hs.append(("TEXT", "Zeit, die Plugin-Code beim Aufruf durch den Server verbraucht (inkl. Unteraufrufe), nach Listener/Befehl/Task:"))
        for kind, rows in m["einstiege"].items():
            hs.append(("TEXT", f"{kind}:"))
            for p_, pl, me in rows[:6]:
                if p_ < 0.3:
                    continue
                hs.append(("WARNUNG" if p_ >= 8 and load_ok(m) else "TEXT", f"  {p_:5.1f}%  {me}   [Plugin: {pl}]"))
                if p_ >= 8 and load_ok(m):
                    tips.append(f"{kind} {me} ({p_:.0f}%): kostet viel Zeit - Handler frueh abbrechen, schwere Arbeit asynchron/gebuendelt ausfuehren.")
    cats = sorted(m["kategorien"].items(), key=lambda kv: -kv[1])
    if cats:
        nt = (sd["metadata"] or {}).get("number_of_ticks") or 0
        ca = rep.section("Tick-Anatomie (wofuer die aktive Zeit ausgegeben wird)")
        ca.append(("TEXT", "Jede Eigenzeit wird dem naechsten passenden Bereich in der Aufrufkette zugeordnet" +
                   (f"; ca. {work / nt:.1f} ms aktive Zeit pro Tick." if nt else ".")))
        for k, p in cats[:10]:
            if p < 0.5:
                continue
            ms = f"  ~{p / 100 * work / nt:5.2f} ms/Tick" if nt else ""
            ca.append(("TEXT", f"  {p:5.1f}%  {'█' * int(p / 2.5):<20} {k}{ms}"))
        top, tp = cats[0]
        if top != "Sonstiges" and tp >= 30:
            ca.append(("TEXT", f"Groesster Bereich: {top} ({tp:.0f} %) - dort liegt der groesste Hebel."))
            m["top_kategorie"] = top
        for k, p in cats[:3]:
            tip = CATEGORY_TIPS.get(k)
            if tip and p >= 15 and m["auslastung"] >= 35:
                tips.append(f"{k} ({p:.0f} %): {tip}")
    load = m["auslastung"]
    relevant = lambda p, thr: p >= thr and (load >= 35 or p * load / 100 >= 2)  # Anteil am Tick-Budget
    m["belastet"] = load >= 35
    seen = set()
    for k, v in hot[:8]:
        p = pct(v["self"], work)
        for pat, tip in HINTS:
            if re.search(pat, k) and tip not in seen and relevant(p, 1.5):
                seen.add(tip)
                tips.append(f"{k} ({p:.1f}%): {tip}")
                break
    pr = rep.section("Bekannte Problemmuster")
    for name, pat, thr, tip in PATTERN_RULES:
        p = pct(pat_time.get(name, 0), work)
        if relevant(p, thr) and load >= 35:
            pr.append(("WARNUNG", f"{name}: {p:.1f}% der aktiven Zeit ({p * load / 100:.1f}% des Tick-Budgets). {tip}"))
            tips.append(f"{name} ({p:.0f}%): {tip}")
        elif relevant(p, thr):
            pr.append(("TEXT", f"Groesster Kostenpunkt, bei der aktuellen Last unkritisch: {name} = {p:.1f}% der aktiven Zeit "
                               f"({p * load / 100:.1f}% des Tick-Budgets). Wird bei mehr Spielern relevant. {tip}"))
        elif p >= thr:
            pr.append(("OK", f"{name}: {p:.1f}% der aktiven Zeit, aber der Server ist kaum ausgelastet ({load:.0f}%) - unkritisch."))
    if not pr:
        pr.append(("OK", "Keine der bekannten Problemmuster (Datenbank, Datei-IO, Netzwerk, Reflection ...) auffaellig."))
    th = rep.section("Threads nach Gesamtzeit")
    for n, v in sorted(((t["name"], thread_total(t)) for t in threads), key=lambda x: -x[1])[:6]:
        th.append(("TEXT", f"  {v / 1000:9.1f} s  {n}"))
    return mt


# ===========================================================================
# 11. Haupt-Analysen (Sampler / Health / Heap)
# ===========================================================================
def head_lines(md, dur, extra=None):
    plat = md.get("platform_metadata") or {}
    ps = md.get("platform_statistics") or {}
    h = [f'Plattform : {plat.get("name", "?")} {plat.get("version", "")} '
         f'(MC {plat.get("minecraft_version", "")}, spark {plat.get("spark_version", "")})']
    if dur:
        h.append(f'Dauer     : {dur / 60:.1f} min, {ps.get("player_count", 0)} Spieler')
    creator = (md.get("creator") or {}).get("name")
    if creator:
        h.append(f"Ersteller : {creator}")
    if md.get("comment"):
        h.append(f'Kommentar : {md["comment"]}')
    return h + (extra or [])


def plugin_section(md, rep, sources_pct):
    src = md.get("sources") or {}
    if not src:
        return
    s = rep.section("Plugins/Mods im Profil")
    names = sorted(((v.get("name", k), v.get("version", ""), v.get("author", "")) for k, v in src.items()
                    if not v.get("builtin")), key=lambda x: -(sources_pct or {}).get(x[0], 0))
    s.append(("TEXT", f"{len(names)} Plugins/Mods (ohne eingebaute)"))
    for n, v, a in names[:40]:
        p = (sources_pct or {}).get(n)
        s.append(("TEXT", f"  {n} {v}" + (f"  - {a[:40]}{'...' if len(a) > 40 else ''}" if a else "") + (f"  [{p:.1f}% Last]" if p else "")))


def verdict(rep, m, md, dur):
    lv = rep.levels()
    crit = [t for k, t in lv if k == "KRITISCH"]
    warn = [t for k, t in lv if k == "WARNUNG"]
    v = []
    if crit:
        v.append(("KRITISCH", f"{len(crit)} kritische Probleme gefunden - zuerst: {crit[0]}"))
    elif m.get("belastet") or (m.get("tps") or 20) < 19.5:
        v.append(("WARNUNG", "Der Server ist belastet - siehe Hotspots und Empfehlungen."))
    else:
        v.append(("OK", "Der Server laeuft gesund (TPS, MSPT und Tick-Auslastung unauffaellig)."))
    players = (md.get("platform_statistics") or {}).get("player_count", 0)
    if players == 0:
        v.append(("WARNUNG", "Beim Profil waren 0 Spieler online - es zeigt nur den Leerlauf. "
                             "Fuer Lag-Suche ein Profil WAEHREND des Lags aufnehmen (/spark profiler start, 2-5 Min)."))
    if warn and not crit:
        v.append(("TEXT", f"{len(warn)} Warnungen (Details unten)."))
    return v


def tip_score(t):
    """Grobe Prioritaet einer Empfehlung (hoeher = wichtiger)."""
    if re.search(r"KONFLIKT|zu alt|Leck|fast voll|Out ?Of ?Memory|Swap", t):
        return 90
    if "emulierte CPU" in t:
        return 70
    if "[Wirkung hoch]" in t:
        return 60
    if "[Wirkung mittel]" in t:
        return 35
    if "[Wirkung niedrig]" in t:
        return 10
    mm = re.search(r"\((\d+(?:\.\d+)?)\s?%\)", t)
    if mm:
        return min(float(mm.group(1)) + 30, 85)
    return 25


def top_measures(tips, n=5):
    seen, ranked = set(), []
    for i, t in enumerate(tips):
        if t in seen:
            continue
        seen.add(t)
        ranked.append((-tip_score(t), i, t))
    return [t for _, _, t in sorted(ranked)[:n]]


def analyse(sd, opts=None):
    opts = opts or {}
    md = sd.get("metadata") or {}
    rep, m = Report(), {}
    tips = Tips(rep)
    notes = []
    if opts.get("deobf"):
        deobfuscate(sd, notes)
    dur = max((md.get("end_time", 0) - md.get("start_time", 0)) / 1000, 0)
    analyse_platform(md, rep, m, tips)
    analyse_sampler_settings(md, dur, rep, sd)
    import spark_vertiefung
    spark_vertiefung.kontext(md, rep, tips, dur)
    alloc = md.get("sampler_mode") == 1
    mt = spark_vertiefung.analyse_alloc(sd, rep, m, tips, dur) if alloc else analyse_profile(sd, rep, m, tips)
    analyse_timeline(sd, md, rep, m, tips, None if alloc else mt)
    healthy0 = not m.get("belastet") and (m.get("tps") or 20) > 19 and (m.get("mspt_median") or 0) < 45
    if mt and not alloc:
        analyse_threads(sd, md, rep, tips, m, dur, mt)
    spark_detail.analyse_metrics(md, rep, tips, m, healthy0)
    spark_detail.analyse_memory_net(md, rep, tips)
    spark_detail.analyse_world_rules(md, rep, tips)
    spark_detail.analyse_entities(md, rep, tips)
    healthy = not m.get("belastet") and (m.get("tps") or 20) > 19 and (m.get("mspt_median") or 0) < 45
    spark_config.analyse_setup(md, rep, tips, healthy)
    spark_config.plugin_knowledge(md, rep, tips, m)
    cfg_full = config_section(md, rep, tips, healthy, sd.get("time_window_statistics"))
    plugin_section(md, rep, m.get("sources"))
    if opts.get("log"):
        try:
            import spark_log
            lpath = opts["log"]
            if lpath == "@crafty":
                import spark_crafty
                import spark_github
                cl = spark_crafty.from_settings(spark_github.load_settings())
                cache = os.path.join(spark_github.server_dir(), "server_latest.log")
                with open(cache, "w", encoding="utf-8") as fh:
                    fh.write("\n".join(cl.log_lines()) + "\n")
                lpath = cache
                if cl.warning:
                    notes.append(("WARNUNG", cl.warning))
            elif lpath == "@remote":
                import spark_github
                import spark_remote
                rl = spark_remote.from_settings(spark_github.load_settings())
                lpath = spark_remote.download_to_cache(rl, spark_github.server_dir())
                if rl.warning:
                    notes.append(("WARNUNG", rl.warning))
            lg = spark_log.analyse_file(lpath)
            spark_log.build_section(lg, md, rep, tips, m)
        except (OSError, EOFError) as e:
            notes.append(("WARNUNG", f"Server-Log nicht lesbar: {e}"))
        except RuntimeError as e:
            notes.append(("WARNUNG", f"Server-Log nicht lesbar: {e}"))
        except Exception as e:
            notes.append(("TEXT", f"Log-Auswertung uebersprungen: {e!r}"))
    if opts.get("github"):
        try:
            import spark_github
            gh_state = opts["github"] if isinstance(opts["github"], dict) else spark_github.load_state()
            spark_github.build_section(gh_state, sd, md, m, rep, tips, spark_github.load_settings().get("token", ""),
                                       opts.get("github_get"))
        except Exception as e:  # GitHub darf die Auswertung nie verhindern
            notes.append(("TEXT", f"GitHub-Auswertung uebersprungen: {e}"))
    if opts.get("updates"):
        n2 = []
        check_updates(md.get("sources") or {}, n2)
        notes += n2
    try:
        import spark_wissen
        wh = spark_wissen.hinweise(md.get("sources"))
    except Exception:
        wh = []
    if wh:
        s = rep.section("Bekannte Plugin-Hinweise (Wissensbasis)")
        for k, t in wh:
            s.append((k, t))
    if notes:
        s = rep.section("Hinweise")
        for k, t in notes:
            s.append((k if k in LEVELS else "TEXT", t))
    smp = (m.get("main_active_ms") or 0) / ((md.get("interval") or 4000) / 1000) if m.get("main_active_ms") else None
    spark_detail.analyse_quality(md, rep, tips, m, dur, smp)
    t = rep.section("Empfehlungen (Soll-Zustand)")
    for tip in dict.fromkeys(tips):
        t.append(("TIP", tip))
    if not tips:
        t.append(("TIP", "Keine auffaelligen Probleme gefunden."))
    rep.sections.insert(0, ("Gesamturteil", verdict(rep, m, md, dur)))
    if len(set(tips)) >= 3:
        rep.sections.insert(1, ("Top-Massnahmen (nach geschaetztem Nutzen sortiert)",
                                [("TIP", f"{i}. {t}") for i, t in enumerate(top_measures(tips), 1)]))
    plat = md.get("platform_metadata") or {}
    info = {"plattform": f'{plat.get("name", "?")} {plat.get("version", "")}'.strip(), "dauer_s": dur}
    return {"typ": "sampler", "report": rep, "metrics": m, "info": info, "tips": tips,
            "head": head_lines(md, dur), "config_full": cfg_full,
            "config_flat": getattr(rep, "config_flat", None)}


def analyse_health(hd, opts=None):
    md = hd.get("metadata") or {}
    rep, m = Report(), {}
    tips = Tips(rep)
    analyse_platform(md, rep, m, tips)
    import spark_vertiefung
    spark_vertiefung.kontext(md, rep, tips, 0)
    spark_detail.analyse_metrics(md, rep, tips, m)
    spark_detail.analyse_memory_net(md, rep, tips)
    spark_detail.analyse_world_rules(md, rep, tips)
    spark_detail.analyse_entities(md, rep, tips)
    spark_config.analyse_setup(md, rep, tips, False)
    st = hd.get("time_window_statistics") or {}
    tps = (md.get("metrics") or {}).get("tps") or {}
    sec = rep.section("Zeitverlauf (Health-Metriken)")
    if tps.get("values"):
        v = tps["values"]
        sec.append(("TEXT", "TPS : " + spark_line(v[-80:]) + f"  min {min(v):.1f}, mittel {sum(v) / len(v):.1f}"))
        ts, worst = tps.get("start_timestamp_ms", 0), None
        acc = ts
        for d, val in zip(tps.get("timestamp_deltas_ms") or [0] * len(v), v):
            acc += d
            if worst is None or val < worst[1]:
                worst = (acc, val)
        if worst and worst[1] < 15:
            sec.append(("WARNUNG", f"TPS-Einbruch auf {worst[1]:.1f} um {fmt_time(worst[0])}."))
    if st:
        for w, s in sorted(st.items())[:40]:
            if s["mspt_max"] > 100:
                sec.append(("WARNUNG", f'Fenster {w}: Tick mit {s["mspt_max"]:.0f} ms.'))
    t = rep.section("Empfehlungen (Soll-Zustand)")
    for tip in dict.fromkeys(tips):
        t.append(("TIP", tip))
    if not tips:
        t.append(("TIP", "Keine auffaelligen Probleme gefunden."))
    plat = md.get("platform_metadata") or {}
    return {"typ": "health", "report": rep, "metrics": m, "tips": tips,
            "info": {"plattform": f'{plat.get("name", "?")} {plat.get("version", "")}'.strip()},
            "head": head_lines(md, 0, ["Typ       : Health-Report (kein CPU-Profil - fuer Hotspots /spark profiler nutzen)"])}


def analyse_heap(hd, opts=None):
    md = hd.get("metadata") or {}
    rep, m = Report(), {}
    tips = Tips(rep)
    analyse_platform(md, rep, m, tips)
    entries = hd.get("entries") or []
    total = sum(e["size"] for e in entries) or 1
    sec = rep.section("Speicher-Verbrauch nach Klasse (Heap-Summary)")
    sec.append(("TEXT", f"Gesamt (Top-Eintraege): {fmt_mem(total)}"))
    for e in sorted(entries, key=lambda e: -e["size"])[:15]:
        sec.append(("TEXT", f'  {pct(e["size"], total):5.1f}%  {fmt_mem(e["size"]):>9}  {e["instances"]:>9} Instanzen  {e["type"]}'))
    big = [e for e in entries if pct(e["size"], total) > 25 and not e["type"].startswith(("[", "java.lang.String", "byte", "int", "long"))]
    for e in big:
        sec.append(("WARNUNG", f'{e["type"]} belegt {pct(e["size"], total):.0f}% - verdaechtig, Verursacher (Plugin/Mod) pruefen.'))
        tips.append(f"{e['type']}: grossen Speicheranteil pruefen (Cache-Groessen, Leaks, Plugin-Updates).")
    hot_prefix = Counter()
    for e in entries:
        parts = e["type"].split(".")
        if len(parts) > 2 and not e["type"].startswith(("java.", "jdk.", "sun.", "net.minecraft.", "[")):
            hot_prefix[".".join(parts[:3])] += e["size"]
    if hot_prefix:
        s2 = rep.section("Speicher nach Paket (moegliche Plugins/Mods)")
        for k, v in hot_prefix.most_common(8):
            s2.append(("TEXT", f"  {fmt_mem(v):>9}  {k}"))
    import spark_vertiefung
    pl = spark_vertiefung.heap_plugins(entries, md)
    if pl:
        s3 = rep.section("Speicher nach Plugin (Paketname passt zum Plugin)")
        for n, b, inst in pl[:8]:
            s3.append(("WARNUNG" if pct(b, total) > 20 else "TEXT", f"  {pct(b, total):5.1f}%  {fmt_mem(b):>9}  {inst:>9} Instanzen  {n}"))
            if pct(b, total) > 20:
                tips.append(f"Plugin {n} belegt {pct(b, total):.0f} % des Heap-Summary - Caches/Einstellungen und Updates pruefen.")
    s4 = rep.section("Hinweise zu den groessten Typen")
    spark_vertiefung.heap_tipps(entries, total, tips, s4)
    t = rep.section("Empfehlungen (Soll-Zustand)")
    for tip in dict.fromkeys(tips):
        t.append(("TIP", tip))
    if not tips:
        t.append(("TIP", "Keine einzelne Klasse dominiert den Speicher auffaellig."))
    plat = md.get("platform_metadata") or {}
    return {"typ": "heap", "report": rep, "metrics": m, "tips": tips,
            "info": {"plattform": f'{plat.get("name", "?")} {plat.get("version", "")}'.strip()},
            "head": head_lines(md, 0, ["Typ       : Heap-Summary"])}


def analyse_data(data, ctype="", opts=None):
    if not data or not data.strip():
        raise SystemExit("Die Datei/Antwort ist leer - kein Spark-Profil.")
    if data.lstrip()[:1] == b"<":
        raise SystemExit("Statt eines Profils kam eine Webseite (HTML) - Link/Code pruefen oder Profil ist abgelaufen.")
    try:
        if data.lstrip()[:1] == b"{":  # spark-JSON
            j = json.loads(data.decode("utf-8"))
            kind = j.get("type", "sampler")
            d = from_json(JSON_KINDS.get(kind, "SamplerData"), j)
            return {"heap": analyse_heap, "health": analyse_health}.get(kind, analyse)(d, opts)
        kind = detect_kind(data, ctype)
        if kind == "heap":
            return analyse_heap(decode("HeapData", data), opts)
        if kind == "health":
            return analyse_health(decode("HealthData", data), opts)
        d = decode("SamplerData", data)
    except (IndexError, ValueError, struct.error, UnicodeDecodeError, KeyError) as e:
        raise SystemExit(f"Profil ist beschaedigt oder abgeschnitten und nicht lesbar ({type(e).__name__}).")
    if not d.get("threads") and not (d.get("metadata") or {}).get("platform_metadata"):
        raise SystemExit("Die Daten sind kein Spark-Profil (nichts Erkennbares gefunden).")
    return analyse(d, opts)


# ===========================================================================
# 12. Vergleich zweier Profile
# ===========================================================================
def compare(a, b):
    ma, mb = a["metrics"], b["metrics"]
    rep = Report()
    s = rep.section("Vergleich vorher -> nachher")
    rows = [("TPS", "tps", "{:.1f}", True), ("MSPT Median (ms)", "mspt_median", "{:.1f}", False),
            ("MSPT 95% (ms)", "mspt_p95", "{:.1f}", False), ("Heap-Nutzung (%)", "heap_pct", "{:.0f}", False),
            ("Tick-Auslastung (%)", "auslastung", "{:.0f}", False), ("GC-Anteil (%)", "gc_share", "{:.1f}", False)]
    s.append(("TEXT", f'{"Messwert":<22}{"vorher":>10}{"nachher":>10}{"Aenderung":>12}'))
    for name, k, fmt, higher_better in rows:
        va, vb = ma.get(k), mb.get(k)
        if va is None or vb is None:
            continue
        d = vb - va
        better = d > 0 if higher_better else d < 0
        mark = "" if abs(d) < 0.05 * max(abs(va), 1e-9) else ("  besser" if better else "  schlechter")
        s.append(("TEXT", f"{name:<22}{fmt.format(va):>10}{fmt.format(vb):>10}{d:>+12.1f}{mark}"))
    sa, sb = ma.get("sources", {}), mb.get("sources", {})
    if sa or sb:
        s.append(("TEXT", "\nPlugin/Mod-Anteil (% aktive Zeit):"))
        for k in sorted(set(sa) | set(sb), key=lambda k: -max(sa.get(k, 0), sb.get(k, 0)))[:10]:
            s.append(("TEXT", f"  {k:<28}{sa.get(k, 0):6.1f} -> {sb.get(k, 0):6.1f}  ({sb.get(k, 0) - sa.get(k, 0):+.1f})"))
    ha, hb = ma.get("hot", {}), mb.get("hot", {})
    if ha or hb:
        s.append(("TEXT", "\nHeisse Methoden (% aktive Zeit), groesste Veraenderungen:"))
        for k in sorted(set(ha) | set(hb), key=lambda k: -abs(hb.get(k, 0) - ha.get(k, 0)))[:8]:
            s.append(("TEXT", f"  {ha.get(k, 0):5.1f} -> {hb.get(k, 0):5.1f}  {k}"))
    v = rep.section("Fazit")
    ta, tb = ma.get("tps"), mb.get("tps")
    if ta is not None and tb is not None:
        v.append(("OK" if tb > ta + 0.3 else "WARNUNG" if tb < ta - 0.3 else "OK",
                  f"TPS {ta:.1f} -> {tb:.1f}: " + ("verbessert." if tb > ta + 0.3 else "verschlechtert." if tb < ta - 0.3 else "unveraendert.")))
    return {"typ": "vergleich", "report": rep, "metrics": {}, "info": {}, "tips": [], "head": []}


# ===========================================================================
# 13. Ausgabe/CLI
# ===========================================================================
def render(res, fmt="text"):
    f = {"text": render_text, "md": render_md, "html": render_html}[fmt]
    return f(res["report"], res.get("head"))


def remote_control(start=None, stop=False):
    """Spark-Profiler am Server fernsteuern (Crafty-API, sonst RCON). start: Minuten (-1 = Standard).
    Rueckgabe: Spark-Code nach 'stop', None nach 'start'. Fehler -> SystemExit mit Klartext."""
    import spark_crafty
    import spark_github
    import spark_rcon
    import spark_remote
    cfg = spark_github.load_settings()
    mins = start if (start is not None and start > 0) else cfg["profil_minuten"]
    try:
        if spark_crafty.use_crafty(cfg):
            cl = spark_crafty.from_settings(cfg)
            if start is not None:
                ok, ans, hint = spark_rcon.start_geprueft(cl, cfg["ticks_over"], mins, timeout=start > 0)
                if hint:
                    print(hint)
                if ok is False:
                    sys.exit("Profiler konnte nicht gestartet werden: " + (ans or "-")[:300])
                print(f"Profiler ueber Crafty gestartet: nur Ticks ueber {cfg['ticks_over']} ms (max. {mins:g} min). Spaeter: --rcon-stop")
                return None
            code, hint = spark_crafty.stop_and_fetch(cl)
            if hint:
                print(hint)
            ans = ""
        else:
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                if start is not None:
                    ok, ans, hint = spark_rcon.start_geprueft(rc, cfg["ticks_over"], mins, timeout=start > 0)
                    if hint:
                        print(hint)
                    if ok is False:
                        sys.exit("Profiler konnte nicht gestartet werden: " + (ans or "-")[:300])
                    print(ans or "Profiler gestartet.")
                    print(f"Es werden nur Ticks ueber {cfg['ticks_over']} ms aufgezeichnet (max. {mins:g} min). Spaeter: --rcon-stop")
                    return None
                code, ans = spark_rcon.stop_and_fetch(rc, cfg.get("logpfad", ""), remote=spark_remote.from_settings(cfg))
    except RuntimeError as e:      # RconError, CraftyError, RemoteError
        sys.exit(str(e))
    if not code:
        sys.exit("Kein Spark-Link erhalten" + (f" (Antwort: {ans[:200]})" if ans else "") +
                 ". Log-Zugriff (Crafty/FTP/Pfad) einrichten oder den Link manuell eintragen.")
    return code


def main():
    from spark_text import schoener as _schoener
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")  # Windows-Konsole (cp1252)
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Minecraft-Spark-Profil auslesen")
    ap.add_argument("profil", nargs="*", help="Spark-Link, Code oder lokale Datei (bei --vergleich zwei)")
    ap.add_argument("--json", action="store_true", help="Metriken als JSON")
    ap.add_argument("--html", metavar="DATEI", help="Bericht als HTML speichern (im Browser als PDF druckbar)")
    ap.add_argument("--md", metavar="DATEI", help="Bericht als Markdown speichern")
    ap.add_argument("--vergleich", action="store_true", help="zwei Profile vergleichen: vorher nachher")
    ap.add_argument("--verlauf", action="store_true", help="bisher ausgewertete Profile anzeigen")
    ap.add_argument("--updates", action="store_true", help="Plugin-Updates via Modrinth pruefen (Internet)")
    ap.add_argument("--deobf", action="store_true", help="verschleierte Namen mit Mappings lesbar machen (Internet)")
    ap.add_argument("--kein-verlauf", action="store_true", help="Auswertung nicht im Verlauf speichern")
    ap.add_argument("--konfig-alles", action="store_true", help="alle erkannten Konfigurationswerte mit Standard und Beschreibung")
    ap.add_argument("--leitfaden", action="store_true", help="Leitfaden: Paper-Server optimieren (ohne Profil)")
    ap.add_argument("--github", action="store_true", help="eigene Plugin-Repos auf GitHub pruefen und ins Profil einbeziehen")
    ap.add_argument("--github-watch", type=float, metavar="STUNDEN", nargs="?", const=-1, help="Endlosschleife: GitHub regelmaessig pruefen")
    ap.add_argument("--github-check", action="store_true", help="GitHub still pruefen und ins Protokoll schreiben (fuer Aufgabenplanung)")
    ap.add_argument("--github-zuordnung", metavar="TEXT", help='Plugin-Repo-Zuordnung speichern, z. B. "MeinPlugin=Repo, Anderes=Besitzer/Repo"')
    ap.add_argument("--github-konto", metavar="NAMEN", help="GitHub-Konten (Komma-getrennt) speichern")
    ap.add_argument("--github-token", metavar="TOKEN", help="GitHub-Token (nur Lesezugriff) speichern, fuer private Repos")
    ap.add_argument("--log", metavar="DATEI", help="Server-Log (latest.log oder .log.gz) mit auswerten")
    ap.add_argument("--version", action="store_true", help="Programmversion anzeigen")
    ap.add_argument("--update-check", action="store_true", help="auf neue Version pruefen")
    ap.add_argument("--crafty", metavar="URL", help="Crafty-Panel-Adresse speichern, z. B. https://host:8443")
    ap.add_argument("--crafty-token", metavar="TOKEN", help="Crafty-API-Schluessel speichern")
    ap.add_argument("--crafty-benutzer", metavar="NAME", help="Crafty-Benutzer (statt API-Schluessel)")
    ap.add_argument("--crafty-passwort", metavar="PW", help="Crafty-Passwort (statt API-Schluessel)")
    ap.add_argument("--crafty-server", metavar="NAME_ODER_ID", help="Servername/ID in Crafty (bei mehreren Servern)")
    ap.add_argument("--crafty-test", action="store_true", help="Verbindung zu Crafty testen")
    ap.add_argument("--log-ftp", metavar="URL", help="Log per FTP/FTPS/SFTP holen, z. B. ftps://host/logs/latest.log (speichert die Adresse)")
    ap.add_argument("--log-benutzer", metavar="NAME", help="FTP/SFTP-Benutzer speichern")
    ap.add_argument("--log-passwort", metavar="PW", help="FTP/SFTP-Passwort speichern (verschluesselt unter Windows)")
    ap.add_argument("--rcon", metavar="HOST[:PORT]", help="RCON-Adresse des Servers speichern")
    ap.add_argument("--rcon-passwort", metavar="PW", help="RCON-Passwort speichern (verschluesselt unter Windows)")
    ap.add_argument("--rcon-start", nargs="?", const=-1, type=float, metavar="MINUTEN", help="Spark-Profiler starten (nur Ticks ueber Schwelle); ohne MINUTEN laeuft er bis --rcon-stop")
    ap.add_argument("--serie", nargs="*", type=float, metavar=("ANZAHL", "MINUTEN"),
                    help="Messreihe: ANZAHL Profile a MINUTEN nacheinander aufnehmen, Durchschnitt auswerten (Standard 5 3)")
    ap.add_argument("--rcon-stop", action="store_true", help="Profiler per RCON beenden, Link holen und auswerten")
    ap.add_argument("--konfig-doku", nargs="?", const="", metavar="SUCHWORT", help="Paper-Konfig-Doku durchsuchen (ohne Profil)")
    a = ap.parse_args()
    if not a.json:  # Anzeige mit echten Umlauten (JSON bleibt unveraendert)
        class _Umlaute:
            def __init__(self, st):
                self._st = st

            def write(self, t):
                return self._st.write(_schoener(t))

            def __getattr__(self, n):
                return getattr(self._st, n)
        sys.stdout = _Umlaute(sys.stdout)
    if a.version or a.update_check:
        import spark_update
        print("Version", spark_update.current_version())
        if a.update_check:
            import spark_github
            print(spark_update.status_text(spark_update.check(token=spark_github.load_settings().get("token", ""))))
        return
    if a.crafty or a.crafty_token or a.crafty_benutzer or a.crafty_passwort or a.crafty_server:
        import spark_github
        spark_github.save_settings(crafty_url=a.crafty, crafty_token=a.crafty_token, crafty_user=a.crafty_benutzer,
                                   crafty_pass=a.crafty_passwort, crafty_server=a.crafty_server,
                                   crafty_fp="" if a.crafty else None)
        print("Crafty-Einstellungen gespeichert.")
        if not (a.profil or a.crafty_test or a.rcon_start is not None or a.rcon_stop or a.github or a.github_check):
            return
    if a.crafty_test:
        import spark_crafty
        import spark_github
        try:
            print("\n".join(spark_crafty.test_connection(spark_crafty.from_settings(spark_github.load_settings()))))
        except (spark_crafty.CraftyError, AttributeError) as e:
            sys.exit(str(e) if isinstance(e, spark_crafty.CraftyError) else "Crafty ist nicht eingerichtet (--crafty URL --crafty-token ...)")
        return
    if a.log_ftp or a.log_benutzer or a.log_passwort:
        import spark_github
        spark_github.save_settings(log_url=a.log_ftp, log_user=a.log_benutzer, log_pass=a.log_passwort)
        print("FTP/SFTP-Einstellungen gespeichert.")
        if not (a.profil or a.rcon or a.rcon_start is not None or a.rcon_stop or a.github or a.github_check):
            return
    if a.rcon or a.rcon_passwort or (a.log and not a.profil):
        import spark_github
        host, port = None, None
        if a.rcon:
            host, _, pt = a.rcon.partition(":")
            port = int(pt) if pt.isdigit() else 25575
        spark_github.save_settings(rcon_host=host, rcon_port=port, rcon_pass=a.rcon_passwort, logpfad=None if a.profil else a.log)
        print("Server-Einstellungen gespeichert.")
        if not (a.profil or a.rcon_start is not None or a.rcon_stop or a.github or a.github_check):
            return
    if a.serie is not None:
        import spark_github
        import spark_serie
        zahlen = a.serie + [None] * 2
        try:
            n, mins = spark_serie.pruefen(zahlen[0] if zahlen[0] else 5, zahlen[1] if zahlen[1] else 3)
        except ValueError as e:
            sys.exit(str(e))
        print(f"Messreihe: {n} Profile a {mins:g} min ({n * mins:g} min gesamt) - bitte waehrenddessen normal spielen lassen. Abbruch mit Strg+C.")

        def _ana(code):
            d, ct = load(code)
            r = analyse_data(d, ct, {})
            try:
                history_add(code, r)
            except Exception:
                pass
            return r

        def _st(i, total, phase, rest):
            if phase == "start":
                print(f"[{i}/{total}] Profiler gestartet ...", flush=True)
            elif phase == "holen":
                print(f"[{i}/{total}] Hole Profil und werte aus ...", flush=True)
            elif rest and rest % 60 == 0:
                print(f"[{i}/{total}] noch {rest // 60} min ...", flush=True)
        try:
            runs, fehler = spark_serie.lauf(n, mins, spark_serie.Steuerung(spark_github.load_settings()), _ana, _st)
        except KeyboardInterrupt:
            sys.exit("Abgebrochen. Ein laufender Profiler kann mit --rcon-stop beendet werden.")
        if not runs:
            sys.exit("Keine Profile erhalten. " + " ".join(fehler))
        print(render(spark_serie.ergebnis(runs, mins, fehler)))
        return
    if a.rcon_start is not None or a.rcon_stop:
        code = remote_control(start=a.rcon_start, stop=a.rcon_stop)
        if code is None:
            return
        a.profil = [code]
    if a.github_check:
        import spark_github
        st, ch, er = spark_github.run_headless()
        print(f"{len(st.get('repos', {}))} Repos, {len(ch)} Aenderung(en)", *["\n  FEHLER " + e for e in er])
        return
    if a.github_konto or a.github_token or a.github_zuordnung is not None:
        import spark_github
        spark_github.save_settings(zuordnung=a.github_zuordnung, owners=[x.strip() for x in a.github_konto.split(",") if x.strip()] if a.github_konto else None,
                                   token=a.github_token)
        print("GitHub-Einstellungen gespeichert.")
        if not (a.github or a.profil):
            return
    if a.github_watch is not None:
        import spark_github
        import time as _t
        while True:
            st, ch, er = spark_github.check()
            spark_github.save_state(st)
            print(_t.strftime("%H:%M"), "|", len(ch), "Aenderung(en)", *["\n  " + c for c in ch], *["\n  FEHLER " + e for e in er])
            h = a.github_watch if a.github_watch and a.github_watch > 0 else spark_github.load_settings()["interval_h"]
            _t.sleep(max(h, 0.05) * 3600)
    if a.github and not a.profil:
        import spark_github
        st, ch, er = spark_github.check()
        spark_github.save_state(st)
        print(spark_github.report_text(st, er, alle=True))
        return
    if a.leitfaden:
        print(spark_config.leitfaden_text())
        return
    if a.konfig_doku is not None:
        print(spark_config.doku_text(a.konfig_doku))
        return
    if a.verlauf:
        print(history_text())
        return
    if not a.profil:
        ap.error("Profil angeben (Link, Code oder Datei)")
    opts = {"updates": a.updates, "deobf": a.deobf}
    try:
        import spark_github
        import spark_remote
        opts["log"] = a.log or spark_remote.log_option(spark_github.load_settings())
    except Exception:
        opts["log"] = a.log
    if a.github:
        import spark_github
        gst, _c, _e = spark_github.check()
        spark_github.save_state(gst)
        opts["github"] = gst
    results = []
    for p in a.profil[:2 if a.vergleich else 1]:
        data, ctype = load(p)
        r = analyse_data(data, ctype, opts)
        results.append((p, r))
        if not a.kein_verlauf and not a.vergleich:
            add_trend(r)
        if not a.kein_verlauf:
            history_add(p, r)
    res = compare(results[0][1], results[1][1]) if a.vergleich and len(results) == 2 else results[0][1]
    if a.vergleich and len(results) < 2:
        ap.error("--vergleich braucht zwei Profile")
    if a.konfig_alles:
        print(res.get("config_full") or "Keine Konfigurationsdaten im Profil.")
        return
    if a.json:
        print(json.dumps({"info": res["info"], "metrics": res["metrics"], "tips": res["tips"]},
                         indent=2, ensure_ascii=False, default=str))
    else:
        print(render(res))
    if a.html:
        with open(a.html, "w", encoding="utf-8") as f:
            f.write(render(res, "html"))
        print(f"\nHTML-Bericht: {a.html}")
    if a.md:
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(render(res, "md"))
        print(f"Markdown-Bericht: {a.md}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(1)
        raise
