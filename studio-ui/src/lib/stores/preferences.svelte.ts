export type ThemePreset = 'light' | 'sepia' | 'dark';

export interface WorkspacePreferences {
	theme: ThemePreset;
	editorFontFamily: string;
	editorFontSize: number;
	catFontFamily: string;
	catFontSize: number;
}

const STORAGE_KEY = 'bookflow_workspace_prefs_v1';

const DEFAULT_PREFS: WorkspacePreferences = {
	theme: 'light',
	editorFontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
	editorFontSize: 15,
	catFontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
	catFontSize: 14
};

function loadInitialPrefs(): WorkspacePreferences {
	if (typeof window === 'undefined') return { ...DEFAULT_PREFS };
	try {
		const raw = localStorage.getItem(STORAGE_KEY);
		if (!raw) return { ...DEFAULT_PREFS };
		return { ...DEFAULT_PREFS, ...JSON.parse(raw) };
	} catch {
		return { ...DEFAULT_PREFS };
	}
}

export const preferences = $state<WorkspacePreferences>(loadInitialPrefs());

export function updatePreferences(patch: Partial<WorkspacePreferences>) {
	Object.assign(preferences, patch);
	if (typeof window !== 'undefined') {
		localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
		applyCssVariables(preferences);
	}
}

export function resetPreferences() {
	updatePreferences({ ...DEFAULT_PREFS });
}

export function applyCssVariables(prefs: WorkspacePreferences) {
	if (typeof document === 'undefined') return;
	const root = document.documentElement;
	root.dataset.theme = prefs.theme;
	root.style.setProperty('--bf-editor-font', prefs.editorFontFamily);
	root.style.setProperty('--bf-editor-size', `${prefs.editorFontSize}px`);
	root.style.setProperty('--bf-cat-font', prefs.catFontFamily);
	root.style.setProperty('--bf-cat-size', `${prefs.catFontSize}px`);
}
