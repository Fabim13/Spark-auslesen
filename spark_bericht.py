"""Druckfertiger HTML-Bericht (mit Diagrammen). In jedem Browser per 'Drucken -> Als PDF speichern' ein PDF."""
import html
import time

E = html.escape
CSS = """
body{font:14px/1.5 "Segoe UI",system-ui,sans-serif;color:#1c2333;max-width:900px;margin:24px auto;padding:0 18px}
h1{font-size:24px;margin:0}h2{font-size:16px;margin:22px 0 8px;border-bottom:1px solid #d5dbe8;padding-bottom:4px}
.sub{color:#667;font-size:13px}.kpis{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
.k{flex:1;min-width:130px;border:1px solid #d5dbe8;border-radius:8px;padding:8px 12px}.k small{color:#667;display:block}.k b{font-size:22px}
.k.KRITISCH b{color:#c0392b}.k.WARNUNG b{color:#b7791f}.k.OK b{color:#1e8449}
.verdict{border-radius:8px;padding:12px 14px;margin:10px 0;font-size:15px;border:1px solid #d5dbe8}
.verdict.KRITISCH{background:#fdecea;border-color:#e6a8a1}.verdict.WARNUNG{background:#fff6e0;border-color:#e6cf8f}.verdict.OK{background:#e8f6ee;border-color:#9fd3b3}
.it{margin:6px 0;padding-left:8px;border-left:3px solid #ccd}.it.KRITISCH{border-color:#c0392b}.it.WARNUNG{border-color:#d4a017}.it.OK{border-color:#27ae60}
.b{display:inline-block;font-size:11px;font-weight:700;border-radius:99px;padding:0 8px;margin-right:6px;background:#eef}
.b.KRITISCH{background:#fadbd8;color:#a93226}.b.WARNUNG{background:#fdebd0;color:#9a6700}.b.OK{background:#d5f5e3;color:#1e8449}
.fix{background:#f1f8f4;border-left:3px solid #27ae60;margin:4px 0 8px 12px;padding:6px 10px;font-size:13px}.fix .o{color:#8a5a00}
pre{background:#f4f6fb;padding:8px;border-radius:6px;white-space:pre-wrap;font-size:12px;margin:2px 0}
details{margin:6px 0}summary{cursor:pointer;font-weight:600}.charts{display:flex;gap:10px;flex-wrap:wrap}
button{margin:10px 0;padding:6px 14px}@media print{button{display:none}details{display:block}details>*{display:block}}
"""


def _chart(points, key, label, color, fixed_max=None, W=280, H=110):
    nums = [p[key] for p in points if p.get(key) is not None]
    if len(points) < 2 or not nums:
        return ""
    mn, mx = min(nums), max(nums)
    if fixed_max is not None:
        mx = max(mx, fixed_max)
    mn = min(mn, 15) if key == "tps" else min(mn, 0)
    if mx == mn:
        mx = mn + 1
    L, R, T, B, n = 30, 6, 6, 16, len(points)

    def X(i):
        return L + i * (W - L - R) / (n - 1)

    def Y(v):
        return T + (H - T - B) * (1 - (v - mn) / (mx - mn))
    pts = " ".join(f"{X(i):.1f},{Y(p[key]):.1f}" for i, p in enumerate(points) if p.get(key) is not None)
    g = (f'<text x="2" y="{T + 8}" font-size="9" fill="#667">{mx:.0f}</text><text x="2" y="{H - B}" font-size="9" fill="#667">{mn:.0f}</text>'
         f'<line x1="{L}" y1="{H - B}" x2="{W - R}" y2="{H - B}" stroke="#ccd"/><polyline fill="none" stroke="{color}" stroke-width="2" points="{pts}"/>')
    return (f'<div><div class="sub">{E(label)}</div><svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{g}'
            f'<text x="{L}" y="{H - 3}" font-size="9" fill="#667">{E(str(points[0]["zeit"])[5:10])}</text>'
            f'<text x="{W - R}" y="{H - 3}" text-anchor="end" font-size="9" fill="#667">{E(str(points[-1]["zeit"])[5:10])}</text></svg></div>')


def bericht(d, verlauf=None, titel="Spark-Auswertung", server="", version=""):
    """d = Api.last_structured(); verlauf = history_data()['punkte']."""
    o = [f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><title>{E(titel)}</title><style>{CSS}</style></head><body>",
         f"<h1>{E(titel)}</h1><div class='sub'>{E(server)} · erstellt {time.strftime('%Y-%m-%d %H:%M')} · Spark Auslesen {E(version)}</div>",
         "<button onclick='window.print()'>Drucken / Als PDF speichern</button>"]
    if d.get("head"):
        o.append("<pre>" + E("\n".join(d["head"])) + "</pre>")
    if d.get("kpis"):
        o.append("<div class='kpis'>" + "".join(
            f"<div class='k {E(k['lvl'])}'><small>{E(k['label'])}</small><b>{E(k['value'])}</b><small>{E(k.get('sub') or '')}</small></div>" for k in d["kpis"]) + "</div>")
    secs = d["sections"]
    for s in secs:
        if s["title"] == "Gesamturteil" and s["items"]:
            it = s["items"][0]
            o.append(f"<div class='verdict {E(it[0]) if it[0] != 'TEXT' else ''}'>{E(it[1])}</div>")
    if verlauf and len(verlauf) >= 2:
        o.append("<h2>Verlauf</h2><div class='charts'>" + _chart(verlauf, "tps", "TPS (Ziel 20)", "#27ae60", 20)
                 + _chart(verlauf, "mspt", "MSPT in ms (Limit 50)", "#d4a017") + _chart(verlauf, "heap", "Heap in %", "#2e86c1") + "</div>")
    for s in secs:
        if s["title"].startswith("Top-Massnahmen"):
            o.append("<h2>Wichtigste Maßnahmen</h2>" + "".join(f"<div class='it'>{E(i[1])}</div>" for i in s["items"]))
    probs = [(s["title"], i) for s in secs if s["title"] != "Gesamturteil" and not s["title"].startswith(("Top-Massnahmen", "Empfehlungen"))
             for i in s["items"] if i[0] in ("KRITISCH", "WARNUNG")]
    probs.sort(key=lambda x: 0 if x[1][0] == "KRITISCH" else 1)
    o.append(f"<h2>Probleme ({len(probs)})</h2>")
    for _, i in probs:
        o.append(f"<div class='it {E(i[0])}'><span class='b {E(i[0])}'>{E(i[0])}</span>{E(i[1])}</div>")
        for f in i[2] if len(i) > 2 else []:
            o.append(f"<div class='fix'>💡 {E(f['was'])}" + (f"<div class='o'>📍 {E(f['ort'])}</div>" if f.get("ort") else "") +
                     (f"<pre>{E(f['kopie'])}</pre>" if f.get("kopie") else "") + "</div>")
    o.append("<h2>Alle Details</h2>")
    for s in secs:
        if s["title"] == "Gesamturteil" or not s["items"]:
            continue
        o.append(f"<details><summary>{E(s['title'])}</summary>")
        for i in s["items"]:
            if i[0] in ("KRITISCH", "WARNUNG", "OK"):
                o.append(f"<div class='it {E(i[0])}'><span class='b {E(i[0])}'>{E(i[0])}</span>{E(i[1])}</div>")
            else:
                o.append(f"<pre>{E(i[1])}</pre>")
        o.append("</details>")
    o.append("</body></html>")
    return "\n".join(o)
