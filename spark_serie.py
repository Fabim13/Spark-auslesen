"""Messreihe: mehrere kurze Spark-Profile nacheinander aufnehmen und den Durchschnitt auswerten.
Standard: 5 Profile a 3 Minuten. Steuerung ueber Crafty (sonst RCON), Auswertung wie bei einem Einzelprofil."""
import statistics
import time

MAX_N, MAX_MIN = 10, 30


def pruefen(n, minuten):
    n, minuten = int(n), float(minuten)
    if not 2 <= n <= MAX_N:
        raise ValueError(f"Anzahl der Profile: 2 bis {MAX_N}.")
    if not 1 <= minuten <= MAX_MIN:
        raise ValueError(f"Dauer je Profil: 1 bis {MAX_MIN} Minuten.")
    return n, minuten


class Steuerung:
    """Startet/beendet den Profiler am Server (Crafty-API, sonst RCON) und holt den Spark-Link."""

    def __init__(self, cfg):
        self.cfg = cfg

    def start(self, minuten):
        import spark_crafty
        import spark_rcon
        cfg = self.cfg
        self.cl = None
        if spark_crafty.use_crafty(cfg):
            # Crafty: Spark beendet das Profil selbst nach 'minuten' (--timeout) und schreibt den Link ins Log - kein manuelles Stoppen
            # (ein von Hand gestoppter Profiler loest spaeter einen Spark-Fehler im Chat/Konsole aus: NullPointerException currentJob).
            self.cl = spark_crafty.from_settings(cfg)
            self.vorher = self.cl.snapshot("profil")
            ok, ans, _ = spark_rcon.start_geprueft(self.cl, 0, minuten)
        else:
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                ok, ans, _ = spark_rcon.start_geprueft(rc, 0, minuten, timeout=False)       # RCON: Link nur ueber explizites Stoppen
        if ok is False:
            raise RuntimeError("Profiler konnte nicht gestartet werden: " + (ans or "-")[:200])

    def stop_fetch(self):
        import spark_crafty
        import spark_rcon
        import spark_remote
        cfg = self.cfg
        if getattr(self, "cl", None) is not None:
            code = self.cl.wait_new_link(self.vorher, 90, art="profil")
            if not code:
                code, _ = spark_crafty.stop_and_fetch(self.cl, wait_s=60)
        else:
            with spark_rcon.Rcon(cfg["rcon_host"], cfg["rcon_port"], cfg["rcon_pass"]) as rc:
                code, _ = spark_rcon.stop_and_fetch(rc, cfg.get("logpfad", ""), wait_s=60, remote=spark_remote.from_settings(cfg))
        return code


def lauf(n, minuten, steuerung, analyse, status=None, abbruch=None, schlafen=time.sleep, pause=5):
    """Fuehrt die Messreihe aus. analyse(code) -> Ergebnis-Dict mit 'metrics'. Gibt (Laeufe, Fehler) zurueck."""
    n, minuten = pruefen(n, minuten)
    runs, fehler = [], []
    st = status or (lambda *a: None)
    for i in range(1, n + 1):
        if abbruch and abbruch():
            break
        st(i, n, "start", 0)
        try:
            steuerung.start(minuten)
        except RuntimeError as e:
            fehler.append(f"Profil {i}: Start fehlgeschlagen ({e})")
            break                      # Server nicht erreichbar - weitere Versuche sind sinnlos
        total = int(minuten * 60)
        for s in range(total):
            if abbruch and abbruch():
                break
            st(i, n, "aufnahme", total - s)
            schlafen(1)
        st(i, n, "holen", 0)
        try:
            code = steuerung.stop_fetch()
            if not code:
                raise RuntimeError("kein Spark-Link erhalten")
            res = analyse(code)
            runs.append({"code": code, "metrics": res.get("metrics") or {}, "dauer_s": (res.get("info") or {}).get("dauer_s")})
        except (RuntimeError, SystemExit) as e:
            fehler.append(f"Profil {i}: {e}")
        if abbruch and abbruch():
            break
        if i < n:
            schlafen(pause)
    return runs, fehler


ZEILEN = [("TPS", "tps", "{:.1f}", True), ("MSPT Median (ms)", "mspt_median", "{:.1f}", False), ("MSPT 95 % (ms)", "mspt_p95", "{:.1f}", False),
          ("Tick-Auslastung (%)", "auslastung", "{:.0f}", False), ("Heap-Nutzung (%)", "heap_pct", "{:.0f}", False), ("GC-Anteil (%)", "gc_share", "{:.1f}", False)]


def _vals(runs, key):
    return [r["metrics"][key] for r in runs if r["metrics"].get(key) is not None]


def _avg_dict(runs, key, top=10):
    keys = {k for r in runs for k in (r["metrics"].get(key) or {})}
    out = {k: sum((r["metrics"].get(key) or {}).get(k, 0.0) for r in runs) / len(runs) for k in keys}
    return dict(sorted(out.items(), key=lambda kv: -kv[1])[:top])


def ergebnis(runs, minuten, fehler=()):
    """Baut aus den Einzelprofilen ein Ergebnis im selben Format wie analyse_data (Report, Kennzahlen = Durchschnitt)."""
    import spark_auslesen as sa
    rep = sa.Report()
    n = len(runs)
    metrics = {}
    for _, key, _, _ in ZEILEN:
        v = _vals(runs, key)
        if v:
            metrics[key] = sum(v) / len(v)
    for key in ("mspt_max", "tick_max"):
        v = _vals(runs, key)
        if v:
            metrics[key] = max(v)
    metrics["sources"] = _avg_dict(runs, "sources")
    metrics["hot"] = _avg_dict(runs, "hot", 8)
    metrics["kategorien"] = _avg_dict(runs, "kategorien", 8)
    metrics["top_source"] = next(iter(metrics["sources"]), None)

    s = rep.section(f"Messreihe: Durchschnitt aus {n} Profilen")
    s.append(("TEXT", f"{n} Profile je {minuten:g} min, nacheinander aufgenommen (zusammen {n * minuten:g} min)."))
    head = f'{"Messwert":<22}' + "".join(f"{'#' + str(i + 1):>8}" for i in range(n)) + f'{"Schnitt":>9}{"Min":>8}{"Max":>8}'
    s.append(("TEXT", head))
    for name, key, fmt, _ in ZEILEN:
        vals = [r["metrics"].get(key) for r in runs]
        if all(v is None for v in vals):
            continue
        ok = [v for v in vals if v is not None]
        s.append(("TEXT", f"{name:<22}" + "".join(f"{(fmt.format(v) if v is not None else '-'):>8}" for v in vals) +
                  f"{fmt.format(sum(ok) / len(ok)):>9}{fmt.format(min(ok)):>8}{fmt.format(max(ok)):>8}"))
    if metrics["sources"]:
        s.append(("TEXT", "\nPlugin/Mod-Anteil im Durchschnitt (% aktive Zeit):"))
        for k, v in list(metrics["sources"].items())[:8]:
            s.append(("TEXT", f"  {k:<30}{v:6.1f}"))
    if metrics["hot"]:
        s.append(("TEXT", "\nHeisse Methoden im Durchschnitt (% aktive Zeit):"))
        for k, v in metrics["hot"].items():
            s.append(("TEXT", f"  {v:5.1f}  {k}"))

    f = rep.section("Fazit")
    tps, ms = metrics.get("tps"), metrics.get("mspt_median")
    if tps is not None:
        lvl = "KRITISCH" if tps < 15 else "WARNUNG" if tps < 19 else "OK"
        f.append((lvl, f"Durchschnitt: TPS {tps:.1f}" + (f", MSPT-Median {ms:.1f} ms" if ms is not None else "") + f" ueber {n * minuten:g} Minuten."))
    if ms is not None and ms > 35:
        f.append(("KRITISCH" if ms > 50 else "WARNUNG", f"Der Hauptthread ist im Schnitt mit {ms:.0f} ms pro Tick belegt (Limit 50 ms) - wenig bis keine Reserve."))
    ms_v = _vals(runs, "mspt_median")
    if len(ms_v) >= 3 and statistics.mean(ms_v) > 0:
        rel = statistics.pstdev(ms_v) / statistics.mean(ms_v)
        if rel > 0.25:
            f.append(("WARNUNG", f"Die Last schwankt stark zwischen den Profilen (Streuung {rel * 100:.0f} % beim MSPT) - einzelne Messungen sind nicht repraesentativ; Reihe mit mehr Profilen wiederholen."))
        else:
            f.append(("OK", f"Die Profile sind konsistent (Streuung {rel * 100:.0f} % beim MSPT) - der Durchschnitt ist aussagekraeftig."))
    for e in fehler:
        f.append(("WARNUNG", e))
    if n < 2:
        f.append(("WARNUNG", "Nur ein Profil erfolgreich - kein echter Durchschnitt."))
    if metrics.get("top_source") and metrics["sources"][metrics["top_source"]] > 20:
        f.append(("WARNUNG", f"Im Durchschnitt braucht {metrics['top_source']} {metrics['sources'][metrics['top_source']]:.0f} % der aktiven Zeit - zuerst dort ansetzen."))
    return {"typ": "messreihe", "report": rep, "metrics": metrics, "info": {}, "tips": [],
            "head": [f"Messreihe     : {n} Profile a {minuten:g} min", "Codes         : " + ", ".join(r["code"] for r in runs)]}
