"""Print a chart-first HTML page to an A4 PDF with headless Chromium, laying blocks out by real measurement.

Usage:  python print/print_pdf.py <page.html> <out.pdf> [--dark]

Steps: open the page -> wait for fonts -> switch to print media -> run paginate.js (packs .wrap blocks onto
.page boxes, shrinks a chart a little rather than leave half a page empty, splits long tables and paragraphs)
-> save the PDF. Needs `pip install playwright` and either `playwright install chromium` or a system Chrome
(set PDF_BROWSER_CHANNEL=chrome to use it).
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    src, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    dark = "--dark" in sys.argv
    with sync_playwright() as p:
        channel = os.environ.get("PDF_BROWSER_CHANNEL")
        b = p.chromium.launch(**({"channel": channel} if channel else {}))
        pg = b.new_page(color_scheme="dark" if dark else "light", viewport={"width": 1000, "height": 1400})
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(src.as_uri(), wait_until="networkidle")
        pg.evaluate(f"document.documentElement.setAttribute('data-theme', '{'dark' if dark else 'light'}')")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(500)
        pg.emulate_media(media="print")
        pg.wait_for_timeout(300)
        pages = pg.evaluate((HERE / "paginate.js").read_text(encoding="utf-8"))
        pg.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True,
               margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        b.close()
    print(f"{out.name}: {pages} pages" + (f", page errors: {errors}" if errors else ""))


if __name__ == "__main__":
    main()
