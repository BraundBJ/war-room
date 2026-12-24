"""Combine the page template and its data bundles."""
from pathlib import Path
import sys
from pipeline.succession import publish

work, repo = map(Path, sys.argv[1:3])
site = repo / "site"
(repo / "public").mkdir(exist_ok=True)
page = (site / "page.src.html").read_text()
page = page.replace("__SUCCESSION_JS__", (site / "succession.js").read_text())
page = page.replace("__SUCCESSION_CSS__", (site / "succession.css").read_text())
page = page.replace("__SUCCESSION_DATA__", publish(work, repo).replace("</", "<\\/"))
page = page.replace("__DATA__", (work / "site/data.json").read_text().replace("</", "<\\/"))
html = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
        + page + "\n</html>\n")
(repo / "public/index.html").write_text(html)
print("wrote public/index.html", round(len(html) / 1024), "KB")
