import re
from datetime import date

import pytest

from app.models.transaction import Transaction
from tests.form_helper import assert_divs_balanced


@pytest.mark.parametrize("url", [
    "/dashboard",
    "/accounting/income-statement?year=2026",
    "/accounting/cash-flow?year=2026",
    "/reports/spending?period=custom&start=2026-01-01&end=2026-12-31",
    "/transactions/",
    "/export/",
    "/forecast/",
])
def test_pages_render_with_data(client, sample_data, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", ["/dashboard", "/accounting/income-statement", "/accounting/cash-flow", "/reports/spending"])
def test_pages_render_empty(client, app, url):
    assert client.get(url).status_code == 200


def test_income_statement_shows_categories(client, sample_data):
    html = client.get("/accounting/income-statement?year=2026").get_data(as_text=True)
    assert "Stipendio" in html and "Alimentari" in html
    assert "€ 5.800,00" in html


def test_transaction_filters(client, sample_data):
    rows = client.get("/transactions/?q=esselunga").get_data(as_text=True).split("<tbody", 1)[1].split("</tbody>")[0]  # the list only
    assert "Spesa" in rows and "Affitto" not in rows

    html = client.get("/transactions/?type=income&month=2026-05").get_data(as_text=True)
    assert "1 transazioni trovate" in html

    html = client.get("/transactions/?category=Nope").get_data(as_text=True)
    assert "Nessun risultato" in html


def test_api_create_and_get_transaction(client, db):
    payload = {
        "description": "Pranzo", "amount": 12.5, "date": "2026-06-15",
        "type": "expense", "category": "Svago", "tags": ["lavoro"],
    }
    response = client.post("/transactions/api", json=payload)
    assert response.status_code == 201, response.get_json()
    created = response.get_json()
    assert created["description"] == "Pranzo" and created["tags"] == ["lavoro"]

    fetched = client.get(f"/transactions/api/{created['id']}").get_json()
    assert fetched["amount"] == 12.5
    assert Transaction.query.count() == 1


def test_api_rejects_invalid_type(client, db):
    response = client.post("/transactions/api", json={
        "description": "X", "amount": 1, "date": "2026-06-15", "type": "gift",
    })
    assert response.status_code == 422


@pytest.mark.parametrize("url", [
    "/dashboard", "/transactions/", "/transactions/?category=Nope",
    "/accounting/income-statement", "/accounting/cash-flow", "/reports/spending", "/export/",
    "/transactions/duplicates", "/settings/ai", "/settings/", "/transactions/new", "/forecast/",
])
def test_pages_have_balanced_divs(client, sample_data, url):
    assert_divs_balanced(client.get(url).get_data(as_text=True))


def test_sidebar_sections_are_collapsible(client, app):
    html = client.get("/transactions/").get_data(as_text=True)
    # UI-34: Dashboard, Transazioni, Portafoglio, Obiettivi on top; the rest in «Da smistare», closed at first
    sections = re.findall(r'<div class="nav-section(?: collapsed)?" data-section="(\w+)"', html)
    assert sections == ["dati", "altro"]  # Dati (Cambi, Prezzi storici), then «Da smistare»
    top = html.split('<div class="nav-top">')[1].split("</div>")[0]
    assert [label for label in re.findall(r'<span class="nav-label"[^>]*>([^<]+)</span>', top)] == [
        "Dashboard", "Transazioni", "Portafoglio", "Obiettivi"]
    assert 'id="page-find-btn"' in html and 'class="page-find-macro"' in html
    for key in sections:
        # each title is a button controlling its own group of links
        assert f'aria-controls="nav-{key}"' in html and f'<div class="nav-section-items" id="nav-{key}">' in html
    # the ☰ button sits in the sidebar and switches icons + names ↔ icons only (remembered): the menu never
    # disappears on desktop; a second ☰ in the topbar opens the hidden menu on phones
    assert 'aria-controls="sidebar"' in html and "mfp-sidebar-mini" in html
    assert "sidebar-hidden" not in html and 'id="sidebar-mini-toggle"' not in html
    sidebar = html.split('<aside class="sidebar"')[1].split("</aside>")[0]
    assert 'id="sidebar-toggle"' in sidebar and 'class="sidebar-toggle-btn"' in sidebar
    assert 'id="sidebar-open"' in html and 'id="sidebar-open"' not in sidebar
    # every link keeps its label in a span, so the icons-only mode can hide it and show it as a tooltip
    # (the section title and the search box have one too)
    links = len(re.findall(r'class="nav-item', html))
    assert links == len(re.findall(r'<span class="nav-label"[ >]', html)) - len(sections) - 1
    assert 'href="/transactions/add"' not in sidebar and 'class="add-bubble"' in html  # the round + out of the menu


def test_new_transaction_chooser(client, app):
    html = client.get("/transactions/add").get_data(as_text=True)
    assert 'href="/transactions/new"' in html and 'href="/export/import"' in html


def test_theme_switch_and_reminders_in_the_sidebar(client, app):
    """At the bottom, after the user: the reminders, light/dark, the settings."""
    html = client.get("/transactions/").get_data(as_text=True)
    row = html.split('<div class="sidebar-user-row">')[1].split("</aside>")[0]
    toggle = re.search(r'<button type="button" id="theme-toggle"(.*?)</button>', row, re.S)
    assert toggle, "light/dark switch missing from the sidebar footer"
    assert row.index("topbar-bell") < row.index('id="theme-toggle"') < row.index("sidebar-settings")
    # a plain button: the sun in light mode, the moon in dark mode (CSS shows one of the two)
    assert "bi-sun-fill theme-icon-light" in toggle.group(1) and "bi-moon-stars-fill theme-icon-dark" in toggle.group(1)
    assert 'aria-label="Passa alla modalità scura"' in toggle.group(1)
    topbar = html.split('<header class="topbar">')[1].split("</header>")[0]
    assert 'id="theme-toggle"' not in topbar and "topbar-settings" not in html
    # UI-57: the right side of the top bar is empty, the page's controls are in the page
    assert "topbar-actions" not in topbar and "<form" not in topbar and "<select" not in topbar
    # the theme is applied before paint: the saved choice, else the system preference
    head = html.split("</head>")[0]
    assert "mfp-theme" in head and "prefers-color-scheme: dark" in head


def test_settings_next_to_the_user_not_in_the_menu(client, app):
    html = client.get("/transactions/").get_data(as_text=True)
    nav = html.split('<nav class="sidebar-nav">')[1].split("</nav>")[0]
    assert 'href="/settings/"' not in nav  # no longer an item of the scrolling menu
    row = html.split('<div class="sidebar-user-row">')[1].split("</aside>")[0]
    assert re.search(r'<a href="/settings/" class="sidebar-tool sidebar-settings"', row)
    # highlighted while on the settings pages
    settings_page = client.get("/settings/").get_data(as_text=True)
    assert 'aria-current="page"' in settings_page.split("sidebar-settings")[1][:300]


def test_theme_tokens_are_well_formed():
    """A missing ';' in theme.css silently drops the next token (e.g. a chart colour turns black)."""
    from pathlib import Path

    css = (Path(__file__).parents[1] / "app/static/css/theme.css").read_text()
    for block in re.findall(r"\{(.*?)\}", css, re.S):
        body = re.sub(r"/\*.*?\*/", "", block, flags=re.S)
        for declaration in filter(None, (d.strip() for d in body.split(";"))):
            assert declaration.count(":") == 1 and declaration.startswith("--"), declaration


def test_static_files_carry_a_version(client, app):
    """CSS and JS links change when the file changes, so browsers don't keep showing the old look."""
    html = client.get("/dashboard").get_data(as_text=True)  # a page with charts
    for name in ("css/theme.css", "css/main.css", "js/main.js", "js/charts.js", "vendor/chart.umd.min.js",
                 "vendor/icons/icons.css"):
        assert re.search(rf'/static/{name}\?v=\d+"', html), name


def test_spese_e_tendenze_is_part_of_uscite(client, db):
    assert client.get("/lifestyle/").headers["Location"].endswith("/reports/spending")
    html = client.get("/reports/spending").get_data(as_text=True)
    assert "Andamento mensile per categoria" in html and "Natura delle spese" in html and "Spese per gruppo e categoria" in html
    assert "Natura delle spese" not in client.get("/reports/income").get_data(as_text=True)
    menu = client.get("/dashboard").get_data(as_text=True)
    assert 'href="/lifestyle/"' not in menu and 'class="nav-item nav-sub' not in menu  # Entrate, Uscite, Ricorrenti live in the cards


def test_entrate_and_uscite_show_the_forecast_after_the_cards(client, db, monkeypatch):
    from app.routes import reports as route
    monkeypatch.setattr(route, "_outlook", lambda kind: {"rows": [{"label": "Nov 26", "value": 10}, {"label": "Dic 26", "value": 20}],
                                                          "total": 20, "method": "Media mobile"})
    html = client.get("/reports/income").get_data(as_text=True)
    assert "Previsione delle entrate" in html and html.index("report-outlook") < html.index("Entrate per categoria")
    assert "Previsione delle uscite" in client.get("/reports/spending").get_data(as_text=True)


def test_the_outlook_needs_six_recent_months_of_history(app, db):
    """UI-90: the outlook shows only an «ok» forecast — six complete months, movements that do not stop."""
    from app.routes.reports import _outlook
    from app.services.periods import add_months, first_of_month
    from tests.conftest import make_tx
    assert _outlook("expenses") is None
    first = first_of_month(date.today())
    for k in range(1, 6):
        db.session.add(make_tx(amount=100, date=add_months(first, -k).replace(day=28)))
    db.session.commit()
    assert _outlook("expenses") is None  # five complete months: too few
    db.session.add(make_tx(amount=100, date=add_months(first, -6).replace(day=28)))
    db.session.commit()
    outlook = _outlook("expenses")
    assert outlook and len(outlook["rows"]) == 4 and outlook["method"]


def test_the_dashboard_is_in_bands_with_the_new_blocks_and_no_last_transactions(client, db):
    from tests.conftest import make_tx
    db.session.add(make_tx(description="Spesa grande", amount=500, category="Casa"))
    db.session.commit()
    html = client.get("/dashboard").get_data(as_text=True)
    # UI-18: «Come sto» first, then «Questo mese»; UI-25: «Nel tempo» and «Futuro» open too
    for band in ("now", "month", "time", "future"):
        assert f'id="fc-grid-{band}"' in html, band
    assert '<details class="dash-band" data-band="month" open>' in html
    assert '<details class="dash-band" data-band="time" open>' in html and '<details class="dash-band" data-band="future" open>' in html
    assert 'id="paceChart"' in html and 'data-widget="to_fix"' in html and 'id="nextDaysChart"' in html
    assert 'id="recent-table"' not in html
    # UI-19: a block without its data says what is missing (the Sankey of a month without movements); UI-71: «Calo
    # dal massimo» is a real block now, with the reason it cannot be drawn yet (no investments); UI-77: «Variazione
    # del patrimonio» too, drawn from the one expense
    assert "In arrivo" in html
    drawdown = html.split('data-widget="drawdown"', 1)[1].split("</section>", 1)[0]
    assert "ghost-card" not in drawdown and "Nessun investimento" in drawdown
    bridge = html.split('data-widget="net_worth_bridge"', 1)[1].split("</section>", 1)[0]
    assert "ghost-card" not in bridge and 'id="netWorthBridgeChart"' in bridge


def test_uscite_keeps_the_unrecorded_cash_apart(client, db):
    from tests.conftest import make_tx
    for category, amount in (("Casa", 80), ("Spese non annotate", 20)):
        db.session.add(make_tx(category=category, amount=amount, date=date.today()))
    db.session.commit()
    html = client.get("/reports/spending?period=this_month").get_data(as_text=True)
    assert "A parte: «Spese non annotate»" in html and '<span class="report-legend-name">Spese non annotate</span>' not in html


def test_every_page_drawing_a_chart_loads_the_chart_helpers():
    """Chart.js and charts.js come only with {% block chart_scripts %}: a page calling makeLineChart without it breaks."""
    from pathlib import Path

    templates = Path(__file__).resolve().parents[1] / "app" / "templates"
    texts = {path.relative_to(templates).as_posix(): path.read_text(encoding="utf-8") for path in templates.rglob("*.html")}
    drawing = [name for name, text in texts.items() if re.search(r"\bmake[A-Z]\w*Chart\(|new Chart\(", text)]
    # a macro of partials/ drawing a chart (the retirement fan, UI-72): the pages importing it load the helpers
    pages = [other for name in drawing if name.startswith("partials/") for other, text in texts.items()
             if f'"{name}"' in text] + [name for name in drawing if not name.startswith("partials/")]
    assert "forecast/retirement.html" in pages and [name for name in pages if "chart_scripts" not in texts[name]] == []
