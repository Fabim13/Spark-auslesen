"""Minimaler RCON-Client (Source-RCON-Protokoll) + Spark-Profiler fernsteuern.

Voraussetzung am Server (server.properties): enable-rcon=true, rcon.port=25575, rcon.password=...
Spark meldet das Profil-Ergebnis teils asynchron (nur in die Konsole/ins Log). Deshalb wird der Link
zuerst in der RCON-Antwort gesucht und sonst im latest.log (falls dessen Pfad bekannt ist).
"""
import os
import re
import socket
import struct
import time

LINK = re.compile(r"https://spark\.lucko\.me/([A-Za-z0-9]{6,})")


class RconError(RuntimeError):
    pass


class Rcon:
    def __init__(self, host="127.0.0.1", port=25575, password="", timeout=8.0):
        self.host, self.port, self.password, self.timeout = host, int(port), password, timeout
        self.sock = None
        self._id = 0

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *a):
        self.close()

    def _send(self, typ, body):
        self._id += 1
        data = struct.pack("<ii", self._id, typ) + body.encode("utf-8") + b"\x00\x00"
        try:
            self.sock.sendall(struct.pack("<i", len(data)) + data)
        except OSError as e:
            raise RconError(f"Senden fehlgeschlagen: {e}")
        return self._id

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            try:
                chunk = self.sock.recv(n - len(buf))
            except socket.timeout:
                raise RconError("Zeitueberschreitung - der Server antwortet nicht (Firewall? falscher Port? kein RCON?)")
            except OSError as e:
                raise RconError(f"Verbindungsfehler: {e}")
            if not chunk:
                raise RconError("Verbindung vom Server geschlossen")
            buf += chunk
        return buf

    def _recv(self):
        (ln,) = struct.unpack("<i", self._recv_exact(4))
        if ln < 10 or ln > 8192:
            raise RconError("Ungueltige RCON-Antwort")
        data = self._recv_exact(ln)
        rid, typ = struct.unpack("<ii", data[:8])
        return rid, typ, data[8:-2].decode("utf-8", "replace")

    def connect(self):
        try:
            self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as e:
            raise RconError(f"Keine Verbindung zu {self.host}:{self.port} ({e}). RCON am Server aktiv und Port freigegeben?")
        self.sock.settimeout(self.timeout)
        rid = self._send(3, self.password)
        while True:
            r, typ, _ = self._recv()
            if typ == 2:
                if r == -1 or r != rid:
                    raise RconError("RCON-Passwort falsch")
                return

    def close(self):
        try:
            if self.sock:
                self.sock.close()
        finally:
            self.sock = None

    def command(self, cmd):
        """Sendet einen Befehl, sammelt (ggf. mehrteilige) Antwort."""
        rid = self._send(2, cmd)
        out = []
        self.sock.settimeout(self.timeout)
        while True:
            r, typ, body = self._recv()
            if r == rid and typ == 0:
                out.append(body)
                if len(body.encode("utf-8")) < 4000:      # kurze Antwort = letzte
                    break
        return "".join(out)


def start_profiler(rc, ticks_over=100, minutes=30):
    """Startet den Spark-Profiler, der nur Ticks ueber der Schwelle aufzeichnet."""
    return rc.command(_startbefehl(ticks_over, minutes, True))


ALREADY_RX = re.compile(r"already running|bereits", re.I)
STARTED_RX = re.compile(r"profiler is now running|now running|started", re.I)


def _antwort(rc, cmd, wait_s=8.0, poll=1.5, sleep=time.sleep):
    """Befehl senden und die Server-Antwort lesen: bei RCON direkt, bei Crafty aus den neuen Log-Zeilen."""
    if not hasattr(rc, "log_lines"):
        return rc.command(cmd) or ""
    vor = rc.log_lines(False)
    marker, n0 = (vor[-1] if vor else None), len(vor)
    rc.command(cmd)
    end, text = time.time() + wait_s, ""
    while True:
        sleep(poll)
        zeilen = rc.log_lines(False)
        if marker is not None and marker in zeilen:
            idx = len(zeilen) - 1 - zeilen[::-1].index(marker)
            neu = zeilen[idx + 1:]
        else:
            neu = zeilen[n0:] if len(zeilen) > n0 else zeilen[-12:]
        text = "\n".join(neu)
        if ALREADY_RX.search(text) or STARTED_RX.search(text) or re.search(r"error|unknown|permission|fehler", text, re.I) or time.time() >= end:
            return text


def _startbefehl(ticks_over, minutes, timeout):
    # Ohne --timeout: Spark plant keinen Abbruch-Timer. Wird der Profiler von Hand gestoppt, feuert ein geplanter Timer sonst spaeter ins Leere
    # (Spark-Fehler 'NullPointerException ... currentJob is null' in Chat und Konsole).
    return "spark profiler start" + (f" --timeout {int(minutes * 60)}" if timeout else "") + (f" --only-ticks-over {int(ticks_over)}" if ticks_over else "")


def start_geprueft(rc, ticks_over=100, minutes=30, sleep=time.sleep, timeout=True, ersetzen=False):
    """Startet den Profiler und prueft die Server-Antwort. Laeuft schon einer, wird er NICHT angefasst (koennte von jemand anderem stammen);
    nur mit ersetzen=True wird er beendet (Ergebnis wird hochgeladen) und neu gestartet.
    Rueckgabe: (gestartet True/False/None=unklar, Antwort, Hinweis)."""
    ans = _antwort(rc, _startbefehl(ticks_over, minutes, timeout), sleep=sleep)
    hinweis = ""
    if not ersetzen and ALREADY_RX.search(ans) and STARTED_RX.search(ans):
        # Zwei Antworten im selben Log-Fenster: jemand anderes hat gleichzeitig gestartet - wessen Start gilt, ist aus dem Text nicht erkennbar
        return None, ans, ("Gleichzeitig hat anscheinend jemand anderes ebenfalls einen Profiler gestartet. Bitte in der Server-Konsole mit "
                           "/spark profiler info prüfen, bevor du weitermachst (mit dem Plugin SparkAuslesenAgent wird so etwas durch die Profil-Sperre verhindert).")
    if ersetzen and ALREADY_RX.search(ans) and not STARTED_RX.search(ans):
        alt = _antwort(rc, "spark profiler stop", wait_s=25.0, sleep=sleep)
        link = find_link(alt)
        hinweis = "Es lief noch ein anderer Profiler - er wurde beendet" + (f" (sein Ergebnis: https://spark.lucko.me/{link})." if link else ".")
        sleep(2)
        ans = _antwort(rc, _startbefehl(ticks_over, minutes, timeout), sleep=sleep)
    if STARTED_RX.search(ans):
        return True, ans, hinweis
    if ALREADY_RX.search(ans):
        return False, ans, "Es läuft bereits ein Profiler – möglicherweise von jemand anderem gestartet. Er wurde nicht angefasst." if not ersetzen else hinweis
    return (None if not ans.strip() else False), ans, hinweis


def stop_profiler(rc):
    return rc.command("spark profiler stop")


def find_link(text, since_pos=0):
    m = LINK.findall(text[since_pos:] if text else "")
    return m[-1] if m else None


def link_from_log(log_path, since_size=0, wait_s=60, poll=2.0):
    """Wartet, bis im Log (ab Byte-Position since_size) ein Spark-Link auftaucht."""
    end = time.time() + wait_s
    while True:
        try:
            with open(log_path, "rb") as f:
                f.seek(since_size)
                code = find_link(f.read().decode("utf-8", "replace"))
            if code:
                return code
        except OSError:
            pass
        if time.time() >= end:
            return None
        time.sleep(poll)


def log_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def stop_and_fetch(rc, log_path="", wait_s=90, remote=None):
    """Profiler beenden und Link liefern (RCON-Antwort, sonst lokales Log oder entferntes Log per FTP/SFTP).
    Rueckgabe: (code|None, antwort)."""
    pos = 0
    if remote is not None:
        try:
            pos = remote.size()
        except Exception:
            pos = 0
    elif log_path:
        pos = log_size(log_path)
    ans = stop_profiler(rc)
    code = find_link(ans)
    if not code and remote is not None:
        import spark_remote
        code = spark_remote.link_from_remote(remote, pos, wait_s)
    elif not code and log_path:
        code = link_from_log(log_path, pos, wait_s)
    return code, ans
