"""What every template can use (settings, display preferences, the bell, the open client) and versioned static
URLs."""
import os

from flask import Flask

from app.extensions import db
from app.services import display, family, fx_status, groups, notifications, onboarding, page_index, palettes, sections, shared_period, studio
from app.services.ui_settings import current_font, current_language, current_settings


def register_context(app: Flask) -> None:
    @app.url_defaults
    def static_version(endpoint, values):
        """A version in the URL of static files (their modification time): after an update the browser fetches the
        new CSS/JS instead of showing the old look from its cache."""
        if endpoint == "static" and "filename" in values and "v" not in values:
            try:
                values["v"] = int(os.path.getmtime(os.path.join(app.static_folder, values["filename"])))
            except OSError:
                pass

    def working_client():
        """The client being worked on, for the badge in the top bar (F11); None for a single archive."""
        try:
            return (studio.current() or studio.primary()) if studio.is_studio() else None
        except Exception:  # noqa: BLE001 - never breaks a page
            app.logger.exception("clients unavailable")
            db.session.rollback()
            return None

    def shown_archive():
        """F98: the archive open, shown only to an administrator — the one who moves between archives; a user is
        bound to their own and sees no archive at all."""
        return working_client() if studio.sees_archives() else None

    def client_groups(client):
        """The groups of the open archive, next to its badge (F21)."""
        try:
            return groups.of(client)
        except Exception:  # noqa: BLE001 - never breaks a page
            app.logger.exception("groups unavailable")
            db.session.rollback()
            return []

    def notification_count() -> int:
        """Reminders not yet seen, for the bell (never breaks a page)."""
        try:
            return len(notifications.collect())
        except Exception:  # noqa: BLE001 - a broken reminder source must not take the page down
            app.logger.exception("reminders unavailable")
            db.session.rollback()
            return 0

    def archive_choices():
        """F98: the archives the selector at the top of the menu can open (the archived ones aside)."""
        try:
            return [client for client in studio.clients() if not client.archived]
        except Exception:  # noqa: BLE001 - never breaks a page
            db.session.rollback()
            return []

    def archive_owner(client) -> str | None:
        """F98: whose archive this is — the user whose own archive it is — for the selector's label; None: nobody's."""
        if client is None:
            return None
        try:
            from app.models.user import User
            user = User.query.filter_by(default_client_id=client.id).order_by(User.id).first()
            return user.username if user else None
        except Exception:  # noqa: BLE001 - a label must not break a page
            db.session.rollback()
            return None

    def is_own_archive(client) -> bool:
        """F98: the open archive is the signed-in user's own — theirs, or the primary one for a user without one."""
        from flask_login import current_user
        if client is None or not current_user.is_authenticated:
            return True
        own = getattr(current_user, "default_client_id", None)
        return client.id == own if own else client.database is None

    def period_view() -> dict:
        """F101: the shared period for the page bar — the period, the years offered and the parts of the year."""
        from app.services import analytics
        period = shared_period.current()
        return {"period": period, "years": shared_period.years(analytics.available_years())}

    def no_accounts() -> bool:
        """F97: no account of the user's yet — only the fixed Contanti and Debiti — so what is entered lands in cash."""
        from app.models.account import Account
        try:
            return Account.query.filter(Account.fixed.is_(None), Account.active.is_(True)).count() == 0
        except Exception:  # noqa: BLE001 - a page must not break over a notice
            db.session.rollback()
            return False

    # globals, not context: the form macros imported without context use them too (F20: whose things are)
    app.jinja_env.globals.update(owner_choices=family.choices, owner_label=family.label)
    # UI-67: what the period chip of the imported period_box macros builds its links and its days with
    app.jinja_env.globals.update(period_nav=shared_period.nav, page_url=shared_period.page_url,
                                 split_running=shared_period.split_running)

    def first_steps():
        """«Primi passi» in the menu: (done, total, shown); never breaks a page."""
        try:
            done, total = onboarding.progress()
            return done, total, onboarding.in_menu()
        except Exception:  # noqa: BLE001 - an archive not upgraded yet, a database down
            db.session.rollback()
            return 0, 0, False

    def rate_problems():
        """Dati → Cambi in the menu: how many currencies miss rates; never breaks a page."""
        try:
            return fx_status.problems()
        except Exception:  # noqa: BLE001 - an archive not upgraded yet, the market store unreadable
            db.session.rollback()
            return 0

    @app.context_processor
    def inject_settings():
        return {"settings": current_settings(), "palette_vars": lambda: palettes.css_vars(current_settings()), "notification_count": notification_count, "display": display.prefs(),
                "current_language": current_language, "working_client": working_client, "no_accounts": no_accounts, "period_view": period_view, "archive_choices": archive_choices, "shown_archive": shown_archive, "is_own_archive": is_own_archive, "archive_owner": archive_owner, "client_groups": client_groups, "ui_font": current_font,
                "shown": sections.in_menu, "allowed": sections.allowed, "shown_any": lambda *keys: any(sections.in_menu(k) for k in keys),
                "period_unshared": shared_period.unshared, "year_days": shared_period.year_text, "month_days": shared_period.month_text, "month_day": shared_period.month_day_text, "ahead_days": shared_period.ahead_text,
                "page_menu": page_index.menu, "page_search_rows": page_index.search_rows, "first_steps": first_steps, "rate_problems": rate_problems}
