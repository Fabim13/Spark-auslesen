"""Langzeittest der echten Programm-Logik (ohne Fenster): Live-Ueberwachung, regelmaessige Lag-Profile mit Auswertung,
Leitfaden usw. laufen Stunden lang gegen einen Server; dabei werden Speicher, Threads, Handles und Fehler protokolliert.
Aufruf: SparkAuslesen.exe --soak <Minuten> <bericht.json>     (Zugang ueber SOAK_URL / SOAK_TOKEN, siehe soak_einrichten)"""
import json
import os
import statistics
import sys
import threading
import time


def prozess_werte():
    """(Arbeitsspeicher in MB, Threads, Handles) dieses Prozesses."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        p = ctypes.WinDLL("psapi", use_last_error=True)
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.GetCurrentProcess.argtypes = []
        k.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k.GetProcessHandleCount.restype = wintypes.BOOL
        p.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        p.GetProcessMemoryInfo.restype = wintypes.BOOL
        h = k.GetCurrentProcess()
        pm = PMC()
        pm.cb = ctypes.sizeof(pm)
        n = wintypes.DWORD()
        try:
            p.GetProcessMemoryInfo(h, ctypes.byref(pm), pm.cb)
            k.GetProcessHandleCount(h, ctypes.byref(n))
        except Exception as e:
            sys.stderr.write("prozess_werte: %r\n" % (e,))
            return 0.0, threading.active_count(), 0
        return pm.WorkingSetSize / 1048576.0, threading.active_count(), int(n.value)
    rss = 0.0
    try:
        for z in open("/proc/self/status"):
            if z.startswith("VmRSS:"):
                rss = int(z.split()[1]) / 1024.0
    except OSError:
        pass
    try:
        fds = len(os.listdir("/proc/self/fd"))
    except OSError:
        fds = 0
    return rss, threading.active_count(), fds


def einrichten(env=os.environ):
    """Crafty-Zugang aus den Umgebungsvariablen in die Einstellungen schreiben."""
    import spark_github
    spark_github.save_settings(zugang="crafty", crafty_url=env["SOAK_URL"], crafty_token=env.get("SOAK_TOKEN", ""), live_intervall=10,
                               live_spark_alle=30, live_autostart=False, live_last=True, live_last_pause=300, ticks_over=100, profil_minuten=5,
                               waechter=False)


def _text(res):
    return " | ".join(str(x[-1]) if isinstance(x, (list, tuple)) else str(x) for x in (res or []))


def lauf(api, minuten, bericht, profil_alle=25, plugin=True, lag=True, takt=30, jetzt=time.time, schlafen=time.sleep, ausgabe=print, name="PC", offset=0):
    """Fuehrt den Langzeittest aus. Rueckgabe: Exit-Code (0 = alle Kriterien erfuellt)."""
    t0 = jetzt()
    ende = t0 + minuten * 60
    proben, zyklen, fehler_log = [], [], []
    stop = threading.Event()

    def zyklus_thread():
        n = 0
        naechst = t0 + 120 + offset * 60
        while not stop.is_set() and jetzt() < ende - 240:
            if jetzt() < naechst:
                schlafen(5)
                continue
            n += 1
            z = {"nr": n, "start": time.strftime("%H:%M:%S")}
            try:
                s = _text(api.rcon_start(1))
                z["start_ok"] = "[OK]" in s or "OK" in s.split("|")[0] or "gestartet" in s and "KRITISCH" not in s
                z["start_text"] = s[:200]
                if "hat gerade ein Profil gestartet" in s:        # Profil-Sperre eines anderen Programms: richtig so, spaeter nochmal
                    z["gesperrt"] = True
                    z["start_ok"] = z["auswertung_ok"] = True
                    zyklen.append(z)
                    ausgabe(f"[{name}] Profil-Zyklus {n}: durch Sperre eines anderen Programms abgelehnt - versuche es in 3 Minuten wieder")
                    naechst = jetzt() + 180
                    continue
                if z["start_ok"]:
                    r = _text(api.rcon_stop(None, auto=True))
                    z["auswertung_ok"] = len(r) > 1000 and not any(m in r for m in ("konnte nicht gestartet", "Keine Profile erhalten", "Kein Spark-Link", "Abholen nicht möglich", "[KRITISCH] Fehler"))
                    z["auswertung_text"] = r[:300]
                    z["auswertung_zeichen"] = len(r)
                else:
                    z["auswertung_ok"] = False
            except Exception as e:
                z["start_ok"] = z["auswertung_ok"] = False
                z["fehler"] = repr(e)
            zyklen.append(z)
            ausgabe(f"[{name}] Profil-Zyklus {n}: start={z.get('start_ok')} auswertung={z.get('auswertung_ok')} ({z.get('auswertung_zeichen', 0)} Zeichen)")
            if not z.get("auswertung_ok"):
                ausgabe(f"[{name}]   Start-Antwort: {z.get('start_text', '')[:200]!r}  Auswertung: {z.get('auswertung_text', '')[:300]!r}")
            try:
                lf = api.leitfaden_config(25)
                z["leitfaden_ok"] = bool(lf) and "Fehler" not in _text(lf)[:80]
            except Exception as e:
                z["leitfaden_ok"] = False
                z["fehler"] = repr(e)
            naechst = jetzt() + profil_alle * 60

    r = api.live_start({"intervall": 10, "spark_alle": 30, "last": True, "last_pause": 300, "autostart": False})
    ausgabe(f"[{name}] live_start: {r}")
    if not r.get("ok"):
        schreibe(bericht, {"fehler": "live_start fehlgeschlagen", "r": r})
        return 1
    th = threading.Thread(target=zyklus_thread, daemon=True)
    th.start()
    letzter_ausdruck = 0
    while jetzt() < ende:
        schlafen(takt)
        try:
            st = api.live_status()
            mb, thr, hdl = prozess_werte()
            p = (st.get("letzte") or {})
            proben.append({"t": jetzt() - t0, "mb": mb, "threads": thr, "handles": hdl, "punkte": len(st.get("punkte") or []),
                           "alter": jetzt() - (p.get("t") or 0) if p.get("t") else None, "fehler": st.get("fehler") or "",
                           "agent": bool((st.get("agent") or {}).get("aktiv")), "tps": max([q.get("tps1m") or 0 for q in (st.get("punkte") or [])[-6:]] or [0]),
                           "alarme": [a.get("text", "")[:60] for a in st.get("alarme") or []], "dauer": (st.get("last") or {}).get("dauer_v", 0)})
            if proben[-1]["fehler"]:
                fehler_log.append(proben[-1]["fehler"])
        except Exception as e:
            fehler_log.append("Probe: " + repr(e))
            if len(fehler_log) <= 3:
                ausgabe(f"[{name}] Probe-Fehler: {e!r}")
        if jetzt() - letzter_ausdruck >= 300:
            letzter_ausdruck = jetzt()
            q = proben[-1] if proben else {}
            ausgabe(f"[{name}] +{(jetzt() - t0) / 60:.0f} min: {q.get('mb', 0):.0f} MB, {q.get('threads')} Threads, {q.get('handles')} Handles, "
                    f"TPS {q.get('tps')}, Plugin {q.get('agent')}, Punkte {q.get('punkte')}, Alarme {q.get('alarme')}, Fehler {q.get('fehler')!r}")
    stop.set()
    th.join(timeout=300)
    st = api.live_status()
    events = [e.get("text", "") for e in st.get("ereignisse") or []]
    api.live_stop()

    # ---------------- Kriterien
    k = []

    def pruefe(bed, text):
        k.append({"ok": bool(bed), "text": text})
        ausgabe(("  ok:   " if bed else "  FAIL: ") + text)
    n = max(1, len(proben))
    pruefe(len(proben) >= max(3, minuten * 60 / takt * 0.9), f"{len(proben)} Messproben ({minuten * 60 / takt:.0f} erwartet)")
    pruefe(sum(1 for p in proben if p["fehler"]) <= 0.05 * n, f"Live-Fehler in {sum(1 for p in proben if p['fehler'])} von {n} Proben (max. 5 %)")
    pruefe(all((p["alter"] is None or p["alter"] < 90) for p in proben), "Messwerte waren nie älter als 90 s (Überwachung hing nie)")
    if plugin:
        pruefe(sum(1 for p in proben if p["agent"]) >= 0.95 * n, f"Plugin lieferte in {sum(1 for p in proben if p['agent'])} von {n} Proben")
    if len(proben) >= 20:
        fruh = statistics.median([p["mb"] for p in proben if 600 <= p["t"] <= 1200] or [proben[len(proben) // 4]["mb"]])
        spaet = statistics.median([p["mb"] for p in proben[-20:]])
        pruefe(spaet - fruh <= 80, f"Arbeitsspeicher: {fruh:.0f} MB (10-20 min) -> {spaet:.0f} MB am Ende ({spaet - fruh:+.0f} MB, max. +80)")
        pruefe(max(p["threads"] for p in proben) <= proben[0]["threads"] + 12, f"Threads: Start {proben[0]['threads']}, Maximum {max(p['threads'] for p in proben)}")
        pruefe(max(p["handles"] for p in proben) <= proben[0]["handles"] + 250, f"Handles: Start {proben[0]['handles']}, Maximum {max(p['handles'] for p in proben)}")
    if zyklen:
        gut = sum(1 for z in zyklen if z.get("auswertung_ok"))
        pruefe(gut >= 0.9 * len(zyklen), f"Lag-Profile mit echter Auswertung: {gut} von {len(zyklen)} erfolgreich")
        pruefe(all(z.get("leitfaden_ok", True) for z in zyklen), "Leitfaden aus Server-Konfiguration funktionierte in jedem Zyklus")
    elif minuten - offset >= 20:
        pruefe(False, "kein einziger Profil-Zyklus lief")
    if lag and minuten >= 60:
        pruefe(any("TPS" in e for e in events), "Lag-Phase löste einen TPS-Alarm aus")
        pruefe(any("Wieder normal" in e for e in events), "Entwarnung nach der Lag-Phase kam")
    ok = all(x["ok"] for x in k)
    schreibe(bericht, {"minuten": minuten, "ok": ok, "kriterien": k, "zyklen": zyklen, "proben": proben[::max(1, len(proben) // 200)], "ereignisse": events[:60],
                       "fehler_beispiele": sorted(set(fehler_log))[:15]})
    ausgabe("ERGEBNIS: " + ("ALLES OK" if ok else "FEHLER"))
    return 0 if ok else 1


def schreibe(pfad, d):
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def main(minuten, bericht):
    import spark_gui
    einrichten()
    api = spark_gui.Api()
    api._selftest = False
    logf = open(bericht + ".log", "a", encoding="utf-8", buffering=1)

    def ausgabe(*a):
        text = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
        logf.write(text + "\n")
        if sys.stdout is not None:                # die installierte App hat keine Konsole
            print(text, flush=True)
    return lauf(api, float(minuten), bericht, profil_alle=float(os.environ.get("SOAK_PROFIL_ALLE", "25")),
                plugin=os.environ.get("SOAK_PLUGIN", "1") == "1", lag=os.environ.get("SOAK_LAG", "1") == "1", name=os.environ.get("SOAK_NAME", "PC"), ausgabe=ausgabe, offset=float(os.environ.get("SOAK_OFFSET", "0")))
