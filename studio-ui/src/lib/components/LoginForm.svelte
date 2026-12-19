<script lang="ts">
	import { getServerBaseUrl, setServerBaseUrl, loginUser, type UserProfile } from '$lib/api/client';
	import { isTauriApp } from '$lib/adapters/workspace';

	let {
		onLoginSuccess,
		onOpenOfflineFolder
	}: {
		onLoginSuccess: (user: UserProfile) => void;
		onOpenOfflineFolder?: () => Promise<void>;
	} = $props();

	let serverUrl = $state(getServerBaseUrl());
	let email = $state('');
	let password = $state('');
	let loading = $state(false);
	let errorMsg = $state<string | null>(null);
	const inDesktop = isTauriApp();

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		loading = true;
		errorMsg = null;
		try {
			if (inDesktop) {
				setServerBaseUrl(serverUrl);
			}
			const user = await loginUser(email, password);
			onLoginSuccess(user);
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Unbekannter Fehler';
		} finally {
			loading = false;
		}
	}

	async function handleOfflineClick() {
		if (!onOpenOfflineFolder) return;
		errorMsg = null;
		try {
			await onOpenOfflineFolder();
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Ordner konnte nicht geöffnet werden.';
		}
	}
</script>

<div class="flex min-h-screen items-center justify-center bg-slate-100 p-4">
	<form
		onsubmit={handleSubmit}
		class="w-full max-w-sm rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
	>
		<h1 class="text-lg font-semibold text-slate-900">Book-Flow Studio</h1>
		<p class="mt-1 text-xs text-slate-500">Anmeldung für Autoren, Übersetzer &amp; Verleger</p>

		{#if errorMsg}
			<div class="mt-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
				{errorMsg}
			</div>
		{/if}

		<div class="mt-4 space-y-3">
			{#if inDesktop}
				<div>
					<label for="server-url" class="block text-xs font-medium text-slate-700">
						Book-Flow Server URL
					</label>
					<input
						id="server-url"
						type="url"
						required
						bind:value={serverUrl}
						placeholder="http://127.0.0.1:8000"
						class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 font-mono text-xs focus:border-slate-900 focus:outline-none"
					/>
				</div>
			{/if}

			<div>
				<label for="email" class="block text-xs font-medium text-slate-700">E-Mail</label>
				<input
					id="email"
					type="email"
					required
					bind:value={email}
					class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
				/>
			</div>

			<div>
				<label for="password" class="block text-xs font-medium text-slate-700">Passwort</label>
				<input
					id="password"
					type="password"
					required
					bind:value={password}
					class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
				/>
			</div>
		</div>

		<button
			type="submit"
			disabled={loading}
			class="mt-5 w-full rounded bg-slate-900 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
		>
			{loading ? 'Anmelden…' : 'Anmelden'}
		</button>

		{#if inDesktop && onOpenOfflineFolder}
			<div class="mt-4 border-t border-slate-200 pt-4">
				<button
					type="button"
					onclick={handleOfflineClick}
					class="w-full rounded border border-slate-300 bg-slate-50 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
				>
					Lokalen Buchordner öffnen… (Offline)
				</button>
			</div>
		{/if}
	</form>
</div>
