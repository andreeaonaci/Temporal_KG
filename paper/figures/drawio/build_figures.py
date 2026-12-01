"""Build all paper figures (editable .drawio + SVG). Then run export.py.

    python paper/figures/drawio/build_figures.py && python paper/figures/drawio/export.py

Style rule: figures carry short labels and notation only; every explanation
lives in the LaTeX caption (see FIGURE_GUIDE.md).
Canvas widths: 720 px -> figure* (\\textwidth), 360 px -> figure (\\columnwidth).
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figlib import Fig, STROKE, text_width  # noqa: E402

DARK = "#333333"
AXIS = "#404040"
P = STROKE["purple"]
O = STROKE["orange"]


def legend(f: Fig, y, items, x0=8, fs=9.5, max_x=712):
    x = x0
    for kind, label, dashed in items:
        need = 23 + text_width(label, fs) + 14
        if x + need - 12 > max_x:
            x, y = x0, y + 16
        f.box(x, y + 1, 18, 11, kind=kind, dashed=dashed, dash="3 2", pill=True)
        f.text(x + 23, y - 2, text_width(label, fs) + 6, 16, label, fs=fs, align="left", pad=0)
        x += need


LEG = [
    ("grey", "engineering", False),
    ("blue", "neural", False),
    ("purple", "temporal reasoning", False),
    ("orange", "lifecycle", False),
    ("white", "proposed", True),
]


def chip(f, x, y, w, label, kind, dashed=False, h=18, fs=9.5):
    f.box(x, y, w, h, label, kind=kind, dashed=dashed, fs=fs, pad=1, pill=True)


def badge(f, x, y, letter, kind):
    f.box(x, y, 18, 18, f"<b>{letter}</b>", kind=kind, shape="ellipse", fill=STROKE[kind],
          stroke=STROKE[kind], color="#FFFFFF", fs=10, pad=0)


def event_dot(f, cx, cy, r=4):
    f.box(cx - r, cy - r, 2 * r, 2 * r, kind="purple", shape="ellipse", fill=P, stroke=P)


def report_mark(f, cx, cy, r=4.5):
    f.box(cx - r, cy - r, 2 * r, 2 * r, kind="grey", shape="diamond", fill="#595959", stroke="#404040")


# ─────────────────────────────────────────────────────────────────────────────
def fig1() -> None:
    f = Fig("fig1_system_architecture", 720, 328)

    f.box(8, 34, 84, 112, "<b>China–Romania\nnews</b>\n\nGDELT\nRSS", kind="white",
          dashed=True, dash="2 2", fs=10)

    f.box(100, 8, 612, 194, "", kind="zone")
    f.text(106, 10, 200, 16, "<b>engineering pipeline</b>", fs=9.5, align="left", color="#6B7280")

    xs, W = [112, 216, 320, 424], 92
    for x, lab in zip(xs, ["Scraping", "Translation", "Relevance\nfilter", "Article\nstore"]):
        f.box(x, 34, W, 40, lab, fs=10)
    f.arrow([(92, 54), (112, 54)])
    for a, b in zip(xs, xs[1:]):
        f.arrow([(a + W, 54), (b, 54)])

    for x, lab in zip(xs, ["Entities", "TIMEX3", "Events", "Relations"]):
        f.box(x, 100, W, 34, lab, fs=10)
    f.line([(470, 74), (470, 87), (158, 87)])
    for x in xs:
        f.arrow([(x + W / 2, 87), (x + W / 2, 100)])

    f.box(112, 160, 300, 30, "<b>Claims</b>   c = (s, τ, I, p, d)", fs=10)
    for x in xs[:3]:
        f.arrow([(x + W / 2, 134), (x + W / 2, 160)])

    f.box(540, 34, 160, 56, "<b>Temporal KG</b>\n(Neo4j)", fs=10)
    f.box(540, 104, 160, 30, "Queries CQ1–5", fs=10)
    f.arrow([(620, 90), (620, 104)])
    f.arrow([(516, 54), (540, 54)])
    f.arrow([(516, 117), (540, 117)])

    # research layer
    f.box(8, 208, 704, 94, "", kind="zone_purple", sw=1.2)
    f.arrow([(140, 190), (140, 218), (70, 218), (70, 234)])
    f.text(152, 210, 240, 16, "<b>claim adjudication (this work)</b>", fs=10, align="left",
           color=STROKE["purple"])

    f.box(20, 234, 100, 34, "Grouping", kind="blue", fs=10)
    f.box(136, 234, 100, 34, "NLI", kind="blue", fs=10)
    f.box(252, 234, 116, 34, "Temporal gate", kind="purple", fs=10)
    f.box(384, 234, 100, 34, "Lifecycle", kind="orange", fs=10)
    chip(f, 260, 272, 100, "uncertain time", "white", dashed=True, h=16, fs=9)
    chip(f, 392, 272, 84, "reachability", "white", dashed=True, h=16, fs=9)
    for a, c in [(120, 136), (236, 252), (368, 384)]:
        f.arrow([(a, 251), (c, 251)])

    vx = 508
    chip(f, vx, 222, 96, "evolution", "green")
    chip(f, vx, 244, 96, "contradiction", "red")
    chip(f, vx, 266, 96, "undetermined", "white", dashed=True)
    chip(f, vx + 104, 232, 92, "corroborated", "green")
    chip(f, vx + 104, 256, 92, "unresolved", "grey")
    f.line([(484, 251), (498, 251)])
    f.line([(498, 231), (498, 275)])
    for yy in (231, 253, 275):
        f.arrow([(498, yy), (vx, yy)])
    # no disagreement -> support-based verdicts
    f.line([(186, 268), (186, 295), (606, 295), (606, 241)])
    f.arrow([(606, 241), (612, 241)])
    f.arrow([(606, 265), (612, 265)])
    # verdicts -> KG (proposed)
    f.arrow([(690, 232), (690, 134)], dashed=True, color=DARK)

    legend(f, 310, LEG, x0=10)
    f.save()


# ─────────────────────────────────────────────────────────────────────────────
def fig2() -> None:
    f = Fig("fig2_process_aware_adjudication", 720, 232)
    cols = [
        (8, 124, "A  Grouping", "blue"),
        (140, 116, "B  Disagreement", "blue"),
        (264, 140, "C  Time", "purple"),
        (412, 140, "D  Temporal gate", "purple"),
        (560, 152, "E  Lifecycle", "orange"),
    ]
    f.H = 240
    for x, w, lab, kind in cols:
        f.box(x, 34, w, 176, "", kind="zone")
        letter, title = lab.split("  ", 1)
        badge(f, x, 8, letter, kind)
        f.text(x + 23, 8, w - 23, 18, f"<b>{title}</b>", fs=10.5, align="left", color=STROKE[kind])

    # A: reports -> group
    for i in range(3):
        y = 46 + 30 * i
        f.box(14, y, 36, 20, f"r<sub>{i+1}</sub>", kind="grey", fs=10)
        f.arrow([(50, y + 10), (70, y + 10)])
    f.box(70, 40, 58, 92, "G\n\nc<sub>1</sub> c<sub>2</sub> c<sub>3</sub>", kind="blue", fs=10)
    f.text(60, 136, 76, 16, "cos ≥ τ<sub>m</sub>", fs=10)
    f.arrow([(128, 86), (150, 86)])
    f.text(124, 66, 30, 14, "(a,b)", fs=9)

    # B: NLI
    f.box(150, 66, 96, 40, "NLI\nd(a,b)", kind="blue", fs=10)
    f.box(150, 118, 96, 44, "d ≥ τ<sub>n</sub>", kind="blue", shape="diamond", fs=10)
    f.arrow([(198, 106), (198, 118)])
    chip(f, 150, 184, 96, "compatible", "grey")
    f.arrow([(198, 162), (198, 184)])
    f.text(202, 166, 20, 12, "no", fs=9, align="left")
    f.arrow([(246, 140), (284, 140)])
    f.text(250, 126, 26, 12, "yes", fs=9, align="left")

    # C: two claims on a time axis (event time dot / uncertain bar, report time diamond)
    for lab, y in (("a", 56), ("b", 86)):
        f.text(278, y - 8, 14, 16, f"<b>{lab}</b>", fs=10)
        f.line([(294, y), (398, y)], color="#C8C8C8")
    event_dot(f, 328, 56)
    report_mark(f, 344, 56)
    f.box(300, 81, 70, 10, kind="purple", dashed=True, dash="3 2")
    f.line([(300, 79), (300, 93)], color=P)
    f.line([(370, 79), (370, 93)], color=P)
    report_mark(f, 385, 86)
    f.arrow([(294, 108), (400, 108)], color=AXIS)
    f.text(388, 110, 14, 12, "t", fs=9)
    f.box(284, 128, 110, 30, "ℛ(a,b) ⊆ 𝒜", kind="white", dashed=True, stroke=P, fs=10)
    f.arrow([(394, 143), (416, 143)])

    # D: three-way decision
    conds = [("ℛ ⊆ SEQ", "evolution", "green", False, 46),
             ("ℛ ⊆ COIN", "contradict.", "red", False, 92),
             ("otherwise", "undeterm.", "white", True, 138)]
    f.line([(416, 59), (416, 151)])
    for cond, out, kind, dsh, y in conds:
        f.arrow([(416, y + 13), (422, y + 13)])
        f.box(422, y, 62, 26, cond, kind="purple", fs=9.5, dashed=dsh)
        f.arrow([(484, y + 13), (490, y + 13)])
        chip(f, 490, y + 4, 58, out, kind, dashed=dsh, fs=9)

    # E: lifecycle chain + reachability check
    f.arrow([(548, 59), (556, 59), (556, 76), (566, 76)])
    f.arrow([(548, 155), (556, 155), (556, 84), (566, 84)], dashed=True)
    for i, st in enumerate(["proposed", "signed", "ratified"]):
        x = 566 + 50 * i
        chip(f, x, 70, 44, st, "orange", h=20, fs=8.5)
        if i < 2:
            f.arrow([(x + 44, 80), (x + 50, 80)], color=O)
    f.box(572, 106, 128, 26, "q<sub>i+1</sub> ∈ E<sub>τ</sub><sup>+</sup>(q<sub>i</sub>)", kind="white",
          dashed=True, stroke=O, fs=10)
    f.arrow([(636, 90), (636, 106)])
    chip(f, 568, 154, 62, "evolution", "green")
    chip(f, 640, 154, 62, "violation", "red")
    f.arrow([(604, 132), (604, 154)])
    f.arrow([(668, 132), (668, 154)])
    f.text(578, 136, 22, 12, "✓", fs=9)
    f.text(672, 136, 22, 12, "✗", fs=9)

    legend(f, 220, LEG, x0=10)
    f.save()


# ─────────────────────────────────────────────────────────────────────────────
def fig3() -> None:
    f = Fig("fig3_bitemporal_uncertainty", 360, 252)
    x0, x1 = 44, 352
    d0, d1 = date(2025, 5, 25), date(2025, 7, 5)
    px = (x1 - x0) / (d1 - d0).days

    def X(m, d):
        return round(x0 + (date(2025, m, d) - d0).days * px, 1)

    rows = [  # label, event spec, report date
        ("c<sub>1</sub>", ("pt", (6, 5)), (6, 9)),
        ("c<sub>4</sub>", ("pt", (6, 12)), (6, 16)),
        ("c<sub>2</sub>", ("rng", (6, 1), (6, 30)), (7, 2)),
        ("c<sub>3</sub>", ("ub", (6, 20)), (6, 20)),
    ]
    for m, d in [(6, 1), (6, 15), (7, 1)]:
        f.line([(X(m, d), 10), (X(m, d), 106)], color="#D0D0D0", dashed=True, sw=0.8)
    for i, (lab, ev, rep) in enumerate(rows):
        y = 20 + 24 * i
        f.text(8, y - 8, 30, 16, f"<b>{lab}</b>", fs=10, align="left")
        if ev[0] == "pt":
            event_dot(f, X(*ev[1]), y)
        elif ev[0] == "rng":
            a, b = X(*ev[1]), X(*ev[2])
            f.box(a, y - 4, b - a, 8, kind="purple", dashed=True, dash="3 2")
            f.line([(a, y - 6), (a, y + 6)], color=P)
            f.line([(b, y - 6), (b, y + 6)], color=P)
        else:
            b = X(*ev[1])
            f.box(x0 + 8, y - 4, b - x0 - 8, 8, kind="purple", dashed=True, dash="3 2")
            f.line([(b, y - 6), (b, y + 6)], color=P)
            f.arrow([(x0 + 10, y), (x0, y)], color=P)
        report_mark(f, X(*rep), y)
    f.line([(x0, 110), (x1, 110)], color=AXIS)
    for (m, d), lab in [((6, 1), "1 Jun"), ((6, 15), "15 Jun"), ((7, 1), "1 Jul")]:
        f.line([(X(m, d), 107), (X(m, d), 113)], color=AXIS)
        f.text(X(m, d) - 20, 113, 40, 12, lab, fs=9)

    # pair table
    hy = 136
    f.text(8, hy, 54, 16, "<b>pair</b>", fs=9.5, align="left")
    f.text(64, hy, 76, 16, "<b>ℛ</b>", fs=9.5, align="left")
    f.text(150, hy, 90, 16, "<b>crisp Allen</b>", fs=9.5)
    f.text(256, hy, 90, 16, "<b>proposed</b>", fs=9.5)
    f.line([(8, hy + 18), (352, hy + 18)], color="#7F7F7F")
    table = [
        ("c<sub>1</sub>, c<sub>4</sub>", "{ < }", ("green", "evolution", False), ("green", "evolution", False)),
        ("c<sub>1</sub>, c<sub>2</sub>", "{ <, =, > }", ("red", "contradiction", False), ("white", "undetermined", True)),
        ("c<sub>1</sub>, c<sub>3</sub>", "{ <, =, > }", ("red", "contradiction", False), ("white", "undetermined", True)),
    ]
    for i, (pair, rel, a, b) in enumerate(table):
        y = hy + 26 + 26 * i
        f.text(8, y, 54, 18, pair, fs=10, align="left")
        f.text(64, y, 76, 18, rel, fs=10, align="left")
        chip(f, 150, y, 90, a[1], a[0], dashed=a[2])
        chip(f, 256, y, 90, b[1], b[0], dashed=b[2])
    f.save()


# ─────────────────────────────────────────────────────────────────────────────
def fig4() -> None:
    f = Fig("fig4_lifecycle_verification", 360, 248)

    # (a) TradeAgreement machine, as in src/temporal/lifecycle.py
    f.text(8, 6, 30, 14, "<b>(a)</b>", fs=10, align="left")
    nx = {"proposed": 12, "negotiating": 96, "signed": 180, "ratified": 264}
    for name, x in nx.items():
        f.box(x, 40, 72, 24, name, kind="orange", fs=9.5, sw=2 if name == "ratified" else 1)
    f.box(138, 106, 72, 24, "rejected", kind="orange", fs=9.5, sw=2)
    for a, b in [(84, 96), (168, 180), (252, 264)]:
        f.arrow([(a, 52), (b, 52)], color=O)
    f.arrow([(48, 40), (48, 26), (216, 26), (216, 40)], color=O)
    f.arrow([(36, 64), (36, 118), (138, 118)], color=O)
    f.arrow([(132, 64), (132, 84), (158, 84), (158, 106)], color=O)
    f.arrow([(216, 64), (216, 84), (190, 84), (190, 106)], color=O)

    # (b) sequences checked two ways
    f.text(8, 140, 30, 14, "<b>(b)</b>", fs=10, align="left")
    f.text(232, 140, 58, 14, "<b>adjacent</b>", fs=9.5)
    f.text(294, 140, 58, 14, "<b>reachable</b>", fs=9.5)
    seqs = [
        ("(i)", ["proposed", "negotiating", "signed"], ("green", "✓"), ("green", "✓")),
        ("(ii)", ["proposed", "ratified"], ("red", "✗"), ("green", "✓")),
        ("(iii)", ["ratified", "signed"], ("red", "✗"), ("red", "✗")),
    ]
    for i, (tag, chain, adj, reach) in enumerate(seqs):
        y = 160 + 28 * i
        f.text(4, y, 26, 20, tag, fs=9, align="left")
        x = 30
        for j, st in enumerate(chain):
            chip(f, x, y, 60, st, "orange", h=20, fs=9)
            if j < len(chain) - 1:
                f.arrow([(x + 60, y + 10), (x + 68, y + 10)], color=O)
            x += 68
        chip(f, 242, y + 1, 38, adj[1], adj[0], fs=10)
        chip(f, 304, y + 1, 38, reach[1], reach[0], dashed=True, fs=10)
    f.save()


# ─────────────────────────────────────────────────────────────────────────────
def fig5() -> None:
    f = Fig("fig5_evolution_vs_contradiction", 360, 176)
    cx = [160, 226, 292]
    for x, lab, kind in zip(cx, ["NLI", "+ time", "+ lifecycle"], ["blue", "purple", "orange"]):
        f.box(x, 8, 62, 20, f"<b>{lab}</b>", kind=kind, fs=9.5, pad=1)

    def dx(d):  # 1..6 Jun on [30, 140]
        return 30 + (d - 1) * 22

    scen = [
        ("S1", 40, [(1, "proposed"), (5, "signed")],
         [("red", "contradiction ✗"), ("green", "evolution"), ("green", "evolution")]),
        ("S2", 106, [(1, "signed"), (1, "not signed")],
         [("red", "contradiction"), ("red", "contradiction"), ("grey", "n/a")]),
    ]
    for lab, y, pts, verdicts in scen:
        f.box(8, y - 4, 344, 60, "", kind="zone")
        f.text(12, y - 2, 20, 14, f"<b>{lab}</b>", fs=9.5, align="left")
        ay = y + 40
        f.line([(dx(1) - 8, ay), (dx(6) + 8, ay)], color=AXIS)
        for d in (1, 5):
            f.line([(dx(d), ay - 3), (dx(d), ay + 3)], color=AXIS)
            f.text(dx(d) - 16, ay + 2, 32, 12, f"{d} Jun", fs=8.5)
        if lab == "S1":
            for d, quote in pts:
                f.text(dx(d) - 36, y + 12, 72, 13, f"<i>“{quote}”</i>", fs=8.5)
                event_dot(f, dx(d), ay)
        else:
            for k, (d, quote) in enumerate(pts):
                f.text(dx(d) + 10, y + 6 + 14 * k, 80, 13, f"<i>“{quote}”</i>", fs=8.5, align="left")
            event_dot(f, dx(1), ay)
        for x, (kind, txt) in zip(cx, verdicts):
            chip(f, x, y + 16, 62, txt, kind, h=22, fs=8.5)
    f.save()


# ─────────────────────────────────────────────────────────────────────────────
def fig6() -> None:
    f = Fig("fig6_reasoning_comparison", 360, 214)
    heads = [("NLI", "blue", False), ("Bucket", "grey", False), ("Allen", "purple", False),
             ("Allen\n+LC", "orange", False), ("P-Allen", "purple", True),
             ("P-Allen\n+LC", "orange", True), ("Target", "white", False)]
    LX, CW, X0 = 8, 33, 108
    for i, (lab, kind, dsh) in enumerate(heads):
        f.box(X0 + i * (CW + 2), 8, CW, 30, lab, kind=kind, dashed=dsh, fs=8.5, pad=1)
    E, C, U = "E", "C", "U"
    rows = [
        ("(i) sequential", E, [C, E, E, E, E, E]),
        ("(ii) same-day conflict", C, [C, C, C, C, C, C]),
        ("(iii) interval ∋ point", C, [C, E, C, C, C, C]),
        ("(iv) month vs. day", U, [C, E, C, C, U, U]),
        ("(v) undated claim", U, [C, E, C, C, U, U]),
        ("(vi) impossible order", C, [C, E, E, C, E, C]),
        ("(vii) skipped state", E, [C, E, E, C, E, E]),
    ]
    kind_of = {E: ("green", False), C: ("red", False), U: ("white", True)}
    for r, (lab, want, outs) in enumerate(rows):
        y = 46 + 22 * r
        f.text(LX, y, X0 - LX - 4, 18, lab, fs=9, align="left")
        for i, o in enumerate(outs + [want]):
            k, dsh = kind_of[o]
            wrong = i < 6 and o != want
            f.box(X0 + i * (CW + 2), y, CW, 18, f"<b>{o}</b>" + (" ✗" if wrong else ""), kind=k,
                  dashed=dsh, fs=9, pad=1, sw=1.6 if i == 6 else 1)
    f.text(8, 202, 344, 12, "E evolution · C contradiction · U undetermined · ✗ ≠ target",
           fs=8.5, align="left")
    f.save()


if __name__ == "__main__":
    which = sys.argv[1:] or [n for n in list(globals()) if n.startswith("fig") and n[3:].isdigit()]
    for name in which:
        globals()[name]()
