"""Profil-Sperre ueber das Plugin 'SparkAuslesenAgent': verhindert, dass mehrere Programme (auf verschiedenen PCs) gleichzeitig
einen Spark-Profiler starten oder sich gegenseitig die Profile stoppen.
Ablauf: Programm sendet '/sparkagent lock <id> <sek> <name>' per Crafty-Konsole; das Plugin vergibt die Sperre auf dem Server
(Befehle kommen nacheinander an - wer zuerst kommt, gewinnt) und schreibt sie in lock.json. Ohne Plugin gibt es keine Sperre
(dann schuetzt nur, dass ein fremder laufender Profiler nicht mehr automatisch beendet wird)."""
import os
import re
import socket
import time
import uuid

PFAD = "plugins/SparkAuslesenAgent/lock.json"
_ID = uuid.uuid4().hex[:8]          # pro Programmstart


def eigener_name():
    n = re.sub(r"[^\w .@-]", "", os.environ.get("COMPUTERNAME") or socket.gethostname() or "PC")
    return (n.strip() or "PC")[:30]


class Sperre:
    def __init__(self, cl, id=None, name=None, schlafen=time.sleep, jetzt=time.time):
        self.cl, self.id, self.name = cl, id or _ID, name or eigener_name()
        self.schlafen, self.jetzt = schlafen, jetzt
        self.gehalten = False

    def lesen(self):
        """lock.json -> dict | None (Plugin fehlt/alt/kein Zugriff)."""
        import json
        try:
            d = json.loads(self.cl.read_file(PFAD))
        except Exception:
            return None
        return d if isinstance(d, dict) and d.get("v") == 1 else None

    def _fremd(self, d):
        """Text, wenn eine andere Kopie die Sperre haelt, sonst ''."""
        if not d or not d.get("owner") or d.get("owner") == self.id:
            return ""
        rest = (d.get("bis") or 0) / 1000.0 - self.jetzt()
        if rest <= 0:
            return ""
        return (f"„{d.get('name') or 'Jemand anderes'}“ hat gerade ein Profil gestartet (Sperre noch ca. {max(1, round(rest / 60))} Min). "
                "Bitte warten oder kurz absprechen – sonst würden sich die Profile gegenseitig stören.")

    def fremd(self):
        return self._fremd(self.lesen())

    def erwerben(self, sekunden, warte=10):
        """-> (ok, Text). Ohne Plugin immer (True, '')."""
        d = self.lesen()
        if d is None:
            return True, ""
        t = self._fremd(d)
        if t:
            return False, t
        sek = max(30, min(7200, int(sekunden)))
        self.cl.command(f"sparkagent lock {self.id} {sek} {self.name}")
        for _ in range(max(1, int(warte))):
            self.schlafen(1)
            d = self.lesen()
            if d and d.get("owner") == self.id:
                self.gehalten = True
                return True, ""
            t = self._fremd(d)
            if t:
                return False, t
        return True, "Hinweis: Das Plugin hat die Sperre nicht bestätigt (alte Plugin-Version?) – kein Schutz vor gleichzeitigen Profilen."

    def freigeben(self):
        if not self.gehalten:
            return
        self.gehalten = False
        try:
            self.cl.command(f"sparkagent unlock {self.id}")
        except Exception:
            pass          # laeuft sonst von selbst ab


def fuer(cfg):
    """Sperre fuer den eingerichteten Crafty-Zugang oder None (RCON/ohne Plugin-Zugriff)."""
    import spark_crafty
    if not spark_crafty.use_crafty(cfg):
        return None
    return Sperre(spark_crafty.from_settings(cfg))
