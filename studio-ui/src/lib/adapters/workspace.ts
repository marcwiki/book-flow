import { apiFetch, fetchStudioBooks, fetchTypstFile, type BookSummary } from '../api/client';

export interface PreviewOutput {
	pdfBytes: Uint8Array;
	jumpMap: Array<{ text: string; page: number; y: number }>;
}

export function isTauriApp(): boolean {
	return typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;
}

const localBooks = new Map<string, { rootDir: string; srcDir: string; summary: BookSummary }>();

export function getLocalBookPaths(bookId: string): { rootDir: string; srcDir: string } | null {
	const entry = localBooks.get(bookId);
	return entry ? { rootDir: entry.rootDir, srcDir: entry.srcDir } : null;
}

export async function openLocalBookFolder(): Promise<BookSummary | null> {
	if (!isTauriApp()) return null;

	const { open } = await import('@tauri-apps/plugin-dialog');
	const { readDir, readTextFile, exists } = await import('@tauri-apps/plugin-fs');

	const selected = await open({
		directory: true,
		multiple: false,
		title: 'Select Book-Flow Book Folder (containing config.yaml)'
	});
	if (!selected || typeof selected !== 'string') return null;

	const sep = selected.includes('\\') ? '\\' : '/';
	const configPath = `${selected}${sep}config.yaml`;
	if (!(await exists(configPath))) {
		throw new Error(`No config.yaml found in ${selected}`);
	}

	const cfgText = await readTextFile(configPath);
	const srcMatch = cfgText.match(/source_dir:\s*["']?([^"'\r\n]+)["']?/);
	const srcRel = srcMatch ? srcMatch[1].trim() : 'src_de';
	const sourceLang = srcRel.split('_').pop() || 'de';

	const targetMatches = [...cfgText.matchAll(/-\s*lang:\s*["']?([a-zA-Z-]+)["']?/g)];
	const targetLangs = targetMatches.map((m) => m[1]).filter((l) => l !== sourceLang);

	const srcDir = `${selected}${sep}${srcRel.replace(/\//g, sep)}`;
	const entries = await readDir(srcDir);
	const files = entries
		.filter((e) => e.isFile && e.name.endsWith('.typ'))
		.map((e) => e.name)
		.sort();

	const idMatch = cfgText.match(/book_id:\s*["']?([^"'\r\n]+)["']?/);
	const bookId = idMatch ? idMatch[1].trim() : selected.split(/[/\\]/).pop() || 'local-book';

	const summary: BookSummary = {
		book_id: bookId,
		source_lang: sourceLang,
		target_langs: targetLangs,
		files,
		roles: ['author']
	};

	localBooks.set(bookId, { rootDir: selected, srcDir, summary });
	return summary;
}

export interface SyncReport {
	syncedFiles: number;
	totalSegments: number;
	errors: string[];
}

export function hasLocalBook(bookId: string | null): boolean {
	return Boolean(bookId && localBooks.has(bookId) && isTauriApp());
}

/**
 * Pushes all `.typ` chapters from a locally opened Tauri book folder to the remote
 * Book-Flow server, running the AST linter and updating the SQLite Translation Memory.
 */
export async function pushLocalBookToServer(bookId: string): Promise<SyncReport> {
	const local = localBooks.get(bookId);
	if (!local || !isTauriApp()) {
		throw new Error('Kein lokaler Buchordner geöffnet.');
	}

	const { readDir, readTextFile } = await import('@tauri-apps/plugin-fs');
	const sep = local.srcDir.includes('\\') ? '\\' : '/';
	const entries = await readDir(local.srcDir);
	const typFiles = entries
		.filter((e) => e.isFile && e.name.endsWith('.typ'))
		.map((e) => e.name)
		.sort((a, b) => (a === 'main.typ' ? -1 : b === 'main.typ' ? 1 : a.localeCompare(b)));

	let syncedFiles = 0;
	let totalSegments = 0;
	const errors: string[] = [];

	for (const filename of typFiles) {
		const content = await readTextFile(`${local.srcDir}${sep}${filename}`);
		const res = await apiFetch(
			`/api/studio/books/${encodeURIComponent(bookId)}/files/${encodeURIComponent(filename)}`,
			{
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ content })
			}
		);

		if (res.ok) {
			const data = await res.json();
			syncedFiles += 1;
			totalSegments += Number(data.segment_count || 0);
		} else {
			const err = await res.json().catch(() => ({}));
			errors.push(`${filename}: ${err.detail || `HTTP ${res.status}`}`);
		}
	}

	return { syncedFiles, totalSegments, errors };
}

/**
 * Downloads the latest `.typ` chapters from the remote server into the local Tauri folder.
 */
export async function pullRemoteBookToLocal(bookId: string): Promise<number> {
	const local = localBooks.get(bookId);
	if (!local || !isTauriApp()) {
		throw new Error('Kein lokaler Buchordner geöffnet.');
	}

	const { writeTextFile } = await import('@tauri-apps/plugin-fs');
	const sep = local.srcDir.includes('\\') ? '\\' : '/';

	const remoteBooks = await fetchStudioBooks();
	const remote = remoteBooks.find((b) => b.book_id === bookId);
	if (!remote) {
		throw new Error(`Buch '${bookId}' wurde auf dem Server nicht gefunden.`);
	}

	let updated = 0;
	for (const filename of remote.files) {
		const content = await fetchTypstFile(bookId, filename);
		await writeTextFile(`${local.srcDir}${sep}${filename}`, content);
		updated += 1;
	}

	local.summary.files = [...remote.files].sort();
	return updated;
}


export async function listWorkspaceBooks(includeRemote = true): Promise<BookSummary[]> {
	const results: BookSummary[] = Array.from(localBooks.values()).map((b) => b.summary);
	if (includeRemote) {
		try {
			const remote = await fetchStudioBooks();
			for (const r of remote) {
				if (!localBooks.has(r.book_id)) results.push(r);
			}
		} catch {
			// Offline in Tauri: silently ignore unreachable server
		}
	}
	return results;
}

export async function readWorkspaceFile(bookId: string, filename: string): Promise<string> {
	const local = localBooks.get(bookId);
	if (local && isTauriApp()) {
		const { readTextFile } = await import('@tauri-apps/plugin-fs');
		const sep = local.srcDir.includes('\\') ? '\\' : '/';
		return readTextFile(`${local.srcDir}${sep}${filename}`);
	}
	return fetchTypstFile(bookId, filename);
}

export async function saveWorkspaceFile(
	bookId: string,
	filename: string,
	content: string
): Promise<{ segment_count?: number }> {
	const local = localBooks.get(bookId);
	if (local && isTauriApp()) {
		const { writeTextFile } = await import('@tauri-apps/plugin-fs');
		const sep = local.srcDir.includes('\\') ? '\\' : '/';
		await writeTextFile(`${local.srcDir}${sep}${filename}`, content);
		return {};
	}

	const res = await apiFetch(
		`/api/studio/books/${encodeURIComponent(bookId)}/files/${encodeURIComponent(filename)}`,
		{
			method: 'PUT',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ content })
		}
	);
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Linter error while saving');
	}
	return res.json();
}

export async function compileWorkspacePreview(
	bookId: string,
	filename: string,
	draftContent: string
): Promise<PreviewOutput> {
	const local = localBooks.get(bookId);
	if (local && isTauriApp()) {
		const { writeTextFile, readFile, mkdir, readDir, copyFile, exists } = await import(
			'@tauri-apps/plugin-fs'
		);
		const { Command } = await import('@tauri-apps/plugin-shell');

		const sep = local.rootDir.includes('\\') ? '\\' : '/';
		const tmpDir = `${local.rootDir}${sep}.preview_tmp`;
		const tmpSrc = `${tmpDir}${sep}src`;
		const tmpLib = `${tmpDir}${sep}lib`;
		await mkdir(tmpSrc, { recursive: true });
		await mkdir(tmpLib, { recursive: true });

		// 1. Aktuellen Entwurf in den echten Buchordner speichern & alle Kapitel nach tmpSrc kopieren
		await writeTextFile(`${local.srcDir}${sep}${filename}`, draftContent);
		const srcEntries = await readDir(local.srcDir);
		for (const entry of srcEntries) {
			if (entry.isFile && entry.name.endsWith('.typ')) {
				await copyFile(`${local.srcDir}${sep}${entry.name}`, `${tmpSrc}${sep}${entry.name}`);
			}
		}

		// 2. Typst-Master-Bibliothek aus `source/assets/typst` nach `tmpDir/lib` kopieren
		const workspaceRoot = local.rootDir.replace(/[/\\]books[/\\][^/\\]+$/, '');
		const assetsTypstDir = `${workspaceRoot}${sep}source${sep}assets${sep}typst`;
		if (await exists(assetsTypstDir)) {
			const libEntries = await readDir(assetsTypstDir);
			for (const entry of libEntries) {
				if (entry.isFile && entry.name.endsWith('.typ')) {
					await copyFile(`${assetsTypstDir}${sep}${entry.name}`, `${tmpLib}${sep}${entry.name}`);
				}
			}
		}

		// 2a. Copy Images of book
		const localImagesDir = `${local.rootDir}${sep}images`;
		if (await exists(localImagesDir)) {
			const tmpImages = `${tmpDir}${sep}images`;
			await mkdir(tmpImages, { recursive: true });
			const imgEntries = await readDir(localImagesDir);
			for (const entry of imgEntries) {
				if (entry.isFile) {
					await copyFile(`${localImagesDir}${sep}${entry.name}`, `${tmpImages}${sep}${entry.name}`);
				}
			}
		}

		// 3. Direkt im isolierten tmpDir kompilieren (`--root tmpDir` -> `/lib/mod.typ` wird gefunden!)
		const entryTyp = local.summary.files.includes('main.typ')
			? `${tmpSrc}${sep}main.typ`
			: `${tmpSrc}${sep}${filename}`;
		const outPdf = `${tmpDir}${sep}preview.pdf`;

		const cmd = Command.create('typst', ['compile', '--root', tmpDir, entryTyp, outPdf]);
		const output = await cmd.execute();
		if (output.code !== 0) {
			throw new Error(`Typst compilation error:\n${output.stderr}`);
		}

		const pdfBytes = await readFile(outPdf);
		return { pdfBytes, jumpMap: [] };
	}


	const res = await apiFetch(`/api/studio/books/${encodeURIComponent(bookId)}/preview`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ filename, draft_content: draftContent })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || 'Compilation error');
	}
	const rawMap = res.headers.get('X-Jump-Map');
	return {
		pdfBytes: new Uint8Array(await res.arrayBuffer()),
		jumpMap: rawMap ? JSON.parse(rawMap) : []
	};
}
