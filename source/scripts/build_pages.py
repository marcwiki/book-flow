from pathlib import Path
import shutil
import markdown


def main() -> None:
  site_dir = Path("_site")
  out_dir = Path("out/manual")

  for sub in ("de", "en", "de-en", "downloads"):
    (site_dir / sub).mkdir(parents=True, exist_ok=True)

  shutil.copytree(
      out_dir / "manual_de_html", site_dir / "de", dirs_exist_ok=True
  )
  shutil.copytree(
      out_dir / "manual_en_html", site_dir / "en", dirs_exist_ok=True
  )
  shutil.copytree(
      out_dir / "manual_de-en_html", site_dir / "de-en", dirs_exist_ok=True
  )

  for file_path in list(out_dir.glob("*.pdf")) + list(out_dir.glob("*.epub")):
    shutil.copy2(file_path, site_dir / "downloads" / file_path.name)

  readme_text = Path("README.md").read_text(encoding="utf-8")
  readme_html = markdown.markdown(
      readme_text, extensions=["fenced_code", "tables", "toc"]
  )

  html = f"""<!DOCTYPE html>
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
    a {{ color: #0969da; }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="container">
      <h1>Book-Flow Manual &amp; Downloads</h1>
      <p>Read the complete user manual online or download print-ready PDF and EPUB 3 editions.</p>
      <div class="grid">
        <div class="card">
          <div class="card-title">Deutsch (DE)</div>
          <div class="links">
            <a href="./de/">Online lesen (HTML)</a> &middot;
            <a href="./downloads/manual_de.pdf">PDF</a> &middot;
            <a href="./downloads/manual_de.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">English (EN)</div>
          <div class="links">
            <a href="./en/">Read Online (HTML)</a> &middot;
            <a href="./downloads/manual_en.pdf">PDF</a> &middot;
            <a href="./downloads/manual_en.epub">EPUB</a>
          </div>
        </div>
        <div class="card">
          <div class="card-title">Bilingual (DE&ndash;EN)</div>
          <div class="links">
            <a href="./de-en/">Synopsis (HTML)</a> &middot;
            <a href="./downloads/manual_de-en.pdf">PDF</a> &middot;
            <a href="./downloads/manual_de-en.epub">EPUB</a>
          </div>
        </div>
      </div>
    </div>
  </header>
  <main class="container">
    {readme_html}
  </main>
</body>
</html>
"""
  (site_dir / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
  main()
