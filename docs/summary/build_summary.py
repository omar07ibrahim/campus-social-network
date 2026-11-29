#!/usr/bin/env python3
"""Build docs/summary.pdf from docs/summary/summary.md and the diagram sources.

``MERMAID:<file>`` lines are replaced by the first Mermaid block of
``docs/diagrams/<file>``, so the PDF always shows the committed diagram sources.

    pip install markdown playwright && playwright install chromium
    python docs/summary/build_summary.py
"""

import re
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
OUTPUT = DOCS / "summary.pdf"
FENCE = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)

STYLE = """
body { font-family: Helvetica, Arial, sans-serif; font-size: 8.6pt; line-height: 1.32; color: #111; }
h1 { font-size: 15pt; margin: 0 0 4px; }
h2 { font-size: 10.5pt; margin: 9px 0 4px; border-bottom: 1px solid #999; }
table { border-collapse: collapse; width: 100%; font-size: 7.8pt; }
th, td { border: 1px solid #aaa; padding: 2px 4px; text-align: left; vertical-align: top; }
th { background: #eee; }
code { font-size: 7.6pt; background: #f2f2f2; padding: 0 2px; }
p { margin: 3px 0; }
a { color: #1f4fbf; }
.diagram { text-align: center; page-break-inside: avoid; }
.diagram svg { max-width: 100%; height: auto; }
.d-c4-container svg { max-height: 112mm; }
.d-c4-component svg { max-height: 132mm; }
/* The ER diagram is much wider than tall: rotate it to use the full page height. */
.d-er-diagram { position: relative; height: 246mm; margin: 0; overflow: hidden; }
.d-er-diagram svg { position: absolute; top: 50%; left: 50%; width: 244mm !important;
  max-width: none !important; height: auto; max-height: 186mm;
  transform: translate(-50%, -50%) rotate(90deg); }
.break { page-break-before: always; }
"""


def build_html() -> str:
    """Markdown → HTML with Mermaid placeholders filled from docs/diagrams."""
    text = (HERE / "summary.md").read_text(encoding="utf-8")
    blocks: list[tuple[str, str]] = []

    def take(match: re.Match) -> str:
        name = match.group(1).strip()
        source = (DOCS / "diagrams" / name).read_text(encoding="utf-8")
        blocks.append((name, FENCE.search(source).group(1)))
        return f"\n\nDIAGRAM{len(blocks) - 1}\n\n"

    text = re.sub(r"^MERMAID:(.+)$", take, text, flags=re.MULTILINE)
    html = markdown.markdown(text, extensions=["tables"])
    for i, (name, code) in enumerate(blocks):
        css = "d-" + name.removesuffix(".md")
        html = html.replace(f"<p>DIAGRAM{i}</p>", f'<pre class="mermaid diagram {css}">{code}</pre>')
    # Each diagram heading starts a new page section to keep the PDF at three pages.
    html = html.replace("<h2>Container diagram", '<h2 class="break">Container diagram')
    html = html.replace("<h2>Entity relationship", '<h2 class="break">Entity relationship')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{STYLE}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad: true, securityLevel: "loose",
  flowchart: {{useMaxWidth: true}}, er: {{useMaxWidth: true}}}});</script>
</head><body>{html}</body></html>"""


def main() -> None:
    """Render with headless Chromium and print to A4 PDF."""
    html_path = HERE / "_summary.html"
    html_path.write_text(build_html(), encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(html_path.as_uri())
        page.wait_for_function("document.querySelectorAll('.mermaid svg').length === 3", timeout=30000)
        page.pdf(path=str(OUTPUT), format="A4", print_background=True,
                 margin={"top": "11mm", "bottom": "11mm", "left": "11mm", "right": "11mm"})
        browser.close()
    html_path.unlink()
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
