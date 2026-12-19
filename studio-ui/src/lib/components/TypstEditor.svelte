<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { EditorSelection, EditorState } from '@codemirror/state';
	import { EditorView, keymap, lineNumbers, highlightActiveLine } from '@codemirror/view';
	import { defaultKeymap, history, historyKeymap } from '@codemirror/commands';
	import { syntaxHighlighting, defaultHighlightStyle } from '@codemirror/language';
	import { typstLanguage } from '#lib/editor/typstLang';

	let {
		value = $bindable(''),
		onChange,
		onSave,
		onCursorSync
	}: {
		value: string;
		onChange?: (val: string) => void;
		onSave?: () => void;
		onCursorSync?: (searchSnippet: string, ratio: number) => void;
	} = $props();

	let container: HTMLDivElement;
	let view: EditorView | null = null;
	let syncTimer: ReturnType<typeof setTimeout>;

	/** Entfernt Typst-Markup für den Abgleich mit dem gerenderten PDF-Text. */
	function cleanTypstForSearch(raw: string): string {
		if (raw.trim().startsWith('#include') || raw.trim().startsWith('#import')) return '';
		return raw
			.replace(/<[a-zA-Z0-9_.:-]+>/g, '')
			.replace(/^=+\s+/, '')
			.replace(/#[a-zA-Z_][a-zA-Z0-9_-]*(\([^)]*\))?/g, '')
			.replace(/[*_`[\]"]/g, '')
			.replace(/\s+/g, ' ')
			.trim();
	}

	/** Liest den aktuellen Text unter dem Cursor aus und meldet ihn an die PDF-Vorschau. */
	export function syncNow() {
		if (!view || !onCursorSync) return;
		const head = view.state.selection.main.head;
		const curLine = view.state.doc.lineAt(head);
		const totalLines = Math.max(1, view.state.doc.lines);
		const ratio = (curLine.number - 1) / totalLines;

		// Aktuelle Zeile + Nachbarzeilen des Absatzes sammeln
		const lines: string[] = [];
		for (let ln = Math.max(1, curLine.number - 1); ln <= Math.min(totalLines, curLine.number + 2); ln++) {
			const cleaned = cleanTypstForSearch(view.state.doc.line(ln).text);
			if (cleaned && !cleaned.startsWith('//')) {
				lines.push(cleaned);
			}
		}

		const currentClean = cleanTypstForSearch(curLine.text);
		const combined = lines.join(' ').replace(/\s+/g, ' ').trim();
		const snippet = currentClean.length >= 8 ? currentClean : combined;

		if (snippet.length >= 4) {
			onCursorSync(snippet.slice(0, 120), ratio);
		}
	}

	export function jumpToText(candidates: string[]): boolean {
		if (!view) return false;
		const fullText = view.state.doc.toString();

		for (const rawCandidate of candidates) {
			const needle = rawCandidate.trim();
			if (needle.length < 8) continue;

			const directIdx = fullText.indexOf(needle);
			if (directIdx >= 0) {
				view.dispatch({
					selection: EditorSelection.single(directIdx, directIdx + needle.length),
					effects: EditorView.scrollIntoView(directIdx, { y: 'center' })
				});
				view.focus();
				return true;
			}

			const words = needle.split(/\s+/).filter((w) => w.length >= 3).slice(0, 6);
			if (words.length >= 2) {
				const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
				const fuzzyRe = new RegExp(escaped.join('[*_`\\[\\]\\s\\n]{1,12}'), 'i');
				const match = fuzzyRe.exec(fullText);
				if (match) {
					view.dispatch({
						selection: EditorSelection.single(match.index, match.index + match[0].length),
						effects: EditorView.scrollIntoView(match.index, { y: 'center' })
					});
					view.focus();
					return true;
				}
			}
		}
		return false;
	}

	onMount(() => {
		const customKeymap = keymap.of([
			{
				key: 'Mod-s',
				run: () => {
					onSave?.();
					return true;
				}
			},
			{
				key: 'Mod-j',
				run: () => {
					syncNow();
					return true;
				}
			}
		]);

		const state = EditorState.create({
			doc: value,
			extensions: [
				lineNumbers(),
				highlightActiveLine(),
				history(),
				keymap.of([...defaultKeymap, ...historyKeymap]),
				customKeymap,
				typstLanguage,
				syntaxHighlighting(defaultHighlightStyle),
				EditorView.lineWrapping,
				EditorView.updateListener.of((update) => {
					if (update.docChanged) {
						const nextVal = update.state.doc.toString();
						value = nextVal;
						onChange?.(nextVal);
					}
					if (update.selectionSet) {
						clearTimeout(syncTimer);
						syncTimer = setTimeout(() => syncNow(), 150);
					}
				}),
                EditorView.theme({
                    '&': {
                        height: '100%',
                        maxHeight: '100%',
                        fontSize: 'var(--bf-editor-size, 15px)',
                        backgroundColor: 'var(--bf-surface)',
                        color: 'var(--bf-text)'
                    },
                    '.cm-gutters': {
                        backgroundColor: 'var(--bf-surface-alt)',
                        color: 'var(--bf-text-muted)',
                        borderRight: '1px solid var(--bf-border)'
                    },
                    '.cm-activeLine': {
                        backgroundColor: 'var(--bf-active-row)'
                    },
                    '.cm-cursor': {
                        borderLeftColor: 'var(--bf-text)'
                    },
                    '.cm-scroller': {
                        overflow: 'auto',
                        fontFamily: 'var(--bf-editor-font, ui-monospace, monospace)'
                    }
                })
			]
		});

		view = new EditorView({ state, parent: container });
	});

	$effect(() => {
		if (view && value !== view.state.doc.toString()) {
			view.dispatch({
				changes: { from: 0, to: view.state.doc.length, insert: value }
			});
		}
	});

	onDestroy(() => {
		clearTimeout(syncTimer);
		view?.destroy();
	});
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	bind:this={container}
	onclick={() => setTimeout(() => syncNow(), 50)}
	class="h-full max-h-full min-h-0 w-full border-r border-slate-200"
></div>
