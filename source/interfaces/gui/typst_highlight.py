"""Client-side CodeMirror syntax highlighter and appearance themes for Typst in NiceGUI."""

from __future__ import annotations

from nicegui import ui

TYPST_HIGHLIGHT_HEAD_HTML = """
<style>
  :root {
    --bf-bg: #f8fafc;
    --bf-surface: #ffffff;
    --bf-surface-alt: #f1f5f9;
    --bf-fg: #1e293b;
    --bf-fg-muted: #475569;
    --bf-border: #cbd5e1;
    --bf-editor-bg: #ffffff;
    --bf-editor-fg: #1e293b;
    --bf-editor-gutter: #f8fafc;
    --bf-editor-active: #f1f5f9;
    --bf-editor-font: ui-monospace, 'JetBrains Mono', 'Fira Code', monospace;
    --bf-ui-font: system-ui, -apple-system, 'Inter', sans-serif;
    --bf-editor-size: 14px;
    --bf-ui-size: 14px;
  }
  html[data-bf-theme="sepia"] {
    --bf-bg: #f5eedc;
    --bf-surface: #fbf5e9;
    --bf-surface-alt: #efe3cb;
    --bf-fg: #3b2f23;
    --bf-fg-muted: #6b5744;
    --bf-border: #d6c7ae;
    --bf-editor-bg: #fbf5e9;
    --bf-editor-fg: #3b2f23;
    --bf-editor-gutter: #f3ead8;
    --bf-editor-active: #efe3cb;
  }
  html[data-bf-theme="dark"] {
    --bf-bg: #0b1120;
    --bf-surface: #111827;
    --bf-surface-alt: #1e293b;
    --bf-fg: #e2e8f0;
    --bf-fg-muted: #94a3b8;
    --bf-border: #334155;
    --bf-editor-bg: #0f172a;
    --bf-editor-fg: #e2e8f0;
    --bf-editor-gutter: #1e293b;
    --bf-editor-active: #1e293b;
  }

  /* Global typography & surface adaptation across all Studio panels */
  html {
    font-size: var(--bf-ui-size) !important;
  }
  body, .q-page, .q-tab-panels, .q-tab-panel {
    background-color: var(--bf-bg) !important;
    color: var(--bf-fg) !important;
    font-family: var(--bf-ui-font) !important;
  }
  html[data-bf-theme="sepia"] .q-card,
  html[data-bf-theme="dark"] .q-card,
  html[data-bf-theme="sepia"] .bg-white,
  html[data-bf-theme="dark"] .bg-white {
    background-color: var(--bf-surface) !important;
    color: var(--bf-fg) !important;
    border-color: var(--bf-border) !important;
  }
  html[data-bf-theme="sepia"] .bg-slate-50,
  html[data-bf-theme="dark"] .bg-slate-50,
  html[data-bf-theme="sepia"] .bg-slate-100,
  html[data-bf-theme="dark"] .bg-slate-100,
  html[data-bf-theme="sepia"] .q-tabs,
  html[data-bf-theme="dark"] .q-tabs {
    background-color: var(--bf-surface-alt) !important;
    color: var(--bf-fg) !important;
  }
  html[data-bf-theme="sepia"] .text-slate-700,
  html[data-bf-theme="dark"] .text-slate-700,
  html[data-bf-theme="sepia"] .text-slate-800,
  html[data-bf-theme="dark"] .text-slate-800,
  html[data-bf-theme="sepia"] .text-slate-900,
  html[data-bf-theme="dark"] .text-slate-900 {
    color: var(--bf-fg) !important;
  }
  html[data-bf-theme="sepia"] .text-slate-500,
  html[data-bf-theme="dark"] .text-slate-500,
  html[data-bf-theme="sepia"] .text-slate-600,
  html[data-bf-theme="dark"] .text-slate-600 {
    color: var(--bf-fg-muted) !important;
  }
  html[data-bf-theme="dark"] .q-field__control,
  html[data-bf-theme="dark"] .q-field__native,
  html[data-bf-theme="dark"] .q-field__label,
  html[data-bf-theme="sepia"] .q-field__control,
  html[data-bf-theme="sepia"] .q-field__native {
    color: var(--bf-fg) !important;
  }
  .q-textarea textarea, .q-input input {
    font-size: var(--bf-ui-size) !important;
  }

  /* CodeMirror editor */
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
  const chosenFont = fontMap[cfg.font] || fontMap.mono;
  document.documentElement.style.setProperty('--bf-editor-font', chosenFont);
  document.documentElement.style.setProperty('--bf-ui-font', cfg.font === 'serif' ? fontMap.serif : fontMap.sans);
  document.documentElement.style.setProperty('--bf-editor-size', cfg.size + 'px');
  document.documentElement.style.setProperty('--bf-ui-size', cfg.size + 'px');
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
