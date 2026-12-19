export interface UserProfile {
	user_id: string;
	email: string;
	display_name: string;
	system_role: string;
}

export interface BookSummary {
	book_id: string;
	source_lang: string;
	target_langs: string[];
	files: string[];
	roles: string[];
}

let bearerToken: string | null = null;

export function setBearerToken(token: string | null) {
	bearerToken = token;
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
	const headers = new Headers(init.headers);
	if (bearerToken) {
		headers.set('Authorization', `Bearer ${bearerToken}`);
	}
	return fetch(path, {
		...init,
		headers,
		credentials: 'include'
	});
}

export async function fetchCurrentUser(): Promise<UserProfile | null> {
	const res = await apiFetch('/api/auth/me');
	if (!res.ok) return null;
	return res.json();
}

export async function loginUser(email: string, password: string): Promise<UserProfile> {
	const res = await apiFetch('/api/auth/login', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email, password })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Login Failed.');
	}
	const data = await res.json();
	setBearerToken(data.access_token);
	return {
		user_id: data.user_id,
		email: data.email,
		display_name: data.display_name,
		system_role: data.system_role
	};
}

export async function logoutUser(): Promise<void> {
	await apiFetch('/api/auth/logout', { method: 'POST' });
	setBearerToken(null);
}

export async function fetchStudioBooks(): Promise<BookSummary[]> {
	const res = await apiFetch('/api/studio/books');
	if (!res.ok) throw new Error('Books could not be loaded.');
	return res.json();
}

export async function fetchTypstFile(bookId: string, filename: string): Promise<string> {
	const res = await apiFetch(`/api/studio/books/${encodeURIComponent(bookId)}/files/${encodeURIComponent(filename)}`);
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Error loading ${filename}`);
	}
	const data = await res.json();
	return data.content;
}

export interface SegmentItem {
	segment_key: string;
	source_text: string;
	target_text: string;
	status: 'untranslated' | 'draft' | 'approved';
}

export interface TmMatchItem {
	source_text: string;
	target_text: string;
	score: number;
	origin: string;
}

export async function fetchChapterSegments(
	bookId: string,
	fileStem: string,
	targetLang: string
): Promise<SegmentItem[]> {
	const params = new URLSearchParams({ file_stem: fileStem, target_lang: targetLang });
	const res = await apiFetch(`/api/studio/books/${encodeURIComponent(bookId)}/segments?${params}`);
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Segments could not be loaded.');
	}
	return res.json();
}

export async function searchTmMatches(
	queryText: string,
	sourceLang: string,
	targetLang: string,
	minScore = 60.0
): Promise<TmMatchItem[]> {
	const res = await apiFetch('/api/studio/tm/matches', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			query_text: queryText,
			source_lang: sourceLang,
			target_lang: targetLang,
			min_score: minScore,
			limit: 6
		})
	});
	if (!res.ok) return [];
	return res.json();
}

export async function saveSegmentTranslation(
	bookId: string,
	payload: {
		file_stem: string;
		segment_key: string;
		source_lang: string;
		target_lang: string;
		source_text: string;
		target_text: string;
		status: 'draft' | 'approved';
	}
): Promise<void> {
	const res = await apiFetch(`/api/studio/books/${encodeURIComponent(bookId)}/translations`, {
		method: 'PUT',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(payload)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Error saving the translation.');
	}
}

export interface CatalogProduct {
	product_id: string;
	book_id: string;
	title: string;
	subtitle: string;
	description: string;
	lang: string;
	fulfillment_type: string;
	price_cents: number;
	currency: string;
	formats: string[];
}

export interface LibraryEntry {
	id: string;
	book_id: string;
	edition_key: string;
	target_lang: string;
	order_ref: string;
	purchased_at: string;
	available_formats: string[];
}

export async function fetchPublicCatalog(): Promise<CatalogProduct[]> {
	const res = await apiFetch('/api/shop/catalog');
	if (!res.ok) return [];
	return res.json();
}

export async function startCheckout(
	productId: string,
	buyerEmail: string,
	buyerName: string
): Promise<string> {
	const res = await apiFetch('/api/shop/checkout', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			product_id: productId,
			buyer_email: buyerEmail,
			buyer_name: buyerName
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Checkout konnte nicht gestartet werden.');
	}
	const data = await res.json();
	return data.checkout_url;
}

export async function fetchMyLibrary(): Promise<LibraryEntry[]> {
	const res = await apiFetch('/api/library');
	if (!res.ok) {
		throw new Error('Bücherregal konnte nicht geladen werden.');
	}
	return res.json();
}
