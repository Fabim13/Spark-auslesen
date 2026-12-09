"""Leistung und Vollstaendigkeit des Plugins SparkAuslesenAgent auf einem ECHTEN Paper-Server.
Zwei Laeufe mit gleicher Last (BurnTest: ~8 ms pro Tick, 240 Entities): A ohne Agent, B mit Agent. Verglichen wird die Tick-Dauer laut Spark.
Dann wird live.json auf Vollstaendigkeit und Plausibilitaet geprueft (BurnTest muss als groesster Verbraucher erkannt werden).
Aufruf: leistung.py <paper.jar> <agent.jar> <burn.jar> <arbeitsordner>"""
import json
import os
import shutil
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", ".."))
import spark_live  # noqa: E402

FAILS = []


def pruefe(bed, text):
    print(("  ok:   " if bed else "  FAIL: ") + text, flush=True)
    if not bed:
        FAILS.append(text)


def lauf(name, paper, plugins, port, root, messdauer=70, props=()):
    d = os.path.join(root, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "plugins"))
    shutil.copy(paper, os.path.join(d, "paper.jar"))
    for p in plugins:
        shutil.copy(p, os.path.join(d, "plugins"))
    open(os.path.join(d, "eula.txt"), "w").write("eula=true\n")
    open(os.path.join(d, "server.properties"), "w").write(
        f"online-mode=false\nview-distance=4\nsimulation-distance=4\nserver-port={port}\nlevel-type=minecraft\\:flat\n")
    logf = open(os.path.join(d, "server.log"), "w")
    p = subprocess.Popen(["java", "-Xmx1G", "-Dburn.keinlag=true", *props, "-jar", "paper.jar", "--nogui"], cwd=d, stdin=subprocess.PIPE, stdout=logf, stderr=subprocess.STDOUT, text=True)

    def senden(c):
        p.stdin.write(c + "\n")
        p.stdin.flush()

    def log():
        with open(os.path.join(d, "server.log"), encoding="utf-8", errors="replace") as f:
            return f.read()
    t0 = time.time()
    while "Done (" not in log() and time.time() - t0 < 240:
        time.sleep(2)
    senden("execute in minecraft:overworld run forceload add 0 0 64 64")      # ohne Spieler sind sonst keine Chunks geladen
    time.sleep(8)
    for x in range(0, 66, 6):                       # 11 x 11 Positionen x 2 = 242 Entities in den Spawn-Chunks
        for z in range(0, 66, 6):
            for _ in range(2):
                senden(f"execute in minecraft:overworld run summon minecraft:armor_stand {x}.5 100 {z}.5")
    for x in range(0, 40, 8):
        senden(f"execute in minecraft:overworld run setblock {x} 100 40 minecraft:hopper")
        senden(f"execute in minecraft:overworld run setblock {x} 100 44 minecraft:chest")
    senden("execute in minecraft:overworld run summon minecraft:ender_pearl 32.5 100 32.5 {Owner:[I;1,2,3,4],owner:[I;1,2,3,4],NoGravity:1b}")   # Enderperle mit Besitzer (Chunk-Loader)
    time.sleep(20)                                   # Einschwingen
    time.sleep(messdauer)
    senden("sparkagent chunk world 2 2")              # bereits geladener Chunk -> sofort neu erfasst
    senden("sparkagent chunk world 900 900")          # nie erzeugter Chunk -> wird nicht erzeugt
    time.sleep(5)
    senden("spark tps")
    time.sleep(4)
    senden("spark tps")
    time.sleep(4)
    text = log()
    m = spark_live.spark_parse(text)
    live = None
    try:
        live = json.load(open(os.path.join(d, "plugins", "SparkAuslesenAgent", "live.json"), encoding="utf-8"))
    except (OSError, ValueError):
        pass
    senden("stop")
    try:
        p.wait(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()
    return m, live


def main(paper, agent, burn, root):
    print("== Lauf A: nur BurnTest (ohne Agent)", flush=True)
    a, _ = lauf("A", paper, [burn], 25611, root)
    print("   ", {k: a.get(k) for k in ("tps1m", "mspt_med", "mspt_p95", "mspt_max", "cpu_proc")})
    print("== Lauf B: BurnTest + SparkAuslesenAgent", flush=True)
    b, live = lauf("B", paper, [burn, agent], 25612, root)
    print("   ", {k: b.get(k) for k in ("tps1m", "mspt_med", "mspt_p95", "mspt_max", "cpu_proc")})

    print("== Leistung: Mehraufwand durch den Agent (gleiche Last)")
    pruefe(bool(a) and bool(b), "Spark-Tickwerte beider Läufe gelesen")
    if a and b:
        dm, dp = b["mspt_med"] - a["mspt_med"], b["mspt_p95"] - a["mspt_p95"]
        print(f"   Median: {a['mspt_med']:.2f} -> {b['mspt_med']:.2f} ms ({dm:+.2f}); 95 %: {a['mspt_p95']:.2f} -> {b['mspt_p95']:.2f} ms ({dp:+.2f})")
        pruefe(dm <= 1.5, f"Tick-Median steigt höchstens um 1,5 ms ({dm:+.2f})")
        pruefe(dp <= 4.0, f"95-%-Tick steigt höchstens um 4 ms ({dp:+.2f})")
        pruefe(b["tps1m"] >= 19.0, f"TPS bleibt bei {b['tps1m']}")

    print("== Vollständigkeit und Plausibilität der live.json")
    pruefe(live is not None, "live.json vorhanden und gültig")
    if live:
        s, sa_, j = live["sampler"], live["selbst"], live["jvm"]
        pruefe(len(live["tps"]) == 3 and all(isinstance(x, (int, float)) for x in live["tps"]), f"TPS (1m/5m/15m): {live['tps']}")
        pruefe(5 <= live["mspt"]["med"] <= 40 and live["mspt"]["p95"] >= live["mspt"]["med"] and live["mspt"]["max"] >= live["mspt"]["p95"],
               f"Tick-Dauer plausibel zur Last (Median {live['mspt']['med']:.1f}, 95 % {live['mspt']['p95']:.1f}, max {live['mspt']['max']:.1f} ms)")
        pruefe(j["heap_max"] > 0 and 0 < j["heap_used"] <= j["heap_max"] and j["cpu_proc"] >= 0, f"JVM: Heap {j['heap_used'] >> 20}/{j['heap_max'] >> 20} MB, CPU {j['cpu_proc']:.0f} %")
        w = {x["name"]: x for x in live["welten"]}
        ow = w.get("world")
        pruefe(ow is not None and ow["entities"] >= 200 and ow["chunks"] > 0, f"Welt-Zähler: {ow}")
        h = live["hotspots"] or {}
        pruefe((h.get("typen") or {}).get("armor_stand", 0) >= 200, f"Entity-Hotspots nach Typ: {h.get('typen')}")
        td = (h.get("typen_detail") or {}).get("armor_stand") or {}
        pruefe(len(td.get("orte") or {}) >= 3 and max((td.get("orte") or {"": 0}).values()) >= 10, f"Orte pro Entity-Typ (Hover-Details): {td}")
        cd = h.get("chunks_detail") or {}
        pruefe(bool(cd) and all("armor_stand" in v for v in cd.values()), f"Typen pro Chunk (Hover-Details): {cd}")
        cpz = h.get("chunks_pos") or {}
        pruefe(len(cpz) >= 3 and all(len(v) == 5 and -64 <= v[1] <= 320 for v in cpz.values()) and any(0 <= v[0] <= 64 and 0 <= v[2] <= 64 for v in cpz.values()), f"Block-Koordinaten der Entity-Chunks (X Y Z, Y-Bereich): {cpz}")
        la = live.get("last") or {}
        pruefe(la.get("n", 0) > 100 and sum((la.get("bereiche") or {}).values()) > 0 and all(0 <= v <= 100 for v in (la.get("bereiche") or {}).values()),
               f"Last pro Server-Bereich (letzte 60 s, % der Server-Zeit): {la}")
        pruefe(all(0 <= v <= 100 for v in (la.get("typen") or {}).values()), f"Last pro Entity-Typ im gültigen Bereich: {la.get('typen')}")
        sl_ = live.get("spieler_last") or {}
        pruefe(isinstance(sl_.get("liste"), list) and (sl_.get("ohne") or {}).get("e", 0) + sum(x.get("e", 0) for x in sl_["liste"]) >= 200,
               f"Last pro Spieler: Entities ohne Spieler zuordenbar {sl_.get('ohne')}, Liste {sl_.get('liste')}")
        tpa = {}
        for x in sl_.get("liste", []):
            for k, v in (x.get("tp") or {}).items(): tpa[k] = tpa.get(k, 0) + v
        pruefe(tpa.get("hopper", 0) >= 5 and tpa.get("block_entity", 0) >= 5, f"Trichter/Block-Entities in der Spieler-Zuordnung (Anzahl): {tpa}")
        print("   Enderperlen-Zuordnung (Info):", [(x["n"], x.get("perlen")) for x in sl_.get("liste", []) if x.get("perlen")] or "keine Perle mit Besitzer erkannt")
        pruefe(0 <= (sl_.get("ohne") or {}).get("l", 0) <= 100, "Last ohne Zuordnung im gültigen Bereich")
        cj = json.load(open(os.path.join(root, "B", "plugins", "SparkAuslesenAgent", "chunks.json"), encoding="utf-8"))
        cz_ = cj.get("chunks") or {}
        pruefe(len(cz_) >= 3 and all(isinstance(v, list) and len(v) == 5 and v[3] >= 0 for v in cz_.values()), f"chunks.json: Last je Chunk ({len(cz_)} Chunks, Beispiel {list(cz_.items())[:2]})")
        pruefe("world 2 2" in cz_ and cz_.get("world 900 900", [0, 0, 0, 0, ""])[4] == "nicht erzeugt", f"Chunk gezielt laden: bekannter Chunk erfasst, nicht erzeugter nicht erzeugt: {cz_.get('world 2 2')} / {cz_.get('world 900 900')}")
        pruefe(sum(v[0] for v in cz_.values()) >= 200 and sum(v[2] for v in cz_.values()) >= 5, "chunks.json enthält Entities und Trichter")
        pruefe(len(h.get("chunks") or {}) >= 3, f"Entity-Hotspots nach Chunk: {h.get('chunks')}")
        anteil = s["plugins"].get("BurnTest", 0) / max(1, s["aktiv"])
        pruefe(s["n"] > 100 and 0.05 <= s["aktiv"] / s["n"] <= 0.6, f"Stichproben {s['n']}, davon aktiv {s['aktiv']} ({100 * s['aktiv'] / max(1, s['n']):.0f} %)")
        pruefe(anteil >= 0.5 and max(s["plugins"], key=s["plugins"].get) == "BurnTest", f"BurnTest als größter Verbraucher erkannt ({100 * anteil:.0f} % der aktiven Zeit): {s['plugins']}")
        pruefe(any(k.startswith("BurnTest: ") and "burn" in k for k in s["einstiege"]), f"Einstiegspunkt erkannt: {s['einstiege']}")
        pruefe(len(s["heiss"]) >= 1, f"heißeste Methoden: {s['heiss']}")
        pruefe(any("BurnTest" in (v.get("pl") or {}) for v in live["verlauf"]), f"Verlauf enthält Plugin-Anteile ({len(live['verlauf'])} Punkte)")
        print(f"   Eigener Aufwand: Messung {sa_['messen_ms']:.2f} ms (max {sa_['messen_ms_max']:.2f}), Hotspot-Zählung {sa_['hotspot_ms']:.0f} ms gesamt auf viele Ticks verteilt, "
              f"Stichprobe hält den Haupt-Thread {s['pause_us_avg']:.0f} µs (max {s['pause_us_max']:.0f} µs) auf")
        pruefe(sa_["messen_ms"] < 5 and sa_["messen_ms_max"] < 25, "Messung auf dem Haupt-Thread kostet unter 5 ms (max unter 25 ms)")
        pruefe(s["pause_us_avg"] < 500, "eine Stichprobe hält den Haupt-Thread im Schnitt unter 0,5 ms auf")
        pruefe(sa_["hotspot_ms"] < 300, "Entity-Zählung insgesamt unter 300 ms")
        print("   Server:", live["server"])
    print("== Lauf C: langsamste Ticks (BurnTest erzeugt alle ca. 10 s einen Tick von 150 ms)", flush=True)
    _, c = lauf("C", paper, [burn, agent], 25613, root, messdauer=25, props=("-Dburn.spike=true",))
    pruefe(bool(c), "live.json im Spike-Lauf vorhanden")
    if c:
        ls = c.get("langsam") or {}
        z = ls.get("liste") or []
        print("   ", {k: ls.get(k) for k in ("schwelle", "gesamt")}, (z[-1] if z else None))
        pruefe(ls.get("gesamt", 0) >= 2 and len(z) >= 2, f"langsame Ticks erkannt (insgesamt {ls.get('gesamt')})")
        pruefe(all(x["ms"] >= 100 for x in z) and sum(1 for x in z if 140 <= x["ms"] <= 400) >= 2, f"Dauer der langsamen Ticks plausibel (die ersten beim Welt-Laden sind laenger): {[round(x['ms']) for x in z]}")
        gut = [x for x in z if "BurnTest" in (x.get("pl") or {})]
        pruefe(len(gut) >= max(1, len(z) // 2), f"Verursacher BurnTest in {len(gut)} von {len(z)} langsamen Ticks erkannt: {z[-1].get('pl') if z else None}")
        pruefe(any("burn" in (x.get("ein") or "") for x in z), f"Einstiegspunkt im langsamen Tick: {[x.get('ein') for x in z][-2:]}")
        pruefe(isinstance(c.get("spieler_liste"), list), "Spielerliste (mit Ping) vorhanden")
    print("\nERGEBNIS:", "ALLES OK" if not FAILS else f"{len(FAILS)} FEHLER")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(*[os.path.abspath(x) for x in sys.argv[1:5]]))
