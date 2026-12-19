<script lang="ts">
	import {
		fetchChapterSegments,
		saveSegmentTranslation,
		searchTmMatches,
		type SegmentItem,
		type TmMatchItem
	} from '#lib/api/client';

	let {
		bookId,
		fileStem,
		sourceLang,
		targetLang
	}: {
		bookId: string;
		fileStem: string;
		sourceLang: string;
		targetLang: string;
	} = $props();

	let segments = $state<SegmentItem[]>([]);
	let loading = $state(false);
	let errorMsg = $state<string | null>(null);
	let onlyUntranslated = $state(false);

	let activeIndex = $state<number>(0);
	let tmMatches = $state<TmMatchItem[]>([]);
	let loadingTm = $state(false);
	let savingKey = $state<string | null>(null);

	let approvedCount = $derived(segments.filter((s) => s.status === 'approved').length);
	let progressPct = $derived(segments.length > 0 ? Math.round((approvedCount / segments.length) * 100) : 0);

	let visibleSegments = $derived(
		segments
			.map((seg, idx) => ({ seg, idx }))
			.filter(({ seg }) => (!onlyUntranslated ? true : seg.status !== 'approved'))
	);

	async function loadSegments() {
		loading = true;
		errorMsg = null;
		try {
			segments = await fetchChapterSegments(bookId, fileStem, targetLang);
			const firstOpen = segments.findIndex((s) => s.status !== 'approved');
			const startIdx = firstOpen >= 0 ? firstOpen : 0;
			if (segments.length > 0) {
				await selectSegment(startIdx);
			} else {
				tmMatches = [];
			}
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Fehler beim Laden.';
		} finally {
			loading = false;
		}
	}

	async function selectSegment(idx: number) {
		if (idx < 0 || idx >= segments.length) return;
		activeIndex = idx;
		const current = segments[idx];
		loadingTm = true;
		try {
			tmMatches = await searchTmMatches(current.source_text, sourceLang, targetLang);
		} finally {
			loadingTm = false;
		}
	}

	function applyMatch(match: TmMatchItem) {
		if (!segments[activeIndex]) return;
		segments[activeIndex].target_text = match.target_text;
		if (segments[activeIndex].status === 'untranslated') {
			segments[activeIndex].status = 'draft';
		}
	}

	async function confirmSegment(idx: number, jumpNext = true) {
		const item = segments[idx];
		if (!item) return;

		savingKey = item.segment_key;
		const nextStatus: 'draft' | 'approved' = item.target_text.trim() ? 'approved' : 'draft';
		try {
			await saveSegmentTranslation(bookId, {
				file_stem: fileStem,
				segment_key: item.segment_key,
				source_lang: sourceLang,
				target_lang: targetLang,
				source_text: item.source_text,
				target_text: item.target_text,
				status: nextStatus
			});
			segments[idx].status = nextStatus;

			if (jumpNext) {
				const nextOpen = segments.findIndex((s, i) => i > idx && s.status !== 'approved');
				const targetIdx = nextOpen >= 0 ? nextOpen : Math.min(idx + 1, segments.length - 1);
				await selectSegment(targetIdx);
				requestAnimationFrame(() => {
					const el = document.getElementById(`seg-input-${targetIdx}`);
					el?.focus();
				});
			}
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Speichern fehlgeschlagen.';
		} finally {
			savingKey = null;
		}
	}

	function handleKeydown(e: KeyboardEvent, idx: number) {
		if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
			e.preventDefault();
			confirmSegment(idx, true);
		} else if (e.altKey && ['1', '2', '3', '4', '5'].includes(e.key)) {
			const match = tmMatches[Number(e.key) - 1];
			if (match) {
				e.preventDefault();
				applyMatch(match);
			}
		}
	}

	$effect(() => {
		if (bookId && fileStem && targetLang) {
			loadSegments();
		}
	});
</script>

<div
	class="flex h-full min-h-0 flex-1 overflow-hidden"
	style="font-family: var(--bf-cat-font); font-size: var(--bf-cat-size); background-color: var(--bf-bg); color: var(--bf-text);"
>
	<!-- Linke Spalte: Segment-Liste -->
	<div class="flex min-h-0 flex-1 flex-col overflow-hidden border-r" style="border-color: var(--bf-border);">
		<div
			class="flex shrink-0 items-center justify-between border-b px-4 py-2 text-xs"
			style="background-color: var(--bf-surface); border-color: var(--bf-border);"
		>
			<div class="flex items-center gap-3">
				<span class="font-medium">
					Fortschritt: {approvedCount} / {segments.length} ({progressPct}%)
				</span>
				<div class="h-1.5 w-28 overflow-hidden rounded-full bg-slate-200/50">
					<div class="h-full bg-emerald-600 transition-all" style="width: {progressPct}%"></div>
				</div>
			</div>

			<label class="flex cursor-pointer items-center gap-1.5" style="color: var(--bf-text-muted);">
				<input type="checkbox" bind:checked={onlyUntranslated} class="rounded" />
				<span>Nur offene Segmente</span>
			</label>
		</div>

		{#if errorMsg}
			<div class="m-3 rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800">
				{errorMsg}
			</div>
		{/if}

		<div class="min-h-0 flex-1 overflow-y-auto divide-y" style="border-color: var(--bf-border);">
			{#if loading}
				<p class="p-6 text-xs" style="color: var(--bf-text-muted);">Lade Segmente…</p>
			{:else if visibleSegments.length === 0}
				<p class="p-6 text-xs" style="color: var(--bf-text-muted);">Keine Segmente in dieser Ansicht.</p>
			{/if}

			{#each visibleSegments as { seg, idx } (seg.segment_key)}
				{@const isActive = idx === activeIndex}
				<div
					role="button"
					tabindex="-1"
					onclick={() => selectSegment(idx)}
					onkeydown={(e) => e.key === 'Enter' && selectSegment(idx)}
					class="grid grid-cols-12 gap-3 px-4 py-3 transition-colors"
					style="background-color: {isActive ? 'var(--bf-active-row)' : 'var(--bf-surface)'}; border-color: var(--bf-border);"
				>
					<!-- Nummer & Status -->
					<div class="col-span-1 flex flex-col items-start gap-1 pt-1 text-[11px]" style="color: var(--bf-text-muted);">
						<span>#{idx + 1}</span>
						{#if seg.status === 'approved'}
							<span class="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-medium text-emerald-800">OK</span>
						{:else if seg.status === 'draft'}
							<span class="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-medium text-sky-800">TM</span>
						{:else}
							<span class="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] text-slate-600">Offen</span>
						{/if}
					</div>

					<!-- Quelltext (nutzt deine gewählte CAT-Schriftgrösse) -->
					<div class="col-span-5 pt-1 leading-relaxed select-text">
						{seg.source_text}
					</div>

					<!-- Zieltext-Eingabe (nutzt ebenfalls deine gewählte CAT-Schriftgrösse) -->
					<div class="col-span-6 flex flex-col gap-1.5">
						<textarea
							id="seg-input-{idx}"
							rows="2"
							bind:value={segments[idx].target_text}
							onfocus={() => selectSegment(idx)}
							onkeydown={(e) => handleKeydown(e, idx)}
							placeholder="Übersetzung eingeben… (Ctrl+Enter zum Bestätigen)"
							class="w-full rounded border px-2.5 py-1.5 leading-relaxed focus:outline-none"
							style="font-family: var(--bf-cat-font); font-size: var(--bf-cat-size); background-color: var(--bf-bg); color: var(--bf-text); border-color: {isActive
								? 'var(--bf-accent)'
								: 'var(--bf-border)'};"
						></textarea>
						{#if isActive}
							<div class="flex items-center justify-between text-[11px]" style="color: var(--bf-text-muted);">
								<span class="font-mono">{seg.segment_key}</span>
								<button
									onclick={(e) => {
										e.stopPropagation();
										confirmSegment(idx, true);
									}}
									disabled={savingKey === seg.segment_key}
									class="rounded px-2.5 py-1 text-[11px] font-medium transition-opacity hover:opacity-90"
									style="background-color: var(--bf-accent); color: var(--bf-accent-fg);"
								>
									{savingKey === seg.segment_key ? 'Speichere…' : 'Bestätigen & Weiter (Ctrl+↵)'}
								</button>
							</div>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	</div>

	<!-- Rechte Spalte: RapidFuzz Translation Memory -->
	<aside
		class="flex min-h-0 w-80 shrink-0 flex-col"
		style="background-color: var(--bf-surface); border-color: var(--bf-border);"
	>
		<div
			class="shrink-0 border-b px-4 py-2 text-xs font-semibold"
			style="border-color: var(--bf-border);"
		>
			Translation Memory ({sourceLang} → {targetLang})
		</div>

		<div class="min-h-0 flex-1 overflow-y-auto p-3 space-y-2.5">
			{#if loadingTm}
				<p class="text-xs" style="color: var(--bf-text-muted);">Suche Treffer…</p>
			{:else if tmMatches.length === 0}
				<p class="text-xs" style="color: var(--bf-text-muted);">Keine ähnlichen Segmente im TM gefunden.</p>
			{/if}

			{#each tmMatches as match, mIdx}
				<button
					onclick={() => applyMatch(match)}
					class="w-full rounded border p-2.5 text-left transition-opacity hover:opacity-90"
					style="background-color: var(--bf-bg); border-color: var(--bf-border);"
				>
					<div class="flex items-center justify-between text-[11px]">
						<span
							class="rounded px-1.5 py-0.5 font-semibold {match.score >= 99
								? 'bg-emerald-100 text-emerald-800'
								: 'bg-amber-100 text-amber-800'}"
						>
							{match.score}% Match
						</span>
						<span style="color: var(--bf-text-muted);">Alt+{mIdx + 1}</span>
					</div>
					<p class="mt-1.5 text-[11px]" style="color: var(--bf-text-muted);">{match.source_text}</p>
					<p class="mt-1 font-medium" style="font-size: var(--bf-cat-size);">{match.target_text}</p>
				</button>
			{/each}
		</div>
	</aside>
</div>
