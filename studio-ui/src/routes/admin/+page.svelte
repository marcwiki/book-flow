<script lang="ts">
	import { onMount } from 'svelte';
	import {
		apiFetch,
		fetchCurrentUser,
		fetchStudioBooks,
		type BookSummary,
		type UserProfile
	} from '$lib/api/client';

	interface PermissionEntry {
		book_id: string;
		role: string;
		allowed_langs: string;
	}

	interface UserWithPerms {
		id: string;
		email: string;
		display_name: string;
		system_role: string;
		created_at: string;
		permissions: PermissionEntry[];
	}

	interface OutboxJob {
		id: number;
		job_type: string;
		idempotency_key: string;
		status: string;
		attempts: number;
		max_attempts: number;
		last_error: string | null;
		created_at: string;
		updated_at: string;
	}

	let currentUser = $state<UserProfile | null>(null);
	let loading = $state(true);
	let activeTab = $state<'team' | 'jobs'>('team');
	let errorMsg = $state<string | null>(null);
	let successMsg = $state<string | null>(null);

	let users = $state<UserWithPerms[]>([]);
	let books = $state<BookSummary[]>([]);
	let jobs = $state<OutboxJob[]>([]);

	// Form state for granting permissions
	let grantEmail = $state('');
	let grantName = $state('');
	let grantBookId = $state('');
	let grantRole = $state<'author' | 'editor' | 'translator'>('translator');
	let grantLangs = $state('en');
	let submitting = $state(false);

	async function loadAll() {
		errorMsg = null;
		const [uRes, bList, jRes] = await Promise.all([
			apiFetch('/api/admin/users'),
			fetchStudioBooks().catch(() => []),
			apiFetch('/api/admin/jobs')
		]);

		if (!uRes.ok) {
			const err = await uRes.json().catch(() => ({}));
			throw new Error(err.detail || 'Kein Verleger-Zugriff.');
		}

		users = await uRes.json();
		books = bList;
		if (books.length > 0 && !grantBookId) {
			grantBookId = books[0].book_id;
		}
		if (jRes.ok) {
			jobs = await jRes.json();
		}
	}

	onMount(async () => {
		try {
			const me = await fetchCurrentUser();
			if (!me) {
				window.location.href = '/';
				return;
			}
			currentUser = me;
			await loadAll();
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Fehler beim Laden.';
		} finally {
			loading = false;
		}
	});

	async function handleGrant(e: SubmitEvent) {
		e.preventDefault();
		submitting = true;
		errorMsg = null;
		successMsg = null;
		try {
			const res = await apiFetch('/api/admin/permissions', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					email: grantEmail,
					display_name: grantName,
					book_id: grantBookId,
					role: grantRole,
					allowed_langs: grantRole === 'translator' ? grantLangs : '*'
				})
			});
			if (!res.ok) {
				const err = await res.json().catch(() => ({}));
				throw new Error(err.detail || 'Freigabe fehlgeschlagen.');
			}
			successMsg = `Berechtigung (${grantRole}) für ${grantEmail} gespeichert.`;
			grantEmail = '';
			grantName = '';
			await loadAll();
		} catch (err) {
			errorMsg = err instanceof Error ? err.message : 'Fehler beim Speichern.';
		} finally {
			submitting = false;
		}
	}

	async function handleRevoke(userId: string, bookId: string, role: string) {
		if (!confirm(`Rolle "${role}" für Buch "${bookId}" wirklich entziehen?`)) return;
		errorMsg = null;
		const res = await apiFetch('/api/admin/permissions/revoke', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ user_id: userId, book_id: bookId, role })
		});
		if (res.ok) {
			await loadAll();
		}
	}

	async function handleRetryJob(jobId: number) {
		errorMsg = null;
		const res = await apiFetch(`/api/admin/jobs/${jobId}/retry`, { method: 'POST' });
		if (res.ok) {
			successMsg = `Job #${jobId} wurde erneut in die Warteschlange gestellt.`;
			await loadAll();
		} else {
			const err = await res.json().catch(() => ({}));
			errorMsg = err.detail || 'Retry fehlgeschlagen.';
		}
	}
</script>

<div class="min-h-screen bg-slate-50 text-slate-900">
	<header class="border-b border-slate-200 bg-white">
		<div class="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
			<div class="flex items-center gap-3">
				<span class="text-lg font-bold tracking-tight">Book-Flow Verleger-Cockpit</span>
				{#if currentUser}
					<span class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
						{currentUser.display_name} ({currentUser.system_role})
					</span>
				{/if}
			</div>
			<nav class="flex items-center gap-4 text-xs font-medium">
				<a href="/" class="rounded bg-slate-900 px-3 py-1.5 text-white hover:bg-slate-700">
					← Zurück zum Studio
				</a>
				<a href="/shop" class="text-slate-600 hover:text-slate-900">Buchladen</a>
				<a href="/library" class="text-slate-600 hover:text-slate-900">Bücherregal</a>
			</nav>
		</div>
	</header>

	<main class="mx-auto max-w-6xl px-6 py-8">
		{#if loading}
			<p class="text-sm text-slate-500">Lade Verleger-Daten…</p>
		{:else if errorMsg && users.length === 0}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
				{errorMsg}
			</div>
		{:else}
			<!-- Tabs -->
			<div class="flex gap-2 border-b border-slate-200 pb-3 text-xs font-semibold">
				<button
					type="button"
					onclick={() => (activeTab = 'team')}
					class="rounded-lg px-4 py-2 transition-colors {activeTab === 'team'
						? 'bg-slate-900 text-white'
						: 'bg-white text-slate-600 hover:bg-slate-100'}"
				>
					Team &amp; Buch-Berechtigungen ({users.length})
				</button>
				<button
					type="button"
					onclick={() => (activeTab = 'jobs')}
					class="rounded-lg px-4 py-2 transition-colors {activeTab === 'jobs'
						? 'bg-slate-900 text-white'
						: 'bg-white text-slate-600 hover:bg-slate-100'}"
				>
					Bestellungen &amp; PoD-Queue ({jobs.length})
				</button>
			</div>

			{#if errorMsg}
				<div class="mt-4 rounded border border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700">
					{errorMsg}
				</div>
			{/if}
			{#if successMsg}
				<div class="mt-4 rounded border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
					{successMsg}
				</div>
			{/if}

			{#if activeTab === 'team'}
				<div class="mt-6 grid gap-6 lg:grid-cols-3">
					<!-- Linke Karte: Neue Berechtigung erteilen -->
					<form
						onsubmit={handleGrant}
						class="h-fit rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
					>
						<h2 class="text-sm font-semibold text-slate-900">Autor / Übersetzer freischalten</h2>
						<p class="text-xs text-slate-500">
							Weist einem Konto Schreib- oder Übersetzungsrechte für ein Buch zu.
						</p>

						<div>
							<label for="g-email" class="block text-xs font-medium text-slate-700">E-Mail-Adresse</label>
							<input
								id="g-email"
								type="email"
								required
								bind:value={grantEmail}
								placeholder="uebersetzer@example.ch"
								class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-xs"
							/>
						</div>

						<div>
							<label for="g-name" class="block text-xs font-medium text-slate-700">Anzeigename (optional)</label>
							<input
								id="g-name"
								type="text"
								bind:value={grantName}
								placeholder="Elena Petrova"
								class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-xs"
							/>
						</div>

						<div>
							<label for="g-book" class="block text-xs font-medium text-slate-700">Buch</label>
							{#if books.length > 0}
								<select
									id="g-book"
									bind:value={grantBookId}
									class="mt-1 w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-xs"
								>
									{#each books as b}
										<option value={b.book_id}>{b.book_id} ({b.source_lang})</option>
									{/each}
								</select>
							{:else}
								<input
									id="g-book"
									type="text"
									required
									bind:value={grantBookId}
									placeholder="manual"
									class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-xs"
								/>
							{/if}
						</div>

						<div>
							<label for="g-role" class="block text-xs font-medium text-slate-700">Rolle</label>
							<select
								id="g-role"
								bind:value={grantRole}
								class="mt-1 w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-xs"
							>
								<option value="author">Autor (Typst-Manuskripte bearbeiten)</option>
								<option value="translator">Übersetzer (CAT-Editor &amp; TM)</option>
								<option value="editor">Lektor (Manuskripte &amp; Übersetzungen)</option>
							</select>
						</div>

						{#if grantRole === 'translator'}
							<div>
								<label for="g-langs" class="block text-xs font-medium text-slate-700">
									Erlaubte Zielsprachen (kommagetrennt, z. B. <code>en, ru</code>)
								</label>
								<input
									id="g-langs"
									type="text"
									required
									bind:value={grantLangs}
									class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-xs"
								/>
							</div>
						{/if}

						<button
							type="submit"
							disabled={submitting}
							class="w-full rounded-lg bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-50"
						>
							{submitting ? 'Speichere…' : 'Berechtigung erteilen'}
						</button>
					</form>

					<!-- Rechte Tabelle: Nutzer & aktive Buchrechte -->
					<div class="lg:col-span-2 rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
						<table class="w-full text-left text-xs">
							<thead class="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
								<tr>
									<th class="px-4 py-3">Benutzer</th>
									<th class="px-4 py-3">Systemrolle</th>
									<th class="px-4 py-3">Buch-Berechtigungen</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-slate-200">
								{#each users as u}
									<tr>
										<td class="px-4 py-3">
											<div class="font-medium text-slate-900">{u.display_name}</div>
											<div class="text-slate-500">{u.email}</div>
										</td>
										<td class="px-4 py-3">
											<span class="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
												{u.system_role}
											</span>
										</td>
										<td class="px-4 py-3">
											{#if u.permissions.length === 0}
												<span class="text-slate-400">Keine Buchrollen</span>
											{:else}
												<div class="flex flex-wrap gap-1.5">
													{#each u.permissions as p}
														<span class="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px]">
															<strong>{p.book_id}</strong>: {p.role}
															{#if p.allowed_langs !== '*'}
																<span class="text-slate-500">({p.allowed_langs})</span>
															{/if}
															<button
																type="button"
																onclick={() => handleRevoke(u.id, p.book_id, p.role)}
																title="Berechtigung entziehen"
																class="ml-1 text-red-500 hover:text-red-700"
															>
																✕
															</button>
														</span>
													{/each}
												</div>
											{/if}
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				</div>
			{:else}
				<!-- Tab 2: Fulfillment & Print-on-Demand Queue -->
				<div class="mt-6 rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
					<div class="flex items-center justify-between border-b border-slate-200 px-5 py-3">
						<h2 class="text-sm font-semibold text-slate-900">Fulfillment &amp; Print-on-Demand Jobs</h2>
						<button
							type="button"
							onclick={loadAll}
							class="rounded border border-slate-300 px-3 py-1 text-xs text-slate-700 hover:bg-slate-50"
						>
							Aktualisieren
						</button>
					</div>

					{#if jobs.length === 0}
						<p class="p-6 text-xs text-slate-500">
							Noch keine Aufträge in <code>workspace/orders.db</code> vorhanden.
						</p>
					{:else}
						<table class="w-full text-left text-xs">
							<thead class="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
								<tr>
									<th class="px-4 py-3">ID</th>
									<th class="px-4 py-3">Typ</th>
									<th class="px-4 py-3">Auftrag / Key</th>
									<th class="px-4 py-3">Status</th>
									<th class="px-4 py-3">Versuche</th>
									<th class="px-4 py-3">Aktion</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-slate-200">
								{#each jobs as job}
									<tr>
										<td class="px-4 py-3 font-mono text-slate-500">#{job.id}</td>
										<td class="px-4 py-3 font-medium">{job.job_type}</td>
										<td class="px-4 py-3">
											<div class="font-mono text-[11px] text-slate-700">{job.idempotency_key}</div>
											{#if job.last_error}
												<div class="mt-1 max-w-md truncate text-[11px] text-red-600" title={job.last_error}>
													{job.last_error}
												</div>
											{/if}
										</td>
										<td class="px-4 py-3">
											<span
												class="rounded px-2 py-0.5 text-[11px] font-medium {job.status === 'completed'
													? 'bg-emerald-100 text-emerald-800'
													: job.status === 'failed' || job.status === 'dead_letter'
														? 'bg-red-100 text-red-800'
														: 'bg-amber-100 text-amber-800'}"
											>
												{job.status}
											</span>
										</td>
										<td class="px-4 py-3 text-slate-600">{job.attempts} / {job.max_attempts}</td>
										<td class="px-4 py-3">
											{#if job.status === 'failed' || job.status === 'dead_letter'}
												<button
													type="button"
													onclick={() => handleRetryJob(job.id)}
													class="rounded bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-slate-700"
												>
													Retry
												</button>
											{:else}
												<span class="text-slate-400">–</span>
											{/if}
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					{/if}
				</div>
			{/if}
		{/if}
	</main>
</div>
