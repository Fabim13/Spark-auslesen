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
            lines.append(f"    {e['desc'][:400]}")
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
        self.entity_counts = world.get("entity_counts") or {}
        self.cpu_threads = (ss.get("cpu") or {}).get("threads", 0)
        self.plugins = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
        st = sorted((window_stats or {}).values(), key=lambda s: s.get("start_time", 0))
        last = st[-1] if st else {}
        self.chunks = last.get("chunks", 0)
        self.tile_entities = last.get("tile_entities", 0)
        self.entities = last.get("entities", 0) or world.get("total_entities", 0)
        sp = cfg.get("server.properties", "simulation-distance")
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
    ("server.properties", "simulation-distance", _gt(8), "5 bis 8 (nicht unter 5)", "hoch", "mittel",
     "Entities, Redstone und Block-Ticks laufen nur in diesem Radius - der groesste Hebel neben der Mob-Cap. "
     "Farmen auf Vanilla-Basis (Distanz 10) werden kleiner.", None),
    ("server.properties", "view-distance", _gt(10), "8 bis 10", "mittel", "gering",
     "Kostet vor allem RAM und Netzwerk; Chunks pro Spieler = ((VD+2)*2+1)^2.", None),
    ("server.properties", "entity-broadcast-range-percentage", _gt(100), "100 oder weniger", "niedrig", "gering",
     "Entities werden weiter gesendet = mehr Netzwerk- und Client-Last.", None),
    ("server.properties", "use-native-transport", _is(False), "true (Linux)", "mittel", "kein",
     "Nativer Transport (epoll) ist auf Linux schneller.", None),
    ("server.properties", "region-file-compression", _is("deflate"), "lz4 (optional)", "niedrig", "gering",
     "lz4 spart CPU beim Chunk-Speichern/Laden, Dateien werden etwas groesser und sind nicht Vanilla-kompatibel.", None),
    # --- bukkit.yml ---
    ("bukkit", "spawn-limits.monsters", _gt(50), "35 bis 45", "hoch", "gering",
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


def check_advice(cfg, ctx):
    items = []
    entries = list(ADVICE) + data_advice(cfg, ctx)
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
    bun = cfg.get("paper-global", "proxies.bungee-cord.online-mode")  # nur Hinweis, falls vorhanden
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
                lines.append(f"      {e['desc'][:300]}")
        lines.append("")
    if unknown:
        lines.append(f"=== {len(unknown)} Werte ohne Eintrag in der Doku (neu/entfernt/frei benennbar) ===")
        lines += ["  " + u for u in unknown[:80]]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Haupteinstieg
# ---------------------------------------------------------------------------
def analyse_config(md, rep, tips, healthy, window_stats=None):
    """Fuellt den Bericht; gibt (volltext, ctx) zurueck."""
    cfg = Cfg(md.get("server_configurations"))
    if cfg.empty():
        return "", None
    ctx = Ctx(cfg, md, window_stats)
    items = check_advice(cfg, ctx)
    cons = check_consistency(cfg, ctx)
    devs = deviations(cfg)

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
                tips.append(f"{FILE_LABEL[it['fid']]} {it['pfad']}: {it['jetzt']!r} -> {it['ziel']} ({it['warum'][:110]})")
    else:
        s.append(("OK", "Keine der geprueften Optimierungs-Einstellungen weicht von den Empfehlungen ab."))

    if devs:
        d = rep.section("Konfiguration: Abweichungen vom Paper-Standard")
        d.append(("TEXT", f"{len(devs)} Optionen weichen vom Standard ab (Beschreibung aus der Paper-Doku, englisch):"))
        for fid, p, v, e in devs[:45]:
            d.append(("TEXT", f"  {FILE_LABEL[fid]}  {p} = {v!r}  (Standard: {e.get('default')})"))
            if e.get("desc"):
                d.append(("TEXT", f"      {e['desc'][:170]}" + ("..." if len(e['desc']) > 170 else "")))
        if len(devs) > 45:
            d.append(("TEXT", f"  ... und {len(devs) - 45} weitere (Button/Option 'alle Konfig-Infos' zeigt alles)"))
    return full_dump(cfg), ctx
