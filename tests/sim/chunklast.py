"""Lag-Spitzen beim gezielten Chunk-Laden (Chunk-Auswertung) auf einem ECHTEN Paper-Server.
256 erzeugte Chunks werden (1) vom Plugin per /sparkagent chunk in Schueben geladen, ausgewertet und wieder freigegeben,
(2) zum Vergleich auf einen Schlag mit /forceload geladen. Gemessen wird die laengste Tick-Dauer je Phase (live.json: Verlauf + langsame Ticks).
Aufruf: chunklast.py <paper.jar> <agent.jar> <burn.jar> <arbeitsordner>"""
import json
import os
import shutil
import subprocess
import sys
import time

FAILS = []


def pruefe(bed, text):
    print(("  ok:   " if bed else "  FAIL: ") + text, flush=True)
    if not bed:
        FAILS.append(text)


def main(paper, agent, burn, root):
    d = os.path.join(root, "chunklast")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "plugins"))
    shutil.copy(paper, os.path.join(d, "paper.jar"))
    for p in (agent, burn):
        shutil.copy(p, os.path.join(d, "plugins"))
    open(os.path.join(d, "eula.txt"), "w").write("eula=true\n")
    open(os.path.join(d, "server.properties"), "w").write("online-mode=false\nview-distance=4\nsimulation-distance=4\nserver-port=25614\nlevel-type=minecraft\\:flat\n")
    logf = open(os.path.join(d, "server.log"), "w")
    p = subprocess.Popen(["java", "-Xmx1G", "-Dburn.keinlag=true", "-jar", "paper.jar", "--nogui"], cwd=d, stdin=subprocess.PIPE, stdout=logf, stderr=subprocess.STDOUT, text=True)

    def senden(c):
        p.stdin.write(c + "\n")
        p.stdin.flush()

    def log():
        with open(os.path.join(d, "server.log"), encoding="utf-8", errors="replace") as f:
            return f.read()

    def live():
        try:
            return json.load(open(os.path.join(d, "plugins", "SparkAuslesenAgent", "live.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def chunks_json():
        try:
            return json.load(open(os.path.join(d, "plugins", "SparkAuslesenAgent", "chunks.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def geladen():
        lv = live() or {}
        w = {x["name"]: x for x in lv.get("welten", [])}
        return (w.get("world") or {}).get("chunks", -1)

    def ms():
        return int(time.time() * 1000)

    t0 = time.time()
    while "Done (" not in log() and time.time() - t0 < 240:
        time.sleep(2)
    # 256 Chunks erzeugen, ein paar Entities hineinsetzen, wieder freigeben
    senden("execute in minecraft:overworld run forceload add 0 0 240 240")
    time.sleep(45)
    for x in range(0, 240, 24):
        for z in range(0, 240, 24):
            senden(f"execute in minecraft:overworld run summon minecraft:armor_stand {x}.5 100 {z}.5")
    time.sleep(10)
    senden("execute in minecraft:overworld run forceload remove all")
    time.sleep(60)                                   # entladen lassen
    basis_chunks = geladen()
    phasen = {}
    # Phase 1: Ruhe
    a = ms(); time.sleep(40); phasen["Ruhe (Vergleich)"] = (a, ms())
    # Phase 2: Plugin laedt alle 256 Chunks in Schueben (wie die App: Befehle kurz hintereinander)
    a = ms()
    tstart = time.time()
    ziele = [(x, z) for x in range(16) for z in range(16)]
    for x, z in ziele:
        senden(f"sparkagent chunk world {x} {z}")
        time.sleep(0.03)
    t1 = time.time()
    fertig = False
    while time.time() - t1 < 180:
        cj = chunks_json() or {}
        if sum(1 for x, z in ziele if f"world {x} {z}" in (cj.get("chunks") or {})) >= 256:
            fertig = True
            break
        time.sleep(1)
    dauer = time.time() - tstart
    phasen["Plugin laedt 256 Chunks"] = (a, ms())
    time.sleep(40)                                   # entladen lassen
    nachher = geladen()
    # Phase 3: Vergleich - alle auf einen Schlag
    a = ms()
    senden("execute in minecraft:overworld run forceload add 0 0 240 240")
    time.sleep(25)
    phasen["Zum Vergleich: alle auf einmal (forceload)"] = (a, ms())
    time.sleep(12)
    lv = live() or {}
    cj = chunks_json() or {}
    senden("stop")
    try:
        p.wait(timeout=60)
    except subprocess.TimeoutExpired:
        p.kill()

    print("== Chunk-Laden: Lag-Spitzen je Phase (laengste Tick-Dauer laut Plugin)")
    erg = {}
    for name, (a, b) in phasen.items():
        mx = [h["max"] for h in lv.get("verlauf", []) if a - 10500 <= h["t"] <= b + 10500]
        med = [h["med"] for h in lv.get("verlauf", []) if a - 10500 <= h["t"] <= b + 10500]
        lang = [z["ms"] for z in (lv.get("langsam") or {}).get("liste", []) if a <= z["t"] <= b + 10500]
        erg[name] = (max(mx) if mx else -1, max(med) if med else -1, lang)
        print(f"   {name}: längster Tick {erg[name][0]:.0f} ms, höchster Median {erg[name][1]:.1f} ms, Ticks über {lv.get('langsam', {}).get('schwelle')} ms: {len(lang)} {[round(x) for x in lang]}")
    print(f"   Plugin-Laden: {dauer:.1f} s für 256 Chunks ({256 / max(dauer, 0.1):.0f} Chunks/s); geladene Chunks vorher {basis_chunks}, 40 s danach {nachher}")
    pruefe(fertig, "alle 256 Chunks wurden vom Plugin ausgewertet (chunks.json)")
    zeilen = [cj.get("chunks", {}).get(f"world {x} {z}") for x, z in ziele]
    pruefe(all(zz is not None for zz in zeilen) and sum(zz[0] for zz in zeilen if zz) >= 50, "Entities in den geladenen Chunks erfasst")
    pruefe(nachher != -1 and nachher <= basis_chunks + 40, f"Chunks wurden danach wieder entladen ({basis_chunks} -> {nachher})")
    pl = erg.get("Plugin laedt 256 Chunks", (-1, -1, []))
    pruefe(0 <= pl[0] < 250, f"Plugin-Laden: längster Tick unter 250 ms ({pl[0]:.0f} ms)")
    pruefe(not pl[2] or max(pl[2]) < 250, f"Plugin-Laden: keine Lag-Spitze über 250 ms ({[round(x) for x in pl[2]]})")
    print("\nERGEBNIS:", "ALLES OK" if not FAILS else f"{len(FAILS)} FEHLER")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(*[os.path.abspath(x) for x in sys.argv[1:5]]))
