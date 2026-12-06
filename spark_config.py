"""Konfigurations-Analyse fuer Paper / Spigot / Bukkit / server.properties.

Wissensbasis: paper_config_kb.json (aus der PaperMC-Doku erzeugt, siehe tools/build_config_kb.py)
Empfehlungen: PaperMC-Doku + "Paper Chan's Little Guide to Minecraft Server Optimization" (Stand MC 26.4).
Alle Empfehlungen sind Richtwerte - je nach Server-Typ (Survival, Skyblock, Minigames ...) pruefen.
"""
import json
import os
import re
import sys

FILE_LABEL = {"paper-world-defaults": "paper-world-defaults.yml", "paper-global": "paper-global.yml",
              "spigot": "spigot.yml", "bukkit": "bukkit.yml", "server.properties": "server.properties"}
WIRKUNG = {"hoch": 0, "mittel": 1, "niedrig": 2}
ZIEL = 0           # Ziel-Spielerzahl des Servers (Einstellung 'ziel_spieler', 0 = nicht angegeben, max. 50)


HW = {}            # Hardware-Angaben des Nutzers: cpu, kerne, takt (GHz), ram_gb, speicher (nvme|ssd|hdd), betrieb (physisch|vm|shared)


def set_hw(d):
    global HW
    d = d or {}

    def num(k, lo, hi):
        try:
            v = float(d.get(k) or 0)
        except (TypeError, ValueError):
            return 0
        return v if lo <= v <= hi else 0
    HW = {"cpu": str(d.get("cpu") or "").strip()[:80], "kerne": int(num("kerne", 1, 512)), "takt": num("takt", 0.5, 7.0), "ram_gb": num("ram_gb", 0.5, 4096),
          "speicher": d.get("speicher") if d.get("speicher") in ("nvme", "ssd", "hdd") else "",
          "betrieb": d.get("betrieb") if d.get("betrieb") in ("physisch", "vm", "shared") else "",
          "cpu_fest": bool(d.get("cpu_fest"))}
    HW = {k: v for k, v in HW.items() if v}


EMULIERT_RX = r"qemu virtual cpu|kvm64|common kvm|virtual cpu"


def cpu_fest_emuliert(model):
    """True, wenn die CPU emuliert ist und der Nutzer angegeben hat, dass der CPU-Typ nicht umstellbar ist."""
    return bool(HW.get("cpu_fest")) and bool(re.search(EMULIERT_RX, model or "", re.I))


def hw_schwach():
    """Schwache Hardware (niedriger Takt, wenige Kerne, HDD, geteilter Host): strengere Richtwerte."""
    return bool((HW.get("takt") and HW["takt"] < 3.2) or HW.get("speicher") == "hdd" or (HW.get("kerne") and HW["kerne"] < 4) or HW.get("betrieb") == "shared")


def einstellungen_laden():
    """Liest Ziel-Spielerzahl und Hardware-Angaben aus den Programm-Einstellungen."""
    try:
        import spark_github
        s = spark_github.load_settings()
        set_ziel(s.get("ziel_spieler", 0))
        set_hw({"cpu": s.get("hw_cpu"), "kerne": s.get("hw_kerne"), "takt": s.get("hw_takt"), "ram_gb": s.get("hw_ram"),
                "speicher": s.get("hw_speicher"), "betrieb": s.get("hw_betrieb"), "cpu_fest": s.get("hw_cpu_fest")})
    except Exception:
        set_ziel(0)
        set_hw({})


def set_ziel(n):
    global ZIEL
    try:
        ZIEL = max(0, min(50, int(n)))
    except (TypeError, ValueError):
        ZIEL = 0


# ---------------------------------------------------------------------------
# Wissensbasis
# ---------------------------------------------------------------------------
def _kb_file():
    for base in (getattr(sys, "_MEIPASS", None), os.path.dirname(os.path.abspath(__file__))):
        if base and os.path.exists(os.path.join(base, "paper_config_kb.json")):
            return os.path.join(base, "paper_config_kb.json")
    return None


_KB = None
_WILD = {}


def kb():
    global _KB
    if _KB is None:
        try:
            with open(_kb_file(), encoding="utf-8") as f:
                data = json.load(f)
            _KB = data["dateien"]
            _KB["_stand"] = data.get("stand", "")
        except Exception:
            _KB = {}
    return _KB


def lookup(fid, path):
    """Eintrag der Doku; Platzhalter wie <entity-type> passen auf beliebige Namen."""
    files = kb().get(fid) or {}
    if path in files:
        return files[path]
    if fid not in _WILD:
        _WILD[fid] = [(re.compile("^" + re.sub(r"<[^>]+>", "[^.]+", re.escape(p).replace("\\<", "<").replace("\\>", ">")) + "$"), e)
                      for p, e in files.items() if "<" in p]
    for rx, e in _WILD[fid]:
        if rx.match(path):
            return e
    return None


def doku_suche(query, limit=60):
    """Durchsucht die komplette Paper-Doku-Wissensbasis (Pfad, Standardwert, Beschreibung)."""
    q = (query or "").lower().split()
    out = []
    for fid, entries in kb().items():
        if fid.startswith("_"):
            continue
        for path, e in entries.items():
            hay = (path + " " + e.get("desc", "")).lower()
            if all(w in hay for w in q):
                out.append((fid, path, e))
    return out[:limit], len(out)


def doku_text(query):
    hits, total = doku_suche(query)
    if not kb():
        return "Wissensbasis (paper_config_kb.json) nicht gefunden."
    lines = [f"Paper-Konfigurations-Doku (Stand {kb().get('_stand', '?')}) - Suche: '{query}' - {total} Treffer"
             + (f", erste {len(hits)}" if total > len(hits) else "")]
    for fid, path, e in hits:
        lines.append(f"\n{FILE_LABEL.get(fid, fid)}  {path}")
        if e.get("default") != "":
            lines.append(f"    Standard: {e['default']}")
        if e.get("desc"):
            lines.append(f"    {e['desc']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Konfiguration einlesen
# ---------------------------------------------------------------------------
def _flatten(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flatten(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, obj


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", v.strip()):
        return float(v)
    return None


def _classify(name):
    n = name.lower()
    if n.endswith("server.properties"):
        return "server.properties", None
    if "bukkit" in n:
        return "bukkit", None
    if "spigot" in n:
        return "spigot", None
    if "world-defaults" in n:
        return "paper-world-defaults", None
    if "global" in n:
        return "paper-global", None
    if n.endswith(".yml"):
        return "paper-world", re.sub(r"\.ya?ml$", "", os.path.basename(n))
    return None, None


class Cfg:
    def __init__(self, server_configurations):
        self.files = {}      # fid -> {pfad: wert}
        self.overrides = {}  # (fid, welt) -> {pfad: wert}
        for name, raw in (server_configurations or {}).items():
            try:
                data = json.loads(raw)
            except Exception:
                continue
            if isinstance(data, dict) and data and all(str(k).endswith((".yml", ".yaml")) for k in data):
                for child, cdata in data.items():
                    self._add(child, cdata)
            else:
                self._add(name, data)

    def _add(self, name, data):
        fid, world = _classify(name)
        if not fid or not isinstance(data, dict):
            return
        flat = {p: v for p, v in _flatten(data) if not p.startswith("_version") and p != "config-version"}
        if fid == "paper-world":
            if flat:
                self.overrides[("paper-world", world)] = flat
            return
        if fid == "spigot":
            main = {}
            for p, v in flat.items():
                m = re.match(r"world-settings\.([^.]+)\.(.*)$", p)
                if not m:
                    main[p] = v
                elif m.group(1) == "default":
                    main[m.group(2)] = v
                else:
                    self.overrides.setdefault(("spigot", m.group(1)), {})[m.group(2)] = v
            flat = main
        self.files.setdefault(fid, {}).update(flat)

    def get(self, fid, path, default=None):
        return (self.files.get(fid) or {}).get(path, default)

    def empty(self):
        return not self.files


def same(v, default):
    """True/False, wenn vergleichbar; None, wenn der Standardwert nicht vergleichbar ist."""
    if isinstance(v, (list, dict)) or default in ("", "amount", "N/A", "default", None):
        return None
    if isinstance(v, bool):
        return str(v).lower() == str(default).lower()
    dn, vn = _num(default), _num(v)
    if dn is not None and vn is not None:
        return dn == vn
    return str(v).lower() == str(default).lower()


# ---------------------------------------------------------------------------
# Kontext (was ueber den Server bekannt ist)
# ---------------------------------------------------------------------------
class Ctx:
    def __init__(self, cfg, md, window_stats=None):
        ps = md.get("platform_statistics") or {}
        ss = md.get("system_statistics") or {}
        world = ps.get("world") or {}
        self.players = ps.get("player_count", 0)
        self.ziel = ZIEL
        self.schwach = hw_schwach() or cpu_fest_emuliert(((ss.get("cpu") or {}).get("model_name")))
        self.entity_counts = world.get("entity_counts") or {}
        self.cpu_threads = (ss.get("cpu") or {}).get("threads", 0) or HW.get("kerne", 0)
        self.proxy = False
        self.plugins = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
        st = sorted((window_stats or {}).values(), key=lambda s: s.get("start_time", 0))
        last = st[-1] if st else {}
        self.chunks = last.get("chunks", 0)
        self.tile_entities = last.get("tile_entities", 0)
        self.entities = last.get("entities", 0) or world.get("total_entities", 0)
        sp = cfg.get("server.properties", "simulation-distance")
        self.proxy = cfg.get("paper-global", "proxies.velocity.enabled") is True or cfg.get("spigot", "settings.bungeecord") is True
        self.sim = int(_num(sp) or 10)
        sd = cfg.get("spigot", "simulation-distance")
        if _num(sd) is not None:
            self.sim = int(_num(sd))
        vp = cfg.get("server.properties", "view-distance")
        self.view = int(_num(vp) or 10)
        vd = cfg.get("spigot", "view-distance")
        if _num(vd) is not None:
            self.view = int(_num(vd))

    def plugin_match(self, rx):
        return [p for p in self.plugins if re.search(rx, p, re.I)]


# ---------------------------------------------------------------------------
# Optimierungs-Empfehlungen (kuratiert)
# Felder: Datei, Pfad, Test(v, ctx), Zielwert (Text oder Funktion), Wirkung, Risiko, Begruendung, Plugin-Regex
# ---------------------------------------------------------------------------
def _gt(n):
    return lambda v, c: _num(v) is not None and _num(v) > n


def _lt(n):
    return lambda v, c: _num(v) is not None and _num(v) < n


def _is(x):
    return lambda v, c: str(v).lower() == str(x).lower()


def _unl(v, c):  # unbegrenzt
    return _num(v) is not None and _num(v) < 0


ADVICE = [
    # --- server.properties ---
    ("server.properties", "simulation-distance", lambda v, c: _num(v) is not None and _num(v) > (6 if (c.ziel >= 25 or c.schwach) else 8),
     "5 bis 6 bei 25 bis 30 Spielern oder schwacher Hardware, sonst 5 bis 8 (nicht unter 5)", "hoch", "mittel",
     "Entities, Redstone und Block-Ticks laufen nur in diesem Radius - der groesste Hebel neben der Mob-Cap. "
     "Farmen auf Vanilla-Basis (Distanz 10) werden kleiner.", None),
    ("server.properties", "view-distance", lambda v, c: _num(v) is not None and _num(v) > (8 if (c.ziel >= 25 or c.schwach) else 10),
     "8 bei 25 bis 30 Spielern oder schwacher Hardware, sonst 8 bis 10", "mittel", "gering",
     "Kostet vor allem RAM und Netzwerk; Chunks pro Spieler = ((VD+2)*2+1)^2.", None),
    ("server.properties", "entity-broadcast-range-percentage", _gt(100), "100 oder weniger", "niedrig", "gering",
     "Entities werden weiter gesendet = mehr Netzwerk- und Client-Last.", None),
    ("server.properties", "use-native-transport", _is(False), "true (Linux)", "mittel", "kein",
     "Nativer Transport (epoll) ist auf Linux schneller.", None),
    ("server.properties", "region-file-compression", _is("deflate"), "lz4 (optional)", "niedrig", "gering",
     "lz4 spart CPU beim Chunk-Speichern/Laden, Dateien werden etwas groesser und sind nicht Vanilla-kompatibel.", None),
    # --- bukkit.yml ---
    ("bukkit", "spawn-limits.monsters", lambda v, c: _num(v) is not None and _num(v) > (40 if (c.ziel >= 25 or c.schwach) else 45),
     "30 bis 40 bei 25 bis 30 Spielern oder schwacher Hardware (20 bei Skyblock, bis 45 bei Farm-Server)", "hoch", "gering",
     "Mob-Cap ist der staerkste Hebel gegen Mob-Last; eine Senkung um bis ~50 % faellt kaum auf. "
     "mob-spawn-range in spigot.yml mit anpassen (49 -> 6/7, 42 -> 6, 35 -> 5/6).", None),
    ("bukkit", "spawn-limits.animals", _gt(10), "5 bis 10", "mittel", "gering", "Weniger Tiere = weniger Pathfinding/Kollisionen.", None),
    ("bukkit", "spawn-limits.water-animals", _gt(5), "3 bis 5", "niedrig", "gering", "Wassertiere sind nur Deko.", None),
    ("bukkit", "spawn-limits.water-ambient", _gt(5), "2 bis 5", "niedrig", "kein", "Fische sind nur Deko.", None),
    ("bukkit", "spawn-limits.ambient", _gt(0), "0", "niedrig", "kein", "Fledermaeuse haben keine Spielfunktion - 0 ist gefahrlos.", None),
    ("bukkit", "ticks-per.monster-spawns", _lt(2), "2 (zweiter Hebel nach spawn-limits)", "niedrig", "mittel",
     "Weniger Spawn-Versuche pro Tick; senkt aber den Ertrag von Monsterfarmen.", None),
    # --- spigot.yml ---
    ("spigot", "nerf-spawner-mobs", _is(False), "true (nur wenn Spawner verschiebbar sind)", "niedrig", "mittel",
     "Mobs aus Spawnern ohne KI; dazu spawner-nerfed-mobs-should-jump=true in paper-world-defaults.yml.", None),

    # --- Hardware-abhaengig (Angaben aus den Einstellungen) ---
    ("paper-world-defaults", "chunks.max-auto-save-chunks-per-tick", lambda v, c: HW.get("speicher") == "hdd" and _num(v) is not None and _num(v) > 4, "4 (HDD)", "mittel", "kein",
     "Auf einer Festplatte (HDD) blockiert Chunk-Speichern den Server schnell - pro Tick weniger Chunks schreiben.", None),
    ("server.properties", "region-file-compression", lambda v, c: HW.get("speicher") == "hdd" and str(v).lower() == "deflate", "lz4", "mittel", "gering",
     "Weniger CPU- und Plattenzeit beim Speichern/Laden - hilft vor allem auf langsamen Datentraegern.", None),
    ("paper-global", "chunk-system.worker-threads", lambda v, c: bool(HW.get("kerne")) and HW["kerne"] <= 4 and _num(v) is not None and _num(v) > 2,
     "-1 (auto) bzw. hoechstens 2 bei 4 Kernen", "mittel", "kein", "Bei wenigen Kernen nehmen zu viele Chunk-Worker dem Hauptthread die Rechenzeit.", None),
    # --- Kapazitaet fuer 25 bis 30 Spieler (Paper-Performance-Leitfaeden) ---
    ("spigot", "entity-tracking-range.animals", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 48, "48", "mittel", "gering",
     "Tiere werden nur noch bis 48 Bloecke an Clients gesendet - spart bei vielen Spielern Netzwerk und Server-Zeit (Netty/Tracker).", None),
    ("spigot", "entity-tracking-range.monsters", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 48, "48", "mittel", "gering",
     "Monster werden nur bis 48 Bloecke gesendet - der Entity-Tracker ist bei 25+ Spielern einer der groessten Posten.", None),
    ("spigot", "entity-tracking-range.misc", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 32, "32", "mittel", "gering",
     "Items, Loren, Rahmen: kurze Sichtweite reicht, spart Pakete pro Spieler.", None),
    ("spigot", "entity-tracking-range.players", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 64, "64", "niedrig", "gering",
     "Andere Spieler muessen nicht ueber 64 Bloecke einzeln getrackt werden (Sicht bleibt durch view-distance begrenzt).", None),
    ("paper-world-defaults", "collisions.max-entity-collisions", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 2, "2", "mittel", "gering",
     "Begrenzt Kollisions-Berechnungen pro Entity - Mob-Haufen kosten sonst quadratisch viel Zeit. Entity-Cramming wirkt dann etwas anders.", None),
    ("paper-world-defaults", "chunks.max-auto-save-chunks-per-tick", lambda v, c: c.ziel >= 20 and _num(v) is not None and _num(v) > 8, "8", "mittel", "kein",
     "Speichert pro Tick weniger Chunks - verteilt die Auto-Save-Last gleichmaessiger (keine Lag-Spitzen alle paar Minuten).", None),
    ("paper-world-defaults", "entities.spawning.non-player-arrow-despawn-rate", lambda v, c: c.ziel >= 20 and str(v).lower() == "default", "20", "niedrig", "kein",
     "Pfeile von Skeletten verschwinden nach 20 Ticks nach dem Aufprall statt nach 1 Minute.", None),
    ("paper-world-defaults", "entities.spawning.creative-arrow-despawn-rate", lambda v, c: c.ziel >= 20 and str(v).lower() == "default", "20", "niedrig", "kein",
     "Creative-Pfeile verschwinden schneller - weniger Entities.", None),
    ("paper-world-defaults", "entities.spawning.alt-item-despawn-rate.enabled", lambda v, c: c.ziel >= 20 and v is False, "true (Muell-Items schneller entfernen)", "niedrig", "gering",
     "Cobblestone, Dirt, Netherrack u. a. verschwinden nach ca. 5 s statt 5 min (Liste in der Config pruefen).", None),
    # --- weitere Empfehlungen aus dem Paper-Optimierungsleitfaden ---
    ("server.properties", "network-compression-threshold", lambda v, c: c.proxy and _num(v) not in (None, -1.0), "-1 (hinter Proxy auf demselben Rechner)", "niedrig", "kein",
     "Der Proxy komprimiert bereits; doppelte Kompression kostet nur CPU.", None),
    ("server.properties", "sync-chunk-writes", _is(True), "false (nur mit Paper-Chunk-Speicher)", "mittel", "gering",
     "Asynchrones Chunk-Schreiben statt synchronem Flush; kleines Risiko bei Stromausfall/Absturz.", None),
    ("bukkit", "chunk-gc.period-in-ticks", _gt(400), "400", "niedrig", "kein",
     "Von Plugins geladene Chunks werden eher entladen (weniger RAM).", None),
    ("spigot", "entity-activation-range.animals", _gt(16), "16", "mittel", "gering", "Tiere weiter entfernt ticken seltener.", None),
    ("spigot", "entity-activation-range.monsters", _gt(24), "24", "mittel", "gering", "Monster ausserhalb ticken seltener.", None),
    ("spigot", "entity-activation-range.raiders", _gt(48), "48", "niedrig", "gering", "Plünderer-Reichweite.", None),
    ("spigot", "entity-activation-range.misc", _gt(8), "8", "mittel", "gering", "Items/Loren/Pfeile ticken ausserhalb seltener.", None),
    ("spigot", "entity-activation-range.water", _gt(8), "8", "niedrig", "gering", "Wassermobs sind selten wichtig.", None),
    ("spigot", "entity-activation-range.villagers", _gt(16), "16", "mittel", "mittel",
     "Dorfbewohner ausserhalb ticken seltener - Handelshallen koennen traege wirken.", None),
    ("spigot", "entity-activation-range.flying-monsters", _gt(32), "32", "niedrig", "gering", "Phantome/Ghasts.", None),
    ("spigot", "entity-activation-range.tick-inactive-villagers", _is(True), "false", "mittel", "mittel",
     "Inaktive Dorfbewohner ticken nicht - spart viel, kann Farmen mit Villagern verlangsamen.", None),
    ("spigot", "merge-radius.item", lambda v, c: _num(v) is not None and _num(v) < 3.5, "3.5", "mittel", "gering", "Mehr Items werden zu Stapeln verschmolzen.", None),
    ("spigot", "merge-radius.exp", lambda v, c: _num(v) is not None and _num(v) < 4.0, "4.0", "niedrig", "gering", "XP-Kugeln verschmelzen frueher.", None),
    ("spigot", "item-despawn-rate", _gt(3000), "3000 (2,5 min statt 5 min)", "mittel", "gering", "Weniger liegengebliebene Items.", None),
    ("spigot", "ticks-per.hopper-check", _lt(8), "8 (optional)", "mittel", "mittel", "Trichter pruefen seltener auf Items; Item-Sortierer werden langsamer.", None),
    ("spigot", "settings.save-user-cache-on-stop-only", _is(False), "true", "niedrig", "kein", "Weniger Plattenzugriffe.", None),
    ("paper-world-defaults", "entities.armor-stands.do-collision-entity-lookups", _is(True), "false", "mittel", "gering",
     "Ruestungsstaender suchen nicht mehr nach kollidierenden Entities.", None),
    ("paper-world-defaults", "entities.behavior.disable-creeper-lingering-effect", _is(False), "true", "niedrig", "kein",
     "Keine Effektwolken-Entities nach Creeper-Explosionen.", None),
    ("paper-world-defaults", "tick-rates.container-update", _gt(1), "1 (Standard lassen)", "niedrig", "mittel",
     "Hoehere Werte erzeugen Item-Desync/Geisterbilder - zurueck auf 1.", None),
    ("paper-world-defaults", "tick-rates.sensor.villager.secondarypoisensor", lambda v, c: _num(v) is not None and _num(v) < 40, "40 bis 80", "mittel", "gering",
     "Dorfbewohner suchen seltener nach Berufsbloecken; spart bei vielen Villagern.", None),
    ("paper-world-defaults", "anticheat.obfuscation.items.enable-item-obfuscation", _is(True), "false (wenn nicht benoetigt)", "mittel", "mittel",
     "Item-Verschleierung kostet CPU pro Inventar-Paket; nur sinnvoll gegen Cheat-Clients.", None),
    ("paper-world-defaults", "chunks.auto-save-interval", lambda v, c: _num(v) is not None and 0 < _num(v) < 6000, "6000 oder default", "mittel", "gering",
     "Haeufigeres Speichern = mehr Last. Lieber max-auto-save-chunks-per-tick klein halten.", None),
    ("paper-world-defaults", "environment.disable-thunder", _is(False), "true (optional)", "niedrig", "kein", "Keine Gewitter - spart Blitz/Feuer-Berechnung.", None),
    ("paper-world-defaults", "misc.disable-end-credits", _is(False), "true (optional)", "niedrig", "kein", "Kein Abspann beim Verlassen des Ends.", None),
    ("paper-global", "timings.enabled", _is(True), "false (spark nutzen)", "mittel", "kein",
     "Timings sind veraltet und kosten Leistung; spark ist praeziser.", None),
    ("paper-global", "collisions.enable-player-collisions", _is(True), "false (optional)", "niedrig", "gering",
     "Spieler-Kollisionen kosten Packets/Rechenzeit; Vanilla-Verhalten aendert sich.", None),
    ("paper-global", "misc.region-file-cache-size", _gt(256), "256", "niedrig", "kein", "Gross = mehr RAM.", None),
    ("paper-global", "chunk-system.io-threads", lambda v, c: _num(v) is not None and _num(v) > 4, "-1 (auto) oder 2 bis 4", "niedrig", "kein",
     "Mehr IO-Threads bringen meist nichts.", None),
    ("paper-global", "chunk-system.worker-threads", lambda v, c: _num(v) is not None and c.cpu_threads and _num(v) > c.cpu_threads // 2, "-1 (auto)", "mittel", "kein",
     "Zu viele Worker-Threads konkurrieren mit dem Hauptthread.", None),
    # --- paper-world-defaults.yml ---
    ("paper-world-defaults", "entities.spawning.per-player-mob-spawns", _is(False), "true", "mittel", "gering",
     "Verteilt die Mob-Cap gleichmaessig auf Spieler und skaliert sie mit der Spielerzahl.", None),
    ("paper-world-defaults", "chunks.prevent-moving-into-unloaded-chunks", _is(False), "true", "mittel", "gering",
     "Verhindert synchrones Chunk-Laden, wenn Spieler in ungeladene Chunks laufen.", None),
    ("paper-world-defaults", "hopper.disable-move-event", _is(False), "true", "hoch", "mittel",
     "Schaltet das InventoryMoveItemEvent fuer Hopper ab - verbessert Hopper-Leistung drastisch, bricht aber Plugins, "
     "die dieses Event brauchen (Shop-/Schutz-Plugins).",
     r"quickshop|chestshop|shopchest|bossshop|lwc|blocklocker|lockette|chestprotect|griefprevention|residence|towny|"
     r"protectionstones|claim"),
    ("paper-world-defaults", "hopper.cooldown-when-full", _is(False), "true", "mittel", "gering",
     "Volle Hopper ziehen nicht mehr jeden Tick neue Items.", None),
    ("paper-world-defaults", "hopper.ignore-occluding-blocks", _is(False), "true (optional)", "niedrig", "gering",
     "Hopper ignorieren Container in blockierenden Bloecken - schnellere Ziel-Suche.", None),
    ("paper-world-defaults", "environment.optimize-explosions", _is(False), "true", "mittel", "gering",
     "Cacht Entity-Abfragen bei Explosionen - beschleunigt grosse Sprengungen deutlich.", None),
    ("paper-world-defaults", "environment.treasure-maps.find-already-discovered.villager-trade", _is(False), "true", "niedrig", "gering",
     "Schatzkarten aus Haendler-Handel suchen nicht mehr ewig nach unentdeckten Schaetzen (Radius ~1100 Bloecke).", None),
    ("paper-world-defaults", "misc.redstone-implementation", _is("VANILLA"), "ALTERNATE_CURRENT (testen!)", "mittel", "mittel",
     "Alternate Current reduziert Redstone-Lag stark, veraendert aber das Verhalten von Redstone-Staub leicht.", None),
    ("paper-world-defaults", "misc.update-pathfinding-on-block-update", _is(True), "false", "mittel", "gering",
     "Spart Pfad-Neuberechnungen bei Block-Updates, vor allem bei vielen Mobs und Farmen/Redstone-Clocks.", None),
    ("paper-world-defaults", "tick-rates.mob-spawner", _is(1), "2", "niedrig", "gering", "Spawner ticken seltener.", None),
    ("paper-world-defaults", "tick-rates.grass-spread", _is(1), "4", "niedrig", "gering", "Gras breitet sich etwas langsamer aus.", None),
    ("paper-world-defaults", "tick-rates.dry-farmland", _is(1), "2 (optional)", "niedrig", "gering",
     "Farmland-Austrocknung wird seltener geprueft.", None),
    ("paper-world-defaults", "entities.spawning.alt-item-despawn-rate.enabled", _is(False), "true", "mittel", "gering",
     "Schneller Despawn fuer Muell-Items (Cobblestone, Faulfleisch, Kaktus ...) reduziert Item-Entities.", None),
    ("paper-world-defaults", "collisions.max-entity-collisions", _gt(8), "8 oder weniger (nicht unter 3)", "niedrig", "gering",
     "Weniger Kollisions-Abfragen, wenn viele Mobs auf engem Raum stehen.", None),
    ("paper-world-defaults", "entities.behavior.disable-chest-cat-detection", _is(False), "true", "niedrig", "kein",
     "Katzen blockieren Truhen nicht mehr - spart Abfragen beim Oeffnen.", None),
]
# Items begrenzen, die bei grossen Entity-Fluten Probleme machen (Leitfaden)
SAVE_LIMITS = {"arrow": 20, "snowball": 20, "ender_pearl": 20, "experience_orb": 50, "fireball": 10, "small_fireball": 10}

# Empfehlungen, die von den Profildaten abhaengen
def data_advice(cfg, ctx):
    out = []
    n = ctx.entity_counts
    stands = n.get("armor_stand") or n.get("minecraft:armor_stand") or 0
    if stands > 300 and cfg.get("paper-world-defaults", "entities.armor-stands.tick") is True:
        out.append(("paper-world-defaults", "entities.armor-stands.tick", True, "false (nur bei Armorstand-Lag)", "mittel", "mittel",
                    f"{stands} Armorstaender geladen. Nicht tickende Armorstaender brechen aber Plugins (Hologramme/Deko mit Animation) und manche Farmen.", None))
    vill = n.get("villager") or n.get("minecraft:villager") or 0
    if vill > 150:
        out.append(("paper-world-defaults", "tick-rates.sensor.villager.secondarypoisensor", cfg.get("paper-world-defaults", "tick-rates.sensor.villager.secondarypoisensor", "?"),
                    "VillagerLobotomizer o. ae. + seltener pruefen", "hoch", "mittel",
                    f"{vill} Villager geladen - sie sind die teuersten Entities. Besser Anzahl begrenzen oder KI von Handelshallen-Villagern entfernen (Plugin).", None))
    if ctx.players == 0 and False:
        pass
    return out


def _projektion(window_stats, ziel, players_now):
    """Schaetzt den MSPT-Median bei 'ziel' Spielern. Gibt (mspt, Basis-Text) oder (None, Grund) zurueck."""
    rows = [(s.get("players", 0), s.get("mspt_median", 0.0)) for s in (window_stats or {}).values() if s.get("mspt_median")]
    if not rows:
        return None, "Im Profil sind keine Zeitfenster-Messwerte enthalten."
    maxp = max(p for p, _ in rows)
    if maxp < 1:
        return None, "Waehrend des Profils war kein Spieler online - es zeigt nur den Leerlauf. Profil bei Betrieb mit Spielern aufnehmen."
    xs, ys = [p for p, _ in rows], [m for _, m in rows]
    if len(rows) >= 4 and max(xs) - min(xs) >= 3:
        n = len(rows)
        mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        b = max(0.0, sum((x - mx) * (y - my) for x, y in rows) / sxx) if sxx else 0.0
        a = max(0.0, my - b * mx)
        return a + b * ziel, f"aus dem Verlauf: ca. {a:.1f} ms Grundlast + {b:.2f} ms je Spieler (Spieler {min(xs)} bis {max(xs)} im Profil)"
    srt = sorted(ys)
    med = srt[len(srt) // 2]
    p = max(1, round(sum(xs) / len(xs)))
    if p >= ziel:
        return med, f"gemessen bei {p} Spielern - das entspricht schon dem Ziel"
    return med * (0.25 + 0.75 * ziel / p), (f"Hochrechnung von {p} Spielern (Annahme: 25 % der Tick-Zeit sind spielerunabhaengig) - ungenau, "
                                             "besser ein Profil bei mehr Spielern aufnehmen")


def kapazitaet(cfg, ctx, window_stats, md, rep, tips):
    """Bewertet, ob der Server fuer die Ziel-Spielerzahl (Richtwert 25 bis 30) ausgelegt ist."""
    z = ctx.ziel
    sec = rep.section(f"Eignung fuer {z} Spieler")
    sec.append(("TEXT", f"Ziel: {z} Spieler gleichzeitig (Einstellung 'Ziel-Spielerzahl'; Richtwert fuer einen Paper-Server: 25 bis 30)."))
    proj, basis = _projektion(window_stats, z, ctx.players) if window_stats is not None else (None, "Es liegt kein Profil vor - die Empfehlungen beruhen nur auf den Einstellungen. Fuer eine Leistungs-Hochrechnung ein Profil aufnehmen")
    if proj is None:
        sec.append(("TEXT", f"MSPT-Hochrechnung nicht moeglich: {basis}"))
    else:
        txt = f"Erwarteter MSPT-Median bei {z} Spielern: ca. {proj:.0f} ms (Grenze 50 ms) - {basis}."
        if proj > 50:
            sec.append(("KRITISCH", txt + f" Der Server haelt {z} Spieler so NICHT bei 20 TPS."))
            tips.append(f"Fuer {z} Spieler reicht die Leistung voraussichtlich nicht (erwartet ca. {proj:.0f} ms pro Tick) - Mob-Cap, Distanzen und Plugins optimieren.")
        elif proj > 35:
            sec.append(("WARNUNG", txt + " Wenig Reserve fuer Spitzen (Farmen, Chunk-Generierung, Backups)."))
            tips.append(f"Fuer {z} Spieler wird es eng (erwartet ca. {proj:.0f} ms pro Tick) - Empfehlungen unter 'Optimierungspotenzial' umsetzen.")
        else:
            sec.append(("OK", txt + " Genug Reserve."))
    sd, vd = ctx.sim, ctx.view
    per_view = ((vd + 2) * 2 + 1) ** 2
    per_sim = (2 * sd + 1) ** 2
    sec.append(("TEXT", f"Chunk-Budget bei {z} Spielern (obere Grenze, Ueberlappung senkt es): bis {z * per_view} geladene Chunks "
                        f"(view-distance {vd}), bis {z * per_sim} tickende Chunks (simulation-distance {sd})."
                        + (f" Aktuell im Profil: {ctx.chunks} Chunks." if ctx.chunks else "")))
    if z >= 25 and sd > 6:
        sec.append(("WARNUNG", f"simulation-distance {sd} bei {z} Spielern = bis zu {z * per_sim} tickende Chunks. Empfohlen: 5 bis 6 "
                               f"({z * (2 * 6 + 1) ** 2} Chunks) - der groesste Hebel fuer viele Spieler."))
    if z >= 25 and vd > 8:
        sec.append(("TEXT", f"view-distance {vd}: 8 reicht fuer {z} Spieler meist aus und spart RAM und Netzwerk."))
    vm = ((md.get("system_statistics") or {}).get("java") or {}).get("vm_args", "") or ""
    xmx = _heap_gb(vm, "Xmx")
    if xmx is not None:
        if xmx < 6 and z >= 20:
            sec.append(("WARNUNG", f"Java-Heap nur {xmx:.1f} GB - fuer {z} Spieler (Paper, G1) sind 8 bis 10 GB ein guter Richtwert."))
            tips.append(f"Heap fuer {z} Spieler auf 8 bis 10 GB erhoehen (aktuell {xmx:.1f} GB).")
        elif xmx > 16:
            sec.append(("TEXT", f"Java-Heap {xmx:.1f} GB ist fuer {z} Spieler mehr als noetig - 8 bis 10 GB reichen und halten GC-Pausen kurz."))
        else:
            sec.append(("OK", f"Java-Heap {xmx:.1f} GB passt fuer {z} Spieler."))
    mcap = _num(cfg.get("bukkit", "spawn-limits.monsters"))
    if mcap is not None and cfg.get("paper-world-defaults", "entities.spawning.per-player-mob-spawns") is False and z >= 20:
        sec.append(("WARNUNG", "per-player-mob-spawns ist aus: Bei vielen Spielern verteilt sich die Mob-Cap ungleich (einzelne Spieler 'verbrauchen' sie). Auf true stellen."))
    sec.append(("TEXT", "Komplettes Rezept fuer 25 bis 30 Spieler: 'Leitfaden' (Abschnitt 11) bzw. Befehl --leitfaden."))


def check_advice(cfg, ctx):
    items = []
    entries, seen = [], set()
    for e in list(ADVICE) + data_advice(cfg, ctx):
        if (e[0], e[1]) in seen:
            continue
        seen.add((e[0], e[1]))
        entries.append(e)
    for fid, path, test, nach, wirk, risk, warum, prx in entries:
        v = cfg.get(fid, path)
        if v is None:
            continue
        try:
            hit = test(v, ctx)
        except Exception:
            hit = False
        if not hit:
            continue
        if path == "spawn-limits.monsters":  # Paper-Weltconfig hat Vorrang vor bukkit.yml
            pw = cfg.get("paper-world-defaults", "entities.spawning.spawn-limits.monster")
            if pw is not None and _num(pw) is not None and _num(pw) >= 0:
                continue
        note = ""
        if prx:
            hits = ctx.plugin_match(prx)
            if hits:
                note = f" Achtung: erkannte Plugins ({', '.join(hits[:4])}) nutzen das evtl. - vorher testen."
                if risk in ("kein", "gering"):
                    risk = "mittel"
        if path == "view-distance" and isinstance(v, (int, float, str)) and _num(v):
            warum += f" Aktuell {int(((_num(v) + 2) * 2 + 1) ** 2)} Chunks pro Spieler."
        items.append({"fid": fid, "pfad": path, "jetzt": v, "ziel": nach, "wirkung": wirk, "risiko": risk, "warum": warum + note})
    # Entity-Speichergrenzen
    unl = [k for k in SAVE_LIMITS if (lambda x: x is not None and _unl(x, ctx))(cfg.get("paper-world-defaults", f"chunks.entity-per-chunk-save-limit.{k}"))]
    if unl:
        items.append({"fid": "paper-world-defaults", "pfad": "chunks.entity-per-chunk-save-limit.*",
                      "jetzt": "unbegrenzt: " + ", ".join(unl),
                      "ziel": ", ".join(f"{k}: {SAVE_LIMITS[k]}" for k in unl), "wirkung": "niedrig", "risiko": "kein",
                      "warum": "Begrenzt gespeicherte Projektile/XP-Orbs pro Chunk und schuetzt vor Entity-Fluten (Lag-Maschinen)."})
    anti = cfg.get("paper-world-defaults", "anticheat.anti-xray.enabled")
    if anti is True and _num(cfg.get("paper-world-defaults", "anticheat.anti-xray.engine-mode")) in (2.0, 3.0):
        items.append({"fid": "paper-world-defaults", "pfad": "anticheat.anti-xray.engine-mode",
                      "jetzt": cfg.get("paper-world-defaults", "anticheat.anti-xray.engine-mode"), "ziel": "1 (am guenstigsten)",
                      "wirkung": "mittel", "risiko": "mittel",
                      "warum": "Modus 2/3 erzeugt Fake-Erze pro Chunk-Paket und kostet CPU auf Netty-Threads; Modus 1 schuetzt weniger, ist aber billig."})
    items.sort(key=lambda i: WIRKUNG[i["wirkung"]])
    return items


# ---------------------------------------------------------------------------
# Konsistenz-Pruefungen (aus dem Leitfaden)
# ---------------------------------------------------------------------------
def check_consistency(cfg, ctx):
    out = []
    sim, view = ctx.sim, ctx.view
    if sim > view:
        out.append(("WARNUNG", f"simulation-distance ({sim}) ist groesser als view-distance ({view}) - wirksam ist nur bis view-distance. "
                               "simulation-distance sollte <= view-distance sein."))
    reach = (sim - 1) * 16
    msr = _num(cfg.get("spigot", "mob-spawn-range"))
    if msr is not None:
        lim = min(8, sim - 1)
        if msr > sim - 1:
            out.append(("WARNUNG", f"spigot.yml mob-spawn-range={int(msr)} ist groesser als simulation-distance-1 ({sim - 1}): "
                                   f"Mobs versuchen ausserhalb des tickenden Bereichs zu spawnen (weniger Mobs, verschwendete Versuche). "
                                   f"Empfohlen: {max(3, lim)}."))
        elif msr < 3:
            out.append(("WARNUNG", f"spigot.yml mob-spawn-range={int(msr)} ist unter 3 - innerhalb von 24 Bloecken spawnen keine Mobs, "
                                   "die Mob-Cap wird evtl. nie erreicht (Dauer-Spawnversuche). Empfohlen: mindestens 3."))
    for k in ("animals", "monsters", "raiders", "misc", "water", "villagers", "flying-monsters"):
        v = _num(cfg.get("spigot", f"entity-activation-range.{k}"))
        if v is not None and v > reach > 0:
            out.append(("WARNUNG", f"spigot.yml entity-activation-range.{k}={int(v)} liegt ueber (simulation-distance-1)*16 = {reach} - "
                                   "wirkungslos, Wert kann auf hoechstens diesen Wert gesenkt werden."))
    for k in ("players", "animals", "monsters", "misc", "display", "other"):
        v = _num(cfg.get("spigot", f"entity-tracking-range.{k}"))
        if v is not None and v > reach > 0:
            out.append(("WARNUNG", f"spigot.yml entity-tracking-range.{k}={int(v)} liegt ueber (simulation-distance-1)*16 = {reach} "
                                   "- mehr als dieser Wert wird nie gesendet."))
    if sim < 10:
        far = []
        for p, v in (cfg.files.get("paper-world-defaults") or {}).items():
            if p.startswith("entities.spawning.despawn-ranges.") and (p.endswith(".hard") or p.endswith(".hard.horizontal")):
                if _num(v) is not None and _num(v) > reach:
                    far.append(f"{p.split('.')[3]}={int(_num(v))}")
        if far:
            out.append(("WARNUNG", f"paper-world-defaults despawn-ranges (hard): {', '.join(far)} - bei simulation-distance {sim} sollte der harte "
                                   f"Despawn-Bereich {max(36, reach)} (=(sim-1)*16, nicht unter 36) sein, sonst bleiben Mobs ausserhalb des tickenden "
                                   "Bereichs bestehen."))
    # Autosave-Durchsatz
    mx = _num(cfg.get("paper-world-defaults", "chunks.max-auto-save-chunks-per-tick"))
    ai = cfg.get("paper-world-defaults", "chunks.auto-save-interval")
    interval = _num(ai) if _num(ai) and _num(ai) > 0 else _num(cfg.get("bukkit", "ticks-per.autosave"))
    if mx and interval and ctx.chunks and mx * interval < ctx.chunks:
        out.append(("WARNUNG", f"Auto-Save schafft {int(mx)} Chunks/Tick x {int(interval)} Ticks = {int(mx * interval)} Chunks pro Intervall, "
                               f"aber {ctx.chunks} Chunks sind geladen - zu wenig fuer vollstaendiges Speichern. "
                               "max-auto-save-chunks-per-tick erhoehen (Standard 24)."))
    # Proxy / Online-Modus
    onl = cfg.get("server.properties", "online-mode")
    vel = cfg.get("paper-global", "proxies.velocity.enabled") is True
    if onl is False and not vel and cfg.get("paper-global", "proxies.bungee-cord.online-mode") is not False:
        out.append(("WARNUNG", "online-mode=false ohne aktivierten Velocity-/BungeeCord-Proxy: Spieler koennen sich mit fremden Namen "
                               "anmelden (Konten-Spoofing). Nur hinter einem Proxy oder mit Auth-Plugin betreiben."))
    if vel and onl is True:
        out.append(("WARNUNG", "Velocity ist aktiviert, aber server.properties online-mode=true - hinter Velocity muss online-mode=false "
                               "sein (der Proxy authentifiziert)."))
    # Threads
    for p in ("chunk-system.worker-threads", "chunk-system.io-threads"):
        v = _num(cfg.get("paper-global", p))
        if v and ctx.cpu_threads and v > ctx.cpu_threads:
            out.append(("WARNUNG", f"paper-global {p}={int(v)} ist groesser als die CPU-Threads ({ctx.cpu_threads}) - -1 (automatisch) ist meist optimal."))
    # nicht unterstuetzte Einstellungen
    for fid in ("paper-global", "paper-world-defaults"):
        bad = [f"{p}={v}" for p, v in (cfg.files.get(fid) or {}).items()
               if p.startswith("unsupported-settings.") and same(v, (lookup(fid, p) or {}).get("default")) is False]
        if bad:
            out.append(("WARNUNG", f"{FILE_LABEL[fid]} aktiviert 'unsupported-settings': {', '.join(bad)} - nicht unterstuetzt, oeffnet "
                                   "Exploits/Duplizierung (nur bewusst nutzen)."))
    # Welt-spezifische Ueberschreibungen
    for (fid, world), flat in cfg.overrides.items():
        keys = [p for p in flat if not p.startswith(("view-distance", "simulation-distance"))]
        if keys or any(p.startswith(("view-distance", "simulation-distance")) for p in flat):
            out.append(("INFO", f"{FILE_LABEL.get(fid, fid)} ueberschreibt fuer Welt '{world}': " + ", ".join(
                f"{p}={flat[p]}" for p in list(flat)[:6]) + (" ..." if len(flat) > 6 else "")))
    return out


# ---------------------------------------------------------------------------
# Abweichungen vom Standard / vollstaendige Auflistung
# ---------------------------------------------------------------------------
def deviations(cfg):
    out = []
    for fid in ("paper-world-defaults", "paper-global", "spigot", "bukkit"):
        for p, v in sorted((cfg.files.get(fid) or {}).items()):
            e = lookup(fid, p)
            if not e or e.get("gruppe"):
                continue
            if same(v, e.get("default")) is False:
                out.append((fid, p, v, e))
    return out


def full_dump(cfg):
    lines = [f"Alle erkannten Konfigurationswerte (Doku-Stand {kb().get('_stand', '?')}); '*' = weicht vom Standard ab", ""]
    unknown = []
    for fid in ("server.properties", "bukkit", "spigot", "paper-global", "paper-world-defaults"):
        vals = cfg.files.get(fid)
        if not vals:
            continue
        lines.append(f"=== {FILE_LABEL[fid]} ({len(vals)} Werte) ===")
        for p, v in sorted(vals.items()):
            e = lookup(fid, p)
            if not e:
                unknown.append(f"{FILE_LABEL[fid]} {p}")
                continue
            d = same(v, e.get("default"))
            mark = "*" if d is False else " "
            lines.append(f"{mark} {p} = {v!r}   (Standard: {e.get('default') or '-'})")
            if e.get("desc"):
                lines.append(f"      {e['desc'][:600]}")
        lines.append("")
    if unknown:
        lines.append(f"=== {len(unknown)} Werte ohne Eintrag in der Doku (neu/entfernt/frei benennbar) ===")
        lines += ["  " + u for u in unknown[:80]]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Haupteinstieg
# ---------------------------------------------------------------------------
def analyse_config(md, rep, tips, healthy, window_stats=None, cfg=None):
    """Fuellt den Bericht; gibt (volltext, ctx) zurueck. cfg: bereits gelesene Konfiguration (sonst aus dem Profil)."""
    if cfg is None:
        cfg = Cfg(md.get("server_configurations"))
    if cfg.empty():
        return "", None
    ctx = Ctx(cfg, md, window_stats)
    items = check_advice(cfg, ctx)
    rep.config_items = items
    rep.config_flat = {k: dict(v) for k, v in cfg.files.items()}
    cons = check_consistency(cfg, ctx)
    devs = deviations(cfg)
    if ctx.ziel > 0:
        kapazitaet(cfg, ctx, window_stats, md, rep, tips)

    if cons:
        s = rep.section("Konfiguration: Konsistenz-Pruefung")
        for k, t in cons:
            s.append((k if k in ("WARNUNG", "KRITISCH") else "TEXT", t))
            if k == "WARNUNG":
                tips.append(t)
    else:
        rep.section("Konfiguration: Konsistenz-Pruefung").append(
            ("OK", "Keine Widersprueche zwischen simulation-distance, mob-spawn-range, Despawn-/Aktivierungsreichweiten und Auto-Save gefunden."))

    title = ("Konfiguration: Optimierungspotenzial (optional - der Server ist gesund)" if healthy
             else "Konfiguration: Optimierungspotenzial")
    s = rep.section(title)
    if items:
        s.append(("TEXT", f"{len(items)} Einstellungen koennten angepasst werden (Quellen: PaperMC-Doku, Paper-Optimierungsleitfaden; Richtwerte!)."))
        for it in items:
            s.append(("TIP", f"[Wirkung {it['wirkung']} | Risiko {it['risiko']}] {FILE_LABEL[it['fid']]} {it['pfad']}: "
                             f"jetzt {it['jetzt']!r} -> {it['ziel']}. {it['warum']}"))
            if not healthy and it["wirkung"] in ("hoch", "mittel"):
                tips.append(f"[Wirkung {it['wirkung']}] {FILE_LABEL[it['fid']]} {it['pfad']}: {it['jetzt']!r} -> {it['ziel']} ({it['warum'][:110]})")
    else:
        s.append(("OK", "Keine der geprueften Optimierungs-Einstellungen weicht von den Empfehlungen ab."))

    if devs:
        d = rep.section("Konfiguration: Abweichungen vom Paper-Standard")
        d.append(("TEXT", f"{len(devs)} Optionen weichen vom Standard ab (Beschreibung aus der Paper-Doku):"))
        for fid, p, v, e in devs[:45]:
            d.append(("TEXT", f"  {FILE_LABEL[fid]}  {p} = {v!r}  (Standard: {e.get('default')})"))
            if e.get("desc"):
                d.append(("TEXT", f"      {e['desc'][:260]}" + ("..." if len(e['desc']) > 260 else "")))
        if len(devs) > 45:
            d.append(("TEXT", f"  ... und {len(devs) - 45} weitere (Button/Option 'alle Konfig-Infos' zeigt alles)"))
    return full_dump(cfg), ctx


# ---------------------------------------------------------------------------
# Server-Setup: Java, Startparameter, Hardware, Fork, Plugins
# ---------------------------------------------------------------------------
def _mc_version(md):
    pm = md.get("platform_metadata") or {}
    m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", str(pm.get("minecraft_version") or ""))
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _min_java(mc):
    if not mc:
        return None
    if mc[0] >= 26:
        return 25
    if mc[:2] >= (1, 20) and (mc[:2] > (1, 20) or mc[2] >= 5):
        return 21
    if mc[:2] >= (1, 18):
        return 17
    return 8


def _heap_gb(vm, flag):
    m = re.search(rf"-{flag}(\d+)([kKmMgG])", vm or "")
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2).lower()
    return n / (1024 ** 2) if u == "k" else n / 1024 if u == "m" else float(n)


# Plugin-Muster: (Regex, Hinweis)
PLUGIN_HINTS = [
    (r"clearlag|lagg ?remover|entityclearer|mobclear", "Entity-Clear-Plugins loesen oft selbst Lag-Spitzen aus. Besser Ursachen beheben (Limits, Mob-Cap, Despawn-Ranges)."),
    (r"plugman|plugmanx|serverutils|reload", "Plugin-Reload zur Laufzeit (PlugMan/ServerUtils) ist instabil und verursacht Speicherlecks - nur zum Testen verwenden."),
    (r"orebfuscator|antixray|anti-xray", "Ein separates Anti-Xray-Plugin plus Paper-Anti-Xray doppelt die Arbeit - nur eins nutzen."),
    (r"^worldedit$", "Fuer grosse Bearbeitungen FastAsyncWorldEdit (FAWE) erwaegen - asynchron und schneller."),
    (r"^chunky$", "Chunky vorhanden: Welt vorab generieren (/chunky) und Weltgrenze setzen verhindert Chunk-Generierungs-Lag."),
    (r"lagfixer|lag ?fix", "Sogenannte Lag-Fixer-Plugins verbessern selten etwas; auf Paper-Config und Ursachenanalyse setzen."),
    (r"holographicdisplays|decentholograms|armorstand", "Viele Hologramme/Rüstungsständer erzeugen Entities - Packet-basierte Hologramme (z. B. DecentHolograms/FancyHolograms) bevorzugen."),
    (r"viaversion|viabackwards|viarewind|protocollib|packetevents", "Protokoll-Plugins (Via*/ProtocolLib/PacketEvents) kosten pro Paket CPU - nur installieren, was gebraucht wird; ViaVersion lieber am Proxy."),
    (r"worldborder", "Weltgrenze vorhanden - gut, begrenzt die Chunk-Generierung."),
]
FORKS = {
    "paper": "Paper - gute Basis fuer Optimierungen.",
    "purpur": "Purpur (Paper-Fork) - zusaetzliche Optionen, z. B. purpur.yml.",
    "pufferfish": "Pufferfish (Paper-Fork) - SIMD/DAB (Entity-Aktivierung nach Entfernung).",
    "leaf": "Leaf (Paper-Fork) - viele Zusatzoptimierungen.",
    "folia": "Folia - regionalisiertes Multithreading; viele Plugins sind nicht kompatibel.",
    "spigot": "Spigot - deutlich weniger Optimierungen als Paper. Wechsel auf Paper bringt meist sofort Leistung (gleiche Plugins, Konfig wird uebernommen).",
    "craftbukkit": "CraftBukkit - veraltet; auf Paper wechseln.",
}


def hardware_check(md, ss, java, xmx, ram_gb, heap, healthy):
    """Bewertet die in den Einstellungen angegebene Hardware (Takt, Kerne, RAM, Speicher, Betrieb) und gleicht sie mit dem Profil ab."""
    if not HW:
        return []
    out = []
    ziel = ZIEL
    beschr = ", ".join(x for x in (HW.get("cpu"), f"{HW['kerne']} Kerne/Threads" if HW.get("kerne") else "", f"{HW['takt']:g} GHz" if HW.get("takt") else "",
                                   f"{HW['ram_gb']:g} GB RAM" if HW.get("ram_gb") else "", {"nvme": "NVMe-SSD", "ssd": "SSD", "hdd": "HDD"}.get(HW.get("speicher"), ""),
                                   {"physisch": "eigener/physischer Server", "vm": "virtuelle Maschine", "shared": "geteilter Host"}.get(HW.get("betrieb"), "")) if x)
    out.append(("TEXT", f"Deine Hardware-Angaben: {beschr}.", False))
    t = HW.get("takt")
    if t:
        if t < 3.2:
            out.append(("WARNUNG", f"Einzelkern-Takt {t:g} GHz ist niedrig - der Minecraft-Hauptthread ist single-threaded und wird dadurch zum Engpass. "
                                   "Distanzen und Mob-Cap strenger setzen (siehe Optimierungspotenzial) oder auf eine CPU mit hoeherem Takt wechseln.", not healthy))
        elif t < 4.0:
            out.append(("TEXT", f"Einzelkern-Takt {t:g} GHz ist ausreichend, fuer grosse Spielerzahlen sind ab ca. 4 GHz (Boost) von Vorteil.", False))
        else:
            out.append(("OK", f"Einzelkern-Takt {t:g} GHz ist gut fuer den Hauptthread.", False))
    k = HW.get("kerne")
    pk = (ss.get("cpu") or {}).get("threads")
    if k:
        if k < 4:
            out.append(("WARNUNG", f"Nur {k} Kerne/Threads: GC, Chunk-IO, Netty und Hauptthread konkurrieren - mindestens 4 empfohlen. Chunk-Worker begrenzen.", not healthy))
        else:
            out.append(("OK", f"{k} Kerne/Threads reichen (der Hauptthread nutzt nur einen, der Rest bedient GC, Chunk-IO und Netzwerk).", False))
        if pk and pk != k and HW.get("betrieb") == "vm":
            out.append(("TEXT", f"Das Profil sieht in der VM {pk} Threads, du hast {k} angegeben - fuer die Bewertung zaehlen die Werte der VM.", False))
    sp = HW.get("speicher")
    if sp == "hdd":
        out.append(("WARNUNG", "Festplatte (HDD): Chunk-Laden/Speichern und Backups sind der groesste Lag-Treiber. SSD/NVMe verwenden; bis dahin Welt vorab generieren, "
                               "Auto-Save entlasten und view-distance klein halten.", True))
    elif sp == "ssd":
        out.append(("TEXT", "SSD: gut. NVMe bringt vor allem bei Chunk-Generierung und Backups noch etwas.", False))
    elif sp == "nvme":
        out.append(("OK", "NVMe-SSD: ideal fuer Chunk-Laden/Speichern.", False))
    bt = HW.get("betrieb")
    cpu_model = (ss.get("cpu") or {}).get("model_name") or ""
    if bt == "vm":
        if cpu_fest_emuliert(cpu_model):
            out.append(("TEXT", "Virtuelle Maschine mit emulierter CPU: Umstellung auf 'host' ist beim Hoster laut deiner Angabe nicht moeglich - die Auswertung gleicht das "
                                "mit strengeren Richtwerten aus.", False))
        elif re.search(EMULIERT_RX, cpu_model, re.I):
            out.append(("WARNUNG", "Virtuelle Maschine mit generischer Emulations-CPU: im Hypervisor den CPU-Typ auf 'host' (Host-Passthrough) stellen - bringt meist "
                                   "sofort spuerbar mehr Einzelkern-Leistung. Beim Hoster (z. B. Proxmox/KVM) erfragen, wenn du keinen Zugriff hast.", True))
        else:
            out.append(("TEXT", "Virtuelle Maschine: Auf dedizierte (nicht ueberbuchte) Kerne und CPU-Typ 'host' achten.", False))
    elif bt == "shared":
        out.append(("WARNUNG", "Geteilter Host: andere Kunden teilen sich die CPU - schwankende Tick-Zeiten sind dann kaum zu beheben; Messreihe (mehrere Profile) zeigt die Streuung.", False))
    ram = HW.get("ram_gb")
    if ram:
        heap_reco = max(2.0, min(ram - max(2.0, ram * 0.25), 12.0))
        txt = f"Bei {ram:g} GB RAM sind etwa {heap_reco:.0f} GB Java-Heap (-Xmx = -Xms) ein guter Wert; der Rest bleibt fuer System, Metaspace und Native-Speicher."
        if xmx and xmx > ram * 0.8:
            out.append(("WARNUNG", txt + f" Aktuell {xmx:.1f} GB - zu viel (Gefahr von Swap/OOM-Kill).", True))
        elif xmx and heap.get("used") and heap.get("max") and heap["used"] / heap["max"] > 0.85 and xmx < heap_reco - 1:
            out.append(("WARNUNG", txt + f" Aktuell {xmx:.1f} GB bei hoher Auslastung - Heap erhoehen.", True))
        elif xmx and xmx > heap_reco + 2:
            out.append(("TEXT", txt + f" Aktuell {xmx:.1f} GB - mehr bringt kaum etwas und verlaengert GC-Pausen.", False))
        else:
            out.append(("OK" if xmx else "TEXT", txt, False))
        if ZIEL >= 25 and ram < 12:
            out.append(("WARNUNG", f"Fuer {ziel} Spieler sind {ram:g} GB RAM knapp (Heap 8 bis 10 GB + System) - mindestens 12 GB einplanen.", True))
    return out


def analyse_setup(md, rep, tips, healthy):
    einstellungen_laden()
    ss = md.get("system_statistics") or {}
    ps = md.get("platform_statistics") or {}
    pm = md.get("platform_metadata") or {}
    java = ss.get("java") or {}
    vm = java.get("vm_args", "") or ""
    items = []  # (Stufe, Text, in_tips)

    # Fork
    name = (pm.get("name") or "").lower()
    for k, t in FORKS.items():
        if k in name:
            items.append(("WARNUNG" if k in ("spigot", "craftbukkit") else "OK", f"Server-Software: {pm.get('name')} {pm.get('version', '')}. {t}".replace("  ", " "), k in ("spigot", "craftbukkit")))
            break

    # Java
    mc = _mc_version(md)
    jv = java.get("version", "")
    jm = re.match(r"(\d+)", jv[2:] if jv.startswith("1.") else jv)
    need = _min_java(mc)
    if jm and need:
        j = int(jm.group(1))
        if j < need:
            items.append(("WARNUNG", f"Java {jv} ist zu alt fuer Minecraft {'.'.join(map(str, mc[:3]))} (mindestens Java {need}).", True))
        elif j >= need:
            items.append(("OK", f"Java {jv} ({java.get('vendor', '?')}) passt zu Minecraft {'.'.join(map(str, mc[:3]))} (mindestens Java {need}).", False))
    # Speicher
    xmx, xms = _heap_gb(vm, "Xmx"), _heap_gb(vm, "Xms")
    ram = ((ss.get("memory") or {}).get("physical") or {}).get("total")
    ram_gb = ram / 1024 ** 3 if ram else None
    heap = (ps.get("memory") or {}).get("heap") or {}
    if xmx:
        txt = f"Java-Heap max. {xmx:.1f} GB" + (f" von {ram_gb:.1f} GB System-RAM" if ram_gb else "") + "."
        if ram_gb and xmx > ram_gb * 0.8:
            items.append(("WARNUNG", txt + " Mehr als 80 % des RAMs - fuer Betriebssystem, Metaspace und Native-Speicher bleibt zu wenig (Swapping/OOM-Kill).", True))
        elif xmx > 32:
            items.append(("WARNUNG", txt + " Ueber ~32 GB verliert die JVM 'Compressed Oops' (mehr Speicherverbrauch) - bei G1 selten sinnvoll; ZGC erwaegen.", True))
        elif heap.get("used") and heap.get("max") and heap["used"] < 0.3 * heap["max"] and xmx >= 8:
            items.append(("TEXT", txt + f" Nur {100 * heap['used'] / heap['max']:.0f} % belegt - ein kleinerer Heap (mit passenden GC-Flags) verkuerzt GC-Pausen; nicht zu knapp kuerzen.", False))
        else:
            items.append(("OK", txt, False))
    # Flags
    if vm:
        flags = []
        if xms and xmx and abs(xms - xmx) > 0.01:
            flags.append("-Xms und -Xmx auf denselben Wert (kein Heap-Resize)")
        if "UseG1GC" in vm or not re.search(r"Use(Z|Shenandoah|Parallel|Serial)GC", vm):
            for f, why in (("AlwaysPreTouch", "Heap beim Start reservieren (stabilere Tick-Zeiten)"), ("DisableExplicitGC", "System.gc()-Aufrufe von Plugins ignorieren"),
                           ("ParallelRefProcEnabled", "schnellere Referenz-Verarbeitung")):
                if f not in vm:
                    flags.append(f"-XX:+{f} ({why})")
            if "MaxGCPauseMillis" not in vm and "G1NewSizePercent" not in vm:
                flags.append("Aikar's-Flags (G1-Feintuning) - siehe mcflags.emc.gs")
            elif xmx and xmx > 12 and re.search(r"G1NewSizePercent=30", vm):
                flags.append("bei Heap > 12 GB G1NewSizePercent=40, G1MaxNewSizePercent=50, G1HeapRegionSize=16M, G1ReservePercent=15, InitiatingHeapOccupancyPercent=20 (Aikar)")
        if re.search(r"UseZGC", vm) and not re.search(r"ZGenerational", vm) and need and need < 25:
            flags.append("-XX:+ZGenerational (ab Java 21 bis 23; ab Java 24 Standard)")
        if re.search(r"-XX:\+UseConcMarkSweepGC|-XX:\+UseParNewGC|PermSize", vm):
            flags.append("veraltete JVM-Flags (CMS/PermSize) entfernen - werden von neuen Java-Versionen abgelehnt/ignoriert")
        if flags:
            items.append(("WARNUNG", "Startparameter verbessern: " + "; ".join(flags) + ".", True))
        elif "aikars.flags" in vm or "MaxGCPauseMillis" in vm:
            items.append(("OK", "Startparameter entsprechen den bewaehrten Aikar's Flags (G1).", False))
    # CPU / VM
    cpu = ss.get("cpu") or {}
    model = cpu.get("model_name") or ""
    if cpu_fest_emuliert(model):
        items.append(("TEXT", f"CPU-Modell '{model}' ist emuliert; laut deiner Angabe laesst sich der CPU-Typ nicht auf 'host' umstellen - das wird nicht mehr als Problem gemeldet. "
                              "Ausgleich: Der Hauptthread ist dadurch langsamer, deshalb gelten strengere Richtwerte (view-/simulation-distance, Mob-Cap, Aktivierungsreichweiten), "
                              "Plugins mit hohem Anteil zuerst pruefen und Redstone/Hopper/Entities begrenzen. Einen Vergleich der Tick-Zeiten ueber die Messreihe nutzen.", False))
    elif re.search(EMULIERT_RX, model, re.I):
        items.append(("WARNUNG", f"CPU-Modell '{model}' ist eine generisch emulierte CPU (VM ohne Host-Passthrough): Java verliert dadurch Erweiterungen (AVX2/AES/SHA) "
                                 "und der Hauptthread laeuft spuerbar langsamer. Im Hypervisor (Proxmox: CPU-Typ 'host') umstellen.", True))
    if cpu.get("threads") and cpu["threads"] < 4:
        items.append(("WARNUNG", f"Nur {cpu['threads']} CPU-Threads: JVM-GC, Chunk-IO und Netty teilen sich den Rechner mit dem Hauptthread - mindestens 4 Threads empfohlen.", not healthy))
    items.append(("TEXT", "Hinweis: Der Minecraft-Hauptthread ist single-threaded - die Leistung eines einzelnen Kerns (hoher Takt, moderne Architektur) zaehlt mehr als die Kernzahl.", False))
    # Swap / Platte
    sw = (ss.get("memory") or {}).get("swap") or {}
    if sw.get("total") and sw.get("used", 0) > 0.1 * sw["total"]:
        items.append(("WARNUNG", f"Swap wird genutzt ({sw['used'] / 1024 ** 3:.1f} GB) - Auslagerung des Java-Heaps verursacht massive Lags. Heap verkleinern oder RAM erhoehen.", True))
    dk = ss.get("disk") or {}
    if dk.get("total") and dk.get("used", 0) / dk["total"] > 0.9:
        items.append(("WARNUNG", f"Datentraeger zu {100 * dk['used'] / dk['total']:.0f} % voll - freien Platz schaffen (Chunk-Speichern/Backups).", True))
    items += hardware_check(md, ss, java, xmx, ram_gb, heap, healthy)
    # Plugin-Hinweise
    names = " | ".join((v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin"))
    for rx, t in PLUGIN_HINTS:
        hit = [p for p in names.split(" | ") if re.search(rx, p, re.I)]
        if hit:
            items.append(("TEXT", f"Plugin {', '.join(hit[:3])}: {t}", False))
    n_plug = len([1 for v in (md.get("sources") or {}).values() if not v.get("builtin")])
    if n_plug > 80:
        items.append(("TEXT", f"{n_plug} Plugins/Mods - jedes Plugin kostet Start- und Tick-Zeit; ungenutzte entfernen.", False))
    sec = rep.section("Server-Setup (Java, Startparameter, Hardware, Plugins)")
    for lvl, t, tip in items:
        sec.append((lvl if lvl in LEVELS_CFG else "TEXT", t))
        if tip:
            tips.append(t)
    return items


LEVELS_CFG = ("KRITISCH", "WARNUNG", "OK", "TIP", "TEXT", "INFO")


LEITFADEN = """=== LEITFADEN: PAPER-SERVER OPTIMIEREN (Stand Paper 26.x / MC 1.21.x) ===

1. Messen statt raten
   - Mit spark profilen: /spark profiler start (ca. 5 bis 10 Minuten bei Last), dann /spark profiler stop.
   - Auf Tick-Auslastung, MSPT (nicht nur TPS) und Spitzen achten. TPS 20 heisst nicht, dass Luft nach oben ist.
   - Immer nur EINE Aenderung auf einmal, danach erneut profilen und mit diesem Programm vergleichen (Vergleich vorher/nachher).

2. Server-Software
   - Paper (oder ein Paper-Fork wie Purpur/Pufferfish/Leaf) statt Spigot/CraftBukkit.
   - Immer die neueste Paper-Version fuer die eigene Minecraft-Version; Performance-Fixes kommen laufend.
   - Folia nur, wenn alle Plugins kompatibel sind (regionalisiertes Multithreading, grosse Server).

3. Hardware / Hosting
   - Hauptthread ist single-threaded: Hoher Einzelkern-Takt schlaegt viele Kerne. Moderne CPU, NVMe-SSD.
   - Genug RAM: Heap + ca. 1 bis 2 GB fuer System. In VMs CPU-Typ 'host' statt generischem QEMU/KVM64.
   - Kein Swap fuer den Server-Prozess; keine Ueberbuchung der CPU durch andere Dienste.

4. Java
   - Aktuelle LTS-Version (fuer MC 26.x: Java 25, fuer 1.21: Java 21), z. B. Temurin/GraalVM.
   - Xms = Xmx. Heap nicht zu gross: eher 6 bis 12 GB (G1) fuer typische Server; mehr RAM macht GC-Pausen laenger.
   - Aikar's Flags fuer G1: -XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions
     -XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 -XX:G1MixedGCLiveThresholdPercent=90
     -XX:G1RSetUpdatingPauseTimePercent=5 -XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem -XX:MaxTenuringThreshold=1
     und bei < 12 GB Heap: G1NewSizePercent=30, G1MaxNewSizePercent=40, G1HeapRegionSize=8M, G1ReservePercent=20, InitiatingHeapOccupancyPercent=15;
     bei >= 12 GB: G1NewSizePercent=40, G1MaxNewSizePercent=50, G1HeapRegionSize=16M, G1ReservePercent=15, InitiatingHeapOccupancyPercent=20.
   - Alternative bei sehr grossen Heaps: ZGC (generational).

5. Welt
   - Welt vorab generieren (Chunky) und Weltgrenze setzen - Chunk-Generierung ist der groesste Einzel-Lagverursacher.
   - view-distance 8 bis 10, simulation-distance 5 bis 8 (nicht unter 5); no-tick-view-distance steuert die reine Sichtweite.
   - mob-spawn-range <= simulation-distance - 1; despawn-ranges (hard) an (simulation-distance - 1) * 16 anpassen.

6. Mobs und Entities
   - Mob-Cap senken (bukkit.yml spawn-limits), per-player-mob-spawns aktivieren.
   - entity-activation-range (spigot.yml): Tiere 16, Monster 24, Raider 48, Misc 8, Wasser 8, Villager 16, fliegende 32.
   - Tiere/Villager zuechten begrenzen (Farmen), Items stapeln (merge-radius), alt-item-despawn-rate fuer Muell-Items.
   - Entity-Limits pro Chunk (entity-per-chunk-save-limit) gegen Lag-Maschinen.

7. Redstone / Bloecke
   - Hopper: disable-move-event nur, wenn kein Plugin das Event braucht; cooldown-when-full aktiv lassen; Hopper-Ketten vermeiden.
   - Redstone: Alternate Current erwaegen (Verhalten leicht anders). Grosse Clocks/Observer-Schleifen vermeiden.
   - optimize-explosions aktivieren; TNT-Kanonen/Duplikation begrenzen.

8. Plugins
   - Nur noetige Plugins; keine Lag-Fixer/Entity-Clear-Plugins; kein /reload.
   - Alles Datenbank-/Datei-/Web-Zugriffe asynchron; Plugin-Updates regelmaessig; Holograms packet-basiert.
   - Per spark die teuersten Plugins ermitteln (Plugin-Zuordnung in diesem Programm).

9. Netzwerk
   - Proxy (Velocity) auf demselben Rechner: network-compression-threshold=-1, online-mode=false am Backend, Modern Forwarding mit Secret.
   - Firewall: Backend-Port nur fuer den Proxy erreichbar.
   - Bei DDoS/Join-Spam: connection-throttle, packet-limiter, Anti-Bot-Plugin am Proxy.

10. Wartung
   - Regelmaessig neu starten (z. B. taeglich nachts), Backups ausserhalb der Spitzenzeit (komprimierend async).
   - Ungenutzte/alte Welten entladen, gigantische Chunk-Regionen bereinigen (Entity-Hotspots).
   - Logs beobachten: 'Can't keep up!', Watchdog-Meldungen, Fehler-Spam kosten Zeit.

11. Rezept fuer 25 bis 30 gleichzeitige Spieler (Paper, Survival)
   Richtwert: Pro Spieler ca. 1,0 bis 1,5 ms Tick-Zeit; bei 30 Spielern bleiben so etwa 30 bis 40 ms - das Limit ist 50 ms.
   Hardware : Hoher Einzelkern-Takt (ab ca. 4 GHz Boost, moderne Architektur), 8 bis 10 GB Heap (Xms = Xmx), NVMe-SSD, kein Swap.
   Distanzen: view-distance 8, simulation-distance 5 bis 6 (spigot.yml mob-spawn-range auf 5 bis 6, despawn-ranges passend). Das ist der groesste Hebel:
              30 Spieler x (2*6+1)^2 = 5070 tickende Chunks statt 8670 bei simulation-distance 8.
   Mobs     : bukkit.yml spawn-limits: monsters 30 bis 40, animals 8, water-animals 3 bis 5, water-ambient 2, ambient 0;
              paper-world-defaults entities.spawning.per-player-mob-spawns = true; Tier-/Villager-Farmen pro Spieler begrenzen.
   Tracker  : spigot.yml entity-tracking-range: players 64, animals 48, monsters 48, misc 32, other 64 (weniger Pakete je Spieler).
   Aktivierung: entity-activation-range wie in Abschnitt 6; tick-inactive-villagers=false, wake-up-inactive nur bei Bedarf.
   Entities : paper-world-defaults collisions.max-entity-collisions = 2, alt-item-despawn-rate aktivieren, Pfeil-Despawn 20,
              entity-per-chunk-save-limit (Pfeile/Schneebaelle/Perlen 20, XP-Orbs 50).
   Speichern: chunks.max-auto-save-chunks-per-tick = 8, auto-save-interval default lassen; Welt vorab generieren (Chunky) + Weltgrenze,
              prevent-moving-into-unloaded-chunks = true (vermeidet synchrones Chunk-Laden).
   Hopper / Redstone: hopper.cooldown-when-full, optimize-explosions, ggf. Alternate Current; Hopper-Ketten vermeiden.
   Netzwerk : network-compression-threshold 256 (ohne Proxy) bzw. -1 hinter lokalem Proxy; packet-limiter belassen; Via*-Plugins nur wenn gebraucht.
   Plugins  : Anticheat/Claim/Shop/Hologramm-Plugins kosten mit Spielerzahl am meisten - per spark die Top-Plugins pruefen, Datenbankzugriffe async.
   Pruefen  : Profil bei vollem Betrieb (25 bis 30 Spieler, mind. 10 Minuten) aufnehmen; Ziel: MSPT-Median unter 35 ms, 95 % unter 50 ms.
              Das Programm rechnet im Abschnitt 'Eignung fuer 30 Spieler' hoch, was bei Ziel-Spielerzahl zu erwarten ist.
"""


def leitfaden_text():
    return LEITFADEN


# ---------------------------------------------------------------------------
# Plugin-Wissen: bekannte Plugins mit konkreten Einstellungen
# (Regex auf Plugin-Name, Hinweis, Konfig-Tipp bei hoher Last)
# ---------------------------------------------------------------------------
PLUGIN_KB = [
    (r"quickshop", "QuickShop schuetzt Shop-Kisten per InventoryMoveItemEvent vor Trichtern. Mit Paper hopper.disable-move-event=true wird dieser Schutz wirkungslos (Trichter koennen Shops leeren).",
     "In der QuickShop-Config Anzeige-Items (display) reduzieren/abschalten, Datenbank asynchron (MySQL) nutzen, alte Shops bereinigen."),
    (r"chestprotect|lwc|blocklocker|lockette", "Truhen-Schutz-Plugins nutzen oft InventoryMoveItemEvent - mit hopper.disable-move-event=true koennen Trichter geschuetzte Kisten leeren.",
     "Schutz-Plugin pruefen: Einstellung fuer Trichter-Schutz aktiv lassen oder disable-move-event abschalten."),
    (r"pl3xmap|dynmap|bluemap|squaremap", "Karten-Plugins rendern Chunks im Hintergrund (CPU/IO, teils auf dem Hauptthread beim Sammeln).",
     "Render-Threads und Update-Intervall senken, Nether/End nicht rendern, Vollrender ausserhalb der Spitzenzeit, Weltgrenze setzen."),
    (r"coreprotect", "CoreProtect protokolliert jede Blockaenderung; grosse Logs bremsen die Datenbank.",
     "MySQL statt SQLite nutzen, unnoetiges Logging (z. B. natuerliche Block-Aenderungen, Chat/Befehle) abschalten, alte Daten purgen (/co purge)."),
    (r"discordsrv", "DiscordSRV sendet Konsolen- und Chat-Nachrichten ueber das Netzwerk.",
     "Konsolen-Kanal (DiscordConsoleChannelId) nur bei Bedarf, Update-Check/Debug abschalten, Nachrichten-Rate begrenzen."),
    (r"^tab$|tabtps|^tab ", "TAB aktualisiert Tablist/Scoreboard/Nametags fuer alle Spieler periodisch.",
     "refresh-interval in der TAB-Config erhoehen (z. B. 1000 ms+), teure Placeholder (Latenz, TPS, viele Gruppen) vermeiden."),
    (r"placeholderapi", "PlaceholderAPI-Erweiterungen werden oft haeufig abgefragt (Scoreboards/Tablist).",
     "Nur benoetigte Erweiterungen installieren; teure Placeholder (z. B. %player_*% in Schleifen) cachen oder seltener aktualisieren."),
    (r"worldguard", "WorldGuard prueft bei jeder Aktion Regionen und Flags.",
     "Viele ueberlappende Regionen vermeiden; teure Flags (entry/exit-Nachrichten, Blockierlisten) sparsam einsetzen."),
    (r"griefprevention|residence|towny|claim", "Claim-/Grundstuecks-Plugins pruefen bei jeder Bau-/Interaktions-Aktion Berechtigungen.",
     "Claim-Cache/Datenbank pruefen, Datenbank-Zugriffe asynchron halten, abgelaufene Claims entfernen."),
    (r"citizens|znpcs|fancynpcs", "NPC-Plugins erzeugen Entities/Packets, die jeden Tick aktualisiert werden.",
     "Anzahl NPCs reduzieren, Look-Close/Pathfinding abschalten, Packet-basierte NPCs bevorzugen."),
    (r"mythicmobs|elitemobs", "Benutzerdefinierte Mobs mit Skills laufen auf dem Hauptthread.",
     "Skill-Zahl/Intervalle reduzieren, Spawner-Cooldowns erhoehen, viele gleichzeitige Boss-Mobs vermeiden."),
    (r"slimefun", "Slimefun tickt viele Bloecke (Maschinen) pro Tick.",
     "Tick-Raten fuer Maschinen/Generatoren in der Slimefun-Config erhoehen, Block-Ticker asynchron halten, Anzahl Maschinen begrenzen."),
    (r"mcmmo|aureliumskills|auraskills|jobs", "RPG-/Jobs-Plugins verarbeiten fast jedes Spiel-Event.",
     "Unbenutzte Faehigkeiten/Jobs abschalten, Datenbank-Speicher-Intervall erhoehen, Boss-Bars/Aktionsleisten-Updates reduzieren."),
    (r"graves", "Grab-Plugins erzeugen Hologramm-/Ruestungsstaender-Entities.",
     "Anzahl/Dauer der Graeber begrenzen, Anzeige auf Packet-Hologramme umstellen, Entity-Anzeige abschalten."),
    (r"treefeller|veinminer|timber", "Massen-Abbau-Plugins loesen viele Block-Updates in einem Tick aus (Lag-Spitzen).",
     "Maximale Baumgroesse/Blockzahl begrenzen und Abbau ueber mehrere Ticks verteilen."),
    (r"voicechat", "Simple Voice Chat nutzt eigene UDP-Threads und Netzwerk-Bandbreite.", "Audio-Bitrate/Distanz im Voice-Chat-Config begrenzen, wenn das Netzwerk ausgelastet ist."),
    (r"villagerlimiter|villageroptimizer|entitylimiter|stackmob|wildstacker", "Entity-Begrenzung/-Stapelung ist sinnvoll - Intervalle/Radien so waehlen, dass das Plugin selbst nicht teuer wird.",
     "Pruef-Intervall erhoehen und Radius verkleinern."),
    (r"luckperms", "LuckPerms ist gut optimiert; Rechte-Pruefungen sind gecached.", "Verbose-Logging nicht dauerhaft aktiv lassen; MySQL/H2 statt Dateien bei vielen Spielern."),
    (r"essentials", "EssentialsX: Teile (z. B. Wirtschaft, Warps) greifen auf Dateien zu.",
     "economy-log, teleport-Cooldown-Logging und AFK-Pruefungen nur bei Bedarf; Userdata-Speicherintervall pruefen."),
    (r"votifier|votingplugin", "Vote-Plugins verarbeiten Netzwerkanfragen/Datenbank.", "Datenbank asynchron/MySQL, Vote-Reminder-Intervalle erhoehen."),
    (r"geyser|floodgate", "Geyser uebersetzt das Bedrock-Protokoll (CPU/Netzwerk), vor allem bei vielen Bedrock-Spielern.",
     "Geyser moeglichst am Proxy statt am Backend betreiben; Cache-Chunks/Bedrock-Optionen pruefen."),
]


def plugin_knowledge(md, rep, tips, m):
    names = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
    if not names:
        return
    share = m.get("sources") or {}
    cfg = Cfg(md.get("server_configurations"))
    items = []
    for rx, info, fix in PLUGIN_KB:
        hit = [n for n in names if re.search(rx, n, re.I)]
        if not hit:
            continue
        p = max((share.get(n, 0) for n in hit), default=0)
        lvl = "WARNUNG" if p >= 3 else "TEXT"
        txt = f"{', '.join(hit[:3])}: {info}"
        if p >= 3:
            txt += f" [{p:.1f} % der aktiven Zeit] Empfehlung: {fix}"
            tips.append(f"Plugin {hit[0]} ({p:.0f} %): {fix}")
        elif not items:
            pass
        items.append((lvl, txt))
    dm = cfg.get("paper-world-defaults", "hopper.disable-move-event") is True
    if dm:
        bad = [n for n in names if re.search(r"quickshop|chestshop|shopchest|bossshop|lwc|blocklocker|lockette|chestprotect", n, re.I)]
        if bad:
            t = (f"KONFLIKT: hopper.disable-move-event=true ist aktiv, aber {', '.join(bad)} schuetzt Kisten/Shops typischerweise ueber InventoryMoveItemEvent - "
                 "Trichter koennen diese Behaelter leeren oder befuellen. Event-Abschaltung zuruecknehmen oder den Schutz testen.")
            items.insert(0, ("WARNUNG", t))
            tips.append(t)
    if items:
        s = rep.section("Plugin-Wissen (bekannte Plugins und passende Einstellungen)")
        for it in items:
            s.append(it)
