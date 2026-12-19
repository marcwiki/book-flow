<script lang="ts">
	import { onMount } from 'svelte';
	import {
		apiFetch,
		fetchCurrentUser,
		fetchStudioBooks,
		fetchTypstFile,
		logoutUser,
		type BookSummary,
		type UserProfile
	} from '$lib/api/client';
	import LoginForm from '$lib/components/LoginForm.svelte';
	import BookSidebar from '$lib/components/BookSidebar.svelte';
	import TypstEditor from '$lib/components/TypstEditor.svelte';
	import PdfPreview from '$lib/components/PdfPreview.svelte';
	import CatEditor from '$lib/components/CatEditor.svelte';
	import AppearanceSettings from '$lib/components/AppearanceSettings.svelte';
	import { applyCssVariables, preferences } from '$lib/stores/preferences.svelte';

	let user = $state<UserProfile | null>(null);
	let authChecked = $state(false);
	let books = $state<BookSummary[]>([]);

	let selectedBookId = $state<string | null>(null);
	let selectedFilename = $state<string | null>(null);
	let sourceCode = $state('');
	let savedCode = $state('');

	let workspaceMode = $state<'editor' | 'translate'>('editor');
	let selectedTargetLang = $state<string>('');

	let pdfBytes = $state<Uint8Array | null>(null);
	let jumpMap = $state<Array<{ text: string; page: number; y: number }>>([]);
	let errorMsg = $state<string | null>(null);
	let compiling = $state(false);
	let saveStatus = $state('');
	let debounceTimer: ReturnType<typeof setTimeout>;

	let editorRef = $state<TypstEditor | null>(null);
	let previewRef = $state<PdfPreview | null>(null);

	let isDirty = $derived(sourceCode !== savedCode);
	let currentBook = $derived(books.find((b) => b.book_id === selectedBookId) ?? null);
	let currentFileStem = $derived(selectedFilename ? selectedFilename.replace(/\.typ$/, '') : '');

	$effect(() => {
		if (
			currentBook &&
			currentBook.target_langs.length > 0 &&
			!currentBook.target_langs.includes(selectedTargetLang)
		) {
			selectedTargetLang = currentBook.target_langs[0];
		}
	});

	async function initWorkspace(loggedInUser: UserProfile) {
		user = loggedInUser;
		books = await fetchStudioBooks();
		if (books.length > 0 && books[0].files.length > 0) {
			const defaultFile = books[0].files.includes('main.typ') ? 'main.typ' : books[0].files[0];
			await openChapter(books[0].book_id, defaultFile);
		}
	}

	onMount(async () => {
		applyCssVariables(preferences);
		const me = await fetchCurrentUser();
		if (me) {
			await initWorkspace(me);
		}
		authChecked = true;
	});

	async function openChapter(bookId: string, filename: string) {
		if (isDirty && !confirm('Ungespeicherte Änderungen verwerfen?')) {
			return;
		}
		selectedBookId = bookId;
		selectedFilename = filename;
		saveStatus = '';
		errorMsg = null;

		const content = await fetchTypstFile(bookId, filename);
		sourceCode = content;
		savedCode = content;
		if (workspaceMode === 'editor') {
			await triggerPreview(content);
		}
	}

	async function triggerPreview(draft: string) {
		if (!selectedBookId || !selectedFilename) return;
		compiling = true;
		try {
			const res = await apiFetch(`/api/studio/books/${encodeURIComponent(selectedBookId)}/preview`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ filename: selectedFilename, draft_content: draft })
			});
			if (!res.ok) {
				const err = await res.json().catch(() => ({}));
				errorMsg = err.detail || 'Kompilierungsfehler';
				return;
			}
			errorMsg = null;
			const rawMap = res.headers.get('X-Jump-Map');
			jumpMap = rawMap ? JSON.parse(rawMap) : [];
			pdfBytes = new Uint8Array(await res.arrayBuffer());
		} finally {
			compiling = false;
		}
	}

	function handleCodeChange(newCode: string) {
		clearTimeout(debounceTimer);
		debounceTimer = setTimeout(() => triggerPreview(newCode), 600);
	}

	function handleCursorSync(snippet: string, ratio: number) {
		previewRef?.scrollToSnippet(snippet, ratio);
	}

	async function handlePdfDblClick(snippets: string[]) {
		if (editorRef?.jumpToText(snippets)) {
			return;
		}
		if (!selectedBookId || !currentBook) return;
		for (const file of currentBook.files) {
			if (file === selectedFilename) continue;
			const content = await fetchTypstFile(selectedBookId, file);
			if (snippets.some((s) => s.length >= 12 && content.includes(s))) {
				await openChapter(selectedBookId, file);
				requestAnimationFrame(() => editorRef?.jumpToText(snippets));
				return;
			}
		}
	}

	async function handleSave() {
		if (!selectedBookId || !selectedFilename) return;
		saveStatus = 'Speichere…';
		const res = await apiFetch(
			`/api/studio/books/${encodeURIComponent(selectedBookId)}/files/${encodeURIComponent(selectedFilename)}`,
			{
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ content: sourceCode })
			}
		);
		if (res.ok) {
			const data = await res.json();
			savedCode = sourceCode;
			saveStatus = `Gespeichert (${data.segment_count} Segmente)`;
			errorMsg = null;
		} else {
			const err = await res.json().catch(() => ({}));
			errorMsg = err.detail || 'Linter-Fehler beim Speichern';
			saveStatus = 'Fehler';
		}
	}

	async function handleLogout() {
		await logoutUser();
		user = null;
		books = [];
		selectedBookId = null;
		selectedFilename = null;
	}
</script>

{#if !authChecked}
	<div
		class="flex h-screen items-center justify-center text-sm"
		style="background-color: var(--bf-bg); color: var(--bf-text-muted);"
	>
		Lade Studio…
	</div>
{:else if !user}
	<LoginForm onLoginSuccess={initWorkspace} />
{:else}
	<div class="flex h-screen overflow-hidden" style="background-color: var(--bf-bg); color: var(--bf-text);">
		<BookSidebar
			{user}
			{books}
			{selectedBookId}
			{selectedFilename}
			{isDirty}
			onSelectFile={openChapter}
			onLogout={handleLogout}
		/>

		<div class="flex flex-1 flex-col overflow-hidden">
			<header
				class="flex items-center justify-between border-b px-4 py-2"
				style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
			>
				<div class="flex items-center gap-2 text-xs" style="color: var(--bf-text-muted);">
					{#if selectedBookId && selectedFilename}
						<span class="font-medium" style="color: var(--bf-text);">{selectedBookId}</span>
						<span>/</span>
						<span>{selectedFilename}</span>
						{#if isDirty}
							<span class="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">ungespeichert</span>
						{/if}
					{:else}
						<span>Wähle links ein Kapitel aus</span>
					{/if}
				</div>

				<div class="flex items-center gap-3">
					<!-- Darstellung (Farben & Schriften) -->
					<AppearanceSettings />

					<!-- Modus-Umschalter: Typst-Editor vs. Übersetzung (CAT) -->
					<div
						class="flex rounded border p-0.5 text-xs"
						style="background-color: var(--bf-surface-alt); border-color: var(--bf-border);"
					>
						<button
							onclick={() => (workspaceMode = 'editor')}
							class="rounded px-2.5 py-1 font-medium transition-colors"
							style={workspaceMode === 'editor'
								? 'background-color: var(--bf-surface); color: var(--bf-text);'
								: 'color: var(--bf-text-muted);'}
						>
							Typst-Editor
						</button>
						<button
							onclick={() => (workspaceMode = 'translate')}
							disabled={!currentBook || currentBook.target_langs.length === 0}
							class="rounded px-2.5 py-1 font-medium transition-colors disabled:opacity-40"
							style={workspaceMode === 'translate'
								? 'background-color: var(--bf-surface); color: var(--bf-text);'
								: 'color: var(--bf-text-muted);'}
						>
							Übersetzung (CAT)
						</button>
					</div>

					{#if workspaceMode === 'translate' && currentBook}
						<select
							bind:value={selectedTargetLang}
							class="rounded border px-2 py-1 text-xs"
							style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
						>
							{#each currentBook.target_langs as lang}
								<option value={lang}>Zielsprache: {lang}</option>
							{/each}
						</select>
					{:else}
						{#if saveStatus}
							<span class="text-xs" style="color: var(--bf-text-muted);">{saveStatus}</span>
						{/if}
						<button
							onclick={handleSave}
							disabled={!selectedFilename}
							class="rounded px-3 py-1.5 text-xs font-medium transition-opacity hover:opacity-90 disabled:opacity-40"
							style="background-color: var(--bf-accent); color: var(--bf-accent-fg);"
						>
							Speichern &amp; Sync (Ctrl+S)
						</button>
					{/if}
				</div>
			</header>

			{#if workspaceMode === 'translate' && selectedBookId && currentFileStem && currentBook && selectedTargetLang}
				<CatEditor
					bookId={selectedBookId}
					fileStem={currentFileStem}
					sourceLang={currentBook.source_lang}
					targetLang={selectedTargetLang}
				/>
			{:else}
				<main class="grid min-h-0 flex-1 grid-cols-2 overflow-hidden">
					<TypstEditor
						bind:this={editorRef}
						bind:value={sourceCode}
						onChange={handleCodeChange}
						onSave={handleSave}
						onCursorSync={handleCursorSync}
					/>
					<PdfPreview
						bind:this={previewRef}
						{pdfBytes}
						{jumpMap}
						{errorMsg}
						{compiling}
						onPageDblClick={handlePdfDblClick}
					/>
				</main>
			{/if}
		</div>
	</div>
{/if}
