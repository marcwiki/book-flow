import markdown
from pathlib import Path
import shutil
import os
import stat

def remove_readonly(func, path, excinfo):
  os.chmod(path, stat.S_IWRITE)
  func(path)

def main() -> None:
  site_dir = Path("_site")
  out_dir = Path("out/manual_")

  if site_dir.exists():
    shutil.rmtree(site_dir, onexc=remove_readonly)

  site_dir.mkdir(parents=True, exist_ok=True)
  (site_dir / "downloads").mkdir(parents=True, exist_ok=True)

  # 1. styles.css auf oberster Ebene (_site/styles.css) kopieren
  if (out_dir / "styles.css").exists():
    shutil.copy2(out_dir / "styles.css", site_dir / "styles.css")

  # 2. Single-File HTMLs auf oberster Ebene kopieren -> <link href="styles.css"> stimmt zu 100 %
  for html_file in out_dir.glob("*.html"):
    shutil.copy2(html_file, site_dir / html_file.name)

  # 3. Multi-Page HTML-Ordner ebenfalls kopieren -> <link href="../styles.css"> stimmt auch zu 100 %
  for html_dir in out_dir.glob("*_html"):
    if html_dir.is_dir():
      shutil.copytree(html_dir, site_dir / html_dir.name, dirs_exist_ok=True)

  # 4. PDF & EPUB Downloads kopieren
  for file_path in list(out_dir.glob("*.pdf")) + list(out_dir.glob("*.epub")):
    shutil.copy2(file_path, site_dir / "downloads" / file_path.name)

  readme_text = Path("README.md").read_text(encoding="utf-8")
  # Converts Markdown—including tables and code blocks—directly to HTML
  readme_html = markdown.markdown(
    readme_text,
    extensions=["tables", "fenced_code"]
  )

  page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Book-Flow – Documentation &amp; Project Overview</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #1f2328; line-height: 1.6; margin: 0; background: #fff; }}
    .hero {{ background: #f6f8fa; border-bottom: 1px solid #d0d7de; padding: 2rem 1.5rem; }}
    .container {{ max-width: 920px; margin: 0 auto; }}
    .hero h1 {{ margin: 0 0 0.5rem 0; font-size: 1.8rem; }}
    .hero p {{ margin: 0 0 1.25rem 0; color: #57606a; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1rem; }}
    .card {{ background: #fff; border: 1px solid #d0d7de; border-radius: 8px; padding: 1rem 1.25rem; }}
    .card-title {{ font-weight: 600; margin-bottom: 0.4rem; }}
    .links a {{ color: #0969da; text-decoration: none; font-weight: 500; font-size: 0.92rem; }}
    .links a:hover {{ text-decoration: underline; }}
    main {{ padding: 2rem 1.5rem 4rem; }}
    pre {{ background: #f6f8fa; padding: 1rem; border-radius: 6px; overflow-x: auto; border: 1px solid #d0d7de; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.9em; }}
    h2 {{ border-bottom: 1px solid #d8dee4; padding-bottom: 0.3rem; margin-top: 2rem; }}
    table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
    th, td {{ border: 1px solid #d0d7de; padding: 0.5rem 0.75rem; text-align: left; }}
    th {{ background: #f6f8fa; }}
    a {{ color: #0969da; }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="container">
      <h1>Book-Flow Manual &amp; Downloads</h1>
      <p>Read the complete user manual_ online or download print-ready PDF and EPUB 3 editions.</p>
      <div class="grid">
        <div class="card">
          <div class="card-title">Deutsch (DE)</div>
          <div class="links">
            <a href="./manual_de.html">Online lesen (HTML)</a> &middot;
            <a href="./downloads/manual_de.pdf">PDF</a> &middot;
            <a href="./downloads/manual_de.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">English (EN)</div>
          <div class="links">
            <a href="./manual_en.html">Read Online (HTML)</a> &middot;
            <a href="./downloads/manual_en.pdf">PDF</a> &middot;
            <a href="./downloads/manual_en.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">Russian (RU)</div>
          <div class="links">
            <a href="./manual_ru.html">Read Online (HTML)</a> &middot;
            <a href="./downloads/manual_ru.pdf">PDF</a> &middot;
            <a href="./downloads/manual_ru.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">Bilingual (DE&ndash;EN)</div>
          <div class="links">
            <a href="./manual_de-en.html">Synopsis (HTML)</a> &middot;
            <a href="./downloads/manual_de-en.pdf">PDF</a> &middot;
            <a href="./downloads/manual_de-en.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">Bilingual (DE&ndash;RU)</div>
          <div class="links">
            <a href="./manual_de-ru.html">Synopsis (HTML)</a> &middot;
            <a href="./downloads/manual_de-ru.pdf">PDF</a> &middot;
            <a href="./downloads/manual_de-ru.epub">EPUB</a>
          </div>
        </div>
      </div>
    </div>
  </header>
  <main class="container" id="readme-content">
      {readme_html}
  </main>
</body>
</html>
"""
  (site_dir / "index.html").write_text(page_html, encoding="utf-8")


if __name__ == "__main__":
  main()

