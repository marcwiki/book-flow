<script lang="ts">
	import * as pdfjsLib from 'pdfjs-dist';
	import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

	pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

	let {
		pdfBytes = null,
		errorMsg = null,
		compiling = false,
		jumpMap = [],
		onPageDblClick
	}: {
		pdfBytes: Uint8Array | null;
		errorMsg: string | null;
		compiling: boolean;
		jumpMap?: Array<{ text: string; page: number; y: number }>;
		onPageDblClick?: (snippets: string[]) => void;
	} = $props();

	let pagesContainer: HTMLDivElement;
	let pageCanvases: HTMLCanvasElement[] = [];
	let pageItems: Array<Array<{ str: string; y: number }>> = [];
	let syncBadge = $state<string | null>(null);
	let badgeTimer: ReturnType<typeof setTimeout>;

	function showBadge(text: string) {
		syncBadge = text;
		clearTimeout(badgeTimer);
		badgeTimer = setTimeout(() => (syncBadge = null), 1800);
	}

	/** Scrollt exakt zur Zeile/Stelle im PDF, auf der der Cursor im Editor steht. */
	export function scrollToSnippet(snippet: string, _ratio: number) {
		if (!pagesContainer || pageCanvases.length === 0) return;
		const needle = snippet.toLowerCase().trim();
		if (needle.length < 4) return;

		const words = needle.split(/\s+/).filter((w) => w.length >= 3);
		const shortNeedle = needle.slice(0, 32);

		let bestPageIdx = -1;
		let bestY = 0;
		let bestScore = 0;

		// 1. Suche über alle PDF-Textzeilen & deren exakte Y-Koordinaten
		for (let pIdx = 0; pIdx < pageItems.length; pIdx++) {
			const items = pageItems[pIdx];
			for (let i = 0; i < items.length; i++) {
				// 3 aufeinanderfolgende PDF-Chunks verbinden (deckt Zeilenumbrüche ab)
				const windowText = `${items[i].str} ${items[i + 1]?.str ?? ''} ${items[i + 2]?.str ?? ''}`
					.toLowerCase()
					.replace(/\s+/g, ' ');

				if (windowText.includes(shortNeedle)) {
					// Letzter exakter Treffer gewinnt (überspringt Inhaltsverzeichnis vorn im Buch)
					bestPageIdx = pIdx;
					bestY = items[i].y;
					bestScore = 999;
				} else if (bestScore < 999 && words.length >= 2) {
					let matchedWords = 0;
					for (const w of words) {
						if (windowText.includes(w)) matchedWords++;
					}
					const score = matchedWords / words.length;
					if (score >= 0.6 && score >= bestScore) {
						bestScore = score;
						bestPageIdx = pIdx;
						bestY = items[i].y;
					}
				}
			}
		}

		// 2. Fallback auf Typsts jumpMap
		if (bestPageIdx < 0 && jumpMap.length > 0) {
			const matches = jumpMap.filter((entry) => entry.text.toLowerCase().includes(needle.slice(0, 25)));
			const best = matches[matches.length - 1];
			if (best) {
				bestPageIdx = best.page - 1;
				bestY = best.y * 1.35;
			}
		}

		if (bestPageIdx < 0 || bestPageIdx >= pageCanvases.length) {
			showBadge(`Keine PDF-Stelle für: „${snippet.slice(0, 24)}…“`);
			return;
		}

		const canvas = pageCanvases[bestPageIdx];
		// Canvas-Pixel in tatsächliche gerenderte DOM-Höhe umrechnen (falls skaliert)
		const renderRatio = canvas.clientHeight / Math.max(1, canvas.height);
		const scaledY = bestY * renderRatio;
		const targetScrollTop = Math.max(0, canvas.offsetTop + scaledY - pagesContainer.clientHeight * 0.35);

		pagesContainer.scrollTo({
			top: targetScrollTop,
			behavior: 'smooth'
		});
		canvas.classList.add('ring-2', 'ring-sky-500');
		setTimeout(() => canvas.classList.remove('ring-2', 'ring-sky-500'), 800);
		showBadge(`Seite ${bestPageIdx + 1}`);
	}

	async function renderPdf(data: Uint8Array) {
		if (!pagesContainer) return;
		const scrollTop = pagesContainer.scrollTop;

		const loadingTask = pdfjsLib.getDocument({ data: data.slice() });
		const pdf = await loadingTask.promise;

		const fragment = document.createDocumentFragment();
		const nextCanvases: HTMLCanvasElement[] = [];
		const nextItems: Array<Array<{ str: string; y: number }>> = [];

		for (let pageNum = 1; pageNum <= pdf.numPages; pageNum++) {
			const page = await pdf.getPage(pageNum);
			const viewport = page.getViewport({ scale: 1.35 });

			const textContent = await page.getTextContent();
			const positionedItems = textContent.items
				.filter((item): item is { str: string; transform: number[] } => 'str' in item && 'transform' in item)
				.map((item) => {
					const [, canvasY] = viewport.convertToViewportPoint(item.transform[4], item.transform[5]);
					return { str: item.str.trim(), y: canvasY };
				})
				.filter((item) => item.str.length > 0);

			nextItems.push(positionedItems);

			const canvas = document.createElement('canvas');
			canvas.width = viewport.width;
			canvas.height = viewport.height;
			canvas.title = 'Doppelklick: Im Typst-Editor exakt zu dieser Zeile springen';
			canvas.className =
				'mx-auto my-4 cursor-pointer rounded bg-white shadow-md transition-shadow max-w-full h-auto';

			canvas.onclick = (e: MouseEvent) => {
				if (!onPageDblClick) return;
				const scaleFactor = canvas.height / Math.max(1, canvas.clientHeight);
				const clickY = e.offsetY * scaleFactor;

				const candidates = positionedItems
					.filter((item) => item.str.length >= 10)
					.sort((a, b) => Math.abs(a.y - clickY) - Math.abs(b.y - clickY))
					.map((item) => item.str)
					.slice(0, 10);

				onPageDblClick(candidates);
			};

			const ctx = canvas.getContext('2d');
			if (ctx) {
				await page.render({ canvasContext: ctx, viewport }).promise;
			}
			fragment.appendChild(canvas);
			nextCanvases.push(canvas);
		}

		pageItems = nextItems;
		pageCanvases = nextCanvases;
		pagesContainer.replaceChildren(fragment);
		pagesContainer.scrollTop = scrollTop;
	}

	$effect(() => {
		if (pdfBytes) {
			renderPdf(pdfBytes);
		}
	});
</script>

<div class="relative flex h-full min-h-0 w-full flex-col bg-slate-100">
	{#if compiling}
		<div class="absolute top-2 right-4 z-10 rounded bg-slate-800/80 px-2.5 py-1 text-xs text-white">
			Kompiliere Typst…
		</div>
	{/if}

	{#if syncBadge}
		<div class="absolute bottom-3 right-4 z-10 rounded bg-sky-700/90 px-2.5 py-1 text-xs text-white shadow">
			{syncBadge}
		</div>
	{/if}

	{#if errorMsg}
		<div class="m-4 shrink-0 rounded border border-red-300 bg-red-50 p-4 font-mono text-xs whitespace-pre-wrap text-red-800">
			{errorMsg}
		</div>
	{/if}

	<div bind:this={pagesContainer} class="min-h-0 flex-1 overflow-y-auto p-4">
		{#if !pdfBytes && !errorMsg}
			<p class="mt-12 text-center text-sm text-slate-400">Noch keine Vorschau geladen.</p>
		{/if}
	</div>
</div>
