"""Export paper/figures/<name>.svg to .pdf (vector) and .png (3x) with headless Chrome.

Run from WSL: python paper/figures/drawio/export.py [names...]
CHROME can point at any Chromium binary; on WSL the Windows Chrome is used and
paths are converted with wslpath.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

FIG_DIR = Path(__file__).resolve().parent.parent
CHROME = os.environ.get(
    "CHROME", "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
)
WIN = CHROME.endswith(".exe")


def _p(path: Path) -> str:
    if not WIN:
        return str(path)
    return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip()


def export(name: str) -> None:
    svg_path = FIG_DIR / f"{name}.svg"
    svg = svg_path.read_text(encoding="utf-8")
    w, h = (int(float(v)) for v in re.search(r'width="([\d.]+)" height="([\d.]+)"', svg).groups())
    page = FIG_DIR / f".{name}.export.html"
    page.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        f"@page{{size:{w}px {h}px;margin:0}}html,body{{margin:0;padding:0;background:#fff}}"
        "svg{display:block}</style></head><body>" + svg + "</body></html>",
        encoding="utf-8",
    )
    base = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars"]
    try:
        subprocess.run(
            base + ["--no-pdf-header-footer", f"--print-to-pdf={_p(FIG_DIR / (name + '.pdf'))}", _p(page)],
            check=True, capture_output=True, timeout=120,
        )
        subprocess.run(
            base + ["--force-device-scale-factor=3", f"--window-size={w},{h}",
                    f"--screenshot={_p(FIG_DIR / (name + '.png'))}", _p(page)],
            check=True, capture_output=True, timeout=120,
        )
    finally:
        page.unlink(missing_ok=True)
    print(f"exported {name}: {w}x{h}px")


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(p.stem for p in FIG_DIR.glob("fig*.svg"))
    for n in names:
        export(n)
