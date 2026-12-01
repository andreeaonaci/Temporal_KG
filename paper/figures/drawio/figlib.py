"""Tiny shared renderer: one geometry definition -> editable .drawio + SVG.

Every figure is described once with Fig.box / Fig.text / Fig.arrow. save()
writes drawio/<name>.drawio (native diagrams.net XML, uncompressed, every
element an editable cell) and <name>.svg (same coordinates). export.py turns
the SVGs into PDF/PNG with headless Chrome.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

FIG_DIR = Path(__file__).resolve().parent.parent
DRAWIO_DIR = FIG_DIR / "drawio"
FONT = "Helvetica"
SVG_FONT = "Helvetica, Arial, sans-serif"
INK = "#2B2B2B"
LINE = "#5F6368"

# fill, stroke. Lightness differs per kind so grayscale prints stay separable;
# meaning is always also carried by a text label.
KIND = {
    "grey": ("#F3F4F6", "#9AA0A6"),
    "white": ("#FFFFFF", "#9AA0A6"),
    "blue": ("#E4EEF9", "#4A78B0"),
    "purple": ("#EFE8F8", "#7C5AA6"),
    "orange": ("#FCEDE0", "#C97A36"),
    "green": ("#E5F2E6", "#4E9A58"),
    "red": ("#F9E3E1", "#C2524B"),
    "zone": ("#F7F8FA", "#E2E5EA"),
    "zone_purple": ("#FAF7FD", "#DCCFEE"),
    "none": ("none", "none"),
}
STROKE = {k: v[1] for k, v in KIND.items()}

_TAG = re.compile(r"(</?(?:b|i|sub|sup)>)")


def _tokens(line: str):
    """Yield (text, bold, italic, script) for a markup line."""
    bold = italic = False
    script = None
    for part in _TAG.split(line):
        if not part:
            continue
        if _TAG.fullmatch(part):
            closing = part.startswith("</")
            name = part.strip("</>")
            if name == "b":
                bold = not closing
            elif name == "i":
                italic = not closing
            else:
                script = None if closing else name
            continue
        yield part, bold, italic, script


def _rounded_path(pts, r):
    """SVG path through pts with corners rounded by radius r (like draw.io rounded=1)."""
    if len(pts) < 3:
        return "M" + " L".join(f"{x},{y}" for x, y in pts)
    out = [f"M{pts[0][0]},{pts[0][1]}"]
    for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
        import math
        l1 = math.hypot(x1 - x0, y1 - y0) or 1
        l2 = math.hypot(x2 - x1, y2 - y1) or 1
        k = min(r, l1 / 2, l2 / 2)
        ax, ay = x1 - (x1 - x0) / l1 * k, y1 - (y1 - y0) / l1 * k
        bx, by = x1 + (x2 - x1) / l2 * k, y1 + (y2 - y1) / l2 * k
        out.append(f"L{ax:.1f},{ay:.1f} Q{x1},{y1} {bx:.1f},{by:.1f}")
    out.append(f"L{pts[-1][0]},{pts[-1][1]}")
    return " ".join(out)


def balance(label: str) -> str:
    """Close tags still open at a line end and reopen them on the next line."""
    out, open_tags = [], []
    for line in label.split("\n"):
        line = "".join(f"<{t}>" for t in open_tags) + line
        stack = []
        for m in _TAG.finditer(line):
            name = m.group(1).strip("</>")
            if m.group(1).startswith("</"):
                if name in stack:
                    stack.remove(name)
            else:
                stack.append(name)
        open_tags = stack
        out.append(line + "".join(f"</{t}>" for t in reversed(stack)))
    return "\n".join(out)


def text_width(line: str, fs: float) -> float:
    total = 0.0
    for txt, bold, _i, script in _tokens(line):
        k = 0.56 if bold else 0.52
        size = fs * (0.72 if script else 1.0)
        total += len(txt) * k * size
    return total


class Fig:
    def __init__(self, name: str, width: int, height: int) -> None:
        self.name, self.W, self.H = name, width, height
        self.cells: list[str] = []
        self.svg: list[str] = []
        self.warnings: list[str] = []
        self._n = 2
        self._markers: set[str] = set()

    # ── primitives ──────────────────────────────────────────────────────
    def _id(self) -> str:
        self._n += 1
        return f"c{self._n}"

    def box(self, x, y, w, h, label="", kind="grey", fs=11, dashed=False,
            align="center", valign="middle", shape="rect", sw=0.9,
            fill=None, stroke=None, color=INK, pad=4, rounded=True,
            dash="4 3", pill=False, bold_color=None):
        f, s = KIND[kind]
        f, s = fill or f, stroke or s
        # drawio cell
        st = []
        if shape == "rect":
            if pill:
                st.append("rounded=1;arcSize=50")
            else:
                st.append(f"rounded={1 if rounded else 0};absoluteArcSize=1;arcSize=12")
        elif shape == "diamond":
            st.append("rhombus")
        elif shape == "ellipse":
            st.append("ellipse")
        st += [
            "html=1",
            f"fillColor={f}",
            f"strokeColor={s}",
            f"strokeWidth={sw}",
            f"fontFamily={FONT}",
            f"fontSize={fs}",
            f"fontColor={color}",
            f"align={align}",
            f"verticalAlign={valign}",
            f"spacing={pad}",
        ]
        if dashed:
            st.append("dashed=1;dashPattern=" + dash.replace(" ", " "))
        label = balance(label)
        value = self._drawio_value(label)
        self.cells.append(
            f'<mxCell id="{self._id()}" value="{html.escape(value, quote=True)}" '
            f'style="{";".join(st)};" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        # svg shape
        da = f' stroke-dasharray="{dash}"' if dashed else ""
        if s != "none" or f != "none":
            if shape == "rect":
                rx = (h / 2 if pill else 6) if rounded else 0
                self.svg.append(
                    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
                    f'fill="{f}" stroke="{s}" stroke-width="{sw}"{da}/>'
                )
            elif shape == "diamond":
                pts = f"{x+w/2},{y} {x+w},{y+h/2} {x+w/2},{y+h} {x},{y+h/2}"
                self.svg.append(
                    f'<polygon points="{pts}" fill="{f}" stroke="{s}" stroke-width="{sw}"{da}/>'
                )
            elif shape == "ellipse":
                self.svg.append(
                    f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" '
                    f'fill="{f}" stroke="{s}" stroke-width="{sw}"{da}/>'
                )
        if label:
            self._svg_text(x, y, w, h, label, fs, align, valign, color, pad, shape)
        return (x, y, w, h)

    def text(self, x, y, w, h, label, fs=11, align="center", valign="middle",
             color=INK, pad=2):
        return self.box(x, y, w, h, label, kind="none", fs=fs, align=align,
                        valign=valign, color=color, pad=pad)

    def arrow(self, pts, color=LINE, dashed=False, sw=0.9, head=True,
              start_head=False):
        (sx, sy), (tx, ty) = pts[0], pts[-1]
        mids = "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in pts[1:-1])
        st = [
            "html=1",
            "rounded=1",
            "arcSize=10",
            f"strokeColor={color}",
            f"strokeWidth={sw}",
            "endArrow=" + ("classic;endFill=1;endSize=4" if head else "none"),
            "startArrow=" + ("classic;startFill=1;startSize=4" if start_head else "none"),
        ]
        if dashed:
            st.append("dashed=1;dashPattern=4 3")
        arr = f'<Array as="points">{mids}</Array>' if mids else ""
        self.cells.append(
            f'<mxCell id="{self._id()}" style="{";".join(st)};" edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry">'
            f'<mxPoint x="{sx}" y="{sy}" as="sourcePoint"/>'
            f'<mxPoint x="{tx}" y="{ty}" as="targetPoint"/>{arr}</mxGeometry></mxCell>'
        )
        mk = "m" + color.strip("#")
        self._markers.add(color)
        d = _rounded_path(pts, 5)
        da = ' stroke-dasharray="4 3"' if dashed else ""
        me = f' marker-end="url(#{mk})"' if head else ""
        ms = f' marker-start="url(#{mk}s)"' if start_head else ""
        self.svg.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-linejoin="round" '
            f'stroke-linecap="round" stroke-width="{sw}"{da}{me}{ms}/>'
        )

    def line(self, pts, color=LINE, dashed=False, sw=0.9):
        self.arrow(pts, color=color, dashed=dashed, sw=sw, head=False)

    def tag(self, x, y, label="PROPOSED", kind="purple", w=None, fs=8.5):
        """Small marker pill, e.g. PROPOSED / IMPLEMENTED."""
        w = w or (text_width(label, fs) * 1.12 + 12)
        dashed = label.upper().startswith("PROPOSED")
        f = "#FFFFFF"
        self.box(x, y, w, 14, f"<b>{label}</b>", kind=kind, fs=fs, fill=f,
                 dashed=dashed, pad=1, color=STROKE[kind])
        return w

    # ── text helpers ────────────────────────────────────────────────────
    @staticmethod
    def _drawio_value(label: str) -> str:
        out = []
        for line in label.split("\n"):
            parts = []
            for p in _TAG.split(line):
                parts.append(p if _TAG.fullmatch(p or "x") else html.escape(p, quote=False))
            out.append("".join(parts))
        return "<br>".join(out)

    def _svg_text(self, x, y, w, h, label, fs, align, valign, color, pad, shape):
        lines = label.split("\n")
        lh = fs * 1.22
        total = lh * len(lines)
        inner_w = w - 2 * pad if shape == "rect" else w * 0.62
        for ln in lines:
            tw = text_width(ln, fs)
            if tw > inner_w + 1:
                self.warnings.append(
                    f"{self.name}: text may overflow ({tw:.0f}>{inner_w:.0f}px): {ln[:50]!r}"
                )
        if total > h + 1 and shape != "none":
            self.warnings.append(f"{self.name}: text block taller than box: {lines[0][:40]!r}")
        if valign == "top":
            y0 = y + pad
        elif valign == "bottom":
            y0 = y + h - pad - total
        else:
            y0 = y + (h - total) / 2
        if align == "left":
            ax, anchor = x + pad, "start"
        elif align == "right":
            ax, anchor = x + w - pad, "end"
        else:
            ax, anchor = x + w / 2, "middle"
        for i, ln in enumerate(lines):
            base = y0 + lh * i + fs * 0.92
            spans = []
            shift = 0.0
            for txt, bold, italic, script in _tokens(ln):
                want = 3.0 if script == "sub" else (-4.0 if script == "sup" else 0.0)
                dy = want - shift
                shift = want
                attrs = []
                if bold:
                    attrs.append('font-weight="bold"')
                if italic:
                    attrs.append('font-style="italic"')
                if script:
                    attrs.append(f'font-size="{fs*0.72:.1f}"')
                if dy:
                    attrs.append(f'dy="{dy}"')
                spans.append(f'<tspan {" ".join(attrs)}>{html.escape(txt, quote=False)}</tspan>')
            self.svg.append(
                f'<text x="{ax}" y="{base:.1f}" font-family="{SVG_FONT}" font-size="{fs}" '
                f'fill="{color}" text-anchor="{anchor}" xml:space="preserve">{"".join(spans)}</text>'
            )

    # ── output ──────────────────────────────────────────────────────────
    def save(self) -> None:
        body = "".join(self.cells)
        xml = (
            '<mxfile host="Electron" type="device">'
            f'<diagram id="{self.name}" name="{self.name}">'
            f'<mxGraphModel grid="1" gridSize="5" guides="1" tooltips="1" connect="1" '
            f'arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.W}" '
            f'pageHeight="{self.H}" math="0" shadow="0" background="#FFFFFF">'
            f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root>'
            "</mxGraphModel></diagram></mxfile>\n"
        )
        (DRAWIO_DIR / f"{self.name}.drawio").write_text(xml, encoding="utf-8")
        defs = []
        for c in sorted(self._markers):
            mk = "m" + c.strip("#")
            defs.append(
                f'<marker id="{mk}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" '
                f'markerHeight="6.5" orient="auto-start-reverse" markerUnits="userSpaceOnUse">'
                f'<path d="M0,0.5 L10,5 L0,9.5 L2.6,5 z" fill="{c}"/></marker>'
                f'<marker id="{mk}s" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" '
                f'markerHeight="6.5" orient="auto-start-reverse" markerUnits="userSpaceOnUse">'
                f'<path d="M0,0.5 L10,5 L0,9.5 L2.6,5 z" fill="{c}"/></marker>'
            )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
            f'viewBox="0 0 {self.W} {self.H}">'
            f'<defs>{"".join(defs)}</defs>'
            f'<rect width="{self.W}" height="{self.H}" fill="#FFFFFF"/>'
            + "".join(self.svg)
            + "</svg>\n"
        )
        (FIG_DIR / f"{self.name}.svg").write_text(svg, encoding="utf-8")
        for w in self.warnings:
            print("WARN", w)
