"""Server-Host fuer den Langzeittest: startet einen ECHTEN Paper-Server (mit Plugin SparkAuslesenAgent und Last-Plugin BurnTest) und
stellt davor ein nachgebildetes Crafty bereit (Konsole, Log, Dateien), damit die installierte App wie mit einem echten Panel arbeiten kann.
Aufruf: host.py <paper.jar> <agent.jar> <burn.jar> <arbeitsordner> <portdatei>"""
import os
import shutil
import subprocess
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "sim"))
import sim_multi  # noqa: E402


def main(paper, agent, burn, d, portdatei):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "plugins"))
    shutil.copy(paper, os.path.join(d, "paper.jar"))
    shutil.copy(agent, os.path.join(d, "plugins"))
    shutil.copy(burn, os.path.join(d, "plugins"))
    open(os.path.join(d, "eula.txt"), "w").write("eula=true\n")
    open(os.path.join(d, "server.properties"), "w").write("online-mode=false\nview-distance=6\nsimulation-distance=6\nserver-port=25577\nlevel-type=minecraft\\:flat\n")
    logf = open(os.path.join(d, "server.log"), "w")
    p = subprocess.Popen(["java", "-Xmx2G", "-jar", "paper.jar", "--nogui"], cwd=d, stdin=subprocess.PIPE, stdout=logf, stderr=subprocess.STDOUT, text=True)

    srv = sim_multi.RealServer(d, True)

    def befehl(tok, cmd):
        with srv.lock:
            srv.befehle.append((tok, cmd))
            p.stdin.write(cmd + "\n")
            p.stdin.flush()
    srv.befehl = befehl
    t0 = time.time()
    while "Done (" not in open(os.path.join(d, "server.log"), encoding="utf-8", errors="replace").read():
        if p.poll() is not None or time.time() - t0 > 300:
            print("Server startet nicht", flush=True)
            return 1
        time.sleep(2)
    for x in range(0, 66, 6):                       # etwas Entity-Last
        for z in range(0, 66, 6):
            p.stdin.write(f"execute in minecraft:overworld run forceload add {x} {z}\nexecute in minecraft:overworld run summon minecraft:armor_stand {x}.5 100 {z}.5\n")
    p.stdin.flush()
    http = sim_multi.starte(srv)
    open(portdatei, "w").write(str(http.server_address[1]))
    print("Server + Fake-Crafty bereit, Port", http.server_address[1], flush=True)
    while p.poll() is None:
        time.sleep(5)
    return 0


if __name__ == "__main__":
    sys.exit(main(*[os.path.abspath(x) for x in sys.argv[1:6]]))
