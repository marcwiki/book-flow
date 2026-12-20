<script lang="ts">
	import { apiFetch } from '$lib/api/client';
	import { hasLocalBook } from '$lib/adapters/workspace';
	import {
		findLocalFuzzyMatches,
		readLocalXliffSegments,
		saveLocalXliffSegment
	} from '$lib/adapters/xliffLocal';

	interface SegmentRow {
		segment_key: string;
		source_text: string;
		target_text: string;
		status: string;
	}

	interface TmMatch {
		source_text: string;
		target_text: string;
		score: number;
		origin: string;
	}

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

	let segments = $state<SegmentRow[]>([]);
	let activeIndex = $state(0);
	let matches = $state<TmMatch[]>([]);
	let loading = $state(false);
	let savingKey = $state<string | null>(null);
	let errorMsg = $state<string | null>(null);
	let isOfflineMode = $state(false);

	let activeSegment = $derived(segments[activeIndex] ?? null);
	let translatedCount = $derived(segments.filter((s) => s.target_text.trim().length > 0).length);

	async function loadSegments() {
		if (!bookId || !fileStem || !targetLang) return;
		loading = true;
		errorMsg = null;

		const localAvailable = hasLocalBook(bookId);
		let serverError = '';

		// 1. Online-Server versuchen
		try {
			const res = await apiFetch(
				`/api/studio/books/${encodeURIComponent(bookId)}/segments?file_stem=${encodeURIComponent(fileStem)}&target_lang=${encodeURIComponent(targetLang)}`
			);
			if (res.ok) {
				segments = await res.json();
				isOfflineMode = false;
				activeIndex = 0;
				if (segments.length > 0) {
					await loadFuzzyMatches(segments[0]);
				}
				loading = false;
				return;
			}
			const errBody = await res.json().catch(() => ({}));
			serverError = errBody.detail || `HTTP ${res.status}`;
		} catch (e) {
			serverError = e instanceof Error ? e.message : 'Server nicht erreichbar';
		}

		// 2. Offline-Modus in Tauri: Direkt aus lokalen `.xlf`-Dateien laden
		if (localAvailable) {
			try {
				segments = await readLocalXliffSegments(bookId, fileStem, targetLang);
				isOfflineMode = true;
				activeIndex = 0;
				if (segments.length > 0) {
					await loadFuzzyMatches(segments[0]);
				}
			} catch (err) {
				errorMsg =
					err instanceof Error ? err.message : 'Lokale XLIFF-Datei konnte nicht geladen werden.';
				segments = [];
			} finally {
				loading = false;
			}
			return;
		}

		errorMsg = `Segmente konnten nicht vom Server geladen werden (${serverError}).`;
		loading = false;
	}


	async function loadFuzzyMatches(seg: SegmentRow) {
		if (isOfflineMode) {
			matches = await findLocalFuzzyMatches(bookId, targetLang, seg.source_text, segments);
			return;
		}

		try {
			const res = await apiFetch('/api/studio/tm/matches', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					query_text: seg.source_text,
					source_lang: sourceLang,
					target_lang: targetLang
				})
			});
			if (res.ok) {
				matches = await res.json();
			}
		} catch {
			matches = [];
		}
	}



	async function selectSegment(idx: number) {
		activeIndex = idx;
		const seg = segments[idx];
		if (seg) {
			await loadFuzzyMatches(seg);
		}
	}

	async function saveSegment(idx: number, advance = true) {
		const seg = segments[idx];
		if (!seg) return;
		savingKey = seg.segment_key;
		errorMsg = null;

		try {
			// 1. Wenn ein lokaler Buchordner in Tauri offen ist, lokale `.xlf`-Datei aktualisieren
			if (hasLocalBook(bookId)) {
				await saveLocalXliffSegment(
					bookId,
					fileStem,
					targetLang,
					seg.segment_key,
					seg.target_text,
					'translated'
				);
			}

			// 2. Online-Server aktualisieren (wenn verbunden)
			if (!isOfflineMode) {
				const res = await apiFetch(
					`/api/studio/books/${encodeURIComponent(bookId)}/translations`,
					{
						method: 'PUT',
						headers: { 'Content-Type': 'application/json' },
						body: JSON.stringify({
							file_stem: fileStem,
							segment_key: seg.segment_key,
							source_lang: sourceLang,
							source_text: seg.source_text,
							target_lang: targetLang,
							target_text: seg.target_text,
							status: 'approved'
						})
					}
				);
				if (!res.ok) {
					const err = await res.json().catch(() => ({}));
					const detail = Array.isArray(err.detail)
						? err.detail.map((d: { loc?: string[]; msg?: string }) => `${d.loc?.join('.')}: ${d.msg}`).join('; ')
						: err.detail;
					throw new Error(detail || `Speichern fehlgeschlagen (HTTP ${res.status})`);
				}
			}

			seg.status = seg.target_text.trim() ? 'approved' : 'untranslated';

			if (advance && idx + 1 < segments.length) {
				await selectSegment(idx + 1);
			}
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Fehler beim Speichern';
		} finally {
			savingKey = null;
		}
	}


	function applyMatch(match: TmMatch) {
		if (!activeSegment) return;
		activeSegment.target_text = match.target_text;
	}

	function handleKeydown(e: KeyboardEvent, idx: number) {
		if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
			e.preventDefault();
			saveSegment(idx, true);
		} else if (e.altKey && ['1', '2', '3', '4', '5'].includes(e.key)) {
			const mIdx = Number(e.key) - 1;
			if (matches[mIdx]) {
				e.preventDefault();
				applyMatch(matches[mIdx]);
			}
		}
	}

	$effect(() => {
		void bookId;
		void fileStem;
		void targetLang;
		loadSegments();
	});
</script>

<div class="flex min-h-0 flex-1 flex-col overflow-hidden" style="background-color: var(--bf-bg); color: var(--bf-text);">
	<!-- Statusleiste -->
	<div
		class="flex items-center justify-between border-b px-4 py-2 text-xs"
		style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text-muted);"
	>
		<div class="flex items-center gap-2">
			<span>
				Sprachrichtung: <strong style="color: var(--bf-text);">{sourceLang.toUpperCase()} → {targetLang.toUpperCase()}</strong>
			</span>
			<span>•</span>
			<span>
				Fortschritt: <strong style="color: var(--bf-text);">{translatedCount} / {segments.length}</strong> Segmente
			</span>
			{#if isOfflineMode}
				<span class="rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
					Offline XLIFF-Modus
				</span>
			{/if}
		</div>
		<div>
			<kbd class="rounded border px-1.5 py-0.5 text-[10px]" style="border-color: var(--bf-border);">Ctrl+Enter</kbd> Bestätigen &amp; Weiter
			<span class="mx-2">•</span>
			<kbd class="rounded border px-1.5 py-0.5 text-[10px]" style="border-color: var(--bf-border);">Alt+1..5</kbd> TM-Treffer übernehmen
		</div>
	</div>

	{#if errorMsg}
		<div class="border-b border-red-200 bg-red-50 px-4 py-2 text-xs whitespace-pre-wrap text-red-700">
			{errorMsg}
		</div>
	{/if}

	<div class="grid min-h-0 flex-1 grid-cols-3 overflow-hidden">
		<!-- Linke 2 Spalten: Segmentliste -->
		<div class="col-span-2 overflow-y-auto divide-y" style="border-color: var(--bf-border);">
			{#if loading}
				<div class="p-6 text-xs" style="color: var(--bf-text-muted);">Lade Segmente…</div>
			{:else if segments.length === 0}
				<div class="p-6 text-xs" style="color: var(--bf-text-muted);">
					Keine Segmente in diesem Kapitel gefunden.
				</div>
			{:else}
				{#each segments as seg, idx}
					{@const isActive = idx === activeIndex}
					<!-- svelte-ignore a11y_click_events_have_key_events -->
					<!-- svelte-ignore a11y_no_static_element_interactions -->
					<div
						onclick={() => selectSegment(idx)}
						class="grid grid-cols-2 gap-4 px-4 py-3 text-xs transition-colors"
						style={isActive
							? 'background-color: var(--bf-surface); outline: 1px solid var(--bf-accent);'
							: 'background-color: var(--bf-bg);'}
					>
						<!-- Quellsatz -->
						<div class="space-y-1">
							<div class="flex items-center gap-2 text-[10px]" style="color: var(--bf-text-muted);">
								<span class="font-mono">#{idx + 1}</span>
								<span
									class="rounded px-1.5 py-0.5 font-medium"
									style={seg.status === 'approved'
										? 'background-color: #dcfce7; color: #166534;'
										: seg.status === 'translated'
											? 'background-color: #dbeafe; color: #1e40af;'
											: 'background-color: var(--bf-surface-alt); color: var(--bf-text-muted);'}
								>
									{seg.status}
								</span>
							</div>
							<div class="leading-relaxed whitespace-pre-wrap" style="color: var(--bf-text);">
								{seg.source_text}
							</div>
						</div>

						<!-- Zieltext-Eingabe -->
						<div class="flex flex-col gap-1.5">
							<textarea
								rows={Math.max(2, Math.ceil(seg.source_text.length / 55))}
								bind:value={seg.target_text}
								onfocus={() => selectSegment(idx)}
								onkeydown={(e) => handleKeydown(e, idx)}
								placeholder="Übersetzung eingeben…"
								class="w-full resize-y rounded border p-2 text-xs leading-relaxed focus:outline-none"
								style="background-color: var(--bf-surface-alt); border-color: var(--bf-border); color: var(--bf-text);"
							></textarea>
							{#if isActive}
								<div class="flex justify-end">
									<button
										type="button"
										disabled={savingKey === seg.segment_key}
										onclick={(e) => {
											e.stopPropagation();
											saveSegment(idx, true);
										}}
										class="rounded px-2.5 py-1 text-[11px] font-medium transition-opacity hover:opacity-90 disabled:opacity-50"
										style="background-color: var(--bf-accent); color: var(--bf-accent-fg);"
									>
										{savingKey === seg.segment_key ? 'Speichere…' : 'Bestätigen (Ctrl+Enter)'}
									</button>
								</div>
							{/if}
						</div>
					</div>
				{/each}
			{/if}
		</div>

		<!-- Rechte Spalte: Translation Memory & Fuzzy Matches -->
		<aside
			class="flex flex-col overflow-y-auto border-l p-4"
			style="background-color: var(--bf-surface-alt); border-color: var(--bf-border);"
		>
			<h3 class="text-xs font-semibold tracking-wide uppercase" style="color: var(--bf-text-muted);">
				Translation Memory ({matches.length})
			</h3>

			{#if !activeSegment}
				<p class="mt-3 text-xs" style="color: var(--bf-text-muted);">
					Wähle links ein Segment aus, um Ähnlichkeitstreffer zu sehen.
				</p>
			{:else if matches.length === 0}
				<p class="mt-3 text-xs" style="color: var(--bf-text-muted);">
					Keine ähnlichen Treffer im Translation Memory gefunden.
				</p>
			{:else}
				<div class="mt-3 space-y-3">
					{#each matches as match, mIdx}
						<div
						<div
							class="rounded-lg border p-3 text-xs space-y-1.5"
							style="background-color: var(--bf-surface); border-color: var(--bf-border);"
						>
							<div class="flex items-center justify-between">
								<span
									class="rounded px-1.5 py-0.5 text-[10px] font-semibold"
									style={match.score >= 95
										? 'background-color: #dcfce7; color: #166534;'
										: 'background-color: #fef3c7; color: #92400e;'}
								>
									{match.score}% Match
								</span>
								<button
									type="button"
									onclick={() => applyMatch(match)}
									class="rounded border px-2 py-0.5 text-[10px] font-medium hover:opacity-80"
									style="border-color: var(--bf-border); color: var(--bf-text);"
								>
									Übernehmen (Alt+{mIdx + 1})
								</button>
							</div>
							<div class="text-[11px]" style="color: var(--bf-text-muted);">{match.source_text}</div>
							<div class="font-medium" style="color: var(--bf-text);">{match.target_text}</div>
						</div>
					{/each}
				</div>
			{/if}
		</aside>
	</div>
</div>
