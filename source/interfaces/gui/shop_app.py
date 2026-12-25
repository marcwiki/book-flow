"""NiceGUI BookShop storefront & authenticated customer library UI with per-visitor i18n."""

from __future__ import annotations

from pathlib import Path
from fastapi import FastAPI
from nicegui import app, ui

from source.interfaces.ui_i18n import get_ui_lang, t
from source.services.shop_session import ShopSession


def build_shop_ui(session: ShopSession) -> None:
    """Displays the BookShop catalog and the authenticated customer's personal library in NiceGUI."""
    visitor_lang = str(app.storage.user.get("ui_lang") or get_ui_lang())

    def tr(key: str, **kwargs: object) -> str:
        return t(key, lang=visitor_lang, **kwargs)

    # Restore authenticated customer session from per-visitor browser storage
    saved_email = str(app.storage.user.get("customer_email") or "")
    saved_name = str(app.storage.user.get("customer_name") or "")
    if saved_email:
        session.set_customer(saved_email, saved_name)
    else:
        session.logout_customer()

    session.refresh_catalog()

    # --- Sign In / Register Dialog ---
    with ui.dialog() as auth_dialog, ui.card().classes("w-96 p-5 gap-3"):
        ui.label(tr("auth_dialog_title")).classes("text-lg font-bold text-slate-900")
        with ui.tabs(value="login").classes("w-full") as auth_tabs:
            login_tab = ui.tab("login", label=tr("auth_sign_in"), icon="login")
            reg_tab = ui.tab("register", label=tr("auth_register"), icon="person_add")

        with ui.tab_panels(auth_tabs, value="login").classes("w-full p-0"):
            with ui.tab_panel(login_tab).classes("p-0 gap-2"):
                in_email = ui.input(tr("shop_customer_email"), placeholder="reader@example.com").classes("w-full")
                in_pass = ui.input(
                    tr("auth_password"),
                    password=True,
                    password_toggle_button=True,
                ).classes("w-full")

                def _do_login() -> None:
                    try:
                        session.authenticate_customer(email=in_email.value, password=in_pass.value)
                        app.storage.user["customer_email"] = session.state.customer_email
                        app.storage.user["customer_name"] = session.state.customer_name
                        auth_dialog.close()
                        ui.notify(tr("auth_welcome", name=session.state.customer_name), type="positive")
                        ui.navigate.reload()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                ui.button(tr("auth_sign_in"), icon="login", on_click=_do_login).props(
                    "unelevated color=primary"
                ).classes("w-full mt-2")

            with ui.tab_panel(reg_tab).classes("p-0 gap-2"):
                reg_name = ui.input(tr("shop_customer_name"), placeholder="Jane Reader").classes("w-full")
                reg_email = ui.input(tr("shop_customer_email"), placeholder="reader@example.com").classes("w-full")
                reg_pass = ui.input(
                    tr("auth_password"),
                    password=True,
                    password_toggle_button=True,
                ).classes("w-full")

                def _do_register() -> None:
                    try:
                        session.register_customer(
                            email=reg_email.value,
                            name=reg_name.value,
                            password=reg_pass.value,
                        )
                        app.storage.user["customer_email"] = session.state.customer_email
                        app.storage.user["customer_name"] = session.state.customer_name
                        auth_dialog.close()
                        ui.notify(tr("auth_welcome", name=session.state.customer_name), type="positive")
                        ui.navigate.reload()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                ui.button(tr("auth_register"), icon="person_add", on_click=_do_register).props(
                    "unelevated color=emerald-7"
                ).classes("w-full mt-2")

    # --- Header with Authenticated Customer Controls & Language Switcher ---
    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-6 py-3"):
        with ui.row().classes("items-center gap-3"):
            ui.icon("storefront", size="md")
            ui.label(tr("shop_header")).classes("text-xl font-bold")

        with ui.row().classes("items-center gap-3"):
            if session.state.customer_email:
                ui.label(
                    f"{session.state.customer_name} ({session.state.customer_email})"
                ).classes("text-xs text-slate-200 font-mono")

                def _do_logout() -> None:
                    session.logout_customer()
                    app.storage.user.pop("customer_email", None)
                    app.storage.user.pop("customer_name", None)
                    ui.navigate.reload()

                ui.button(
                    tr("auth_sign_out"),
                    icon="logout",
                    on_click=_do_logout,
                ).props("outline color=white size=sm")
            else:
                ui.button(
                    f"{tr('auth_sign_in')} / {tr('auth_register')}",
                    icon="account_circle",
                    on_click=auth_dialog.open,
                ).props("unelevated color=primary size=sm")

            def _switch_ui_lang(new_lang: str) -> None:
                app.storage.user["ui_lang"] = new_lang
                ui.navigate.reload()

            ui.select(
                options={"en": "EN", "de": "DE", "ru": "RU"},
                value=visitor_lang,
                on_change=lambda e: _switch_ui_lang(str(e.value)),
            ).props("dense dark outlined").classes("w-20 text-xs")

    with ui.tabs(value="store").classes("w-full bg-slate-100 px-4") as tabs:
        store_tab = ui.tab("store", label=tr("shop_tab_catalog"), icon="menu_book")
        lib_tab = ui.tab("library", label=tr("shop_tab_library"), icon="library_books")

    with ui.tab_panels(tabs, value="store").classes("w-full max-w-6xl mx-auto p-6"):
        # =====================================================================
        # TAB 1: STOREFRONT (CATALOG)
        # =====================================================================
        with ui.tab_panel(store_tab):
            ui.label(tr("shop_available_editions")).classes("text-2xl font-bold text-slate-800 mb-4")
            catalog_grid = ui.row().classes("w-full gap-6 flex-wrap")

            def _refresh_catalog_ui() -> None:
                session.refresh_catalog()
                catalog_grid.clear()
                with catalog_grid:
                    if not session.state.catalog:
                        ui.label(tr("shop_empty_catalog")).classes("text-slate-500")
                    for item in session.state.catalog:
                        with ui.card().classes("w-80 p-5 flex flex-col justify-between border shadow-sm"):
                            with ui.column().classes("gap-2"):
                                ui.badge(item.price_display, color="emerald-7").classes("text-sm font-bold")
                                ui.label(item.title).classes("text-lg font-bold text-slate-900")
                                if item.subtitle:
                                    ui.label(item.subtitle).classes("text-xs text-slate-500")
                                ui.label(tr("shop_by_author", author=item.author)).classes(
                                    "text-xs font-semibold text-slate-600"
                                )
                                ui.label(item.description).classes("text-sm text-slate-700 mt-1")

                            with ui.column().classes("w-full gap-2 mt-4"):
                                lang_sel = ui.select(
                                    options=item.available_langs,
                                    value=item.available_langs[0],
                                    label=tr("shop_select_lang"),
                                ).props("dense outlined").classes("w-full")

                                def _buy(book_id=item.book_id, sel=lang_sel) -> None:
                                    if not session.state.customer_email:
                                        ui.notify(tr("auth_login_required"), type="warning")
                                        auth_dialog.open()
                                        return
                                    purchase = session.record_purchase(book_id, lang=str(sel.value))
                                    _refresh_library_ui()
                                    ui.notify(
                                        tr(
                                            "shop_bought_notify",
                                            title=purchase.book_title,
                                            order_id=purchase.order_id,
                                        ),
                                        type="positive",
                                    )
                                    tabs.set_value("library")

                                ui.button(
                                    tr("shop_buy_now"),
                                    icon="shopping_cart",
                                    on_click=_buy,
                                ).props("unelevated color=primary").classes("w-full")

        # =====================================================================
        # TAB 2: CUSTOMER LIBRARY & WATERMARKED DOWNLOAD
        # =====================================================================
        with ui.tab_panel(lib_tab):
            ui.label(tr("shop_library_heading")).classes("text-2xl font-bold text-slate-800 mb-1")
            ui.label(tr("shop_library_sub")).classes("text-xs text-slate-500 mb-4")
            library_col = ui.column().classes("w-full gap-3")

            def _refresh_library_ui() -> None:
                library_col.clear()
                with library_col:
                    if not session.state.customer_email:
                        with ui.card().classes("w-full p-6 border bg-slate-50 items-start gap-3"):
                            ui.label(tr("auth_login_required")).classes("text-sm text-slate-700")
                            ui.button(
                                f"{tr('auth_sign_in')} / {tr('auth_register')}",
                                icon="account_circle",
                                on_click=auth_dialog.open,
                            ).props("unelevated color=primary")
                        return

                    session.refresh_library()
                    if not session.state.library:
                        ui.label(tr("shop_empty_library")).classes("text-slate-500")
                    for p in session.state.library:
                        with ui.card().classes("w-full p-4 border shadow-none"):
                            with ui.row().classes("w-full items-center justify-between"):
                                with ui.column().classes("gap-0.5"):
                                    ui.label(f"{p.book_title} [{p.lang.upper()}]").classes(
                                        "font-bold text-base")
                                    ui.label(
                                        tr(
                                            "shop_order_meta",
                                            order_id=p.order_id,
                                            buyer=p.customer_name,
                                            date=p.purchased_at[:10],
                                        )
                                    ).classes("text-xs text-slate-500 font-mono")

                                def _download(oid=p.order_id) -> None:
                                    try:
                                        ui.notify(tr("shop_generating_pdf"), type="info")
                                        pdf_file = session.fulfill_download(oid)
                                        ui.download(pdf_file, filename=pdf_file.name)
                                    except Exception as exc:
                                        ui.notify(tr("shop_download_failed", error=exc), type="negative")

                                ui.button(
                                    tr("shop_download_pdf"),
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
        storage_secret: str = "bookflow-shop-secret",
) -> None:
    """Launches BookShop as a standalone NiceGUI web application."""

    @ui.page("/")
    def shop_page() -> None:
        client_session = ShopSession(books_dir, shop_db_path, deliverables_dir)
        build_shop_ui(client_session)

    ui.run(title="Book-Flow Shop", port=port, reload=False, storage_secret=storage_secret)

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
    Integrates the NiceGUI BookShop & Library interface directly into an existing
    FastAPI app (alongside Stripe webhooks and `/api/peers/...`).
    """
    session = ShopSession(books_dir, shop_db_path, deliverables_dir)

    @ui.page("/")
    def shop_page() -> None:
        client_session = ShopSession(books_dir, shop_db_path, deliverables_dir)
        build_shop_ui(client_session)

    ui.run_with(
        fastapi_app,
        mount_path=mount_path,
        title="Book-Flow Shop & Library",
        storage_secret=storage_secret,
    )
    return session
