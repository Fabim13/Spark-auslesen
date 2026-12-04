"""Eigene Plugins auf GitHub: regelmaessig auf Aenderungen pruefen und mit dem Profil auswerten.

- Repos eines/mehrerer Konten (Standard: Fabim13) per GitHub-API; mit Token auch private Repos.
- Aenderungen seit der letzten Pruefung (neue Commits, Versionswechsel, neue/entfernte Repos).
- Zuordnung Profil <-> Repo ueber Klassennamen (class_sources) bzw. plugin.yml-Namen.
- Heisse Methoden des Profils werden mit dem Quelltext (Zeile) aus dem Repo angezeigt.
- Statische Pruefung der Java-Quellen auf bekannte Lag-Muster (Heuristik).
Netzwerk laeuft ueber _get(), in Tests ersetzbar. Der Token wird nur an api.github.com gesendet.
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com/"
UA = {"User-Agent": "spark-auslesen/3.0", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
DEFAULTS = {"owners": ["Fabim13"], "token": "", "interval_h": 6, "autoren": ["fabi", "fabim13", "newblockorder", "flonbo", "nbo"]}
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
def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(os.path.join(data_dir(), "einstellungen.json"), encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    if os.environ.get("GITHUB_TOKEN") and not s.get("token"):
        s["token"] = os.environ["GITHUB_TOKEN"]
    if isinstance(s["owners"], str):
        s["owners"] = [x.strip() for x in re.split(r"[,; ]+", s["owners"]) if x.strip()]
    return s


def save_settings(**kw):
    s = load_settings()
    for k, v in kw.items():
        if v is not None:
            s[k] = v
    s.pop("_", None)
    with open(os.path.join(data_dir(), "einstellungen.json"), "w", encoding="utf-8") as f:
        json.dump({k: s[k] for k in DEFAULTS}, f, ensure_ascii=False, indent=1)
    return s


def state_path():
    return os.path.join(data_dir(), "github_zustand.json")


def load_state():
    try:
        with open(state_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"repos": {}, "changes": [], "unread": 0, "stand": None}


def save_state(st):
    with open(state_path(), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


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
                y = sorted(ymls, key=lambda t: ("main" not in t["path"], len(t["path"])))[0]
                meta = parse_plugin_yml(get(f"repos/{fn}/contents/{urllib.parse.quote(y['path'])}?ref={sha}", token, raw=True))
                entry.update({"name": meta.get("name") or r["name"], "version": meta.get("version", "?"), "main": meta.get("main", ""),
                              "api": meta.get("api-version", "")})
                if prev.get("version") and prev["version"] != entry["version"]:
                    changes.append(f"{fn}: Version {prev['version']} -> {entry['version']}.")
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


def match_repos(st, sd, md):
    """Ordnet Profil-Plugins (Quellen) den Repos zu. Rueckgabe: {plugin_name: repo_fullname}."""
    cs = (sd or {}).get("class_sources") or {}
    names = [(v.get("name") or k) for k, v in (md.get("sources") or {}).items() if not v.get("builtin")]
    res = {}
    for fn, e in st.get("repos", {}).items():
        if not e.get("plugin"):
            continue
        for plug in names:
            if norm(plug) == norm(e.get("name")) or norm(plug) == norm(fn.split("/")[-1]):
                res[plug] = fn
        if fn not in res.values():  # ueber Klassen
            hit = {cs[c] for c in cs if c in e.get("classes", {})}
            for p in hit:
                res.setdefault(p, fn)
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
    for plug, fn in sorted(mp.items()):
        e = st["repos"][fn]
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
        fnd = sorted(e.get("findings", []), key=lambda f: (f["sev"] != "WARNUNG", not f.get("neu")))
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
