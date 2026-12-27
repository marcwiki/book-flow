"""Client-side CodeMirror syntax highlighter and appearance themes for Typst in NiceGUI."""

from __future__ import annotations

from nicegui import ui

TYPST_HIGHLIGHT_HEAD_HTML = """
<style>
  :root {
    --bf-editor-bg: #ffffff;
    --bf-editor-fg: #1e293b;
    --bf-editor-gutter: #f8fafc;
    --bf-editor-active: #f1f5f9;
    --bf-editor-font: ui-monospace, 'JetBrains Mono', 'Fira Code', monospace;
    --bf-editor-size: 14px;
  }
  html[data-bf-theme="sepia"] {
    --bf-editor-bg: #fbf5e9;
    --bf-editor-fg: #3b2f23;
    --bf-editor-gutter: #f3ead8;
    --bf-editor-active: #efe3cb;
  }
  html[data-bf-theme="dark"] {
    --bf-editor-bg: #0f172a;
    --bf-editor-fg: #e2e8f0;
    --bf-editor-gutter: #1e293b;
    --bf-editor-active: #1e293b;
  }
  .cm-editor {
    background-color: var(--bf-editor-bg) !important;
    color: var(--bf-editor-fg) !important;
    font-family: var(--bf-editor-font) !important;
    font-size: var(--bf-editor-size) !important;
  }
  .cm-editor .cm-gutters {
    background-color: var(--bf-editor-gutter) !important;
    color: #94a3b8 !important;
    border-right: 1px solid rgba(148, 163, 184, 0.25) !important;
  }
  .cm-editor .cm-activeLine {
    background-color: var(--bf-editor-active) !important;
  }
  .cm-editor .cm-content {
    white-space: pre-wrap !important;
    word-break: break-word;
    caret-color: var(--bf-editor-fg) !important;
  }
  .cm-typst-heading { color: #1d4ed8; font-weight: 700; }
  .cm-typst-label   { color: #059669; font-weight: 600; }
  .cm-typst-func    { color: #7c3aed; font-weight: 600; }
  .cm-typst-comment { color: #64748b; font-style: italic; }
  .cm-typst-math    { color: #b45309; }
  html[data-bf-theme="dark"] .cm-typst-heading { color: #60a5fa; }
  html[data-bf-theme="dark"] .cm-typst-comment { color: #94a3b8; }
</style>
<script>
window.applyEditorAppearance = function(opts) {
  const saved = JSON.parse(localStorage.getItem('bf_editor_appearance') || '{}');
  const cfg = Object.assign({ theme: 'light', font: 'mono', size: 14 }, saved, opts || {});
  localStorage.setItem('bf_editor_appearance', JSON.stringify(cfg));

  document.documentElement.setAttribute('data-bf-theme', cfg.theme);
  const fontMap = {
    mono: "ui-monospace, 'JetBrains Mono', 'Fira Code', monospace",
    serif: "Georgia, 'Merriweather', 'Times New Roman', serif",
    sans: "system-ui, -apple-system, 'Inter', sans-serif"
  };
  document.documentElement.style.setProperty('--bf-editor-font', fontMap[cfg.font] || fontMap.mono);
  document.documentElement.style.setProperty('--bf-editor-size', cfg.size + 'px');
};

window.runTypstHighlight = function() {
  document.querySelectorAll('.cm-content .cm-line').forEach(line => {
    const raw = line.textContent || '';
    line.classList.remove('cm-typst-comment', 'cm-typst-heading');
    if (raw.trimStart().startsWith('//')) {
      line.classList.add('cm-typst-comment');
    } else if (/^=+\\s/.test(raw.trimStart())) {
      line.classList.add('cm-typst-heading');
    }
  });
};

window.getTypstCursorLine = function() {
  const cm = document.querySelector('.cm-editor');
  if (!cm) return 1;
  const activeLine = cm.querySelector('.cm-activeLine');
  if (!activeLine) return 1;
  const activeTop = activeLine.getBoundingClientRect().top;
  let bestLine = 1;
  let bestDist = Infinity;
  cm.querySelectorAll('.cm-lineNumbers .cm-gutterElement').forEach(el => {
    const num = parseInt(el.textContent.trim(), 10);
    if (!isNaN(num)) {
      const dist = Math.abs(el.getBoundingClientRect().top - activeTop);
      if (dist < bestDist) {
        bestDist = dist;
        bestLine = num;
      }
    }
  });
  return bestLine;
};

document.addEventListener('keydown', function(e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        e.stopPropagation();
        const btn = document.getElementById('btn-save-lint');
        if (btn) btn.click();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'j') {
        e.preventDefault();
        e.stopPropagation();
        const jumpBtn = document.getElementById('btn-jump-pdf');
        if (jumpBtn) jumpBtn.click();
    }
}, true);

document.addEventListener('DOMContentLoaded', () => window.applyEditorAppearance());
</script>
"""


def register_typst_highlighter() -> None:
    """Injects Typst line styling, shortcuts, and appearance themes into the NiceGUI page."""
    ui.add_head_html(TYPST_HIGHLIGHT_HEAD_HTML)
