"""Eigene Plugins auf GitHub: regelmaessig auf Aenderungen pruefen und mit dem Profil auswerten.

- Repos eines/mehrerer Konten (Standard: Fabim13) per GitHub-API; mit Token auch private Repos.
- Aenderungen seit der letzten Pruefung (neue Commits, Versionswechsel, neue/entfernte Repos).
- Zuordnung Profil <-> Repo ueber Klassennamen (class_sources) bzw. plugin.yml-Namen.
- Heisse Methoden des Profils werden mit dem Quelltext (Zeile) aus dem Repo angezeigt.
- Statische Pruefung der Java-Quellen auf bekannte Lag-Muster (Heuristik).
Netzwerk laeuft ueber _get(), in Tests ersetzbar. Der Token wird nur an api.github.com gesendet.
"""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import spark_io

API = "https://api.github.com/"
UA = {"User-Agent": "spark-auslesen/3.0", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
DEFAULTS = {"ziel_spieler": 0, "hw_cpu": "", "hw_kerne": 0, "hw_takt": 0, "hw_ram": 0, "hw_speicher": "", "hw_betrieb": "", "hw_cpu_fest": False, "owners": ["Fabim13"], "token": "", "zuordnung": "", "interval_h": 6,
            "zugang": "", "logpfad": "", "crafty_url": "", "crafty_token": "", "crafty_user": "", "crafty_pass": "", "crafty_server": "", "crafty_fp": "", "log_url": "", "log_user": "", "log_pass": "", "rcon_host": "127.0.0.1", "rcon_port": 25575, "rcon_pass": "", "ticks_over": 100, "profil_minuten": 30, "modus": "einfach", "theme": "dunkel", "sprache": "de", "letzte_version": "", "server_aktiv": "Standard", "server_profile": {}, "wizard": False, "waechter": False, "live_intervall": 10, "live_spark_alle": 30, "live_autostart": False, "live_discord": True, "live_last": False, "live_last_pause": 300, "live_mspt": 45, "live_ram": 92, "waechter_min": 30, "waechter_tps": 17.0, "discord_url": "", "autoren": ["fabi", "fabim13", "newblockorder", "flonbo", "nbo"]}
MAX_JAVA = 60
MAX_BYTES = 300_000


def data_dir():
    base = os.environ.get("SPARK_AUSLESEN_HOME") or os.path.join(
        os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "SparkAuslesen")
    os.makedirs(base, exist_ok=True)
    return base


# ---------------------------------------------------------------------------
# Einstellungen und Zustand
# ---------------------------------------------------------------------------
def _protect(text):
    """Token mit Windows-DPAPI (an das Benutzerkonto gebunden) verschluesseln; sonst Klartext-Markierung."""
    if os.name == "nt" and text:
        try:
            import ctypes
            from ctypes import wintypes

            class BLOB(ctypes.Structure):
                _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
            raw = text.encode("utf-8")
            inb = BLOB(len(raw), ctypes.cast(ctypes.create_string_buffer(raw, len(raw)), ctypes.POINTER(ctypes.c_char)))
            outb = BLOB()
            if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(inb), None, None, None, None, 0, ctypes.byref(outb)):
                data = ctypes.string_at(outb.pbData, outb.cbData)
                ctypes.windll.kernel32.LocalFree(outb.pbData)
                return "dpapi:" + base64.b64encode(data).decode()
        except Exception:
            pass
    return "plain:" + text if text else ""


def _unprotect(stored):
    if not stored:
        return ""
    if stored.startswith("dpapi:") and os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class BLOB(ctypes.Structure):
                _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
            raw = base64.b64decode(stored[6:])
            inb = BLOB(len(raw), ctypes.cast(ctypes.create_string_buffer(raw, len(raw)), ctypes.POINTER(ctypes.c_char)))
            outb = BLOB()
            if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inb), None, None, None, None, 0, ctypes.byref(outb)):
                data = ctypes.string_at(outb.pbData, outb.cbData)
                ctypes.windll.kernel32.LocalFree(outb.pbData)
                return data.decode("utf-8")
        except Exception:
            pass
        return ""
    if stored.startswith("plain:"):
        return stored[6:]
    return stored  # aeltere Dateien: Klartext ohne Praefix


def parse_zuordnung(text):
    """'PluginName=Repo, Anderes=Besitzer/Repo' -> {plugin: repo}"""
    out = {}
    for part in re.split(r"[,;\n]+", text or ""):
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip() and v.strip():
                out[k.strip()] = v.strip()
    return out


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(os.path.join(data_dir(), "einstellungen.json"), encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    s["token"] = _unprotect(s.get("token", ""))
    s["rcon_pass"] = _unprotect(s.get("rcon_pass", ""))
    s["log_pass"] = _unprotect(s.get("log_pass", ""))
    s["crafty_token"] = _unprotect(s.get("crafty_token", ""))
    s["crafty_pass"] = _unprotect(s.get("crafty_pass", ""))
    s["discord_url"] = _unprotect(s.get("discord_url", ""))
    if os.environ.get("GITHUB_TOKEN") and not s.get("token"):
        s["token"] = os.environ["GITHUB_TOKEN"]
    if isinstance(s["owners"], str):
        s["owners"] = [x.strip() for x in re.split(r"[,; ]+", s["owners"]) if x.strip()]
    if isinstance(s.get("zuordnung"), dict):
        s["zuordnung"] = ", ".join(f"{k}={v}" for k, v in s["zuordnung"].items())
    return s


def save_settings(**kw):
    with spark_io.sperre(os.path.join(data_dir(), "einstellungen.json")):      # Lesen-Aendern-Schreiben nie parallel
        return _save_settings(**kw)


def _save_settings(**kw):
    s = load_settings()
    for k, v in kw.items():
        if v is not None:
            s[k] = v
    out = {k: s.get(k, DEFAULTS[k]) for k in DEFAULTS}
    out["token"] = _protect(s.get("token", ""))
    out["rcon_pass"] = _protect(s.get("rcon_pass", ""))
    out["log_pass"] = _protect(s.get("log_pass", ""))
    out["crafty_token"] = _protect(s.get("crafty_token", ""))
    out["crafty_pass"] = _protect(s.get("crafty_pass", ""))
    out["discord_url"] = _protect(s.get("discord_url", ""))
    spark_io.schreibe_json(os.path.join(data_dir(), "einstellungen.json"), out, indent=1)
    return s


# ---------------------------------------------------------------------------
# Mehrere Server (Profile): die aktiven Werte liegen weiter flach in den Einstellungen
# ---------------------------------------------------------------------------
SERVER_KEYS = ("zugang", "logpfad", "crafty_url", "crafty_token", "crafty_user", "crafty_pass", "crafty_server", "crafty_fp",
               "log_url", "log_user", "log_pass", "rcon_host", "rcon_port", "rcon_pass", "ticks_over", "profil_minuten")
SERVER_SECRETS = ("crafty_token", "crafty_pass", "log_pass", "rcon_pass")


def server_aktiv():
    try:
        with open(os.path.join(data_dir(), "einstellungen.json"), encoding="utf-8") as f:
            return json.load(f).get("server_aktiv") or "Standard"
    except Exception:
        return "Standard"


def server_dir():
    """Datenordner des aktiven Servers (Verlauf, Configs, Massnahmen). 'Standard' nutzt den Hauptordner."""
    name = server_aktiv()
    if name == "Standard":
        return data_dir()
    d = os.path.join(data_dir(), "servers", re.sub(r"[^\w-]+", "_", name)[:40])
    os.makedirs(d, exist_ok=True)
    return d


def server_liste():
    s = load_settings()
    names = ["Standard"] + [n for n in (s.get("server_profile") or {}) if n != "Standard"]
    if s.get("server_aktiv") and s["server_aktiv"] not in names:
        names.append(s["server_aktiv"])
    return names


def server_wechseln(name, neu=False):
    s = load_settings()
    prof = dict(s.get("server_profile") or {})
    cur = s.get("server_aktiv") or "Standard"
    if name == cur:
        return s
    prof[cur] = {k: (_protect(s.get(k, "")) if k in SERVER_SECRETS else s.get(k, DEFAULTS.get(k))) for k in SERVER_KEYS}
    ziel = prof.get(name)
    if ziel is None:
        if not neu:
            raise KeyError(name)
        ziel = {k: DEFAULTS[k] for k in SERVER_KEYS}
    vals = {k: (_unprotect(ziel.get(k, "")) if k in SERVER_SECRETS else ziel.get(k, DEFAULTS.get(k))) for k in SERVER_KEYS}
    return save_settings(server_profile=prof, server_aktiv=name, **vals)


def server_neu(name):
    name = (name or "").strip()
    if not 1 <= len(name) <= 40 or not re.fullmatch(r"[\w .()+-]+", name, re.U):
        raise ValueError("Name: 1–40 Zeichen (Buchstaben, Ziffern, Leerzeichen, . - + ( ))")
    if name in server_liste():
        raise ValueError("Diesen Namen gibt es schon.")
    return server_wechseln(name, neu=True)


def server_loeschen(name):
    if name == "Standard":
        raise ValueError("Der Standard-Server kann nicht gelöscht werden.")
    s = load_settings()
    if (s.get("server_aktiv") or "Standard") == name:
        s = server_wechseln("Standard")
    prof = dict(s.get("server_profile") or {})
    prof.pop(name, None)
    return save_settings(server_profile=prof)


def state_path():
    return os.path.join(data_dir(), "github_zustand.json")


def load_state():
    st = spark_io.lies_json(state_path())
    return st if isinstance(st, dict) else {"repos": {}, "changes": [], "unread": 0, "stand": None}


def save_state(st):
    spark_io.schreibe_json(state_path(), st, indent=1)


# ---------------------------------------------------------------------------
# Netzwerk
# ---------------------------------------------------------------------------
class GhError(Exception):
    pass


class _SameHost(urllib.request.HTTPRedirectHandler):
    """Folgt Weiterleitungen nur innerhalb api.github.com (Token darf nie an andere Hosts gehen)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(API):
            raise GhError("Weiterleitung auf fremden Host abgelehnt")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SameHost)


def _get(path, token="", raw=False):
    """GET gegen die GitHub-API. path relativ (users/..) oder absolute URL. Rueckgabe: JSON bzw. Text (raw)."""
    url = path if path.startswith("http") else API + path
    if not url.startswith(API):
        raise GhError("nur api.github.com erlaubt")
    h = dict(UA)
    if raw:
        h["Accept"] = "application/vnd.github.raw+json"
    if token:
        h["Authorization"] = "Bearer " + token
    try:
        with _OPENER.open(urllib.request.Request(url, headers=h), timeout=15) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 403 and e.headers.get("X-RateLimit-Remaining") == "0":
            raise GhError("GitHub-Rate-Limit erreicht (ohne Token 60 Anfragen/Stunde) - Token in den Einstellungen hinterlegen")
        if e.code == 404:
            raise GhError("nicht gefunden (privat? Token noetig): " + path)
        if e.code in (401, 403):
            raise GhError("Zugriff verweigert - Token ungueltig oder ohne Leserecht")
        raise GhError(f"HTTP {e.code}: {path}")
    except Exception as e:
        raise GhError(f"Netzwerkfehler: {e}")
    return body.decode("utf-8", "replace") if raw else json.loads(body)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
def parse_plugin_yml(text):
    """Minimal-Parser fuer plugin.yml / paper-plugin.yml (nur oberste Ebene)."""
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*?)\s*$", line)
        if m and m.group(2) and not line.startswith(" "):
            out[m.group(1).lower()] = m.group(2).strip("'\"")
    return out


def module_dir(yml_path):
    """Verzeichnis des Moduls (Teil vor src/...), '' bei Einzelmodul im Wurzelverzeichnis."""
    m = re.match(r"^(.*?)(?:^|/)?src/", yml_path)
    return (m.group(1).rstrip("/") + "/") if m and m.group(1).strip("/") else ""


def class_from_path(path):
    p = re.sub(r"^.*?src/(?:main/)?(?:java/)?", "", path)
    return re.sub(r"\.java$", "", p).replace("/", ".")


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


# ---------------------------------------------------------------------------
# Statische Pruefung (Heuristik, bewusst vorsichtig formuliert)
# ---------------------------------------------------------------------------
HOT_EVENTS = {
    "PlayerMoveEvent": "wird bei jeder Spielerbewegung (mehrmals pro Tick) ausgeloest",
    "EntityMoveEvent": "wird fuer jede Entity-Bewegung ausgeloest",
    "BlockPhysicsEvent": "wird extrem haeufig bei Block-Updates ausgeloest",
    "InventoryMoveItemEvent": "wird bei jeder Hopper-Bewegung ausgeloest",
    "ChunkLoadEvent": "wird bei jedem Chunk-Laden ausgeloest",
    "PlayerInteractEvent": "wird sehr haeufig ausgeloest (auch Luft-Klicks)",
    "EntityAddToWorldEvent": "wird bei jedem Entity-Spawn ausgeloest",
}
RULES = [
    # (id, Regex, Schwere, Text, nur_wenn_nicht)
    ("sleep", r"Thread\.sleep\s*\(", "WARNUNG", "Thread.sleep blockiert den Thread - auf dem Hauptthread ein Tick-Stopp. Scheduler mit Verzoegerung nutzen.", None),
    ("jdbc", r"DriverManager\.getConnection|\.executeQuery\s*\(|\.executeUpdate\s*\(|PreparedStatement", "WARNUNG",
     "Datenbankzugriff (JDBC): muss asynchron laufen (runTaskAsynchronously/CompletableFuture), sonst haengt der Hauptthread.", r"Async|CompletableFuture|Executor|runTaskAsynchronously"),
    ("http", r"new\s+URL\s*\(|HttpURLConnection|HttpClient|openConnection\s*\(", "WARNUNG",
     "Netzwerkzugriff (HTTP): nie auf dem Hauptthread - asynchron ausfuehren.", r"Async|CompletableFuture|Executor|runTaskAsynchronously"),
    ("fileio", r"new\s+FileWriter|new\s+FileReader|Files\.(read|write|lines|copy)|\.save\s*\(\s*(new\s+)?File|YamlConfiguration\.loadConfiguration", "TEXT",
     "Dateizugriff: in Event-Handlern/Tasks auf dem Hauptthread vermeiden bzw. asynchron und gebuendelt speichern.", r"Async|CompletableFuture|Executor"),
    ("period1", r"(runTaskTimer|scheduleSyncRepeatingTask|runTaskTimerAsynchronously)\s*\([^;]*?,\s*\d+L?\s*,\s*[12]L?\s*\)", "WARNUNG",
     "Wiederholender Task mit Periode 1 bis 2 Ticks: laeuft bis zu 20x pro Sekunde - Intervall erhoehen oder ereignisbasiert arbeiten.", None),
    ("sync_chunk", r"\.getChunkAt\s*\(|\.loadChunk\s*\(|\.getChunk\s*\(", "TEXT",
     "Synchrones Chunk-Laden kann den Tick blockieren - bei Paper getChunkAtAsync verwenden.", r"getChunkAtAsync|isChunkLoaded"),
    ("entities", r"\.getEntities\s*\(\s*\)|\.getNearbyEntities\s*\(|\.getLivingEntities\s*\(\s*\)", "TEXT",
     "Entity-Abfragen koennen bei vielen Entities teuer sein - Radius klein halten, Ergebnis cachen, nicht pro Tick abfragen.", None),
    ("println", r"System\.out\.print|\.printStackTrace\s*\(", "TEXT",
     "System.out/printStackTrace: ueber den Plugin-Logger loggen und nicht in heissen Pfaden.", None),
    ("dispatch", r"dispatchCommand\s*\(", "TEXT", "dispatchCommand in haeufigem Code ist teuer (Befehlsparser, Events).", None),
    ("future_get", r"\.(join|get)\s*\(\s*\)\s*;", "TEXT", "Blockierendes join()/get() auf Futures: auf dem Hauptthread vermeiden.", None),
    ("nms", r"import\s+(net\.minecraft\.server|org\.bukkit\.craftbukkit)\.v1_", "TEXT",
     "Version-spezifischer NMS-Import: bricht bei jedem Minecraft-Update - Paper-API/Mojang-Mappings nutzen.", None),
]


def analyse_java(text, path=""):
    """Gibt [{id, sev, zeile, text}] fuer eine Java-Datei zurueck."""
    out = []
    if not text:
        return out
    for rid, rx, sev, msg, unless in RULES:
        m = re.search(rx, text, re.S if rid == "period1" else 0)
        if not m:
            continue
        if unless and re.search(unless, text):
            continue
        if rid == "future_get" and "Future" not in text:
            continue
        out.append({"id": rid, "sev": sev, "zeile": text[:m.start()].count("\n") + 1, "text": msg, "datei": path})
    # heisse Events: Handler mit schweren Aufrufen
    for ev, why in HOT_EVENTS.items():
        for m in re.finditer(r"@EventHandler[^{]*?\(\s*(?:final\s+)?" + ev + r"\s+\w+\s*\)\s*\{", text, re.S):
            body = text[m.end():m.end() + 1800]
            heavy = re.search(r"getNearbyEntities|getEntities|executeQuery|Files\.|getBlockAt\s*\(.*for\s*\(|for\s*\(.*getOnlinePlayers|loadChunk|\.save\s*\(", body, re.S)
            out.append({"id": "hot:" + ev, "sev": "WARNUNG" if heavy else "TEXT", "datei": path,
                        "zeile": text[:m.start()].count("\n") + 1,
                        "text": f"{ev}-Handler: {why}" + (" - und enthaelt aufwendige Aufrufe! Frueh per return abbrechen (z. B. nur bei Block-/Chunk-Wechsel) und nichts Schweres tun." if heavy
                                                         else ". Frueh per return abbrechen, wenn nichts zu tun ist.")})
    # Speicherleck-Heuristik: Join ohne Quit
    if "PlayerJoinEvent" in text and re.search(r"(Map|List|Set)<[^;]*(UUID|Player)[^;]*>\s*\w+\s*=\s*new", text) \
            and "PlayerQuitEvent" not in text and not re.search(r"\.remove\s*\(", text):
        out.append({"id": "leak", "sev": "TEXT", "datei": path, "zeile": 1,
                    "text": "Spieler-Map/-Liste wird bei Join gefuellt, aber es gibt kein PlayerQuitEvent/remove - moegliches Speicherleck."})
    return out


# ---------------------------------------------------------------------------
# Pruefung (Netzwerk)
# ---------------------------------------------------------------------------
def list_repos(owners, token, get=None):
    get = get or _get
    repos, errors = {}, []
    if token:
        try:
            page = 1
            while page <= 5:
                part = get(f"user/repos?per_page=100&page={page}&sort=pushed&affiliation=owner,collaborator,organization_member", token)
                for r in part:
                    if not owners or r["owner"]["login"].lower() in [o.lower() for o in owners]:
                        repos[r["full_name"]] = r
                if len(part) < 100:
                    break
                page += 1
            return repos, errors
        except GhError as e:
            errors.append(str(e))
    for o in owners:
        try:
            try:
                part = get(f"users/{o}/repos?per_page=100&sort=pushed", token)
            except GhError:
                part = get(f"orgs/{o}/repos?per_page=100&sort=pushed", token)
            for r in part:
                repos[r["full_name"]] = r
        except GhError as e:
            errors.append(f"{o}: {e}")
    return repos, errors


def check(owners=None, token=None, state=None, get=None, now=None):
    """Aktualisiert den Zustand. Rueckgabe: (state, neue_aenderungen[str], fehler[str])."""
    s = load_settings()
    owners = owners or s["owners"]
    token = s["token"] if token is None else token
    get = get or _get
    st = state if state is not None else load_state()
    stamp = now or time.strftime("%Y-%m-%d %H:%M")
    first = st.get("stand") is None
    changes, errors = [], []
    repos, errs = list_repos(owners, token, get)
    errors += errs
    old = st.setdefault("repos", {})
    for gone in [k for k in old if k not in repos and not errs]:
        changes.append(f"Repo {gone} nicht mehr gefunden (geloescht/privat?).")
        del old[gone]
    for fn, r in repos.items():
        prev = old.get(fn) or {}
        try:
            br = r.get("default_branch") or "main"
            c = get(f"repos/{fn}/commits/{urllib.parse.quote(br)}", token)
            sha = c["sha"]
            msg = (c.get("commit", {}).get("message") or "").splitlines()[0][:100]
            if prev.get("sha") == sha and "plugin" in prev and not prev.get("incomplete"):
                prev["checked"] = stamp
                continue
            entry = {"sha": sha, "branch": br, "pushed": r.get("pushed_at"), "checked": stamp, "private": r.get("private", False),
                     "last_msg": msg, "last_date": c.get("commit", {}).get("committer", {}).get("date", ""), "url": r.get("html_url"),
                     "lang": r.get("language"), "plugin": False, "classes": {}, "findings": []}
            if not prev:
                if not first:
                    changes.append(f"Neues Repo: {fn} ({r.get('language') or '?'}, {'privat' if r.get('private') else 'oeffentlich'}).")
            else:
                n_new = []
                try:
                    lst = get(f"repos/{fn}/commits?sha={urllib.parse.quote(br)}&per_page=15", token)
                    for x in lst:
                        if x["sha"] == prev.get("sha"):
                            break
                        n_new.append((x.get("commit", {}).get("message") or "").splitlines()[0][:80])
                except GhError:
                    n_new = [msg]
                changes.append(f"{fn}: {len(n_new)} neue Commit(s): " + "; ".join(n_new[:4]) + (" ..." if len(n_new) > 4 else ""))
            tree = get(f"repos/{fn}/git/trees/{sha}?recursive=1", token)
            files = [t for t in tree.get("tree", []) if t.get("type") == "blob"]
            ymls = [t for t in files if re.search(r"(^|/)(paper-)?plugin\.yml$", t["path"]) and "/target/" not in t["path"] and "/build/" not in t["path"]]
            if ymls:
                entry["plugin"] = True
                ymls = sorted(ymls, key=lambda t: ("main" not in t["path"], len(t["path"])))[:8]
                mods = []
                for y in ymls:
                    meta = parse_plugin_yml(get(f"repos/{fn}/contents/{urllib.parse.quote(y['path'])}?ref={sha}", token, raw=True))
                    mods.append({"name": meta.get("name") or r["name"], "version": meta.get("version", "?"), "main": meta.get("main", ""),
                                 "api": meta.get("api-version", ""), "dir": module_dir(y["path"])})
                entry["modules"] = mods
                entry.update({"name": mods[0]["name"], "version": mods[0]["version"], "main": mods[0]["main"], "api": mods[0]["api"]})
                pv = {m_["name"]: m_["version"] for m_ in prev.get("modules", [])} or ({prev["name"]: prev["version"]} if prev.get("name") else {})
                for m_ in mods:
                    if pv.get(m_["name"]) and pv[m_["name"]] != m_["version"]:
                        changes.append(f"{fn}: {m_['name']} Version {pv[m_['name']]} -> {m_['version']}.")
                javas = [t for t in files if t["path"].endswith(".java") and t.get("size", 0) <= MAX_BYTES and "/test/" not in t["path"]][:MAX_JAVA]
                pb, pf = prev.get("blobs", {}), prev.get("ffind", {})
                entry["blobs"], entry["ffind"] = {}, {}
                for t in javas:
                    entry["classes"][class_from_path(t["path"])] = t["path"]
                    if t.get("sha") and pb.get(t["path"]) == t["sha"] and t["path"] in pf:   # Datei unveraendert: Cache
                        entry["blobs"][t["path"]], entry["ffind"][t["path"]] = t["sha"], pf[t["path"]]
                        continue
                    try:
                        txt = get(f"repos/{fn}/contents/{urllib.parse.quote(t['path'])}?ref={sha}", token, raw=True)
                    except GhError as e:
                        entry["incomplete"] = True      # beim naechsten Lauf erneut versuchen
                        errors.append(f"{fn}: {t['path']}: {e}")
                        if pf.get(t["path"]):
                            entry["ffind"][t["path"]] = pf[t["path"]]
                        continue
                    entry["blobs"][t["path"]], entry["ffind"][t["path"]] = t.get("sha"), analyse_java(txt, t["path"])
                entry["findings"] = [f for lst in entry["ffind"].values() for f in lst]
                known = {(f["datei"], f["id"]) for f in prev.get("findings", [])}
                for f in entry["findings"]:
                    f["neu"] = bool(prev) and (f["datei"], f["id"]) not in known
                nn = sum(1 for f in entry["findings"] if f["neu"] and f["sev"] == "WARNUNG")
                if nn and not entry.get("incomplete"):
                    changes.append(f"{fn}: {nn} neue Lag-Warnung(en) in den Quellen.")
            old[fn] = entry
        except GhError as e:
            errors.append(f"{fn}: {e}")
    if not token and not any(e.get("plugin") for e in old.values()):
        errors.append("Keine Plugin-Repos sichtbar - sind sie privat, ist ein GitHub-Token (nur Lesezugriff) noetig: "
                      "GitHub > Settings > Developer settings > Fine-grained tokens > Repository access: deine Plugin-Repos, "
                      "Permissions: Contents = Read-only.")
    st["stand"] = stamp
    st["changes"] = ([{"zeit": stamp, "text": c} for c in changes] + st.get("changes", []))[:60]
    st["unread"] = st.get("unread", 0) + len(changes)
    return st, changes, errors


# ---------------------------------------------------------------------------
# Berichts-Abschnitte
# ---------------------------------------------------------------------------
def _ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def _module_of(entry, path):
    mods = entry.get("modules") or []
    best = None
    for m_ in mods:
        if path.startswith(m_.get("dir", "")) and (best is None or len(m_.get("dir", "")) > len(best.get("dir", ""))):
            best = m_
    return best or (mods[0] if mods else {"name": entry.get("name"), "version": entry.get("version"), "dir": ""})


def match_repos(st, sd, md):
    """Ordnet Profil-Plugins den Repos/Modulen zu. Rueckgabe: {plugin_name: (repo, modul)}.
    Reihenfolge: manuelle Zuordnung > Name (Modul/Repo) > Klassen."""
    cs = (sd or {}).get("class_sources") or {}
    names = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
    repos = {fn: e for fn, e in st.get("repos", {}).items() if e.get("plugin")}
    res = {}
    for plug, want in parse_zuordnung(load_settings().get("zuordnung")).items():
        for fn, e in repos.items():
            if norm(want) in (norm(fn), norm(fn.split("/")[-1])):
                mod = next((m_ for m_ in e.get("modules", []) if norm(m_["name"]) == norm(plug)), _module_of(e, ""))
                res[plug] = (fn, mod)
    for plug in names:
        if plug in res:
            continue
        for fn, e in repos.items():
            mod = next((m_ for m_ in e.get("modules", []) if norm(m_["name"]) == norm(plug)), None)
            if mod or norm(plug) == norm(fn.split("/")[-1]):
                res[plug] = (fn, mod or _module_of(e, ""))
                break
    for c, plug in cs.items():
        if plug in res:
            continue
        for fn, e in repos.items():
            path = (e.get("classes") or {}).get(c)
            if path:
                res[plug] = (fn, _module_of(e, path))
                break
    return res


def snippet(fn, entry, cls, line, token, get=None, ctx=2):
    path = (entry.get("classes") or {}).get(cls)
    if not path or not line or line < 1:
        return None
    try:
        txt = (get or _get)(f"repos/{fn}/contents/{urllib.parse.quote(path)}?ref={entry['sha']}", token, raw=True)
    except GhError:
        return None
    ls = txt.splitlines()
    a, b = max(0, line - 1 - ctx), min(len(ls), line + ctx)
    return path, [(i + 1, ls[i]) for i in range(a, b)]


def build_section(st, sd, md, m, rep, tips, token="", get=None):
    """Fuellt den Report mit den Ergebnissen fuer die eigenen Plugins."""
    mp = match_repos(st, sd, md)
    sec = rep.section("Eigene Plugins (GitHub)")
    if not st.get("repos"):
        sec.append(("TEXT", "Keine Repos im Zustand - 'Meine Plugins (GitHub) pruefen' ausfuehren bzw. Token fuer private Repos in den Einstellungen hinterlegen."))
        return
    sec.append(("TEXT", f"Stand der GitHub-Pruefung: {st.get('stand')}. {len(st['repos'])} Repos, davon {sum(1 for e in st['repos'].values() if e.get('plugin'))} Plugin-Repos."))
    shares = m.get("sources") or {}
    frames = m.get("plugin_frames") or {}
    sources = (md.get("sources") or {})
    for plug, (fn, mod) in sorted(mp.items()):
        e = st["repos"][fn]
        e = dict(e, version=mod.get("version") or e.get("version"))
        mine = next((v.get("version") for k, v in sources.items() if (v.get("name") or k) == plug), "")
        status = ""
        if mine and e.get("version") and e["version"] != "?":
            a, b = _ver_tuple(mine), _ver_tuple(e["version"])
            status = " (aktuell)" if a == b else (" -> Update auf dem Server moeglich" if a < b else " -> Server ist NEUER als der Repo-Stand")
        lvl = "WARNUNG" if "Update" in status else "TEXT"
        sec.append((lvl, f"{plug}: Server v{mine or '?'} / GitHub-HEAD v{e.get('version', '?')}{status}; letzter Commit {e.get('last_date', '')[:10]}: {e.get('last_msg', '')}"
                         + (f"; {shares[plug]:.1f} % der aktiven Zeit" if plug in shares else "")))
        if "Update" in status:
            tips.append(f"{plug}: neuere Version im Repo ({e['version']}) - bauen und auf dem Server aktualisieren.")
        for pct, cls, meth, line in (frames.get(plug) or [])[:3]:
            if pct < 0.3:
                continue
            sn = snippet(fn, e, cls, line, token, get)
            sec.append(("TEXT", f"  Hotspot {pct:.1f} %: {cls}.{meth}" + (f":{line}" if line else "")))
            if sn:
                sec.append(("TEXT", f"    Quelle {sn[0]}:"))
                for ln, tx in sn[1]:
                    sec.append(("TEXT", f"    {ln:5} | {tx.rstrip()[:140]}"))
        mdir = mod.get("dir", "") if len(e.get("modules") or []) > 1 else ""
        fnd = sorted((f for f in e.get("findings", []) if f["datei"].startswith(mdir)), key=lambda f: (f["sev"] != "WARNUNG", not f.get("neu")))
        shown = 0
        for f in fnd:
            if shown >= 8:
                break
            shown += 1
            sec.append(("WARNUNG" if f["sev"] == "WARNUNG" else "TEXT",
                        f"  Quelltext {f['datei']}:{f['zeile']}{' [NEU]' if f.get('neu') else ''}: {f['text']}"))
            if f["sev"] == "WARNUNG" and plug in shares and shares[plug] >= 2:
                tips.append(f"{plug} ({shares[plug]:.0f} %): {f['datei']}:{f['zeile']} - {f['text'][:120]}")
        if len(fnd) > shown:
            sec.append(("TEXT", f"  ... {len(fnd) - shown} weitere Hinweise zur statischen Pruefung (Befehl --github zeigt alle)."))
    # Plugins mit eigenem Autor ohne Repo
    own = [a.lower() for a in load_settings().get("autoren", [])]
    miss = []
    for k, v in sources.items():
        if v.get("builtin"):
            continue
        name = v.get("name") or k
        if name in mp:
            continue
        if any(a in (v.get("author") or "").lower() for a in own if a):
            miss.append(name)
    if miss:
        sec.append(("TEXT", "Eigene Plugins ohne gefundenes GitHub-Repo: " + ", ".join(miss) +
                    " - Repo privat oder in anderem Konto? Token/Konten in den Einstellungen hinterlegen."))
    rec = [c for c in st.get("changes", [])[:8]]
    if rec:
        sec.append(("TEXT", "Letzte Aenderungen auf GitHub:"))
        for c in rec:
            sec.append(("TEXT", f"  {c['zeit']}  {c['text']}"))


def report_text(st, errors=None, alle=False):
    """Textbericht fuer CLI/GUI ('--github')."""
    lines = [f"=== GITHUB-PRUEFUNG (Stand {st.get('stand')}) ==="]
    for e in errors or []:
        lines.append(f"[WARNUNG ] {e}")
    if not st.get("repos"):
        lines.append("Keine Repos gefunden. Bei privaten Repos: Token (nur Lesezugriff) in den Einstellungen hinterlegen.")
    for fn, e in sorted(st.get("repos", {}).items()):
        kind = "Plugin" if e.get("plugin") else (e.get("lang") or "Repo")
        lines.append(f"\n{fn}  [{kind}{', privat' if e.get('private') else ''}]  Commit {e.get('sha', '')[:7]} {e.get('last_date', '')[:10]}: {e.get('last_msg', '')}")
        if e.get("plugin"):
            lines.append(f"    Plugin {e.get('name')} v{e.get('version')}  main={e.get('main')}  api-version={e.get('api') or '-'}  ({len(e.get('classes', {}))} Klassen geprueft)")
            for f in sorted(e.get("findings", []), key=lambda f: (f["sev"] != "WARNUNG", f["datei"])):
                if alle or f["sev"] == "WARNUNG":
                    lines.append(f"    [{f['sev']:7}] {f['datei']}:{f['zeile']}{' [NEU]' if f.get('neu') else ''}  {f['text']}")
    if st.get("changes"):
        lines.append("\n--- Aenderungen ---")
        lines += [f"{c['zeit']}  {c['text']}" for c in st["changes"][:20]]
    return "\n".join(lines)


def run_headless(get=None):
    """Fuer Aufgabenplanung/Hintergrund: pruefen, Zustand speichern, Zeile ins Protokoll schreiben."""
    st, ch, er = check(get=get)
    save_state(st)
    line = time.strftime("%Y-%m-%d %H:%M") + f" | {len(st.get('repos', {}))} Repos, {len(ch)} Aenderung(en)"
    line += "".join("\n    " + c for c in ch) + "".join("\n    FEHLER " + e for e in er)
    try:
        log = os.path.join(data_dir(), "github_protokoll.txt")
        old = open(log, encoding="utf-8").read()[-20000:] if os.path.exists(log) else ""
        with open(log, "w", encoding="utf-8") as f:
            f.write(old + line + "\n")
    except Exception:
        pass
    return st, ch, er
