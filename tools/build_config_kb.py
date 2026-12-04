#!/usr/bin/env python3
"""Baut paper_config_kb.json aus den PaperMC-Doku-Seiten (Markdown-Export).

    python3 tools/build_config_kb.py world.md global.md spigot.md  -> ../paper_config_kb.json

Quellen (Stand Dez 2026, Paper 26.x):
  https://docs.papermc.io/paper/reference/world-configuration/   -> paper-world-defaults
  https://docs.papermc.io/paper/reference/global-configuration/  -> paper-global
  https://docs.papermc.io/paper/reference/spigot-configuration/  -> spigot
bukkit.yml und server.properties stehen von Hand (deutsch) in tools/manual_kb.py.
"""
import json
import os
import re
import sys

OPT = re.compile(r"^(?P<name>[^\s:\[\]]+): ?(?P<val>.*?) ?\[#\]\((?P<url>[^)#]*)#(?P<anchor>[^)]+)\)\s*$")


def clean(t):
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)          # Links -> Text
    t = t.replace("\\_", "_").replace("\\-", "-").replace("\\*", "*").replace("\\#", "#")
    return re.sub(r"\s+", " ", t).strip()


def parse(md):
    lines = md.splitlines()
    entries, stack, i = [], [], 0
    while i < len(lines):
        m = OPT.match(lines[i].strip())
        if not m:
            i += 1
            continue
        name, val, anchor = clean(m["name"]), m["val"].strip(), m["anchor"]
        j = i + 1
        body = []
        while j < len(lines) and not OPT.match(lines[j].strip()) and not lines[j].startswith("Copyright"):
            body.append(lines[j]); j += 1
        body = [b for b in body if b.strip()]
        items = [clean(b)[2:].strip() for b in body if b.strip().startswith(("\\- ", "- "))]
        prose = [clean(b) for b in body if not b.strip().startswith(("\\- ", "- "))]
        while stack and not anchor.startswith(stack[-1][0] + "_"):
            stack.pop()
        path = ".".join([s[1] for s in stack] + [name])
        nxt = OPT.match(lines[j].strip()) if j < len(lines) else None
        is_group = bool(nxt and nxt["anchor"].startswith(anchor + "_") and val == "" and not items)
        if is_group:
            stack.append((anchor, name))
            if prose:  # Gruppen mit eigener Beschreibung bleiben durchsuchbar
                entries.append({"path": path, "default": "", "desc": " ".join(prose)[:900], "gruppe": True})
        else:
            default = val
            if items:
                bold = re.match(r"\*\*([^*]+)\*\*", items[0])
                default = bold.group(1) if bold else ", ".join(items)
            entries.append({"path": path, "default": default, "desc": " ".join(prose)[:900]})
        i = j
    return entries


def main(world, glob, spigot, out):
    kb = {}
    kb["paper-world-defaults"] = {e["path"]: e for e in parse(open(world, encoding="utf-8").read())}
    kb["paper-global"] = {e["path"]: e for e in parse(open(glob, encoding="utf-8").read())}
    sp = parse(open(spigot, encoding="utf-8").read())
    kb["spigot"] = {}
    for e in sp:
        p = re.sub(r"^world-settings\.(default|<world>)\.", "", e["path"])
        e["path"] = p
        kb["spigot"][p] = e
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import manual_kb
    for fid, rows in manual_kb.MANUAL.items():
        kb[fid] = {p: {"path": p, "default": d, "desc": t} for p, d, t in rows}
    for fid in kb:
        for e in kb[fid].values():
            e.pop("path", None)
    with open(out, "w", encoding="utf-8") as f:
        de = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "de_beschreibungen.json"), encoding="utf-8"))
        for _f, _e in kb.items():  # englische Doku-Texte -> deutsche Uebersetzung
            for _v in _e.values():
                _v["desc"] = de.get(_v.get("desc"), _v.get("desc"))
        json.dump({"stand": "2026-12 (Paper 26.x)", "dateien": kb}, f, ensure_ascii=False, separators=(",", ":"))
    for fid, d in kb.items():
        print(fid, len(d))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    main(*sys.argv[1:4], os.path.join(here, "..", "paper_config_kb.json"))
