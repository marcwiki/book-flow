"""NiceGUI BookShop storefront & customer library UI."""

from __future__ import annotations

from pathlib import Path
from nicegui import ui
from fastapi import FastAPI

from source.services.shop_session import ShopSession


def build_shop_ui(session: ShopSession) -> None:
    """Rendert den BookShop-Katalog und die persönliche Kundenbibliothek in NiceGUI."""
    session.refresh_catalog()
    session.refresh_library()

    # --- Header mit Kunden-Login / Identität ---
    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-6 py-3"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("storefront", size="md")
            ui.label("Book-Flow Shop & Bibliothek").classes("text-xl font-bold")

        with ui.row().classes("items-center gap-2"):
            name_inp = ui.input(value=session.state.customer_name, placeholder="Name").props(
                "dense dark outlined"
            ).classes("w-40")
            email_inp = ui.input(value=session.state.customer_email, placeholder="E-Mail").props(
                "dense dark outlined"
            ).classes("w-56")

            def _switch_customer() -> None:
                session.set_customer(email_inp.value, name_inp.value)
                _refresh_library_ui()
                ui.notify(f"Aktives Konto: {session.state.customer_email}", type="info")

            ui.button("Konto laden", icon="person", on_click=_switch_customer).props("unelevated color=primary")

    with ui.tabs(value="store").classes("w-full bg-slate-100 px-4") as tabs:
        store_tab = ui.tab("store", label="Buch-Katalog", icon="menu_book")
        lib_tab = ui.tab("library", label="Meine Bibliothek", icon="library_books")

    with ui.tab_panels(tabs, value="store").classes("w-full max-w-6xl mx-auto p-6"):
        # =====================================================================
        # TAB 1: STOREFRONT (KATALOG)
        # =====================================================================
        with ui.tab_panel(store_tab):
            ui.label("Verfügbare Ausgaben").classes("text-2xl font-bold text-slate-800 mb-4")
            catalog_grid = ui.row().classes("w-full gap-6 flex-wrap")

            def _refresh_catalog_ui() -> None:
                session.refresh_catalog()
                catalog_grid.clear()
                with catalog_grid:
                    if not session.state.catalog:
                        ui.label(
                            f"Keine `.book`-Archive in '{session.books_dir}' gefunden."
                        ).classes("text-slate-500")
                    for item in session.state.catalog:
                        with ui.card().classes("w-80 p-5 flex flex-col justify-between border shadow-sm"):
                            with ui.column().classes("gap-2"):
                                ui.badge(item.price_display, color="emerald-7").classes("text-sm font-bold")
                                ui.label(item.title).classes("text-lg font-bold text-slate-900")
                                if item.subtitle:
                                    ui.label(item.subtitle).classes("text-xs text-slate-500")
                                ui.label(f"Von {item.author}").classes("text-xs font-semibold text-slate-600")
                                ui.label(item.description).classes("text-sm text-slate-700 mt-1")

                            with ui.column().classes("w-full gap-2 mt-4"):
                                lang_sel = ui.select(
                                    options=item.available_langs,
                                    value=item.available_langs[0],
                                    label="Sprache",
                                ).props("dense outlined").classes("w-full")

                                def _buy(book_id=item.book_id, sel=lang_sel) -> None:
                                    purchase = session.record_purchase(book_id, lang=str(sel.value))
                                    _refresh_library_ui()
                                    ui.notify(
                                        f"Gekauft: {purchase.book_title} ({purchase.order_id})",
                                        type="positive",
                                    )
                                    tabs.set_value("library")

                                ui.button(
                                    "Jetzt kaufen",
                                    icon="shopping_cart",
                                    on_click=_buy,
                                ).props("unelevated color=primary").classes("w-full")

        # =====================================================================
        # TAB 2: KUNDENBIBLIOTHEK & WASSERZEICHEN-DOWNLOAD
        # =====================================================================
        with ui.tab_panel(lib_tab):
            ui.label("Deine gekauften Bücher").classes("text-2xl font-bold text-slate-800 mb-1")
            ui.label(
                "Jeder Download wird live aus dem aktuellen `.book`-Archiv mit deinem persönlichen Wasserzeichen erstellt."
            ).classes("text-xs text-slate-500 mb-4")
            library_col = ui.column().classes("w-full gap-3")

            def _refresh_library_ui() -> None:
                session.refresh_library()
                library_col.clear()
                with library_col:
                    if not session.state.library:
                        ui.label("Noch keine Käufe für dieses Konto vorhanden.").classes("text-slate-500")
                    for p in session.state.library:
                        with ui.card().classes("w-full p-4 border shadow-none"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-0.5"):
                                    ui.label(f"{p.book_title} [{p.lang.upper()}]").classes("font-bold text-base")
                                    ui.label(
                                        f"Bestellung: {p.order_id} | Käufer: {p.customer_name} | Datum: {p.purchased_at[:10]}"
                                    ).classes("text-xs text-slate-500 font-mono")

                                def _download(oid=p.order_id) -> None:
                                    try:
                                        ui.notify("Erstelle personalisiertes Wasserzeichen-PDF...", type="info")
                                        pdf_file = session.fulfill_download(oid)
                                        ui.download(pdf_file, filename=pdf_file.name)
                                    except Exception as exc:
                                        ui.notify(f"Download fehlgeschlagen: {exc}", type="negative")

                                ui.button(
                                    "PDF herunterladen",
                                    icon="download",
                                    on_click=_download,
                                ).props("color=emerald-7")

            _refresh_catalog_ui()
            _refresh_library_ui()


def launch_nicegui_shop(
    books_dir: Path,
    shop_db_path: Path,
    deliverables_dir: Path,
    *,
    port: int = 8081,
) -> None:
    """Startet den BookShop als eigenständige NiceGUI-Webanwendung."""
    session = ShopSession(books_dir, shop_db_path, deliverables_dir)

    @ui.page("/")
    def shop_page() -> None:
        build_shop_ui(session)

    ui.run(title="Book-Flow Shop", port=port, reload=False)

def mount_shop_on_fastapi(
    fastapi_app: FastAPI,
    *,
    books_dir: Path,
    shop_db_path: Path,
    deliverables_dir: Path,
    mount_path: str = "/",
    storage_secret: str = "bookflow-shop-secret",
) -> ShopSession:
    """
    Hängt die NiceGUI BookShop- & Bibliotheks-Oberfläche direkt in eine bestehende
    FastAPI-App ein (parallel zu Stripe-Webhooks und `/api/peers/...`).
    """
    session = ShopSession(books_dir, shop_db_path, deliverables_dir)

    @ui.page("/")
    def shop_page() -> None:
        client_session = ShopSession(books_dir, shop_db_path, deliverables_dir)
        build_shop_ui(client_session)

    ui.run_with(
        fastapi_app,
        mount_path=mount_path,
        title="Book-Flow Shop & Bibliothek",
        storage_secret=storage_secret,
    )
    return session