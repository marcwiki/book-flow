<script lang="ts">
	import {
		preferences,
		resetPreferences,
		updatePreferences,
		type ThemePreset
	} from '#lib/stores/preferences.svelte';

	let open = $state(false);

	const themes: Array<{ id: ThemePreset; label: string; swatch: string }> = [
		{ id: 'light', label: 'Hell', swatch: 'bg-white border-slate-300' },
		{ id: 'sepia', label: 'Sepia', swatch: 'bg-[#f4ecd8] border-[#c4b494]' },
		{ id: 'dark', label: 'Dunkel', swatch: 'bg-slate-900 border-slate-600' }
	];

	const monoFonts = [
		{ label: 'System Monospace', value: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace' },
		{ label: 'JetBrains Mono', value: '"JetBrains Mono", ui-monospace, monospace' },
		{ label: 'Fira Code', value: '"Fira Code", ui-monospace, monospace' },
		{ label: 'Cascadia Code', value: '"Cascadia Code", Consolas, monospace' }
	];

	const readingFonts = [
		{ label: 'System Sans (UI)', value: 'system-ui, -apple-system, "Segoe UI", sans-serif' },
		{ label: 'Literarisch (Serif)', value: 'Georgia, "Palatino Linotype", "Book Antiqua", serif' },
		{ label: 'Inter / Clean Sans', value: '"Inter", system-ui, sans-serif' },
		{ label: 'Monospace (CAT)', value: 'ui-monospace, Consolas, monospace' }
	];
</script>

<div class="relative">
	<button
		type="button"
		onclick={() => (open = !open)}
		title="Schriften & Farben anpassen"
		class="flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs transition-colors"
		style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
	>
		<span>Aa</span>
		<span class="hidden sm:inline">Darstellung</span>
	</button>

	{#if open}
		<!-- Klick ausserhalb schliesst das Menü -->
		<button
			type="button"
			aria-label="Schliessen"
			onclick={() => (open = false)}
			class="fixed inset-0 z-30 cursor-default bg-transparent"
		></button>

		<div
			class="absolute right-0 z-40 mt-2 w-80 rounded-lg border p-4 shadow-xl"
			style="background-color: var(--bf-surface); border-color: var(--bf-border); color: var(--bf-text);"
		>
			<div class="flex items-center justify-between border-b pb-2" style="border-color: var(--bf-border);">
				<span class="text-xs font-semibold">Arbeitsplatz-Darstellung</span>
				<button
					type="button"
					onclick={resetPreferences}
					class="text-[11px] underline opacity-75 hover:opacity-100"
				>
					Zurücksetzen
				</button>
			</div>

			<!-- 1. Farb-Theme -->
			<div class="mt-3">
				<span class="block text-[11px] font-medium" style="color: var(--bf-text-muted);">Farbschema</span>
				<div class="mt-1.5 grid grid-cols-3 gap-2">
					{#each themes as t}
						<button
							type="button"
							onclick={() => updatePreferences({ theme: t.id })}
							class="flex items-center justify-center gap-1.5 rounded border px-2 py-1.5 text-xs font-medium transition-all {preferences.theme === t.id
								? 'ring-2 ring-sky-500'
								: 'opacity-80 hover:opacity-100'}"
							style="border-color: var(--bf-border);"
						>
							<span class="h-3 w-3 rounded-full border {t.swatch}"></span>
							<span>{t.label}</span>
						</button>
					{/each}
				</div>
			</div>

			<!-- 2. Typst-Editor Schrift & Grösse -->
			<div class="mt-4 space-y-2 border-t pt-3" style="border-color: var(--bf-border);">
				<span class="block text-[11px] font-semibold">Typst-Editor (Autor)</span>
				<div>
					<label for="ed-font" class="block text-[11px]" style="color: var(--bf-text-muted);">Schriftart</label>
					<select
						id="ed-font"
						value={preferences.editorFontFamily}
						onchange={(e) => updatePreferences({ editorFontFamily: e.currentTarget.value })}
						class="mt-1 w-full rounded border px-2 py-1 text-xs"
						style="background-color: var(--bf-bg); border-color: var(--bf-border); color: var(--bf-text);"
					>
						{#each monoFonts as f}
							<option value={f.value}>{f.label}</option>
						{/each}
					</select>
				</div>
				<div>
					<div class="flex justify-between text-[11px]" style="color: var(--bf-text-muted);">
						<span>Schriftgrösse</span>
						<span>{preferences.editorFontSize} px</span>
					</div>
					<input
						type="range"
						min="12"
						max="22"
						step="1"
						value={preferences.editorFontSize}
						oninput={(e) => updatePreferences({ editorFontSize: Number(e.currentTarget.value) })}
						class="mt-1 w-full"
					/>
				</div>
			</div>

			<!-- 3. CAT-Übersetzer Schrift & Grösse -->
			<div class="mt-4 space-y-2 border-t pt-3" style="border-color: var(--bf-border);">
				<span class="block text-[11px] font-semibold">Übersetzungs-Editor (CAT)</span>
				<div>
					<label for="cat-font" class="block text-[11px]" style="color: var(--bf-text-muted);">Schriftart</label>
					<select
						id="cat-font"
						value={preferences.catFontFamily}
						onchange={(e) => updatePreferences({ catFontFamily: e.currentTarget.value })}
						class="mt-1 w-full rounded border px-2 py-1 text-xs"
						style="background-color: var(--bf-bg); border-color: var(--bf-border); color: var(--bf-text);"
					>
						{#each readingFonts as f}
							<option value={f.value}>{f.label}</option>
						{/each}
					</select>
				</div>
				<div>
					<div class="flex justify-between text-[11px]" style="color: var(--bf-text-muted);">
						<span>Schriftgrösse</span>
						<span>{preferences.catFontSize} px</span>
					</div>
					<input
						type="range"
						min="12"
						max="20"
						step="1"
						value={preferences.catFontSize}
						oninput={(e) => updatePreferences({ catFontSize: Number(e.currentTarget.value) })}
						class="mt-1 w-full"
					/>
				</div>
			</div>
		</div>
	{/if}
</div>
