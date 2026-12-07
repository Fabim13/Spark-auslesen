"""Sicheres Lesen/Schreiben gemeinsam genutzter Dateien (mehrere Programm-Fenster/Personen gleichzeitig):
atomares Schreiben (nie halbe Dateien) und eine einfache Sperre fuer Lesen-Aendern-Schreiben."""
import contextlib
import json
import os
import threading
import time

_tlock = threading.RLock()


def schreibe_text(pfad, text, encoding="utf-8"):
    """Schreibt in eine eigene Temp-Datei und tauscht sie dann aus (os.replace ist atomar). Wiederholt bei Windows-Sperren."""
    tmp = f"{pfad}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w", encoding=encoding) as f:
        f.write(text)
    for i in range(12):
        try:
            os.replace(tmp, pfad)
            return
        except PermissionError:          # Windows: Ziel gerade von anderem Prozess geoeffnet
            time.sleep(0.05 * (i + 1))
    try:
        os.replace(tmp, pfad)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def schreibe_json(pfad, obj, **kw):
    kw.setdefault("ensure_ascii", False)
    schreibe_text(pfad, json.dumps(obj, **kw))


def lies_json(pfad, standard=None):
    """Liest JSON; fehlt die Datei oder ist sie kaputt -> standard."""
    for _ in range(3):
        try:
            with open(pfad, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            break
        except (OSError, ValueError):
            time.sleep(0.05)
    return standard


@contextlib.contextmanager
def sperre(pfad, timeout=5.0, veraltet=15.0):
    """Sperre fuer 'lesen -> aendern -> schreiben' ueber Threads und Prozesse hinweg (Sperrdatei <pfad>.lock).
    Eine verwaiste Sperrdatei (aelter als 'veraltet' Sekunden) wird uebernommen; nach 'timeout' wird ohne Sperre weitergemacht."""
    lock = pfad + ".lock"
    with _tlock:
        t0 = time.time()
        fd = None
        while fd is None:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(lock) > veraltet:
                        os.remove(lock)
                        continue
                except OSError:
                    pass
                if time.time() - t0 > timeout:
                    break
                time.sleep(0.03)
            except OSError:
                break
        try:
            yield
        finally:
            if fd is not None:
                os.close(fd)
                try:
                    os.remove(lock)
                except OSError:
                    pass
