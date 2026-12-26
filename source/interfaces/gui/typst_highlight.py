"""Client-side CodeMirror syntax highlighter for Typst markup in NiceGUI."""

from __future__ import annotations

from nicegui import ui

TYPST_HIGHLIGHT_HEAD_HTML = """
<style>
  .cm-editor .cm-content { white-space: pre-wrap !important; word-break: break-word; }
  .cm-typst-heading { color: #1d4ed8; font-weight: 700; }
  .cm-typst-label   { color: #059669; font-weight: 600; }
  .cm-typst-func    { color: #7c3aed; font-weight: 600; }
  .cm-typst-comment { color: #64748b; font-style: italic; }
  .cm-typst-math    { color: #b45309; }
</style>
<script>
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

document.addEventListener('keydown', function(e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        e.stopPropagation();
        const btn = document.getElementById('btn-save-lint');
        if (btn) btn.click();
    }
}, true);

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
</script>
"""

def register_typst_highlighter() -> None:
    """Injects lightweight Typst line styling into the current NiceGUI page."""
    ui.add_head_html(TYPST_HIGHLIGHT_HEAD_HTML)
