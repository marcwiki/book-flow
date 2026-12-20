import { getLocalBookPaths, isTauriApp } from './workspace';

export interface LocalSegmentRow {
	segment_key: string;
	source_text: string;
	target_text: string;
	status: string;
}

export interface LocalTmMatch {
	source_text: string;
	target_text: string;
	score: number;
	origin: string;
}

function resolveXliffPath(bookId: string, fileStem: string, targetLang: string): string | null {
	const paths = getLocalBookPaths(bookId);
	if (!paths || !isTauriApp()) return null;
	const sep = paths.rootDir.includes('\\') ? '\\' : '/';
	return `${paths.rootDir}${sep}i18n${sep}target_${targetLang}${sep}xliff_source${sep}${fileStem}_${targetLang}.xlf`;
}

export async function readLocalXliffSegments(
	bookId: string,
	fileStem: string,
	targetLang: string
): Promise<LocalSegmentRow[]> {
	const xliffPath = resolveXliffPath(bookId, fileStem, targetLang);
	if (!xliffPath) {
		throw new Error('Kein lokaler Buchordner für Offline-CAT geöffnet.');
	}

	const { exists, readTextFile } = await import('@tauri-apps/plugin-fs');
	if (!(await exists(xliffPath))) {
		throw new Error(
			`Keine XLIFF-Datei gefunden unter:\n${xliffPath}\n\nBitte führe zuerst 'bookflow-xlate extract' (oder Pull) aus.`
		);
	}

	const xmlText = await readTextFile(xliffPath);
	const doc = new DOMParser().parseFromString(xmlText, 'application/xml');
	const units = Array.from(doc.getElementsByTagName('trans-unit'));

	return units.map((u) => {
		const id = u.getAttribute('id') || '';
		const srcEl = u.getElementsByTagName('source')[0];
		const tgtEl = u.getElementsByTagName('target')[0];
		const stateAttr = tgtEl?.getAttribute('state') || '';
		const tgtText = tgtEl?.textContent ?? '';

		return {
			segment_key: id,
			source_text: srcEl?.textContent ?? '',
			target_text: tgtText,
			status: stateAttr || (tgtText.trim() ? 'translated' : 'new')
		};
	});
}

export async function saveLocalXliffSegment(
	bookId: string,
	fileStem: string,
	targetLang: string,
	segmentKey: string,
	targetText: string,
	status: string = 'translated'
): Promise<void> {
	const xliffPath = resolveXliffPath(bookId, fileStem, targetLang);
	if (!xliffPath) return;

	const { exists, readTextFile, writeTextFile } = await import('@tauri-apps/plugin-fs');
	if (!(await exists(xliffPath))) return;

	const xmlText = await readTextFile(xliffPath);
	const doc = new DOMParser().parseFromString(xmlText, 'application/xml');
	const units = Array.from(doc.getElementsByTagName('trans-unit'));


	for (const u of units) {
		if (u.getAttribute('id') === segmentKey) {
			let tgtEl = u.getElementsByTagName('target')[0];
			if (!tgtEl) {
				tgtEl = doc.createElement('target');
				u.appendChild(tgtEl);
			}
			tgtEl.textContent = targetText;
			tgtEl.setAttribute('state', targetText.trim() ? status : 'new');
			break;
		}
	}

	const serialized = new XMLSerializer().serializeToString(doc);
	await writeTextFile(xliffPath, serialized);
}

/**
 * Einfache lokale Ähnlichkeitssuche (Dice-Koeffizient auf Wort-Ebene) über die bereits
 * geladenen Segmente des Kapitels – funktioniert komplett offline ohne Server.
 */
const cachedBookTm = new Map<string, LocalSegmentRow[]>();

export async function loadFullLocalBookTm(
	bookId: string,
	targetLang: string
): Promise<LocalSegmentRow[]> {
	const cacheKey = `${bookId}:${targetLang}`;
	const paths = getLocalBookPaths(bookId);
	if (!paths || !isTauriApp()) return [];

	const { exists, readDir, readTextFile } = await import('@tauri-apps/plugin-fs');
	const sep = paths.rootDir.includes('\\') ? '\\' : '/';
	const xliffDir = `${paths.rootDir}${sep}i18n${sep}target_${targetLang}${sep}xliff_source`;
	if (!(await exists(xliffDir))) return [];

	const entries = await readDir(xliffDir);
	const allUnits: LocalSegmentRow[] = [];

	for (const entry of entries) {
		if (!entry.isFile || !entry.name.endsWith('.xlf')) continue;
		const xmlText = await readTextFile(`${xliffDir}${sep}${entry.name}`);
		const doc = new DOMParser().parseFromString(xmlText, 'application/xml');
		for (const u of Array.from(doc.getElementsByTagName('trans-unit'))) {
			const tgtText = u.getElementsByTagName('target')[0]?.textContent ?? '';
			if (!tgtText.trim()) continue;
			allUnits.push({
				segment_key: u.getAttribute('id') || '',
				source_text: u.getElementsByTagName('source')[0]?.textContent ?? '',
				target_text: tgtText,
				status: u.getElementsByTagName('target')[0]?.getAttribute('state') || 'translated'
			});
		}
	}

	cachedBookTm.set(cacheKey, allUnits);
	return allUnits;
}

export async function findLocalFuzzyMatches(
	bookId: string,
	targetLang: string,
	querySource: string,
	chapterSegments: LocalSegmentRow[],
	minScore = 55
): Promise<LocalTmMatch[]> {
	const tokenize = (s: string) =>
		new Set(
			s
				.toLowerCase()
				.replace(/[^\p{L}\p{N}\s]/gu, ' ')
				.split(/\s+/)
				.filter((w) => w.length >= 2)
		);

	const qTokens = tokenize(querySource);
	if (qTokens.size === 0) return [];

	const cacheKey = `${bookId}:${targetLang}`;
	const fullTm = cachedBookTm.get(cacheKey) ?? (await loadFullLocalBookTm(bookId, targetLang));
	const pool = [...chapterSegments, ...fullTm];

	const seenSources = new Set<string>();
	const matches: LocalTmMatch[] = [];

	for (const seg of pool) {
		if (!seg.target_text.trim() || seg.source_text === querySource) continue;
		if (seenSources.has(seg.source_text)) continue;
		seenSources.add(seg.source_text);

		const sTokens = tokenize(seg.source_text);
		if (sTokens.size === 0) continue;

		let overlap = 0;
		for (const w of qTokens) {
			if (sTokens.has(w)) overlap += 1;
		}
		const score = Math.round(((2 * overlap) / (qTokens.size + sTokens.size)) * 1000) / 10;
		if (score >= minScore) {
			matches.push({
				source_text: seg.source_text,
				target_text: seg.target_text,
				score,
				origin: 'local_book_tm'
			});
		}
	}

	return matches.sort((a, b) => b.score - a.score).slice(0, 5);
}


