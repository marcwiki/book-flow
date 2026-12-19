<script lang="ts">
	import { onMount } from 'svelte';
	import {
		fetchCurrentUser,
		fetchPublicCatalog,
		startCheckout,
		type CatalogProduct,
		type UserProfile
	} from '$lib/api/client';

	let user = $state<UserProfile | null>(null);
	let products = $state<CatalogProduct[]>([]);
	let loading = $state(true);

	let activeProduct = $state<CatalogProduct | null>(null);
	let buyerEmail = $state('');
	let buyerName = $state('');
	let submitting = $state(false);
	let errorMsg = $state<string | null>(null);

	onMount(async () => {
		const [me, catalog] = await Promise.all([fetchCurrentUser(), fetchPublicCatalog()]);
		user = me;
		products = catalog;
		if (me) {
			buyerEmail = me.email;
			buyerName = me.display_name;
		}
		loading = false;
	});

	function formatPrice(cents: number, currency: string): string {
		return `${currency} ${(cents / 100).toFixed(2)}`;
	}

	async function handleBuySubmit(e: SubmitEvent) {
		e.preventDefault();
		if (!activeProduct) return;
		submitting = true;
		errorMsg = null;
		try {
			const url = await startCheckout(activeProduct.product_id, buyerEmail, buyerName);
			window.location.href = url;
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Checkout-Fehler';
		} finally {
			submitting = false;
		}
	}
</script>

<div class="min-h-screen bg-slate-50 text-slate-900">
	<header class="border-b border-slate-200 bg-white">
		<div class="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
			<div>
				<a href="/shop" class="text-lg font-bold tracking-tight text-slate-900">Book-Flow Verlag</a>
				<span class="ml-2 text-xs text-slate-500">Direktkauf ohne DRM • Personalisierte Ausgaben</span>
			</div>
			<nav class="flex items-center gap-4 text-xs font-medium">
				<a href="/library" class="rounded bg-slate-900 px-3 py-1.5 text-white hover:bg-slate-700">
					Mein Bücherregal
				</a>
				<a href="/" class="text-slate-600 hover:text-slate-900">Studio</a>
			</nav>
		</div>
	</header>

	<main class="mx-auto max-w-5xl px-6 py-10">
		<h1 class="text-2xl font-bold text-slate-900">Bücher &amp; Editionen</h1>
		<p class="mt-1 text-sm text-slate-600">
			Jede digitale Ausgabe wird beim Download frisch mit Ihrem Namen personalisiert (PDF, EPUB, HTML &amp; Obsidian Vault).
		</p>

		{#if loading}
			<p class="mt-8 text-sm text-slate-500">Lade Katalog…</p>
		{:else if products.length === 0}
			<div class="mt-8 rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-600">
				Aktuell sind keine Produkte in <code>shop_catalog.yaml</code> hinterlegt.
			</div>
		{:else}
			<div class="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
				{#each products as prod}
					<div class="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
						<div>
							<div class="flex items-center justify-between text-xs">
								<span class="rounded bg-slate-100 px-2 py-0.5 font-semibold uppercase text-slate-700">
									{prod.lang}
								</span>
								<span class="font-bold text-slate-900">{formatPrice(prod.price_cents, prod.currency)}</span>
							</div>

							<h2 class="mt-3 text-base font-semibold text-slate-900">{prod.title}</h2>
							{#if prod.subtitle}
								<p class="mt-0.5 text-xs text-slate-500">{prod.subtitle}</p>
							{/if}
							{#if prod.description}
								<p class="mt-3 text-xs leading-relaxed text-slate-600">{prod.description}</p>
							{/if}

							<div class="mt-4 flex flex-wrap gap-1">
								{#each prod.formats as fmt}
									<span class="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] uppercase text-slate-600">
										{fmt}
									</span>
								{/each}
							</div>
						</div>

						<button
							type="button"
							onclick={() => {
								activeProduct = prod;
								errorMsg = null;
							}}
							class="mt-6 w-full rounded-lg bg-slate-900 py-2 text-xs font-medium text-white hover:bg-slate-700"
						>
							Kaufen ({formatPrice(prod.price_cents, prod.currency)})
						</button>
					</div>
				{/each}
			</div>
		{/if}
	</main>

	{#if activeProduct}
		<div class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
			<form
				onsubmit={handleBuySubmit}
				class="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl"
			>
				<div class="flex items-center justify-between">
					<h3 class="text-base font-semibold text-slate-900">Bestellung abschliessen</h3>
					<button
						type="button"
						onclick={() => (activeProduct = null)}
						class="text-xs text-slate-400 hover:text-slate-700"
					>
						✕
					</button>
				</div>

				<p class="mt-1 text-xs text-slate-600">
					{activeProduct.title} ({activeProduct.lang.toUpperCase()}) —
					<strong>{formatPrice(activeProduct.price_cents, activeProduct.currency)}</strong>
				</p>

				{#if errorMsg}
					<div class="mt-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
						{errorMsg}
					</div>
				{/if}

				<div class="mt-4 space-y-3">
					<div>
						<label for="buyer-name" class="block text-xs font-medium text-slate-700">
							Ihr Name (für persönliches Wasserzeichen)
						</label>
						<input
							id="buyer-name"
							type="text"
							required
							bind:value={buyerName}
							placeholder="Anna Muster"
							class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
						/>
					</div>

					<div>
						<label for="buyer-email" class="block text-xs font-medium text-slate-700">
							E-Mail-Adresse (Zugang zum Bücherregal)
						</label>
						<input
							id="buyer-email"
							type="email"
							required
							bind:value={buyerEmail}
							placeholder="anna@example.ch"
							class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
						/>
					</div>
				</div>

				<button
					type="submit"
					disabled={submitting}
					class="mt-5 w-full rounded-lg bg-slate-900 py-2.5 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-50"
				>
					{submitting ? 'Weiterleitung…' : 'Weiter zur Zahlung'}
				</button>
			</form>
		</div>
	{/if}
</div>
