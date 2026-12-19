<script lang="ts">
	import type { BookSummary, UserProfile } from '$lib/api/client';
	import { isTauriApp } from '$lib/adapters/workspace';

	let {
		user,
		books,
		selectedBookId,
		selectedFilename,
		isDirty = false,
		onSelectFile,
		onOpenLocalFolder,
		onLogout
	}: {
		user: UserProfile;
		books: BookSummary[];
		selectedBookId: string | null;
		selectedFilename: string | null;
		isDirty?: boolean;
		onSelectFile: (bookId: string, filename: string) => void;
		onOpenLocalFolder?: () => void;
		onLogout: () => void;
	} = $props();

	const inDesktop = isTauriApp();
</script>

<aside
	class="flex h-full w-64 shrink-0 flex-col border-r"
	style="background-color: var(--bf-surface-alt); border-color: var(--bf-border); color: var(--bf-text);"
>
	<div class="border-b px-4 py-3" style="border-color: var(--bf-border);">
		<div class="text-sm font-semibold">Book-Flow Studio</div>
		<div class="mt-0.5 truncate text-xs" style="color: var(--bf-text-muted);">
			{user.display_name} ({user.system_role})
		</div>
	</div>

	{#if inDesktop && onOpenLocalFolder}
		<div class="border-b p-2.5" style="border-color: var(--bf-border);">
			<button
				type="button"
				onclick={onOpenLocalFolder}
				class="w-full rounded border px-2.5 py-1.5 text-xs font-medium transition-opacity hover:opacity-85"
				style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
			>
				+ Lokalen Buchordner öffnen…
			</button>
		</div>
	{/if}

	<div class="flex-1 overflow-y-auto p-3 space-y-4">
		{#if books.length === 0}
			<p class="px-2 text-xs" style="color: var(--bf-text-muted);">Keine Bücher freigeschaltet.</p>
		{/if}

		{#each books as book}
			<div>
				<div class="flex items-center justify-between px-2 py-1">
					<span class="text-xs font-semibold tracking-wide uppercase" style="color: var(--bf-text-muted);">
						{book.book_id}
					</span>
					<span
						class="rounded border px-1.5 py-0.5 text-[10px]"
						style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text-muted);"
					>
						{book.source_lang} → {book.target_langs.join(', ') || '–'}
					</span>
				</div>

				<ul class="mt-1 space-y-0.5">
					{#each book.files as file}
						{@const active = book.book_id === selectedBookId && file === selectedFilename}
						<li>
							<button
								onclick={() => onSelectFile(book.book_id, file)}
								class="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs transition-opacity hover:opacity-85"
								style={active
									? 'background-color: var(--bf-accent); color: var(--bf-accent-fg); font-weight: 500;'
									: 'color: var(--bf-text);'}
							>
								<span class="truncate">{file}</span>
								{#if active && isDirty}
									<span class="ml-1 text-[10px] text-amber-400" title="Ungespeicherte Änderungen">●</span>
								{/if}
							</button>
						</li>
					{/each}
				</ul>
			</div>
		{/each}
	</div>

	<div class="border-t p-3" style="border-color: var(--bf-border);">
		<button
			onclick={onLogout}
			class="w-full rounded border px-3 py-1.5 text-xs transition-opacity hover:opacity-85"
			style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
		>
			Abmelden
		</button>
	</div>
</aside>
