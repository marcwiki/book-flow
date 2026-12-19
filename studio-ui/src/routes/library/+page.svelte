<script lang="ts">
	import { onMount } from 'svelte';
	import {
		apiFetch,
		fetchCurrentUser,
		fetchMyLibrary,
		loginUser,
		logoutUser,
		setBearerToken,
		type LibraryEntry,
		type UserProfile
	} from '$lib/api/client';

	let user = $state<UserProfile | null>(null);
	let loading = $state(true);
	let items = $state<LibraryEntry[]>([]);
	let downloadingKey = $state<string | null>(null);
	let errorMsg = $state<string | null>(null);

	// Auth / Claim Account form for buyers
	let authMode = $state<'login' | 'claim'>('login');
	let email = $state('');
	let password = $state('');
	let displayName = $state('');

	async function loadLibrary() {
		items = await fetchMyLibrary();
	}

	onMount(async () => {
		const me = await fetchCurrentUser();
		if (me) {
			user = me;
			await loadLibrary();
		}
		loading = false;
	});

	async function handleAuthSubmit(e: SubmitEvent) {
		e.preventDefault();
		errorMsg = null;
		try {
			if (authMode === 'login') {
				user = await loginUser(email, password);
			} else {
				const res = await apiFetch('/api/auth/register', {
					method: 'POST',
					headers: { 'Content-Type': 'application/json' },
					body: JSON.stringify({ email, password, display_name: displayName })
				});
				if (!res.ok) {
					const err = await res.json().catch(() => ({}));
					throw new Error(err.detail || 'Registrierung fehlgeschlagen.');
				}
				const data = await res.json();
				setBearerToken(data.access_token);
				user = {
					user_id: data.user_id,
					email: data.email,
					display_name: data.display_name,
					system_role: data.system_role
				};
			}
			await loadLibrary();
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Fehler bei der Anmeldung.';
		}
	}

	async function handleDownload(item: LibraryEntry, fmt: string) {
		const key = `${item.id}_${fmt}`;
		downloadingKey = key;
		errorMsg = null;
		try {
			const res = await apiFetch(
				`/api/library/${encodeURIComponent(item.id)}/download?fmt=${encodeURIComponent(fmt)}`
			);
			if (!res.ok) {
				const err = await res.json().catch(() => ({}));
				throw new Error(err.detail || 'Download fehlgeschlagen.');
			}
			const blob = await res.blob();
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${item.book_id}_${item.target_lang}.${fmt === 'pdf' || fmt === 'epub' ? fmt : 'zip'}`;
			document.body.appendChild(a);
			a.click();
			a.remove();
			URL.revokeObjectURL(url);
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Download-Fehler';
		} finally {
			downloadingKey = null;
		}
	}
</script>

<div class="min-h-screen bg-slate-50 text-slate-900">
	<header class="border-b border-slate-200 bg-white">
		<div class="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
			<div class="flex items-center gap-3">
				<a href="/shop" class="text-lg font-bold tracking-tight text-slate-900">Book-Flow Verlag</a>
				<span class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">Mein Bücherregal</span>
			</div>
			<div class="flex items-center gap-4 text-xs">
				<a href="/shop" class="text-slate-600 hover:text-slate-900">Zum Buchladen</a>
				{#if user}
					<button
						type="button"
						onclick={async () => {
							await logoutUser();
							user = null;
							items = [];
						}}
						class="rounded border border-slate-300 px-2.5 py-1 text-slate-700 hover:bg-slate-100"
					>
						Abmelden
					</button>
				{/if}
			</div>
		</div>
	</header>

	<main class="mx-auto max-w-5xl px-6 py-10">
		{#if loading}
			<p class="text-sm text-slate-500">Lade Bücherregal…</p>
		{:else if !user}
			<div class="mx-auto max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
				<div class="flex border-b border-slate-200 pb-3 text-xs font-medium">
					<button
						type="button"
						onclick={() => (authMode = 'login')}
						class="mr-4 pb-1 {authMode === 'login'
							? 'border-b-2 border-slate-900 text-slate-900'
							: 'text-slate-500'}"
					>
						Anmelden
					</button>
					<button
						type="button"
						onclick={() => (authMode = 'claim')}
						class="pb-1 {authMode === 'claim'
							? 'border-b-2 border-slate-900 text-slate-900'
							: 'text-slate-500'}"
					>
						Kauf-E-Mail freischalten (Passwort setzen)
					</button>
				</div>

				{#if errorMsg}
					<div class="mt-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
						{errorMsg}
					</div>
				{/if}

				<form onsubmit={handleAuthSubmit} class="mt-4 space-y-3">
					{#if authMode === 'claim'}
						<div>
							<label for="claim-name" class="block text-xs font-medium text-slate-700">Name</label>
							<input
								id="claim-name"
								type="text"
								bind:value={displayName}
								class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
							/>
						</div>
					{/if}
					<div>
						<label for="lib-email" class="block text-xs font-medium text-slate-700">E-Mail-Adresse</label>
						<input
							id="lib-email"
							type="email"
							required
							bind:value={email}
							class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
						/>
					</div>
					<div>
						<label for="lib-pass" class="block text-xs font-medium text-slate-700">Passwort</label>
						<input
							id="lib-pass"
							type="password"
							required
							minlength="8"
							bind:value={password}
							class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
						/>
					</div>
					<button
						type="submit"
						class="w-full rounded-lg bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-700"
					>
						{authMode === 'login' ? 'Bücherregal öffnen' : 'Konto aktivieren & Bücher laden'}
					</button>
				</form>
			</div>
		{:else}
			<div class="flex items-center justify-between">
				<div>
					<h1 class="text-2xl font-bold text-slate-900">Willkommen, {user.display_name}</h1>
					<p class="mt-1 text-xs text-slate-500">
						Klicken Sie auf ein Format, um Ihre personalisierte Ausgabe (inkl. Wasserzeichen) herunterzuladen.
					</p>
				</div>
			</div>

			{#if errorMsg}
				<div class="mt-4 rounded border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
					{errorMsg}
				</div>
			{/if}

			{#if items.length === 0}
				<div class="mt-8 rounded-xl border border-slate-200 bg-white p-8 text-center">
					<p class="text-sm text-slate-600">Ihr Bücherregal ist noch leer.</p>
					<a
						href="/shop"
						class="mt-4 inline-block rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-700"
					>
						Jetzt im Buchladen stöbern
					</a>
				</div>
			{:else}
				<div class="mt-8 grid gap-5 sm:grid-cols-2">
					{#each items as item}
						<div class="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
							<div class="flex items-center justify-between text-xs text-slate-500">
								<span class="font-mono">{item.order_ref}</span>
								<span>{new Date(item.purchased_at).toLocaleDateString()}</span>
							</div>

							<h2 class="mt-2 text-lg font-semibold text-slate-900">
								{item.book_id.replace('_', ' ').toUpperCase()} ({item.target_lang.toUpperCase()})
							</h2>
							<p class="text-xs text-slate-500">Edition: {item.edition_key}</p>

							<div class="mt-4 flex flex-wrap gap-2">
								{#each item.available_formats as fmt}
									{@const busy = downloadingKey === `${item.id}_${fmt}`}
									<button
										type="button"
										disabled={busy}
										onclick={() => handleDownload(item, fmt)}
										class="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium uppercase text-slate-800 hover:bg-slate-900 hover:text-white disabled:opacity-50"
									>
										{busy ? 'Erzeuge…' : `↓ ${fmt}`}
									</button>
								{/each}
							</div>
						</div>
					{/each}
				</div>
			{/if}
		{/if}
	</main>
</div>
