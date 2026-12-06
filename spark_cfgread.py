"""Liest die Server-Konfiguration (server.properties, bukkit.yml, spigot.yml, config/paper-*.yml) direkt aus den Dateien.
Kleiner YAML-Leser ohne Fremdbibliothek; merkt sich zu jedem Schluessel die Zeilennummer."""
import json
import re

DATEIEN = ["server.properties", "bukkit.yml", "spigot.yml", "config/paper-global.yml", "config/paper-world-defaults.yml"]


def _skalar(s):
    s = s.strip()
    if s == "" or s in ("~", "null", "Null", "NULL"):
        return None
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if re.fullmatch(r"[-+]?\d+", s):
        return int(s)
    if re.fullmatch(r"[-+]?\d*\.\d+(e[-+]?\d+)?", s, re.I):
        return float(s)
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_skalar(x) for x in re.split(r"\s*,\s*", inner)] if inner else []
    if s == "{}":
        return {}
    return s


def _ohne_kommentar(z):
    q = None
    for i, c in enumerate(z):
        if q:
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == "#" and (i == 0 or z[i - 1] in " \t"):
            return z[:i]
    return z


def parse_properties(text):
    """-> (dict, {key: zeilennummer})"""
    d, zl = {}, {}
    for n, raw in enumerate(text.splitlines(), 1):
        z = raw.strip()
        if not z or z.startswith(("#", "!")) or "=" not in z:
            continue
        k, v = z.split("=", 1)
        d[k.strip()] = _skalar(v) if v.strip() != "" else ""
        zl[k.strip()] = n
    return d, zl


def parse_yaml(text):
    """-> (verschachteltes dict, {punkt.pfad: zeilennummer}). Unterstuetzt Maps, Listen, Kommentare, Anfuehrungszeichen."""
    root, zl = {}, {}
    stack = [(-1, root, "")]   # (einrueckung, container, pfad)
    letzter_schluessel = None  # (einrueckung, container, key, pfad) fuer Listen unter einem Schluessel
    for n, raw in enumerate(text.splitlines(), 1):
        z = _ohne_kommentar(raw).rstrip()
        if not z.strip() or z.strip() in ("---", "..."):
            continue
        ein = len(z) - len(z.lstrip(" "))
        s = z.strip()
        if s.startswith("- ") or s == "-":
            if letzter_schluessel and letzter_schluessel[0] <= ein:
                _, cont, key, _p = letzter_schluessel
                if not isinstance(cont.get(key), list):
                    cont[key] = []
                cont[key].append(_skalar(s[1:]))
            continue
        m = re.match(r"""^("[^"]*"|'[^']*'|[^:]+?)\s*:(?:\s+(.*))?$""", s)
        if not m:
            continue
        key = _skalar(m.group(1)) if m.group(1)[0] in "\"'" else m.group(1).strip()
        key = str(key)
        val = m.group(2)
        while stack and stack[-1][0] >= ein:
            stack.pop()
        cont, base = stack[-1][1], stack[-1][2]
        pfad = f"{base}.{key}" if base else key
        zl[pfad] = n
        if val is None or val.strip() == "" or val.strip().startswith(("&", "!!")) and len(val.split()) == 1:
            cont[key] = {}
            stack.append((ein, cont[key], pfad))
            letzter_schluessel = (ein, cont, key, pfad)
        else:
            cont[key] = _skalar(val)
            letzter_schluessel = None
    # leere Maps, die eigentlich Listen/leer sind, bleiben {} (harmlos)
    return root, zl


def _fid(rel):
    import spark_config
    return spark_config._classify(rel)[0]


def parse_alle(texte):
    """texte: {relativer_dateiname: inhalt} -> (server_configurations fuer spark_config.Cfg, {(fid, pfad): zeile})"""
    sc, zeilen = {}, {}
    for rel, text in texte.items():
        if not text:
            continue
        if rel.endswith(".properties"):
            d, zl = parse_properties(text)
        else:
            d, zl = parse_yaml(text)
        sc[rel] = json.dumps(d)
        fid = _fid(rel)
        for p, n in zl.items():
            if fid == "spigot":
                m = re.match(r"world-settings\.default\.(.*)$", p)
                if m:
                    zeilen[(fid, m.group(1))] = n
                    continue
            zeilen[(fid, p)] = n
    return sc, zeilen


def aus_crafty(cl):
    """Liest die Konfig-Dateien ueber die Crafty-API. -> (texte, info, fehler[])"""
    info = cl.server_info()
    basis = (info.get("path") or "").rstrip("/\\")
    texte, fehler = {}, []
    for rel in DATEIEN:
        try:
            t = cl.read_file(f"{basis}/{rel}")
            if t:
                texte[rel] = t
        except Exception as e:
            fehler.append(f"{rel}: {e}")
    return texte, info, fehler


def vm_args(info):
    """Java-Parameter aus dem Crafty-Startbefehl (alles vor -jar)."""
    cmd = (info or {}).get("execution_command") or ""
    return cmd.split(" -jar")[0].partition(" ")[2].strip() if "-jar" in cmd else ""
