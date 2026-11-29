# chart-first-report-kit

A small kit for chart-first HTML reports: a calm day/night theme, a Markdown-to-page weekly review generator, and a measure-based A4 PDF printer that keeps charts with their titles.

> UI labels and the style guide are in Chinese. All example data is fictional.

![Report demo](docs/screenshot.png)

More screenshots: [weekly review page](docs/weekly-review.png), [theme specimen, dark](docs/specimen-dark.png).

## What's inside

- **Paper & Ink theme** (`theme/paper-ink.css`, `theme/specimen.html`, `docs/paper-ink-style.zh.md`): framework-free CSS with RGB-triplet colour tokens, day and night themes (`data-theme="day|night"`, follows the system when unset), type scale, components, and a three-colour categorical data-viz palette checked with a palette validator (colour distance, colour-blind simulation, lightness band) on the card background of both themes. The example report and the generated weekly page carry their own styles and use `data-theme="light|dark"` for the same thing (`light` = `day`, `dark` = `night`); each file recognises only its own pair. The style guide ends with a checklist and a prompt template for asking an AI to build a page in this style.
- **Weekly review generator** (`weekly/`):
  - `week_stats.py` reads `git log` from one or more repos, assigns each commit to a work line by path regex, and counts commits per week, per day of the latest week, and optional decisions from a Markdown log. Everything is set in a JSON config.
  - `build_weekly.py` turns a Markdown log (one section per week, fixed labels) plus that stats JSON into one self-contained page: a "this week" hero, a swim-lane timeline with numbered milestones, commits stacked by line, collapsible week cards and "change ladders". Work lines use a seven-colour categorical palette (`--c1`…`--c7` in `build_weekly.py`), since a weekly page often has more lines than the theme's three colours. Pure standard library.
- **PDF printing** (`print/`): `paginate.js` flattens the page into blocks and packs them onto fixed A4 boxes by real measurement: headings stay with what follows, a chart may shrink a little rather than leave half a page empty, long tables and paragraphs continue on the next page. `print_pdf.py` drives headless Chromium (Playwright) to run it and save the PDF, light or dark.
- **Examples** (`examples/`): a fictional weekly review (Markdown, stats, generated page) and a fictional quarterly report page with SVG charts, tooltips, a theme toggle, and its printed PDFs.

## Quick start

```bash
# weekly review page from the example (standard library only)
python weekly/build_weekly.py examples/weekly/review.md examples/weekly/stats.json out.html

# stats from your own repos: edit examples/weekly/config.json first
python weekly/week_stats.py examples/weekly/config.json stats.json

# print a page to A4 PDF
pip install playwright && playwright install chromium
python print/print_pdf.py examples/report/report-demo.html report.pdf --dark
```

Open `theme/specimen.html` in a browser to see every component in both themes.

## Page conventions for printing

`paginate.js` expects the content inside `.wrap`; sections as `section.card`; charts as `svg.chart`; chart titles `.ctitle`, notes `.foot`, side-by-side pairs `.two > .box2`; tables `table.t`. `print/print.css` sizes the A4 boxes. See `examples/report/report-demo.html`.

## Tech stack

HTML, CSS custom properties, vanilla JavaScript and inline SVG; Python 3 standard library for generation; Playwright + Chromium for PDF.

## Layout

```
theme/      paper-ink.css, specimen.html
docs/       style guide (Chinese), screenshots
weekly/     week_stats.py, build_weekly.py
print/      paginate.js, print.css, print_pdf.py
examples/   weekly/ (md, config, stats, page), report/ (page, PDFs)
```

## My role

Solo project. I set the house style and the layout rules (conclusion first, numbered chart titles, captions on every chart, day/night), decided what each generator should draw, and used AI coding agents to implement it, reviewing each page and PDF before accepting it. The pieces were extracted from about 40 chart-first report pages I made for my own projects; those pages are private and not included.

## License

MIT, see [LICENSE](LICENSE). The theme's colour and type tokens were first set in the front end of TaskFlow, a team course project.
