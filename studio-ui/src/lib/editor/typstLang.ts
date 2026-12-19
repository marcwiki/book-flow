import { StreamLanguage } from '@codemirror/language';

export const typstLanguage = StreamLanguage.define({
	token(stream) {
		// Kommentare
		if (stream.match('//')) {
			stream.skipToEnd();
			return 'comment';
		}
		if (stream.match('/*')) {
			while (!stream.eol()) {
				if (stream.match('*/')) break;
				stream.next();
			}
			return 'comment';
		}

		// Überschriften am Zeilenanfang (=, ==, ===)
		if (stream.sol() && stream.match(/^=+\s.*/)) {
			return 'heading';
		}

		// Strings
		if (stream.match(/^"(?:\\.|[^"\\])*"/)) {
			return 'string';
		}

		// Typst Funktionsaufrufe (#heading, #summary-box, #include)
		if (stream.match(/^#[a-zA-Z_][a-zA-Z0-9_-]*/)) {
			return 'keyword';
		}

		// Labels (<label:id>) & Referenzen (@ref)
		if (stream.match(/^<[a-zA-Z0-9_.:-]+>/) || stream.match(/^@[a-zA-Z0-9_.:-]+/)) {
			return 'tagName';
		}

		// Mathe-Modus ($...$)
		if (stream.match(/^\$[^$]+\$/)) {
			return 'number';
		}

		// Inline-Code (`...`)
		if (stream.match(/^`[^`]+`/)) {
			return 'monospace';
		}

		// Fett (*...*) & Kursiv (_..._)
		if (stream.match(/^\*[^*\n]+\*/)) {
			return 'strong';
		}
		if (stream.match(/^_[^_\n]+_/)) {
			return 'emphasis';
		}

		stream.next();
		return null;
	}
});
