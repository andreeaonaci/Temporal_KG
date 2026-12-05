"""Editable draw.io system figure: pipeline overview + worked example of the gated verification module.

Run: python3 paper/system_diagram_drawio.py  ->  paper/system_diagram.drawio
Stages and panels are containers (drag one, its contents follow). Regenerating overwrites manual edits.
"""
from pathlib import Path
from xml.sax.saxutils import escape

# ───────────────────────────── palette (matches system_diagram.py) ─────────────────────────────
K, G, LG = "#000000", "#8c8c8c", "#e0e0e0"
ACC, ACC_BG = "#1f4e8c", "#e8eef7"
RED, GRN, AMB = "#b42318", "#1e7b3c", "#c7840f"
PER, ORG, GPE, EVT = "#4c78a8", "#e8a33d", "#54a24b", "#b279a2"   # entity / event span colours
FONT = "fontFamily=Times New Roman;"

cells: list[str] = []
_n = [0]
_origin: dict[str, tuple[float, float]] = {"1": (0.0, 0.0)}


def _id() -> str:
    _n[0] += 1
    return f"c{_n[0]}"


def _rel(parent, x, y):
    ox, oy = _origin[parent]
    return x - ox, y - oy


def V(x, y, w, h, style, value="", parent="1", container=False):
    """Vertex at ABSOLUTE page coords; converted to parent-relative."""
    i = _id()
    rx, ry = _rel(parent, x, y)
    if container:
        style += "container=1;collapsible=0;recursiveResize=0;"
        _origin[i] = (x, y)
    cells.append(
        f'<mxCell id="{i}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" vertex="1" parent="{parent}">'
        f'<mxGeometry x="{rx:.1f}" y="{ry:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
    return i


def E(pts, color=K, w=1.2, arrow=True, dash=False, parent="1", src=None, tgt=None, curved=False,
      end="block", size=6, extra=""):
    """Edge through absolute points pts[0] .. pts[-1]; optional src/tgt cell ids."""
    i = _id()
    st = (f"endArrow={end if arrow else 'none'};endFill=1;endSize={size};html=1;rounded=0;"
          f"strokeColor={color};strokeWidth={w};" + ("dashed=1;" if dash else "") +
          ("curved=1;" if curved else "") + extra)
    rp = [_rel(parent, *p) for p in pts]
    mid = "".join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in rp[1:-1])
    s_t = (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
    cells.append(
        f'<mxCell id="{i}" style="{st}" edge="1" parent="{parent}"{s_t}><mxGeometry relative="1" as="geometry">'
        f'<mxPoint x="{rp[0][0]:.1f}" y="{rp[0][1]:.1f}" as="sourcePoint"/>'
        f'<mxPoint x="{rp[-1][0]:.1f}" y="{rp[-1][1]:.1f}" as="targetPoint"/>'
        + (f'<Array as="points">{mid}</Array>' if mid else "") + "</mxGeometry></mxCell>")
    return i


def T(x, y, s, size=13, color=K, bold=False, italic=False, w=None, h=20, parent="1", align="center", wrap=False):
    w = w or max(20, len(s) * size * 0.55)
    st = (("whiteSpace=wrap;" if wrap else "") + f"text;html=1;align={align};verticalAlign=middle;strokeColor=none;fillColor=none;{FONT}"
          f"fontSize={size};fontColor={color};" + ("fontStyle=%d;" % ((1 if bold else 0) | (2 if italic else 0))))
    xx = x - w / 2 if align == "center" else x
    return V(xx, y - h / 2, w, h, st, s, parent)


def rect(x, y, w, h, fc="#ffffff", ec=K, sw=1, parent="1", rounded=False, dash=False, value="", extra=""):
    st = (f"rounded={1 if rounded else 0};whiteSpace=wrap;html=1;fillColor={fc};strokeColor={ec};strokeWidth={sw};"
          + ("dashed=1;" if dash else "") + FONT + extra)
    return V(x, y, w, h, st, value, parent)


def ell(cx, cy, r, fc="#ffffff", ec=K, sw=1, parent="1", ry=None, dash=False, value="", extra=""):
    ry = ry or r
    st = (f"ellipse;whiteSpace=wrap;html=1;fillColor={fc};strokeColor={ec};strokeWidth={sw};"
          + ("dashed=1;" if dash else "") + FONT + extra)
    return V(cx - r, cy - ry, 2 * r, 2 * ry, st, value, parent)


def doc(x, y, w=34, h=42, lines=4, parent="1", fc="#ffffff", ec=K, value=""):
    i = V(x, y, w, h, f"shape=document;whiteSpace=wrap;html=1;boundedLbl=1;size=0.12;fillColor={fc};"
                      f"strokeColor={ec};{FONT}fontSize=11;fontStyle=1;", value, parent)
    if not value:
        for k in range(lines):
            E([(x + 6, y + 9 + k * 7), (x + w - 6 - (8 if k == lines - 1 else 0), y + 9 + k * 7)],
              color=G, w=1, arrow=False, parent=parent)
    return i


def check(cx, cy, size=18, parent="1", color=GRN):
    return T(cx, cy, "✓", size=size, color=color, bold=True, parent=parent, w=size + 4, h=size + 4)


def cross(cx, cy, size=18, parent="1", color=RED):
    return T(cx, cy, "✗", size=size, color=color, bold=True, parent=parent, w=size + 4, h=size + 4)


def badge(cx, cy, kind, r=11, parent="1"):
    col = {"ok": GRN, "q": G, "bad": RED, "warn": AMB}[kind]
    glyph = {"ok": "✓", "q": "?", "bad": "✗", "warn": "!"}[kind]
    return ell(cx, cy, r, fc="#ffffff", ec=col, sw=1.6, parent=parent, value=glyph,
               extra=f"fontColor={col};fontStyle=1;fontSize={int(r * 1.3)};")


def etype(cx, cy, kind, s=11, fc="#ffffff", ec=K, parent="1", sw=1):
    """Event-type glyph: circle=diplomatic, triangle=trade, square=investment, hexagon=technology."""
    base = f"whiteSpace=wrap;html=1;fillColor={fc};strokeColor={ec};strokeWidth={sw};"
    shape = {"dip": "ellipse;", "trade": "triangle;direction=north;", "inv": "",
             "tech": "shape=hexagon;perimeter=hexagonPerimeter2;size=0.25;"}[kind]
    return V(cx - s / 2, cy - s / 2, s, s, shape + base, "", parent)


def bar(x, y, w, h, fc, parent="1"):
    return rect(x, y, w, h, fc=fc, ec="none", parent=parent)


def span_sentence(x, y, w, spans, parent="1", h=10):
    """Grey sentence line with coloured spans: spans = [(a,b,colour)] in fractions of w."""
    E([(x, y + h + 3), (x + w, y + h + 3)], color=G, w=1, arrow=False, parent=parent)
    for a, b, c in spans:
        bar(x + a * w, y, (b - a) * w, h, c, parent=parent)


# ═════════════════════════════ TOP: pipeline in three phases ═════════════════════════════
W_PAGE = 1900
BW, BH, BG = 122, 118, 20           # box width/height, gap between boxes
PPAD, PGAP = 14, 40                 # phase padding, gap between phases
PH_Y, BOX_Y = 18, 52
phases = [
    ("Ingestion", [
        ("globe", "Sources", "GDELT DOC · GKG<br>(BigQuery) · RSS"),
        ("scrape", "Scrape", "trafilatura<br>full article text"),
        ("dedup", "Deduplicate", "URL + content<br>hash"),
        ("mt", "Translate", "lang-ID →<br>NLLB-200 → EN"),
        ("funnel", "Relevance", "CN ∧ RO dyad,<br>sports excluded"),
    ], "articles: English full text, China–Romania only"),
    ("Knowledge extraction", [
        ("ner", "Entities", "spaCy NER<br>+ gazetteer"),
        ("rel", "Events, relations", "dependency triggers<br>+ DeepKE"),
        ("clock", "Time", "HeidelTime<br>TIMEX3 → interval"),
        ("tree", "Ontology", "event types,<br>CAMEO mapping"),
    ], "claims  c = ⟨ s, t, I, d ⟩ :  sentence, event type, interval, domain"),
    ("Verification &amp; storage", [
        ("gates", "Gated verification", "5 stages,<br>demote-only"),
        ("kg", "Temporal KG", "Neo4j: Article,<br>Entity, Event"),
        ("query", "Queries", "CQ1–CQ5,<br>veracity reports"),
    ], "verdict per claim group + time-stamped edges"),
]
widths = [2 * PPAD + len(b) * BW + (len(b) - 1) * BG for _, b, _ in phases]
x = (W_PAGE - sum(widths) - 2 * PGAP) / 2
PH_H = 236
boxes, box_xy, phase_ids = [], [], []
for (pname, blist, out_txt), pw in zip(phases, widths):
    novel = pname.startswith("Verification")
    fr = V(x, PH_Y, pw, PH_H, "rounded=1;arcSize=4;whiteSpace=wrap;html=1;fillColor=#fbfbfb;strokeColor=#9a9a9a;"
                              "dashed=1;dashPattern=6 3;", "", container=True)
    phase_ids.append(fr)
    T(x + 12, PH_Y + 17, pname.upper(), size=13, bold=True, color="#555555", parent=fr, align="left", w=pw - 20)
    for k, (icon, title, subtitle) in enumerate(blist):
        bx = x + PPAD + k * (BW + BG)
        is_gate = icon == "gates"
        b = V(bx, BOX_Y, BW, BH, f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor={ACC_BG if is_gate else '#ffffff'};"
                                 f"strokeColor={ACC if is_gate else '#555555'};strokeWidth={2.2 if is_gate else 1};",
              "", parent=fr, container=True)
        boxes.append(b); box_xy.append((bx, icon))
        T(bx + BW / 2, BOX_Y + 64, title, size=13, bold=True, color=ACC if is_gate else K, parent=b, w=BW - 4, wrap=True)
        T(bx + BW / 2, BOX_Y + 95, subtitle, size=11, color="#555555", parent=b, w=BW - 6, h=32)
    # phase output: the data that leaves this phase
    rect(x + PPAD, PH_Y + 182, pw - 2 * PPAD, 38, fc="#ffffff", ec="#9a9a9a", parent=fr, rounded=True,
         value=f"<i>{out_txt}</i>", extra="arcSize=30;fontSize=13;fontColor=#333333;")
    T(x + PPAD + 10, PH_Y + 201, "▸", size=13, color=G, parent=fr, w=12)
    x += pw + PGAP

for a, b in zip(boxes, boxes[1:]):
    cells.append(
        f'<mxCell id="{_id()}" style="endArrow=block;endFill=1;endSize=5;html=1;strokeWidth=1.4;strokeColor={K};'
        f'exitX=1;exitY=0.5;entryX=0;entryY=0.5;" edge="1" parent="1" source="{a}" target="{b}">'
        f'<mxGeometry relative="1" as="geometry"/></mxCell>')


# ---- box icons (top 50 px of each box)
def icon(kind, bx):
    cx, cy, p = bx + BW / 2, BOX_Y + 28, "1"
    p = boxes[[k for k, (xx, _) in enumerate(box_xy) if xx == bx][0]]
    if kind == "globe":
        ell(cx, cy, 18, parent=p, sw=1.2); ell(cx, cy, 8, ry=18, parent=p, fc="none")
        E([(cx - 18, cy), (cx + 18, cy)], arrow=False, w=0.8, parent=p)
    elif kind == "scrape":
        rect(cx - 30, cy - 17, 26, 32, parent=p, value="&lt;/&gt;", extra="fontSize=9;fontStyle=1;")
        E([(cx - 2, cy), (cx + 8, cy)], parent=p, size=4)
        doc(cx + 10, cy - 17, w=24, h=32, lines=3, parent=p)
    elif kind == "dedup":
        doc(cx - 32, cy - 18, w=22, h=28, lines=3, parent=p); doc(cx - 26, cy - 12, w=22, h=28, lines=3, parent=p)
        E([(cx - 1, cy), (cx + 9, cy)], parent=p, size=4)
        doc(cx + 12, cy - 14, w=22, h=28, lines=3, parent=p)
    elif kind == "mt":
        rect(cx - 34, cy - 14, 28, 26, fc=LG, ec="none", parent=p, rounded=True, value="ro", extra="fontSize=12;")
        E([(cx - 4, cy - 1), (cx + 6, cy - 1)], parent=p, size=4)
        rect(cx + 8, cy - 14, 28, 26, fc=ACC, ec="none", parent=p, rounded=True, value="en",
             extra="fontSize=12;fontColor=#ffffff;fontStyle=1;")
    elif kind == "funnel":
        V(cx - 22, cy - 18, 44, 22, "shape=trapezoid;perimeter=trapezoidPerimeter;whiteSpace=wrap;html=1;flipV=1;size=0.3;"
                                    f"fillColor=#ffffff;strokeColor={K};", "", p)
        rect(cx - 5, cy + 4, 10, 14, parent=p)
    elif kind == "ner":
        for k, c in enumerate([PER, GPE, ORG]):
            bar(cx - 34 + k * 24, cy - 6, 20, 10, c, parent=p)
        E([(cx - 36, cy + 9), (cx + 36, cy + 9)], arrow=False, color=G, w=1, parent=p)
    elif kind == "rel":
        ell(cx - 24, cy, 9, fc=PER, ec=K, parent=p); ell(cx + 24, cy, 9, fc=GPE, ec=K, parent=p)
        E([(cx - 15, cy), (cx + 15, cy)], parent=p, size=4)
        V(cx - 6, cy - 16, 12, 12, f"rhombus;whiteSpace=wrap;html=1;fillColor={EVT};strokeColor=none;", "", p)
    elif kind == "clock":
        ell(cx - 14, cy, 15, parent=p, sw=1.2)
        E([(cx - 14, cy), (cx - 14, cy - 10)], arrow=False, w=1.4, parent=p)
        E([(cx - 14, cy), (cx - 6, cy + 4)], arrow=False, w=1.4, parent=p)
        bar(cx + 8, cy - 4, 28, 8, ACC, parent=p)
        E([(cx + 4, cy + 10), (cx + 40, cy + 10)], color=G, w=1, parent=p, size=4)
    elif kind == "tree":
        ell(cx, cy - 14, 5, fc=K, parent=p)
        for k, kd in enumerate(["dip", "trade", "inv", "tech"]):
            E([(cx, cy - 9), (cx - 30 + k * 20, cy + 8)], arrow=False, w=0.8, parent=p)
            etype(cx - 30 + k * 20, cy + 12, kd, s=10, parent=p)
    elif kind == "gates":
        E([(cx - 36, cy), (cx + 36, cy)], color=ACC, w=1.2, parent=p, size=4)
        for k in range(5):
            bar(cx - 30 + k * 13, cy - 14, 5, 28, ACC, parent=p)
    elif kind == "kg":
        pts = [(-24, -6), (0, -16), (22, -4), (-10, 14), (14, 14)]
        for a, b in [(0, 1), (1, 2), (0, 3), (3, 4), (2, 4), (1, 3)]:
            E([(cx + pts[a][0], cy + pts[a][1]), (cx + pts[b][0], cy + pts[b][1])], arrow=False, w=0.8, parent=p)
        for k, (dx, dy) in enumerate(pts):
            ell(cx + dx, cy + dy, 5, fc=ACC if k == 1 else "#ffffff", parent=p)
    elif kind == "query":
        ell(cx - 4, cy - 3, 13, parent=p, sw=2)
        E([(cx + 5, cy + 6), (cx + 17, cy + 18)], arrow=False, w=4, parent=p)


for bx, kind in box_xy:
    icon(kind, bx)

# ═════════════════════════════ BOTTOM: worked example through the gated module ═════════════════════════════
FY = PH_Y + PH_H + 46
gate_x = box_xy[[k for k, (_, kd) in enumerate(box_xy) if kd == "gates"][0]][0]
FX, FW, FH = 20, W_PAGE - 40, 572
V(FX, FY, FW, FH, f"rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor={ACC};strokeWidth=1.4;dashed=1;dashPattern=8 4;", "")
E([(gate_x, PH_Y + PH_H), (FX, FY)], color=ACC, w=1, dash=True, arrow=False)
E([(gate_x + BW, PH_Y + PH_H), (FX + FW, FY)], color=ACC, w=1, dash=True, arrow=False)
T(FX + 16, FY + 20, "Gated verification — illustrative group of four claims about one CN–RO trade agreement",
  size=14, bold=True, color=ACC, align="left", w=900)

# network colours for publishers: A and A' are two language editions of the same outlet
NET = {"A": ACC, "A′": ACC, "B": ORG, "C": GRN}
claims = [("c1", "A", "signed", "2 Mar"), ("c2", "A′", "signed", "2 Mar"),
          ("c3", "B", "ratified", "10 Feb"), ("c4", "C", "signed", "3 Mar")]

# ---- input column
IX, IY, IW = FX + 16, FY + 46, 196
inp = V(IX, IY, IW, 440, "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c8c8c8;", "", container=True)
T(IX + IW / 2, IY + 20, "Input: one claim group", size=14, bold=True, parent=inp, w=IW - 8)
T(IX + IW / 2, IY + 40, "event type <i>t</i> = TradeAgreement", size=12, color="#555555", parent=inp, w=IW - 8)
for k, (cid, pub, state, date) in enumerate(claims):
    cy = IY + 62 + k * 70
    rect(IX + 10, cy, IW - 20, 58, fc="#ffffff", ec="#9a9a9a", parent=inp, rounded=True, extra="arcSize=10;")
    rect(IX + 18, cy + 10, 26, 26, fc=NET[pub], ec="none", parent=inp, value=pub,
         extra="fontColor=#ffffff;fontStyle=1;fontSize=12;")
    T(IX + 31, cy + 46, cid, size=12, italic=True, color=G, parent=inp, w=24)
    etype(IX + 60, cy + 23, "trade", s=14, fc=ORG, parent=inp)
    T(IX + 74, cy + 18, f"“… was <b>{state}</b>”", size=13, parent=inp, align="left", w=108)
    T(IX + 74, cy + 40, f"{date} 2023", size=12, color="#555555", parent=inp, align="left", w=100)
T(IX + IW / 2, IY + 410, "A, A′ = two editions of one outlet", size=11, italic=True, color=G, parent=inp, w=IW - 8)

# ---- five stage panels
PX0 = IX + IW + 22
PWD, PGP = (FX + FW - 16 - PX0 - 4 * 18) / 5, 18
PY, PHT = IY, 440
spec = [
    ("Semantic merge", "all-MiniLM-L6-v2", "cos(<i>e</i><sub>a</sub>, <i>e</i><sub>b</sub>) ≥ 0.75,  same <i>t</i>",
     "ok", "1 group, 4 claims"),
    ("NLI disagreement", "nli-deberta-v3-xsmall", "max<sub>dir</sub> <i>P</i>(contra) ≥ 0.5,  cos ≥ 0.15",
     "warn", "3 candidate pairs (c3 vs. rest)"),
    ("Allen gate", "13 interval relations", "<i>R</i>(<i>I</i><sub>a</sub>, <i>I</i><sub>b</sub>) ∈ {&lt;, &gt;, m, mi} ⇒ evolution",
     "ok", "c3 &lt; c1, c2, c4 ⇒ evolution"),
    ("Lifecycle check", "zero-shot NLI → state", "(<i>q</i><sub>i</sub>, <i>q</i><sub>i+1</sub>) ∈ <i>E</i><sub>t</sub>",
     "bad", "ratified → signed ∉ <i>E</i><sub>t</sub> ⇒ violation"),
    ("Publisher networks", "domain → network map ν", "div(<i>G</i>) = |{ ν(<i>d</i>) : <i>c</i> ∈ <i>G</i> }|",
     "bad", "div = 3 (not 4) · contested"),
]
pan, px = [], []
for i, (title, model, rule, kind, outcome) in enumerate(spec):
    x0 = PX0 + i * (PWD + PGP)
    px.append(x0)
    p = V(x0, PY, PWD, PHT, "rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#c8c8c8;", "",
          container=True)
    pan.append(p)
    ell(x0 + 22, PY + 22, 12, fc=ACC, ec="none", parent=p, value=str(i + 1),
        extra="fontColor=#ffffff;fontStyle=1;fontSize=13;")
    T(x0 + 42, PY + 22, title, size=15, bold=True, parent=p, align="left", w=PWD - 50)
    rect(x0 + 12, PY + 42, PWD - 24, 20, fc="#f2f2f2", ec="none", parent=p, rounded=True, value=model,
         extra="arcSize=40;fontSize=11;fontColor=#555555;fontFamily=Courier New;")
    E([(x0 + 12, PY + 330), (x0 + PWD - 12, PY + 330)], arrow=False, color=LG, w=1, parent=p)
    T(x0 + PWD / 2, PY + 350, rule, size=13, parent=p, w=PWD - 12, h=24)
    E([(x0 + 12, PY + 372), (x0 + PWD - 12, PY + 372)], arrow=False, color=LG, w=1, parent=p)
    badge(x0 + 26, PY + 404, kind, r=13, parent=p)
    T(x0 + 46, PY + 404, outcome, size=13, color={"ok": GRN, "warn": AMB, "bad": RED}[kind], bold=True,
      parent=p, align="left", w=PWD - 52, h=34, wrap=True)
for a, b in zip([inp] + pan, pan):
    cells.append(
        f'<mxCell id="{_id()}" style="endArrow=block;endFill=1;html=1;strokeWidth=2.2;strokeColor={ACC};'
        f'exitX=1;exitY=0.45;entryX=0;entryY=0.45;" edge="1" parent="1" source="{a}" target="{b}">'
        f'<mxGeometry relative="1" as="geometry"/></mxCell>')
VY0, VH = PY + 72, 250          # visual area in each panel


def Q(i, fx, fy):               # fractional coordinates inside panel i's visual area
    return px[i] + 12 + fx * (PWD - 24), VY0 + fy * VH


# ① semantic merge: embedding space, the four claims fall in one same-type hull
p = pan[0]
x0, y0 = Q(0, 0, 0); x1, y1 = Q(0, 1, 1)
E([(x0, y1 - 4), (x1, y1 - 4)], color=G, w=1, parent=p, size=4)
E([(x0 + 4, y1), (x0 + 4, y0 + 4)], color=G, w=1, parent=p, size=4)
T(x1 - 40, y1 + 8, "embedding space", size=11, italic=True, color=G, parent=p, w=100)
hx, hy = Q(0, 0.62, 0.42)
ell(hx, hy, 62, ry=50, fc="none", ec=ACC, dash=True, sw=1.5, parent=p)
T(hx + 50, hy - 54, "<i>G</i>", size=15, color=ACC, bold=True, parent=p, w=20)
for cid, (fx, fy) in zip(["c1", "c2", "c3", "c4"], [(0.58, 0.32), (0.62, 0.38), (0.52, 0.56), (0.74, 0.40)]):
    pub = dict((c[0], c[1]) for c in claims)[cid]
    etype(*Q(0, fx, fy), "trade", s=14, fc=NET[pub], parent=p)
    T(Q(0, fx, fy)[0] + 14, Q(0, fx, fy)[1] - 9, cid, size=11, italic=True, parent=p, w=20)
# nearby claims of another event type are never merged in
for fx, fy in [(0.16, 0.30), (0.22, 0.42), (0.12, 0.48)]:
    etype(*Q(0, fx, fy), "dip", s=12, fc="#ffffff", parent=p)
E([Q(0, 0.27, 0.40), Q(0, 0.40, 0.42)], color=RED, w=1.2, dash=True, arrow=False, parent=p)
cross(*Q(0, 0.335, 0.30), size=15, parent=p)
T(*Q(0, 0.20, 0.70), "other <i>t</i>:<br>not merged", size=11, color=G, parent=p, w=80, h=30)
# union-find of two exact-signature groups
ux, uy = Q(0, 0.62, 0.86)
ell(ux - 30, uy + 4, 9, ec=ACC, parent=p, value="g₁", extra="fontSize=10;")
ell(ux + 30, uy + 4, 9, ec=ACC, parent=p, value="g₂", extra="fontSize=10;")
ell(ux, uy - 18, 10, fc=ACC, ec=ACC, parent=p)
E([(ux - 22, uy - 2), (ux - 9, uy - 13)], color=ACC, w=1, parent=p, size=4)
E([(ux + 22, uy - 2), (ux + 9, uy - 13)], color=ACC, w=1, parent=p, size=4)
T(ux - 76, uy - 4, "union-find", size=11, italic=True, color=G, parent=p, w=70)

# ② NLI: pairwise contradiction matrix (max over both premise/hypothesis orders)
p = pan[1]
Pc = {(0, 1): .02, (0, 2): .81, (0, 3): .05, (1, 2): .81, (1, 3): .04, (2, 3): .77}
cs = 42
mx0 = px[1] + (PWD - 4 * cs) / 2 + 10
my0 = VY0 + 26
for r in range(4):
    T(mx0 - 16, my0 + r * cs + cs / 2, f"c{r + 1}", size=12, italic=True, parent=p, w=22)
    T(mx0 + r * cs + cs / 2, my0 - 12, f"c{r + 1}", size=12, italic=True, parent=p, w=22)
    for c in range(4):
        if r == c:
            rect(mx0 + c * cs, my0 + r * cs, cs, cs, fc="#eeeeee", ec="#ffffff", sw=2, parent=p)
            continue
        v = Pc[(min(r, c), max(r, c))]
        hot = v >= 0.5
        rect(mx0 + c * cs, my0 + r * cs, cs, cs, fc="#f0b9b3" if hot else "#fbeceb", ec="#ffffff", sw=2, parent=p,
             value=f"{v:.2f}".lstrip("0"), extra=f"fontSize=11;fontColor={'#7a1209' if hot else '#999999'};"
                                              + ("fontStyle=1;" if hot else ""))
# premise/hypothesis both ways
T(px[1] + PWD / 2, my0 + 4 * cs + 22, "score = max( P(c | a ⊢ b), P(c | b ⊢ a) )", size=12, color="#555555",
  parent=p, w=PWD - 10)
T(px[1] + PWD / 2, my0 + 4 * cs + 42, "pairs with cos &lt; 0.15 skipped", size=11, italic=True, color=G, parent=p,
  w=PWD - 10)

# ③ Allen gate: timeline of the four claims + the 13-relation partition
p = pan[2]
tx0, tx1 = px[2] + 30, px[2] + PWD - 24
ty = VY0 + 128
E([(tx0, ty), (tx1, ty)], color=K, w=1.2, parent=p, size=6)
for frac, lab in [(0.05, "Feb"), (0.55, "Mar"), (0.95, "")]:
    E([(tx0 + frac * (tx1 - tx0), ty - 4), (tx0 + frac * (tx1 - tx0), ty + 4)], arrow=False, w=1, parent=p)
    T(tx0 + frac * (tx1 - tx0), ty + 14, lab, size=11, color=G, parent=p, w=30)
pos = {"c3": 0.20, "c1": 0.58, "c2": 0.58, "c4": 0.63}
lane = {"c3": 0, "c1": 0, "c2": 1, "c4": 2}
for cid, f in pos.items():
    pub = dict((c[0], c[1]) for c in claims)[cid]
    yy = ty - 20 - lane[cid] * 18
    bar(tx0 + f * (tx1 - tx0) - 2, yy - 4, 10, 9, NET[pub], parent=p)
    T(tx0 + f * (tx1 - tx0) + (-14 if cid == "c3" else 22), yy, cid, size=11, italic=True, parent=p, w=22)
E([(tx0 + 0.20 * (tx1 - tx0) + 12, ty - 20), (tx0 + 0.58 * (tx1 - tx0) - 6, ty - 20)], color=GRN, w=1.4, parent=p, size=6)
T(tx0 + 0.39 * (tx1 - tx0), ty - 34, "<b>&lt;</b> (before)", size=12, color=GRN, parent=p, w=80)
# relation partition
gy = ty + 40
rect(px[2] + 14, gy, PWD - 28, 32, fc="#f3faf5", ec=GRN, parent=p, rounded=True,
     value="&lt;  &gt;  m  mi   →  <b>evolution</b>", extra="arcSize=20;fontSize=13;fontColor=#1e7b3c;")
rect(px[2] + 14, gy + 40, PWD - 28, 46, fc="#fcf1f0", ec=RED, parent=p, rounded=True,
     value="o oi s si d di f fi =<br>or no date  →  <b>contradiction</b>",
     extra="arcSize=16;fontSize=12;fontColor=#b42318;")

# ④ lifecycle FSM for TradeAgreement, with the observed (illegal) order overlaid
p = pan[3]
W4 = PWD - 24
nodes = {"proposed": (0.12, 0.18), "negotiating": (0.40, 0.18), "signed": (0.68, 0.18), "ratified": (0.88, 0.62),
         "rejected": (0.40, 0.66)}
short = {"proposed": "prop.", "negotiating": "negot.", "signed": "signed", "ratified": "ratified", "rejected": "rejected"}
NR = 25
npos = {k: Q(3, *v) for k, v in nodes.items()}
legal = [("proposed", "negotiating"), ("negotiating", "signed"), ("signed", "ratified"),
         ("proposed", "rejected"), ("negotiating", "rejected"), ("signed", "rejected")]
import math


def edge_between(a, b, **kw):
    (ax, ay), (bx2, by2) = npos[a], npos[b]
    d = math.hypot(bx2 - ax, by2 - ay)
    ux2, uy2 = (bx2 - ax) / d, (by2 - ay) / d
    return E([(ax + ux2 * NR, ay + uy2 * NR), (bx2 - ux2 * NR, by2 - uy2 * NR)], parent=p, **kw)


for a, b in legal:
    edge_between(a, b, w=1.2, color=K if "rejected" not in (a, b) else G, size=5)
# proposed -> signed skip edge
(ax, ay), (bx2, by2) = npos["proposed"], npos["signed"]
E([(ax + 10, ay - NR + 2), ((ax + bx2) / 2, ay - 52), (bx2 - 10, by2 - NR + 2)], w=1.2, parent=p, size=5, curved=True)
for k, (nx, ny) in npos.items():
    ell(nx, ny, NR, fc=ACC_BG if k in ("ratified", "signed") else "#ffffff",
        ec=K, sw=2 if k in ("ratified", "rejected") else 1, parent=p, value=short[k], extra="fontSize=11;")
# observed order: ratified (10 Feb) then signed (2 Mar) -> no edge ratified -> signed
(ax, ay), (bx2, by2) = npos["ratified"], npos["signed"]
E([(ax - 24, ay - 8), (ax - 50, ay - 44), (bx2 + 8, by2 + NR)], w=1.8, color=RED, dash=True, parent=p, size=7, curved=True)
cross(ax - 46, ay - 22, size=17, parent=p)
T(*Q(3, 0.5, 0.94), "observed: ratified (10 Feb) → signed (2 Mar)", size=11, color=RED, parent=p, w=PWD - 10)
T(*Q(3, 0.16, 0.92 - 0.12), "states via<br>zero-shot NLI", size=10, italic=True, color=G, parent=p, w=70, h=28)

# ⑤ publisher networks + composite veracity
p = pan[4]
doms = [("A", 0.08), ("A′", 0.24), ("B", 0.40), ("C", 0.56)]
for k, (d_, fy) in enumerate(doms):
    x_, y_ = Q(4, 0.02, fy)
    rect(x_, y_ - 12, 40, 24, fc="#ffffff", ec=NET[d_], sw=1.6, parent=p, rounded=True, value=f"{d_}",
         extra=f"fontSize=12;fontStyle=1;fontColor={NET[d_]};")
nets = {"A": 0.16, "B": 0.40, "C": 0.56}
for d_, fy in doms:
    t_ = "A" if d_ in ("A", "A′") else d_
    E([(Q(4, 0.02, fy)[0] + 40, Q(4, 0, fy)[1]), (Q(4, 0.56, nets[t_])[0] - 14, Q(4, 0, nets[t_])[1])],
      w=1, color=G, parent=p, size=4)
for t_, fy in nets.items():
    ell(*Q(4, 0.56, fy), 13, fc=NET[t_], ec=K, parent=p)
T(*Q(4, 0.33, 0.02), "ν", size=17, italic=True, color=ACC, parent=p, w=20)
T(*Q(4, 0.86, 0.13), "4 domains", size=12, color=G, parent=p, w=70)
T(*Q(4, 0.86, 0.36), "→ 3 networks", size=12, bold=True, parent=p, w=90)
# veracity = 0.3 credibility + 0.4 corroboration + 0.3 temporal consistency
vx, vy = Q(4, 0, 0.76)
vw = PWD - 24
for k, (wt, c, lab) in enumerate([(0.3, ORG, "cred."), (0.4, ACC, "corrob."), (0.3, RED, "temporal")]):
    off = [0, 0.3, 0.7][k]
    rect(vx + off * vw, vy, wt * vw, 22, fc=c, ec="#ffffff", parent=p, value=f"{wt}",
         extra="fontColor=#ffffff;fontSize=12;fontStyle=1;")
    T(vx + (off + wt / 2) * vw, vy + 34, lab, size=11, color=G, parent=p, w=wt * vw)
T(vx + vw / 2, vy - 14, "veracity score", size=12, italic=True, color="#555555", parent=p, w=120)

# ---- verdict track: what the group's verdict is after each stage
VTY = PY + PHT + 32
T(IX + IW / 2, VTY, "verdict after stage →", size=13, italic=True, color="#555555", w=IW)
track = [("ok", "corroborated"), ("warn", "candidate conflict"), ("ok", "evolution"),
         ("bad", "lifecycle violation"), ("bad", "contested")]
for i, (kind, lab) in enumerate(track):
    cx = px[i] + PWD / 2
    c = {"ok": GRN, "warn": AMB, "bad": RED}[kind]
    rect(cx - 90, VTY - 15, 180, 30, fc="#ffffff", ec=c, sw=1.6, rounded=True, value=lab,
         extra=f"arcSize=50;fontSize=13;fontStyle=1;fontColor={c};")
    if i < 4:
        E([(cx + 92, VTY), (px[i + 1] + PWD / 2 - 92, VTY)], color=G, w=1.2, size=5)
T(FX + FW - 616, VTY + 30, "each stage refines only with a stated reason; no stage can raise support",
  size=11, italic=True, color=G, align="right", w=600)

PAGE_H = FY + FH + 20
# ───────────────────────────── write ─────────────────────────────
import re

# white backing sheet behind everything (locked, so clicks go to the shapes on top)
cells.insert(0, f'<mxCell id="bg" value="" style="rounded=0;html=1;fillColor=#ffffff;strokeColor=none;locked=1;" '
                f'vertex="1" parent="1"><mxGeometry x="0" y="0" width="{W_PAGE}" height="{PAGE_H}" as="geometry"/></mxCell>')
# Pin every colour to the same value in light AND dark theme, so draw.io's dark mode
# does not invert white fills into black boxes.
_pin = lambda m: f"{m.group(1)}=light-dark({m.group(2)},{m.group(2)})"
cells[:] = [re.sub(r"(fillColor|strokeColor|fontColor)=(#[0-9a-fA-F]{6})", _pin, c) for c in cells]
cells[:] = [c if "fontColor=" in c or 'edge="1"' in c else
            c.replace('style="', 'style="fontColor=light-dark(#000000,#000000);', 1) for c in cells]

xml = (f'<mxfile host="app.diagrams.net"><diagram id="system" name="System">'
       f'<mxGraphModel dx="1900" dy="1200" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
       f'fold="1" page="1" pageScale="1" pageWidth="{W_PAGE}" pageHeight="{PAGE_H}" math="0" shadow="0" background="#ffffff" adaptiveColors="none">'
       f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) +
       "</root></mxGraphModel></diagram></mxfile>")
out = Path(__file__).with_name("system_diagram.drawio")
out.write_text(xml, encoding="utf-8")
print(f"wrote {out} ({len(cells)} cells)")
