"""Chunk-Auswertung: Claims des Plugins ChunkClaim (claims.yml) mit der Chunk-Last des Plugins SparkAuslesenAgent (chunks.json) verknuepfen."""
import json
import re
import time

CLAIMS_PFAD = "plugins/ChunkClaim/claims.yml"
CHUNKS_PFAD = "plugins/SparkAuslesenAgent/chunks.json"


def _wert(t):
    t = t.strip()
    if len(t) >= 2 and t[0] == "'" and t[-1] == "'":
        return t[1:-1].replace("''", "'")
    if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
        try:
            return json.loads(t)
        except ValueError:
            return t[1:-1]
    return t


def _schluessel(t):
    return str(_wert(t))


def yaml_einfach(text):
    """Minimaler Parser fuer die von Bukkit geschriebene claims.yml (verschachtelte Abbildungen; Listen werden ignoriert)."""
    root = {}
    stack = [(-1, root)]
    for roh in (text or "").splitlines():
        if not roh.strip() or roh.lstrip().startswith("#") or roh.lstrip().startswith("- "):
            continue
        einr = len(roh) - len(roh.lstrip(" "))
        m = re.match(r"^(\s*)((?:'(?:[^']|'')*'|\"(?:[^\"\\]|\\.)*\"|[^:'\"][^:]*?))\s*:(?:\s+(.*))?$", roh.rstrip())
        if not m:
            continue
        while stack and stack[-1][0] >= einr:
            stack.pop()
        if not stack:
            stack = [(-1, root)]
        key, rest = _schluessel(m.group(2)), m.group(3)
        if rest is None or rest == "" or rest.startswith("#"):
            d = {}
            stack[-1][1][key] = d
            stack.append((einr, d))
        else:
            stack[-1][1][key] = _wert(rest)
    return root


def _chunks(sec):
    out = []
    for c in (sec.get("chunks") or {}).values():
        if not isinstance(c, dict):
            continue
        try:
            out.append((str(c.get("world", "")), int(c.get("x")), int(c.get("z"))))
        except (TypeError, ValueError):
            continue
    return out


def claims_parsen(text):
    """claims.yml -> Liste der Spieler mit Claims: [{uuid, name, chunks, zonen:[{name, chunks:[(welt,x,z)]}]}] (nach Chunk-Anzahl absteigend)."""
    d = yaml_einfach(text)
    spieler = []
    for uid, sec in (d.get("profiles") or {}).items():
        if not isinstance(sec, dict):
            continue
        zonen, name = [], ""
        zs = sec.get("zones")
        if isinstance(zs, dict):
            for z in zs.values():
                if not isinstance(z, dict):
                    continue
                ch = _chunks(z)
                if ch:
                    zonen.append({"name": str(z.get("name", "Claim")), "chunks": ch})
                name = name or str(z.get("alias") or "")
        else:
            ch = _chunks(sec)
            if ch:
                zonen.append({"name": str(sec.get("name", "Claim")), "chunks": ch})
            name = str(sec.get("alias") or "")
        n = sum(len(z["chunks"]) for z in zonen)
        if n:
            spieler.append({"uuid": str(uid), "name": name or str(uid)[:8], "chunks": n, "zonen": zonen})
    spieler.sort(key=lambda s: (-s["chunks"], s["name"].lower()))
    return spieler


def last_parsen(text):
    """chunks.json -> {"t": ms, "gesamt": n, "chunks": {"welt cx cz": [e, tiles, hoppers, last%, typen]}} oder None."""
    try:
        d = json.loads(text)
    except (TypeError, ValueError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("chunks"), dict) else None


def gebiet(spieler, last):
    """Claims eines Spielers mit Last je Chunk. Reihenfolge: Zone fuer Zone."""
    ch = (last or {}).get("chunks") or {}
    liste, summe = [], 0.0
    for z in spieler["zonen"]:
        for welt, x, zz in z["chunks"]:
            v = ch.get(f"{welt} {x} {zz}")
            e, t, h, l, typ = (v + [0, 0, 0, 0, ""])[:5] if v else (0, 0, 0, 0.0, "")
            summe += l
            liste.append({"zone": z["name"], "welt": welt, "x": x, "z": zz, "bx": x * 16 + 8, "bz": zz * 16 + 8,
                          "e": e, "t": t, "h": h, "l": l, "typen": typ, "gemessen": bool(v)})
    return {"name": spieler["name"], "uuid": spieler["uuid"], "chunks": liste, "summe": round(summe, 2),
            "alter_s": int(time.time() - (last or {}).get("t", 0) / 1000.0) if last and last.get("t") else None}
