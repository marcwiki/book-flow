"""NiceGUI visual Studio shell wrapping AuthorSession and TranslatorSession."""

from __future__ import annotations

from pathlib import Path
from nicegui import app, ui
from typing import Callable

from source.core.living_book import BookContainer, LivingBook
from source.services.author_session import AuthorSession
from source.services.translator_session import TranslatorSession
from source.services.governance_session import GovernanceSession, VALID_ROLES


def build_studio_ui(
    author_session: AuthorSession,
    translator_session: TranslatorSession,
    governance_session: GovernanceSession,
    *,
    on_switch_book: Callable[[Path, str], None] | None = None,
) -> None:

    """Renders the role-adaptive Author + Translator Studio UI in NiceGUI."""
    ui.add_head_html(r"""
    <style>
      ::highlight(typst-heading) { color: #1d4ed8; font-weight: 700; }
      ::highlight(typst-comment) { color: #6b7280; font-style: italic; }
      ::highlight(typst-macro)   { color: #7c3aed; font-weight: 600; }
      ::highlight(typst-label)   { color: #059669; font-weight: 600; }
      ::highlight(typst-string)  { color: #b45309; }
      ::highlight(typst-math)    { color: #0284c7; }
    </style>
    <script>
    window.runTypstHighlight = function() {
        if (!window.CSS || !CSS.highlights) return;
        const buckets = {
            "typst-heading": [],
            "typst-comment": [],
            "typst-macro": [],
            "typst-label": [],
            "typst-string": [],
            "typst-math": [],
        };
        const rules = [
            { re: /^=+.*/g, name: "typst-heading" },
            { re: /\/\/.*/g, name: "typst-comment" },
            { re: /#[a-zA-Z_][a-zA-Z0-9_-]*/g, name: "typst-macro" },
            { re: /<[a-zA-Z0-9_.:-]+>/g, name: "typst-label" },
            { re: /"(?:[^"\\]|\\.)*"/g, name: "typst-string" },
            { re: /\$[^$\n]+\$/g, name: "typst-math" },
        ];

        document.querySelectorAll(".cm-line").forEach((lineEl) => {
            const text = lineEl.textContent || "";
            if (!text) return;

            // Map character offsets inside the line to DOM text nodes
            const segments = [];
            const walker = document.createTreeWalker(lineEl, NodeFilter.SHOW_TEXT);
            let pos = 0, node;
            while ((node = walker.nextNode())) {
                const len = node.nodeValue.length;
                segments.push({ node, start: pos, end: pos + len });
                pos += len;
            }
            const locate = (offset) => {
                for (const s of segments) {
                    if (offset >= s.start && offset <= s.end) {
                        return { node: s.node, offset: offset - s.start };
                    }
                }
                return null;
            };

            for (const { re, name } of rules) {
                re.lastIndex = 0;
                let m;
                while ((m = re.exec(text)) !== null) {
                    if (m[0].length === 0) break;
                    const a = locate(m.index);
                    const b = locate(m.index + m[0].length);
                    if (a && b) {
                        const r = new Range();
                        r.setStart(a.node, a.offset);
                        r.setEnd(b.node, b.offset);
                        buckets[name].push(r);
                    }
                }
            }
        });

        for (const [name, ranges] of Object.entries(buckets)) {
            CSS.highlights.set(name, new Highlight(...ranges));
        }
    };
    </script>
    """)


    author_session.open_book(online=True)
    translator_session.open_book(online=True)
    governance_session.open_book(online=True)

    active_mode = {"tab": "author"}

    # --- Top Header & Sync Bar ---
    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-4 py-2"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("auto_stories", size="sm")
            ui.label(f"Book-Flow Studio — {author_session.book.book_id}").classes("text-lg font-semibold")
            ui.button("Neues Buch", icon="add_circle", on_click=new_book_dialog.open).props("flat color=white dense")
            ui.badge(f"Actor: {author_session.book.actor_id}", color="primary")

        with ui.row().classes("items-center gap-2"):
            status_badge = ui.label(author_session.state.status_message).classes("text-xs text-slate-300 mr-2")

            def _preview_pdf() -> None:
                if active_mode["tab"] == "author":
                    author_session.save_document(author_editor.value, auto_preview=True)
                    status_badge.set_text(author_session.state.status_message)
                else:
                    translator_session.save_segment_translation(cat_editor.value, auto_preview=True)
                    status_badge.set_text(translator_session.state.status_message)
                ui.notify(status_badge.text, type="positive")

            def _commit_and_sync() -> None:
                if active_mode["tab"] == "author":
                    author_session.commit_and_sync("NiceGUI Author sync")
                    status_badge.set_text(author_session.state.status_message)
                elif active_mode["tab"] == "translator":
                    translator_session.commit_and_sync("NiceGUI Translator sync")
                    status_badge.set_text(translator_session.state.status_message)
                else:
                    governance_session.commit_and_sync("NiceGUI Governance sync")
                    status_badge.set_text(governance_session.state.status_message)
                _refresh_author_view()
                _refresh_translator_view()
                _refresh_gov_view()
                ui.notify(status_badge.text, type="info")


            ui.button("Preview PDF", icon="picture_as_pdf", on_click=_preview_pdf).props("flat color=white")
            ui.button("Commit & Sync", icon="sync", on_click=_commit_and_sync).props("unelevated color=emerald-6")

    # --- Mode Tabs (Author vs Translator vs Admin) ---
    with ui.tabs(value="author", on_change=lambda e: active_mode.update(tab=e.value)).classes("w-full bg-slate-100") as tabs:
        author_tab = ui.tab("author", label="Author Studio (Typst)", icon="edit_note")
        translator_tab = ui.tab("translator", label="Translator Studio (CAT)", icon="translate")
        gov_tab = ui.tab("governance", label="Berechtigungen", icon="admin_panel_settings")

    # --- First-Run Sync-Wizard für erhaltene Einladungs-`.book`-Kopien ---
    with ui.dialog().props("persistent") as first_run_dialog, ui.card().classes("w-[460px] p-5 gap-3"):
        ui.label("Willkommen! Sync-Verbindung einrichten").classes("text-lg font-bold text-slate-900")
        ui.label(
            f"Du öffnest diese `.book`-Kopie als {governance_session.book.actor_id}. "
            f"Eingeladen von: {governance_session.state.invited_by}."
        ).classes("text-sm text-slate-700")
        ui.label(
            "Bitte gib den gemeinsamen Sync-Ordner (z. B. Netzlaufwerk / Cloud-Ordner) oder die "
            "Server-URL des Einladenden an, damit Änderungen automatisch ausgetauscht werden:"
        ).classes("text-xs text-slate-600")

        fr_endpoint = ui.input(
            "Sync-Endpoint (Ordnerpfad oder HTTP-URL)",
            placeholder=r"z. B. \\NAS\bookflow oder https://example.com",
        ).classes("w-full")

        def _finish_first_run() -> None:
            try:
                governance_session.complete_first_run_sync(
                    fr_endpoint.value,
                    sync_immediately=True,
                )
                first_run_dialog.close()
                _refresh_author_view()
                _refresh_translator_view()
                _refresh_gov_view()
                status_badge.set_text(governance_session.state.status_message)
                ui.notify(governance_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Später einrichten", on_click=first_run_dialog.close).props("flat")
            ui.button("Verbinden & Synchronisieren", icon="sync", on_click=_finish_first_run).props("color=primary")

    if governance_session.state.needs_sync_setup:
        first_run_dialog.open()


    #--- Dialog: New Book
    with ui.dialog() as new_book_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label("Neues Buch gründen (.book)").classes("font-bold text-base")
        nb_title = ui.input("Buchtitel", placeholder="z. B. Alpen-Handbuch").classes("w-full")
        nb_author = ui.input("Dein Name", value="Marc").classes("w-full")
        nb_email = ui.input("Deine E-Mail (Originator)", value=author_session.book.actor_id).classes("w-full")
        nb_lang = ui.select(
            options={"de": "Deutsch (de)", "en": "Englisch (en)", "fr": "Französisch (fr)", "it": "Italienisch (it)"},
            value="de",
            label="Ausgangssprache",
        ).classes("w-full")

        def _create_and_open_book() -> None:
            try:
                import re
                slug = re.sub(r"[^a-z0-9]+", "_", nb_title.value.lower()).strip("_") or "neues_buch"
                target_path = author_session.book.book_path.parent / f"{slug}.book"
                created = BookContainer.create_new_book(
                    nb_title.value,
                    out_path=target_path,
                    originator_name=nb_author.value,
                    originator_email=nb_email.value,
                    source_lang=str(nb_lang.value),
                )
                new_book_dialog.close()
                ui.notify(f"Buch erstellt: {created.name}", type="positive")
                if on_switch_book is not None:
                    on_switch_book(created, nb_email.value.strip())
                    ui.navigate.to("/")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Abbrechen", on_click=new_book_dialog.close).props("flat")
            ui.button("Buch erstellen & öffnen", on_click=_create_and_open_book).props("color=primary")


    # --- Dialog: Neue Datei (Kapitel / Typst Lib / CSS) auf Seitenebene ---
    with ui.dialog() as new_file_dialog, ui.card().classes("w-96 p-4 gap-3"):
        ui.label("Neue Datei im `.book`-Archiv anlegen").classes("font-bold text-base")
        nf_cat = ui.select(
            options={
                "chapter": f"Kapitel (typst/src_{author_session.lang}/*.typ)",
                "lib": "Typst Layout-Modul (typst/lib/*.typ)",
                "css": "CSS Stylesheet (typst/lib/*.css)",
            },
            value="chapter",
            label="Dateityp",
        ).classes("w-full")
        nf_name = ui.input("Dateiname", placeholder="z. B. 07_anhang.typ oder custom.css").classes("w-full")
        nf_heading = ui.input("Start-Überschrift (nur Kapitel)", value="Neues Kapitel").classes("w-full")

        def _create_new_file() -> None:
            try:
                author_session.create_file(
                    nf_name.value,
                    category=str(nf_cat.value),
                    initial_heading=nf_heading.value,
                )
                nf_name.set_value("")
                new_file_dialog.close()
                _refresh_author_view()
                ui.notify(author_session.state.status_message, type="positive")
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with ui.row().classes("w-full justify-end gap-2"):
            ui.button("Abbrechen", on_click=new_file_dialog.close).props("flat")
            ui.button("Anlegen", on_click=_create_new_file).props("color=primary")

    # --- Genau EIN tab_panels-Container für alle drei Tabs ---
    with ui.tab_panels(tabs, value="author").classes("w-full h-[calc(100vh-115px)] p-2"):
        # =====================================================================
        # PANEL 1: AUTHOR STUDIO
        # =====================================================================
        with ui.tab_panel(author_tab).classes("p-0 h-full"):
                with ui.splitter(value=24).classes("w-full h-full border rounded") as author_split:
                    with author_split.before:
                        with ui.column().classes("w-full h-full p-3 gap-2 bg-slate-50 overflow-y-auto"):
                            with ui.row().classes("w-full items-center justify-between"):
                                ui.label("Dateien & Layout").classes("font-bold text-sm text-slate-700")
                                ui.button(
                                    "+ Neu",
                                    icon="add",
                                    on_click=lambda: new_file_dialog.open(),
                                ).props("dense flat color=primary")
                            files_container = ui.column().classes("w-full gap-1")

                            ui.separator()
                            ui.label("Section Outline").classes("font-bold text-sm text-slate-700")
                            outline_container = ui.column().classes("w-full gap-0.5 text-xs text-slate-600")

                            ui.separator()
                            ui.label("Bundled Images").classes("font-bold text-sm text-slate-700")
                            images_container = ui.column().classes("w-full gap-0.5 text-xs text-slate-500")

                    with author_split.after:
                        with ui.column().classes("w-full h-full p-3 gap-2"):
                            with ui.row().classes("w-full items-center justify-between"):
                                author_file_label = ui.label("").classes("font-mono font-semibold text-sm")
                                ui.button(
                                    "Save & Lint (Ctrl+S)",
                                    icon="save",
                                    on_click=lambda: _save_author(),
                                ).props("size=sm color=primary")

                            lint_banner = ui.label("").classes(
                                "w-full bg-red-100 text-red-800 border border-red-300 rounded px-3 py-1.5 text-xs font-mono"
                            )
                            lint_banner.set_visibility(False)

                            author_editor = ui.codemirror(
                                value=author_session.state.editor_text,
                                language=None,
                                theme="githubLight",
                            ).classes("w-full flex-grow border rounded font-mono text-sm")

                            ui.timer(
                                0.25,
                                lambda: ui.run_javascript(
                                    "window.runTypstHighlight && window.runTypstHighlight()"
                                ),
                            )

        # =====================================================================
        # PANEL 2: TRANSLATOR CAT STUDIO
        # =====================================================================
        with ui.tab_panel(translator_tab).classes("p-0 h-full"):
            with ui.splitter(value=38).classes("w-full h-full border rounded") as cat_split:
                with cat_split.before:
                    with ui.column().classes("w-full h-full p-3 gap-2 bg-slate-50"):
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label(
                                f"Segments ({translator_session.source_lang} → {translator_session.target_lang})"
                            ).classes("font-bold text-sm text-slate-700")
                            chapter_select = ui.select(
                                options=translator_session.state.chapter_stems,
                                value=translator_session.state.active_stem or None,
                                on_change=lambda e: _select_cat_chapter(e.value),
                            ).props("dense outlined").classes("w-44")

                        segment_list_col = ui.scroll_area().classes("w-full flex-grow")

                with cat_split.after:
                    with ui.column().classes("w-full h-full p-3 gap-3"):
                        cat_key_label = ui.label("").classes("font-mono text-xs text-slate-500")
                        cat_source_box = ui.label("").classes(
                            "w-full p-3 bg-amber-50 border border-amber-200 rounded text-sm whitespace-pre-wrap"
                        )

                        cat_editor = ui.textarea(
                            label="Target Translation",
                            placeholder="Enter translation...",
                        ).props("outlined rows=5").classes("w-full font-sans text-sm")

                        with ui.row().classes("w-full items-center justify-between"):
                            with ui.row().classes("gap-2"):
                                ui.button("Prev", icon="arrow_back", on_click=lambda: _step_segment(-1)).props("size=sm outline")
                                ui.button("Next", icon="arrow_forward", on_click=lambda: _step_segment(1)).props("size=sm outline")
                            ui.button("Save Segment (Ctrl+S)", icon="check", on_click=lambda: _save_segment()).props("size=sm color=primary")

                        ui.separator()
                        ui.label("Translation Memory Matches (token_sort_ratio)").classes("font-bold text-xs text-slate-700")
                        tm_matches_col = ui.column().classes("w-full gap-1")

        # =====================================================================
        # PANEL 3: GOVERNANCE / BERECHTIGUNGEN & PEERS
        # =====================================================================
        with ui.tab_panel(gov_tab).classes("p-4 h-full overflow-auto"):
            # --- Obere Hälfte: Team-Mitglieder & Rollen ---
            with ui.row().classes("w-full gap-6 items-start"):
                with ui.card().classes("w-3/5 p-4"):
                    ui.label("Team-Berechtigungen (governance/team.json)").classes("font-bold text-base")
                    gov_list_col = ui.column().classes("w-full gap-2 mt-2")

                with ui.card().classes("w-2/5 p-4 gap-2"):
                    ui.label("Mitglied hinzufügen / bearbeiten").classes("font-bold text-base")
                    g_actor = ui.input("Actor-ID (E-Mail)", placeholder="uebersetzer@peer.ch").classes("w-full")
                    g_name = ui.input("Anzeigename", placeholder="Max").classes("w-full")
                    g_roles = ui.select(
                        options=list(VALID_ROLES),
                        value=["translator"],
                        multiple=True,
                        label="Rollen",
                    ).classes("w-full")
                    g_langs = ui.input("Sprachen (kommagetrennt oder *)", value="en").classes("w-full")
                    g_delegate = ui.checkbox("Darf Rechte delegieren (can_delegate)")

                    def _save_gov_member() -> None:
                        try:
                            governance_session.upsert_member(
                                actor_id=g_actor.value,
                                display_name=g_name.value,
                                roles=list(g_roles.value or []),
                                allowed_langs=g_langs.value.split(","),
                                can_delegate=bool(g_delegate.value),
                            )
                            _refresh_gov_view()
                            ui.notify(governance_session.state.status_message, type="positive")
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    ui.button("Rolle speichern", icon="person_add", on_click=_save_gov_member).props("color=primary")

            ui.separator().classes("my-4")

            # --- Untere Hälfte: Symmetrische `.book`-Peers (Outbox & Upstream in einem) ---
            with ui.row().classes("w-full gap-6 items-start"):
                with ui.card().classes("w-3/5 p-4"):
                    ui.label("Verbundene `.book`-Kopien (Outbox-Empfänger & Delta-Quellen)").classes("font-bold text-base")
                    peer_list_col = ui.column().classes("w-full gap-2 mt-2")

                with ui.card().classes("w-2/5 p-4 gap-2"):
                    ui.label("Peer-Kopie verbinden").classes("font-bold text-base")
                    p_node_id = ui.input(
                        "Peer Node-ID",
                        placeholder="z. B. node_uebersetzer_en",
                    ).classes("w-full")
                    p_endpoint = ui.input(
                        "Endpoint (Ordnerpfad oder HTTP-URL)",
                        placeholder=r"z. B. \\NAS\books oder http://192.168.1.50:8000",
                    ).classes("w-full")

                    def _invite_and_export() -> None:
                        try:
                            exported = governance_session.invite_member_and_export(
                                actor_id=g_actor.value,
                                display_name=g_name.value,
                                roles=list(g_roles.value or []),
                                allowed_langs=g_langs.value.split(","),
                                can_delegate=bool(g_delegate.value),
                                inviter_endpoint=g_sync_ep.value,
                            )
                            _refresh_gov_view()
                            ui.notify(f"Exportiert: {exported.name}", type="positive")
                            ui.download(exported, filename=exported.name)
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    with ui.row().classes("w-full gap-2 mt-2"):
                        ui.button("Nur Rolle speichern", icon="person_add", on_click=_save_gov_member).props("outline color=primary")
                        ui.button("Einladen & .book exportieren", icon="send", on_click=_invite_and_export).props("unelevated color=emerald-7")

                    def _save_peer() -> None:
                        try:
                            governance_session.upsert_peer(
                                peer_node_id=p_node_id.value,
                                endpoint=p_endpoint.value,
                                auto_register=False,
                            )
                            p_node_id.set_value("")
                            p_endpoint.set_value("")
                            _refresh_gov_view()
                            ui.notify(governance_session.state.status_message, type="positive")
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    ui.button("Peer speichern", icon="hub", on_click=_save_peer).props("color=primary")

            def _refresh_gov_view() -> None:
                governance_session.refresh()

                # 1. Mitgliederliste aktualisieren
                gov_list_col.clear()
                with gov_list_col:
                    for m in governance_session.state.members:
                        with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                            with ui.column().classes("gap-0"):
                                ui.label(f"{m.display_name} <{m.actor_id}>").classes("font-semibold text-sm")
                                ui.label(
                                    f"Rollen: {', '.join(m.roles)} | Sprachen: {', '.join(m.allowed_langs)} | Delegieren: {'Ja' if m.can_delegate else 'Nein'}"
                                ).classes("text-xs text-slate-600")
                            with ui.row().classes("gap-1"):
                                def _fill(member=m) -> None:
                                    g_actor.set_value(member.actor_id)
                                    g_name.set_value(member.display_name)
                                    g_roles.set_value(list(member.roles))
                                    g_langs.set_value(", ".join(member.allowed_langs))
                                    g_delegate.set_value(member.can_delegate)

                                def _del(aid=m.actor_id) -> None:
                                    try:
                                        governance_session.remove_member(aid)
                                        _refresh_gov_view()
                                        ui.notify(governance_session.state.status_message, type="info")
                                    except Exception as exc:
                                        ui.notify(str(exc), type="negative")

                                ui.button(icon="edit", on_click=_fill).props("flat dense")
                                ui.button(icon="delete", on_click=_del).props("flat dense color=negative")

                # 2. Symmetrische Peers aktualisieren
                peer_list_col.clear()
                with peer_list_col:
                    if not governance_session.state.peers:
                        ui.label("Noch keine weiteren `.book`-Peers verbunden.").classes("text-xs text-slate-400")
                    for p in governance_session.state.peers:
                        with ui.row().classes("w-full items-center justify-between p-2 border rounded"):
                            with ui.column().classes("gap-0"):
                                ui.label(p.subscriber_id).classes("font-mono font-semibold text-sm")
                                ui.label(
                                    f"Endpoint: {p.endpoint or '(nur lokale Outbox-Spur)'}"
                                ).classes("text-xs text-slate-600")
                            with ui.row().classes("gap-1"):
                                def _fill_peer(peer=p) -> None:
                                    p_node_id.set_value(peer.subscriber_id)
                                    p_endpoint.set_value(peer.endpoint)

                                def _del_peer(pid=p.subscriber_id) -> None:
                                    governance_session.remove_peer(pid)
                                    _refresh_gov_view()
                                    ui.notify(governance_session.state.status_message, type="info")

                                ui.button(icon="edit", on_click=_fill_peer).props("flat dense")
                                ui.button(icon="delete", on_click=_del_peer).props("flat dense color=negative")

            _refresh_gov_view()

    # --- UI State Refresh Helpers ---
    def _select_author_file(fname: str) -> None:
        author_session.select_file(fname)
        _refresh_author_view()

    def _save_author() -> None:
        author_session.save_document(author_editor.value, auto_preview=False)
        _refresh_author_view()
        status_badge.set_text(author_session.state.status_message)

    def _refresh_author_view() -> None:
        st = author_session.state
        author_file_label.set_text(st.active_file or "")
        if author_editor.value != st.editor_text:
            author_editor.set_value(st.editor_text)

        if st.lint_error:
            lint_banner.set_text(f"AST LINT ERROR: {st.lint_error}")
            lint_banner.set_visibility(True)
        else:
            lint_banner.set_visibility(False)

        files_container.clear()
        with files_container:
            for item in st.files:
                is_active = item.rel_path == st.active_file
                ui.button(
                    item.display_name,
                    on_click=lambda rel=item.rel_path: _select_author_file(rel),
                ).props(f"flat dense align=left {'color=primary' if is_active else 'color=dark'}").classes("w-full text-xs font-mono")

        outline_container.clear()
        with outline_container:
            for item in st.outline or ["(no headings)"]:
                ui.label(f"• {item}")

        images_container.clear()
        with images_container:
            for img in st.images or ["(none)"]:
                ui.label(img)

    def _select_cat_chapter(stem: str | None) -> None:
        if not stem:
            return
        translator_session.select_chapter(stem)
        _refresh_translator_view()

    def _select_cat_segment(idx: int) -> None:
        translator_session.select_segment(idx)
        _refresh_translator_view()

    def _step_segment(delta: int) -> None:
        translator_session.select_segment(translator_session.state.selected_index + delta)
        _refresh_translator_view()

    def _save_segment() -> None:
        translator_session.save_segment_translation(cat_editor.value, auto_preview=False)
        _refresh_translator_view()
        status_badge.set_text(translator_session.state.status_message)

    def _refresh_translator_view() -> None:
        st = translator_session.state
        chapter_select.options = st.chapter_stems
        chapter_select.value = st.active_stem or None

        segment_list_col.clear()
        with segment_list_col:
            with ui.column().classes("w-full gap-1 pr-2"):
                for idx, seg in enumerate(st.segments):
                    selected = idx == st.selected_index
                    badge = "✓" if seg.status == "translated" else "•"
                    snippet = seg.source_text.replace("\n", " ")[:55]
                    bg = "bg-blue-100 border-blue-400" if selected else "bg-white border-slate-200"
                    with ui.card().on("click", lambda i=idx: _select_cat_segment(i)).classes(
                            f"w-full p-2 border cursor-pointer shadow-none {bg}"
                    ):
                        ui.label(f"{idx + 1}. [{badge}] {seg.segment_key}").classes(
                            "text-[11px] font-mono text-slate-500")
                        ui.label(snippet).classes("text-xs text-slate-800 truncate")

        seg = translator_session.current_segment
        if seg:
            cat_key_label.set_text(f"Segment: {seg.segment_key} ({seg.status})")
            cat_source_box.set_text(seg.source_text)
            cat_editor.set_value(seg.target_text)
        else:
            cat_key_label.set_text("No segment selected")
            cat_source_box.set_text("")
            cat_editor.set_value("")

        tm_matches_col.clear()
        with tm_matches_col:
            if not st.fuzzy_matches:
                ui.label("No fuzzy matches >= 65%").classes("text-xs text-slate-400")
            for m in st.fuzzy_matches[:3]:
                with ui.row().classes("w-full items-center justify-between p-2 bg-slate-50 border rounded text-xs"):
                    ui.label(f"[{m.score:.0f}% | {m.origin}] {m.target_text}").classes("flex-grow")
                    ui.button(
                        "Use",
                        on_click=lambda txt=m.target_text: cat_editor.set_value(txt),
                    ).props("dense flat color=primary")

    # --- Global Keyboard Shortcuts (Ctrl+S / Ctrl+P) ---
    def _on_key(e) -> None:
        if e.action.keydown and e.modifiers.ctrl:
            if e.key == "s":
                if active_mode["tab"] == "author":
                    _save_author()
                else:
                    _save_segment()
            elif e.key == "p":
                _preview_pdf()

    ui.keyboard(on_key=_on_key)

    _refresh_author_view()
    _refresh_translator_view()

def launch_nicegui_studio(
        book_path: Path,
        tm_db_path: Path,
        *,
        node_id: str = "win-nicegui",
        actor_id: str = "originator@local",
        source_lang: str | None = None,
        target_lang: str | None = None,
        native: bool = True,
        port: int = 8080,
) -> None:
    """Starts the NiceGUI Studio either as a native desktop window or local web app."""
    # 1:1-Kopplung: E-Mail (`actor_id`) ist gleichzeitig die Queue-Node-ID
    effective_node = actor_id if actor_id else node_id
    state_holder = {
        "lb": LivingBook(book_path, node_id=effective_node, actor_id=actor_id),
    }

    def _build_sessions(lb: LivingBook) -> tuple[AuthorSession, TranslatorSession, GovernanceSession]:
        return (
            AuthorSession(lb, lang=source_lang),
            TranslatorSession(
                lb,
                tm_db_path,
                source_lang=source_lang,
                target_lang=target_lang,
            ),
            GovernanceSession(lb),
        )

    sessions = {"current": _build_sessions(state_holder["lb"])}

    def _switch_book(new_book_path: Path, new_actor_id: str) -> None:
        state_holder["lb"].close()
        new_lb = LivingBook(new_book_path, node_id=new_actor_id, actor_id=new_actor_id)
        state_holder["lb"] = new_lb
        sessions["current"] = _build_sessions(new_lb)

    app.on_shutdown(lambda: state_holder["lb"].close())

    @ui.page("/")
    def index_page() -> None:
        a_sess, t_sess, g_sess = sessions["current"]
        build_studio_ui(a_sess, t_sess, g_sess, on_switch_book=_switch_book)

    ui.run(
        title=f"Book-Flow Studio ({book_path.stem})",
        native=native,
        port=port,
        reload=False,
    )

