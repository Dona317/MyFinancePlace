/**
 * main.js — UI interactions for MyFinancePlace
 */

/* ── Preferences kept in this browser (private mode may refuse them) ──── */
const store = {
  get(key) { try { return localStorage.getItem(key); } catch (e) { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* private mode */ } },
};

/* Windows over the page (.modal-overlay): open one by id, close it by id */
function openModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.add("open");
  document.documentElement.classList.add("no-scroll");  // the page behind stays still (it scrolls on <html>)
  setTimeout(() => el.querySelector("input, select, textarea, button")?.focus(), 60);
}
function closeModal(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove("open");
  if (!document.querySelector(".modal-overlay.open")) document.documentElement.classList.remove("no-scroll");
}
window.openModal = openModal;
window.closeModal = closeModal;

/* Fill a translated message: fmt("%(count)s rows", {count: 3}) → "3 rows" */
function fmt(message, values) {
  return String(message).replace(/%\((\w+)\)s/g, (all, key) => (key in values ? values[key] : all));
}

/* A comma-separated tags field shown as chips; the suggestions come from data-suggestions (JSON list) */
function initTagInput(input, text) {
  const pool = JSON.parse(input.dataset.suggestions || "[]");
  const same = (a, b) => a.toLocaleLowerCase() === b.toLocaleLowerCase();
  let tags = input.value.split(",").map(t => t.trim()).filter(Boolean);
  const wrap = document.createElement("div");
  wrap.className = "tag-picker form-control";
  const typing = document.createElement("input");
  typing.type = "text";
  typing.className = "tag-picker-input";
  typing.placeholder = input.placeholder;
  typing.autocomplete = "off";
  const list = document.createElement("datalist");
  list.id = (input.id || input.name) + "-pool";
  typing.setAttribute("list", list.id);
  if (input.id) { typing.id = input.id; input.id = input.id + "-value"; }  // the <label for> now points to the text box
  input.type = "hidden";
  input.after(wrap, list);

  // the tags the chosen category suggests (data-category-tags: {category: [tags]}), one click each (F32)
  const byCategory = JSON.parse(input.dataset.categoryTags || "null");
  const hints = Object.assign(document.createElement("div"), { className: "tag-suggest", hidden: true });
  list.after(hints);
  const paint = () => {
    if (!byCategory) return;
    const select = input.form?.querySelector('select[name="category"]');
    const names = (byCategory[select?.value] || []).filter(t => !tags.some(x => same(x, t)));
    hints.replaceChildren(...names.map(t => {
      const chip = Object.assign(document.createElement("button"), { type: "button", className: "tag-suggest-chip", textContent: "+ " + t });
      chip.addEventListener("click", () => add(t));
      return chip;
    }));
    hints.hidden = !names.length;
  };
  if (byCategory) input.form?.addEventListener("change", e => { if (e.target.name === "category") paint(); });

  const render = () => {
    wrap.querySelectorAll(".tag-chip").forEach(chip => chip.remove());
    tags.forEach((tag, i) => {
      const chip = document.createElement("span");
      chip.className = "tag-chip";
      chip.textContent = tag;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.innerHTML = '<i class="bi bi-x"></i>';
      remove.setAttribute("aria-label", (text.remove_tag || "Togli") + " " + tag);
      remove.addEventListener("click", () => { tags.splice(i, 1); render(); typing.focus(); });
      chip.appendChild(remove);
      wrap.insertBefore(chip, typing);
    });
    input.value = tags.join(", ");
    list.replaceChildren(...pool.filter(p => !tags.some(t => same(t, p))).map(p => Object.assign(document.createElement("option"), { value: p })));
    paint();
  };
  const add = (value) => {
    value.split(",").map(v => v.trim()).filter(Boolean).forEach(tag => {
      if (!tags.some(t => same(t, tag))) tags.push(pool.find(p => same(p, tag)) || tag);
    });
    typing.value = "";
    render();
  };
  typing.addEventListener("keydown", e => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      add(typing.value);
    } else if (e.key === "Backspace" && !typing.value && tags.length) {
      tags.pop();
      render();
    }
  });
  // a suggestion picked from the list arrives as the whole value: take it at once
  typing.addEventListener("input", () => { if (pool.some(p => same(p, typing.value.trim()))) add(typing.value); });
  typing.addEventListener("blur", () => { if (typing.value.trim()) add(typing.value); });
  wrap.addEventListener("click", e => { if (e.target === wrap) typing.focus(); });
  wrap.appendChild(typing);
  render();
}

/* ── Light / dark mode ─────────────────────────────────────────────────── */
// The user's choice is remembered; until they choose, the app follows the operating system.
function currentTheme() {
  return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
}

function applyTheme(theme, remember) {
  document.documentElement.setAttribute("data-theme", theme);
  // One button: the sun in light mode, the moon in dark mode; the label says what a click does
  const toggle = document.getElementById("theme-toggle");
  if (toggle) {
    const text = window.MFP_TEXT || {};
    const label = theme === "dark" ? (text.to_light || "Passa alla modalità chiara") : (text.to_dark || "Passa alla modalità scura");
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
  }
  if (remember) store.set("mfp-theme", theme);
  document.dispatchEvent(new CustomEvent("mfp:themechange", { detail: { theme } }));
}

/* "-€ 1.234,56" like the money filter on the server: sign, symbol, number in the format chosen in Settings
   (on <html>), unless the caller says otherwise */
function formatMoney(value, currency, locale) {
  locale = locale || document.documentElement.dataset.locale || "it-IT";
  currency = currency || document.documentElement.dataset.currency || "EUR";
  const symbol = new Intl.NumberFormat(locale, { style: "currency", currency }).formatToParts(0)
    .find(part => part.type === "currency").value;
  // grouping always: Italian would leave 4-digit amounts without the thousands point (1870,18), unlike the server
  const number = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: "always" })
    .format(Math.abs(value));
  return (value < 0 ? "-" : "") + symbol + " " + number;
}
window.formatMoney = formatMoney;

/* A typed amount as a number, read like the server does (parsing.parse_amount): "1.234,56", "1,234.56", "12,5",
   "€ 12" and a sign; 0 when it is not a number */
function parseAmount(text) {
  let raw = String(text ?? '').replace(/[€\s]/g, '');
  if (raw.includes(',') && raw.includes('.')) {
    raw = raw.lastIndexOf(',') > raw.lastIndexOf('.') ? raw.replace(/\./g, '').replace(',', '.') : raw.replace(/,/g, '');
  } else {
    raw = raw.replace(',', '.');
  }
  const value = Number(raw);
  return isFinite(value) && raw !== '' ? value : 0;
}
window.parseAmount = parseAmount;

/* A dashed box files can be dropped on: they go into the file input, as if chosen with it ("change" fires);
   only the first file when the input takes one */
function initDropZone(zone, input) {
  if (!zone || !input) return;
  ['dragenter', 'dragover'].forEach(ev => zone.addEventListener(ev, e => { e.preventDefault(); zone.classList.add('over'); }));
  zone.addEventListener('dragleave', e => { if (!zone.contains(e.relatedTarget)) zone.classList.remove('over'); });
  zone.addEventListener('drop', e => {
    e.preventDefault();
    zone.classList.remove('over');
    const files = [...e.dataTransfer.files].slice(0, input.multiple ? undefined : 1);
    if (!files.length) return;
    const transfer = new DataTransfer();
    files.forEach(file => transfer.items.add(file));
    input.files = transfer.files;
    input.dispatchEvent(new Event('change'));
  });
}
window.initDropZone = initDropZone;

/* Interface texts in the chosen language (set by base.html), Italian when missing */
const TEXT = Object.assign({
  expand_menu: "Espandi il menu", shrink_menu: "Riduci il menu", confirm: "Sei sicuro?",
}, window.MFP_TEXT || {});

/* Theme switch: show the theme applied in <head>, change it on click, follow the system until the user chooses */
function initTheme() {
  applyTheme(currentTheme(), false);
  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    applyTheme(currentTheme() === "dark" ? "light" : "dark", true);
  });
  window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener?.("change", e => {
    if (!store.get("mfp-theme")) applyTheme(e.matches ? "dark" : "light", false);
  });
}

/* The ☰ button in the sidebar: on desktop it switches the menu between icons + names and icons only
   (remembered), so the menu never disappears; on phones and tablets the sidebar is hidden, the ☰ in the
   topbar slides it in and the one in the sidebar, the overlay or ESC closes it */
function initSidebar() {
  const toggleBtn = document.getElementById("sidebar-toggle");
  const openBtn   = document.getElementById("sidebar-open");
  const sidebar   = document.getElementById("sidebar");
  const overlay   = document.getElementById("sidebar-overlay");
  const phone = window.matchMedia("(max-width: 992px)");
  const closeSidebar = () => {
    sidebar?.classList.remove("open");
    overlay?.classList.remove("active");
  };
  if (openBtn && sidebar) {
    openBtn.addEventListener("click", () => {
      sidebar.classList.add("open");
      overlay?.classList.add("active");
    });
  }
  // Icons only: more room for tables; each icon gets its name as a tooltip
  const applyMini = (mini) => {
    document.documentElement.classList.toggle("sidebar-mini", mini);
    document.querySelectorAll(".sidebar .nav-item").forEach(item => {
      const label = item.querySelector(".nav-label");
      if (mini && label) item.title = label.textContent.trim();
      else item.removeAttribute("title");
    });
    if (!toggleBtn) return;
    const label = mini ? TEXT.expand_menu : TEXT.shrink_menu;
    toggleBtn.setAttribute("aria-label", label);
    toggleBtn.setAttribute("aria-expanded", String(!mini));
    toggleBtn.title = label;
  };
  applyMini(document.documentElement.classList.contains("sidebar-mini"));
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => {
      if (phone.matches) {
        closeSidebar();
        return;
      }
      const mini = !document.documentElement.classList.contains("sidebar-mini");
      applyMini(mini);
      store.set("mfp-sidebar-mini", mini ? "1" : "0");
    });
  }
  overlay?.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeSidebar(); });
}

/* UI-34: the page search at the top of the menu — every page by macro section, section and its tabs; typing keeps
   the pages whose name (or the section's, the macro section's) holds every word, with the headings above them;
   arrows and Enter open one; Ctrl+K (⌘K) opens it from anywhere */
function initPageFind() {
  const button = document.getElementById("page-find-btn"), panel = document.getElementById("page-find-panel");
  const overlay = document.getElementById("page-find-overlay");
  if (!button || !panel || !overlay) return;
  document.body.appendChild(overlay);  // out of the side menu: over the whole page
  const input = document.getElementById("page-find-input"), list = document.getElementById("page-find-list");
  const items = [...list.querySelectorAll(".page-find-item")], empty = list.querySelector(".page-find-empty");
  const plain = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  let active = -1;
  const visible = () => items.filter(a => !a.hidden && !a.classList.contains("is-context"));  // context rows: not picked
  const mark = () => visible().forEach((a, i) => { a.classList.toggle("active", i === active); if (i === active) a.scrollIntoView({ block: "nearest" }); });
  const filter = () => {
    const words = plain(input.value).split(/\s+/).filter(Boolean);
    items.forEach(a => {
      a.classList.remove("is-context");
      a.hidden = words.length > 0 && !words.every(w => plain(a.dataset.find).includes(w));
    });
    // a heading stays when one of its pages does; a section stays (as context) when one of its tabs does
    let macro = null, section = null;
    [...list.children].forEach(row => {
      if (row.classList.contains("page-find-macro")) { macro = row; row.hidden = true; return; }
      if (row.classList.contains("page-find-l1")) section = row;
      if (!row.hidden && row.classList.contains("page-find-item")) {
        if (macro) macro.hidden = false;
        if (row.classList.contains("page-find-l2") && section && section.hidden) { section.hidden = false; section.classList.add("is-context"); }
      }
    });
    empty.hidden = visible().length > 0;
    active = words.length ? 0 : -1;
    mark();
  };
  // a modal window: the page behind dimmed and still until it closes
  const open = (on) => {
    overlay.hidden = !on;
    document.documentElement.classList.toggle("no-scroll", on);
    button.setAttribute("aria-expanded", String(on));
    if (on) { input.value = ""; filter(); input.focus(); } else { button.focus(); }
  };
  const isOpen = () => !overlay.hidden;
  button.addEventListener("click", e => { e.stopPropagation(); open(!isOpen()); });
  overlay.addEventListener("click", e => { if (e.target === overlay) open(false); });  // a click outside the window
  input.addEventListener("input", filter);
  input.addEventListener("keydown", e => {
    const shown = visible();
    if (e.key === "ArrowDown") { active = Math.min(active + 1, shown.length - 1); mark(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { active = Math.max(active - 1, 0); mark(); e.preventDefault(); }
    else if (e.key === "Enter") { const target = shown[Math.max(active, 0)]; if (target) window.location.assign(target.href); e.preventDefault(); }
    else if (e.key === "Escape") { e.stopPropagation(); open(false); }
  });
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); open(!isOpen()); }
    else if (e.key === "Escape" && isOpen()) open(false);
  });
}

/* Collapsible sections of the menu, remembered in this browser */
function initNavSections() {
  const saveCollapsed = () => {
    const closed = [...document.querySelectorAll(".nav-section.collapsed")].map(s => s.dataset.section);
    store.set("mfp-nav-collapsed", JSON.stringify(closed));
    // the sections that start closed («Da smistare»): remembered when opened
    const opened = [...document.querySelectorAll('.nav-section[data-default="closed"]:not(.collapsed)')].map(s => s.dataset.section);
    store.set("mfp-nav-opened", JSON.stringify(opened));
  };
  document.querySelectorAll(".nav-section-title").forEach(title => {
    title.addEventListener("click", () => {
      const section = title.closest(".nav-section");
      const collapsed = section.classList.toggle("collapsed");
      title.setAttribute("aria-expanded", String(!collapsed));
      saveCollapsed();
    });
  });
}

/* Chiedi ai tuoi dati: the round button opens the panel on the right; the questions and answers of this browser tab
   are kept while moving between pages (sessionStorage), «new conversation» clears them */
function initAskPanel() {
  const panel = document.getElementById("ask-panel"), bubble = document.getElementById("ask-bubble");
  if (!panel || !bubble) return;
  const list = document.getElementById("ask-messages"), form = document.getElementById("ask-form");
  const input = document.getElementById("ask-input"), examples = document.getElementById("ask-examples");
  const KEY = "mfp-ask-chat";
  let chat = [], status = null;
  try { chat = JSON.parse(sessionStorage.getItem(KEY) || "[]"); } catch (e) { chat = []; }
  const keep = () => { try { sessionStorage.setItem(KEY, JSON.stringify(chat.slice(-40))); } catch (e) { /* private mode */ } };
  const bubbleOf = (m) => {
    const el = Object.assign(document.createElement("div"), { className: `ask-msg ask-${m.from}` });
    el.appendChild(Object.assign(document.createElement("div"), { className: "ask-text", textContent: m.text }));
    if (m.links?.length) {
      const links = Object.assign(document.createElement("div"), { className: "ask-links" });
      m.links.forEach(([label, url]) => links.appendChild(Object.assign(document.createElement("a"), { href: url, className: "btn btn-ghost btn-sm", textContent: label + " →" })));
      el.appendChild(links);
    }
    if (m.from === "bot" && !m.error) el.appendChild(Object.assign(document.createElement("div"), { className: "ask-check", textContent: TEXT.ask_check || "" }));
    return el;
  };
  const render = () => {
    list.replaceChildren(...chat.map(bubbleOf));
    examples.hidden = chat.length > 0 || !status?.available;
    list.scrollTop = list.scrollHeight;
  };
  const open = async (on) => {
    panel.hidden = !on;
    bubble.setAttribute("aria-expanded", String(on));
    document.body.classList.toggle("ask-open", on);
    if (!on) return;
    if (!status) {
      try { status = await fetch(panel.dataset.status).then(r => r.json()); } catch (e) { status = { available: false, examples: [] }; }
      document.getElementById("ask-note").textContent = !status.available ? TEXT.ask_none : (status.cloud ? TEXT.ask_cloud : TEXT.ask_local);
      form.hidden = !status.available;
      examples.replaceChildren(...(status.examples || []).map(q => {
        const b = Object.assign(document.createElement("button"), { type: "button", className: "ask-example", textContent: q });
        b.addEventListener("click", () => { input.value = q; form.requestSubmit(); });
        return b;
      }));
    }
    render();
    input.focus();
  };
  bubble.addEventListener("click", () => open(panel.hidden));
  document.getElementById("ask-close").addEventListener("click", () => open(false));
  document.getElementById("ask-clear").addEventListener("click", () => { chat = []; keep(); render(); paintBusy(); input.focus(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !panel.hidden) open(false); });
  input.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  // 22 Nov 2026: the question runs on the server in the background; the panel can be closed and the page changed
  // meanwhile — the next page polls the same job (its id is kept with the chat) and says when the answer is ready
  const OPEN_KEY = "mfp-ask-open";
  const chip = Object.assign(document.createElement("div"), { className: "ask-thinking", hidden: true, role: "status" });
  chip.innerHTML = '<span class="ask-thinking-dot"></span>';
  chip.appendChild(Object.assign(document.createElement("span"), { textContent: TEXT.ask_thinking || "L'AI sta pensando…" }));
  chip.addEventListener("click", () => { open(true); shown(true); });
  document.body.appendChild(chip);
  const busy = () => chat.some(m => m.job);
  const paintBusy = () => {
    bubble.classList.toggle("ask-busy", busy());
    chip.hidden = !busy() || !panel.hidden;
  };
  const ready = () => {
    document.querySelector(".toast")?.remove();
    const toast = Object.assign(document.createElement("div"), { className: "toast", role: "status" });
    toast.appendChild(Object.assign(document.createElement("span"), { textContent: TEXT.ask_ready || "La risposta dell'AI è pronta." }));
    const show = Object.assign(document.createElement("button"), { type: "button", className: "toast-link", textContent: TEXT.ask_show || "Apri" });
    show.addEventListener("click", () => { toast.remove(); open(true); });
    toast.appendChild(show);
    const close = Object.assign(document.createElement("button"), { type: "button", className: "toast-close", innerHTML: '<i class="bi bi-x"></i>' });
    close.setAttribute("aria-label", TEXT.cancel || "Chiudi");
    close.addEventListener("click", () => toast.remove());
    toast.appendChild(close);
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 15000);
  };
  const settle = (message, data, ok) => {
    const index = chat.indexOf(message);
    if (index < 0) return;
    chat[index] = ok ? { from: "bot", text: data.text, links: data.links } : { from: "bot", text: data.error || TEXT.ask_error, error: true };
    keep();
    render();
    paintBusy();
    if (panel.hidden && ok) ready();
  };
  const follow = (message) => {
    const poll = async () => {
      if (chat.indexOf(message) < 0) return;  // the conversation was cleared
      try {
        const res = await fetch(`${panel.dataset.job}${message.job}`, { headers: { Accept: "application/json" } });
        const data = await res.json();
        if (data.state === "running") { setTimeout(poll, 1500); return; }
        settle(message, data, data.state === "done");
      } catch (err) { setTimeout(poll, 4000); }  // the server restarting: try again
    };
    poll();
  };
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const question = input.value.trim();
    if (!question) return;
    input.value = "";
    chat.push({ from: "me", text: question });
    const waiting = { from: "bot", text: TEXT.ask_wait || "…", error: true };
    chat.push(waiting);
    render();
    try {
      const res = await fetch(panel.dataset.ask, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) });
      const data = await res.json();
      if (res.ok && data.state === "running") {
        waiting.job = data.id;
        keep();
        paintBusy();
        follow(waiting);
        return;
      }
      settle(waiting, data, res.ok && data.state === "done");
    } catch (err) {
      settle(waiting, {}, false);
    }
  });
  // the panel stays open from a page to the next one, and a question still under way is followed again
  const shown = (on) => { try { sessionStorage.setItem(OPEN_KEY, on ? "1" : ""); } catch (e) { /* private mode */ } paintBusy(); };
  bubble.addEventListener("click", () => shown(!panel.hidden));
  document.getElementById("ask-close").addEventListener("click", () => shown(false));
  document.addEventListener("keydown", e => { if (e.key === "Escape") shown(!panel.hidden); });
  chat.filter(m => m.job).forEach(follow);
  paintBusy();
  let reopen = false;
  try { reopen = sessionStorage.getItem(OPEN_KEY) === "1"; } catch (e) { /* private mode */ }
  if (reopen) open(true).then(paintBusy);
  if (new URLSearchParams(location.search).get("ask") === "1") open(true);
}

/* Tables whose columns are resized by dragging the edge between two titles (th[data-col]), like a spreadsheet:
   the table fills its card and its right edge stays; th[data-fixed] (Azioni) is never wider than it is; the widths
   are remembered in this browser, per table */
function initResizableColumns() {
  document.querySelectorAll("table[id]").forEach(table => {
    const heads = [...table.querySelectorAll("thead th")];
    const cols = heads.filter(th => th.dataset.col);               // the columns that take part (Azioni too)
    if (cols.length < 2) return;
    const others = heads.filter(th => !cols.includes(th));          // the box of the selection
    const locked = (th) => th.hasAttribute("data-fixed");           // Azioni: never wider than it is
    const key = `mfp-cols-${table.id}`;
    let saved = {};
    try { saved = JSON.parse(store.get(key) || "{}"); } catch (e) { saved = {}; }
    const defaults = Object.fromEntries(cols.map(th => [th.dataset.col, parseFloat(th.style.width) || 120]));
    const width = (th) => parseFloat(th.style.width);
    // the narrowest a column can be: its whole title with the cell's padding; a data-min="content" column (the date,
    // the amount) its longest value too, so it is never cut; Azioni neither grows nor shrinks
    const pad = (cell) => { const s = getComputedStyle(cell); return parseFloat(s.paddingLeft) + parseFloat(s.paddingRight) + 2; };
    const minOf = (th) => {
      if (locked(th)) return defaults[th.dataset.col];
      let least = Math.ceil(th.querySelector(".col-title")?.getBoundingClientRect().width || 40) + pad(th) + 6;
      if (th.dataset.min === "content") {
        const i = heads.indexOf(th);
        table.querySelectorAll("tbody tr").forEach(row => {
          const cell = row.children[i];
          if (!cell || cell.colSpan > 1) return;
          const range = document.createRange();
          range.selectNodeContents(cell);
          least = Math.max(least, Math.ceil(range.getBoundingClientRect().width) + pad(cell));
        });
      }
      return least;
    };
    const maxOf = (th) => locked(th) ? defaults[th.dataset.col] : Infinity;
    // the table fills its card: the columns share the room the box leaves, in the proportions last chosen
    const layout = () => {
      const room = table.parentElement.clientWidth - others.reduce((sum, th) => sum + (parseFloat(th.style.width) || 0), 0);
      const fixed = cols.filter(locked), free = cols.filter(th => !locked(th));
      fixed.forEach(th => { th.style.width = Math.min(saved[th.dataset.col] || defaults[th.dataset.col], defaults[th.dataset.col]) + "px"; });
      const left = room - fixed.reduce((sum, th) => sum + width(th), 0);
      const weights = free.map(th => saved[th.dataset.col] || defaults[th.dataset.col]);
      const total = weights.reduce((a, b) => a + b, 0);
      free.forEach((th, i) => { th.style.width = Math.max(minOf(th), left * weights[i] / total) + "px"; });
      table.style.width = table.parentElement.clientWidth + "px";
    };
    const save = () => {
      saved = Object.fromEntries(cols.map(th => [th.dataset.col, Math.round(width(th))]));
      store.set(key, JSON.stringify(saved));
    };
    // an edge between column k and k+1: to the right, k grows and the columns after it give way one after the other,
    // each down to its title; to the left the same the other way. The total never changes: the right edge stays.
    // The edge before Azioni (which never changes) widens or narrows the column before it against the ones on its left.
    const drag = (k, d, start) => {
      const w = start.slice(), mins = cols.map(minOf), maxs = cols.map(maxOf);
      if (locked(cols[k + 1])) {
        if (d > 0) {
          let left = Math.min(d, w.slice(0, k).reduce((sum, x, j) => sum + x - mins[j], 0));
          w[k] += left;
          for (let j = k - 1; j >= 0 && left > 0; j--) { const give = Math.min(left, w[j] - mins[j]); w[j] -= give; left -= give; }
        } else if (d < 0 && k > 0) {
          const give = Math.min(-d, w[k] - mins[k]);
          w[k] -= give;
          w[k - 1] += give;
        }
        cols.forEach((th, i) => { th.style.width = w[i] + "px"; });
        return;
      }
      if (d > 0) {
        let left = Math.min(d, maxs[k] - w[k], w.slice(k + 1).reduce((sum, x, j) => sum + x - mins[k + 1 + j], 0));
        w[k] += Math.max(left, 0);
        for (let j = k + 1; j < w.length && left > 0; j++) { const give = Math.min(left, w[j] - mins[j]); w[j] -= give; left -= give; }
      } else if (d < 0) {
        let left = Math.min(-d, maxs[k + 1] - w[k + 1], w.slice(0, k + 1).reduce((sum, x, j) => sum + x - mins[j], 0));
        w[k + 1] += Math.max(left, 0);
        for (let j = k; j >= 0 && left > 0; j--) { const give = Math.min(left, w[j] - mins[j]); w[j] -= give; left -= give; }
      }
      cols.forEach((th, i) => { th.style.width = w[i] + "px"; });
    };
    cols.slice(0, -1).forEach((th, k) => {
      const grip = Object.assign(document.createElement("span"), { className: "col-resizer", title: TEXT.resize || "" });
      grip.setAttribute("aria-hidden", "true");
      th.appendChild(grip);
      grip.addEventListener("click", e => e.stopPropagation());
      if (th.dataset.grip === "off") {  // the edge is drawn but stays where it is (Data | Descrizione, Importo | Azioni)
        grip.classList.add("col-resizer-off");
        grip.removeAttribute("title");
        return;
      }
      grip.addEventListener("pointerdown", e => {
        e.preventDefault();
        e.stopPropagation();
        const startX = e.clientX, start = cols.map(width);
        try { grip.setPointerCapture(e.pointerId); } catch (err) { /* a pointer the browser does not track */ }
        const move = ev => drag(k, ev.clientX - startX, start);
        const up = () => { grip.removeEventListener("pointermove", move); grip.removeEventListener("pointerup", up); save(); };
        grip.addEventListener("pointermove", move);
        grip.addEventListener("pointerup", up);
      });
    });
    layout();
    window.addEventListener("resize", layout);
  });
}

/* Flash messages marked data-autohide fade out after a few seconds */
function initFlash() {
  document.querySelectorAll(".alert[data-autohide]").forEach(el => {
    setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 300); }, 4000);
  });
}

/* Amounts written by the server as data-amount, shown in the chosen currency and number format */
function initAmounts() {
  document.querySelectorAll("[data-amount]").forEach(el => {
    const raw = parseFloat(el.dataset.amount);
    el.textContent = formatMoney(raw, el.dataset.currency, el.dataset.locale);
    if (raw > 0) el.classList.add("positive");
    else if (raw < 0) el.classList.add("negative");
  });
}

/* A question with OK / Annulla drawn by the app, instead of the browser's box («127.0.0.1 says…», which the desktop
   app's window shows raw). Resolves to true for OK; ESC, Annulla or a click outside are false. */
function mfpConfirm(message, options = {}) {
  return new Promise(resolve => {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay open confirm-overlay";
    overlay.innerHTML = '<div class="modal modal-sm" role="alertdialog" aria-modal="true">'
      + '<div class="modal-body"><p class="confirm-text"></p></div>'
      + '<div class="modal-footer"><button type="button" class="btn btn-ghost" data-answer="no"></button>'
      + '<button type="button" class="btn" data-answer="yes"></button></div></div>';
    overlay.querySelector(".confirm-text").textContent = message;
    const yes = overlay.querySelector('[data-answer="yes"]');
    const no = overlay.querySelector('[data-answer="no"]');
    yes.textContent = options.ok || TEXT.ok || "OK";
    yes.classList.add(options.danger ? "btn-danger" : "btn-primary");
    no.textContent = TEXT.cancel || "Annulla";
    const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); done(false); } };
    const done = (answer) => {
      overlay.remove();
      document.removeEventListener("keydown", onKey, true);
      resolve(answer);
    };
    yes.addEventListener("click", () => done(true));
    no.addEventListener("click", () => done(false));
    overlay.addEventListener("click", e => { if (e.target === overlay) done(false); });
    document.addEventListener("keydown", onKey, true);
    document.body.appendChild(overlay);
    yes.focus();
  });
}
window.mfpConfirm = mfpConfirm;

/* Privacy (the eye next to the light/dark button): amounts become «****» everywhere — text, tables, cards, charts —
   while percentages, dates and counts stay. Remembered in this browser; applied before the page shows (theme_boot).
   An amount is a number with a currency sign or code next to it, a decimal part, or thousands grouped (1.234);
   a number followed by % is a percentage and stays. Fields being edited (inputs) are not touched. */
const PRIVACY_KEY = "mfp-privacy";
const MONEY_TOKEN = /([-+−]?\s?)((?:€|\$|£|¥|CHF|USD|EUR|GBP)\s?)?(\d{1,3}(?:[.,  ']\d{3})+(?:[.,]\d+)?|\d+[.,]\d+|\d+)(\s?(?:€|\$|£|¥|CHF|USD|EUR|GBP|k€))?(?!\s?(?:%|punti|pt\b|p\.p\.))(?![\d.,])/g;
const privacyOriginals = new WeakMap();
const privacyRevealed = new WeakSet();   // amounts clicked open: shown for a few seconds, then hidden again
const PRIVACY_PEEK_MS = 5000;
let privacyObserver = null;

function privacyOn() { return document.documentElement.classList.contains("privacy"); }

function maskAmounts(text) {
  if (!text || !/\d/.test(text)) return text;
  return text.replace(MONEY_TOKEN, (whole, sign, before, number, after, offset, all) => {
    const lead = (sign || "").replace(/\s/g, "");
    const prev = (lead ? all[offset - 1] : all[offset + (sign || "").length - 1]) || "";  // what touches it
    if (/[\w/:-]/.test(prev) && !before) return whole;  // part of a word, a date or a time
    const money = before || after || /[.,]/.test(number);
    return money ? `${sign || ""}${before || ""}****${after || ""}` : whole;
  });
}

function privacySkip(node) {
  const el = node.parentElement;
  return !el || el.closest("script, style, textarea, input, select, option, code, pre, [data-privacy='show']");
}

function maskNode(node) {
  if (node.nodeType !== Node.TEXT_NODE || privacySkip(node) || privacyRevealed.has(node)) return;
  const original = privacyOriginals.has(node) ? privacyOriginals.get(node) : node.nodeValue;
  const masked = maskAmounts(original);
  if (masked !== original) {
    privacyOriginals.set(node, original);
    node.parentElement.classList.add("privacy-masked");
    if (node.nodeValue !== masked) node.nodeValue = masked;
  }
}

/* A click on hidden amounts shows them for a few seconds (the first click only shows: a link under them works on
   the next click) */
function peekAmounts(e) {
  if (!privacyOn()) return;
  const el = e.target instanceof Element ? e.target.closest(".privacy-masked") : null;
  if (!el || el.textContent.length > 200) return;
  const nodes = [];
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (privacyOriginals.has(node) && !privacyRevealed.has(node)) nodes.push(node);
  }
  if (!nodes.length) return;
  e.preventDefault();
  e.stopPropagation();
  nodes.forEach(node => { privacyRevealed.add(node); node.nodeValue = privacyOriginals.get(node); });
  el.classList.add("privacy-peek");
  setTimeout(() => {
    nodes.forEach(node => { privacyRevealed.delete(node); if (privacyOn()) maskNode(node); });
    el.classList.remove("privacy-peek");
  }, PRIVACY_PEEK_MS);
}

function maskTree(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) maskNode(node);
}

function unmaskTree(root) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (privacyOriginals.has(node)) {
      node.nodeValue = privacyOriginals.get(node);
      privacyOriginals.delete(node);
      privacyRevealed.delete(node);
      node.parentElement?.classList.remove("privacy-masked", "privacy-peek");
    }
  }
}

function redrawCharts() {
  if (window.Chart && window.Chart.instances) Object.values(window.Chart.instances).forEach(c => c.update("none"));
}

function setPrivacy(on, remember) {
  document.documentElement.classList.toggle("privacy", on);
  const button = document.getElementById("privacy-toggle");
  if (button) {
    const label = on ? (TEXT.show_amounts || "Mostra gli importi") : (TEXT.hide_amounts || "Nascondi gli importi");
    button.setAttribute("aria-label", label);
    button.title = label;
    button.setAttribute("aria-pressed", on ? "true" : "false");
  }
  if (remember) store.set(PRIVACY_KEY, on ? "1" : "0");
  if (on) {
    maskTree(document.body);
    if (!privacyObserver) {
      privacyObserver = new MutationObserver(records => {
        if (!privacyOn()) return;
        for (const r of records) {
          if (r.type === "characterData") maskNode(r.target);
          r.addedNodes.forEach(n => (n.nodeType === Node.TEXT_NODE ? maskNode(n) : maskTree(n)));
        }
      });
    }
    privacyObserver.observe(document.body, { childList: true, subtree: true, characterData: true });
  } else {
    privacyObserver?.disconnect();
    unmaskTree(document.body);
  }
  redrawCharts();
  document.documentElement.classList.remove("privacy-pending");
}

/* Text drawn on a canvas (chart axes, labels, tooltips) goes through the same mask */
(function () {
  const proto = window.CanvasRenderingContext2D && CanvasRenderingContext2D.prototype;
  if (!proto || proto.mfpPrivacy) return;
  const fill = proto.fillText, stroke = proto.strokeText;
  proto.fillText = function (text, ...rest) { return fill.call(this, privacyOn() ? maskAmounts(String(text)) : text, ...rest); };
  proto.strokeText = function (text, ...rest) { return stroke.call(this, privacyOn() ? maskAmounts(String(text)) : text, ...rest); };
  proto.mfpPrivacy = true;
})();

function initPrivacy() {
  setPrivacy(store.get(PRIVACY_KEY) === "1", false);
  document.getElementById("privacy-toggle")?.addEventListener("click", () => setPrivacy(!privacyOn(), true));
  document.addEventListener("click", peekAmounts, true);
}

/* After a change the page opens again where it was being read, not at the top: a form sent with POST (a save, a
   deletion, a tick) notes the scroll position, and the page that comes back — the same address, within a minute,
   with no #anchor to go to — scrolls there. Filters and searches (GET) start from the top as usual. */
const SCROLL_KEY = "mfp-scroll";

function rememberScroll(form) {
  if ((form.getAttribute("method") || "get").toLowerCase() !== "post") return;
  try {
    sessionStorage.setItem(SCROLL_KEY, JSON.stringify({ path: location.pathname, y: window.scrollY, at: Date.now() }));
  } catch (e) { /* private window: the page simply opens at the top */ }
}

function initKeepScroll() {
  document.addEventListener("submit", e => {
    if (!e.defaultPrevented && e.target instanceof HTMLFormElement) rememberScroll(e.target);
  });
  let saved = null;
  try {
    saved = JSON.parse(sessionStorage.getItem(SCROLL_KEY) || "null");
    sessionStorage.removeItem(SCROLL_KEY);
  } catch (e) { saved = null; }
  if (!saved || location.hash || saved.path !== location.pathname || Date.now() - saved.at > 60000) return;
  const go = () => window.scrollTo({ top: saved.y, behavior: "instant" });
  go();
  window.addEventListener("load", go, { once: true });  // charts and images may make the page taller once loaded
}

/* Forms marked data-confirm ask before they are sent (deletions): the first submit is held back, the answer sends it */
function initConfirm() {
  document.addEventListener("submit", e => {
    const form = e.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-confirm")) return;
    if (form.dataset.confirmed === "1") { delete form.dataset.confirmed; return; }
    e.preventDefault();
    e.stopImmediatePropagation();  // the form's own handlers run once, on the confirmed submit
    const submitter = e.submitter && e.submitter.form === form ? e.submitter : undefined;
    mfpConfirm(form.dataset.confirm || TEXT.confirm, { danger: true }).then(ok => {
      if (!ok) return;
      form.dataset.confirmed = "1";
      form.requestSubmit(submitter);
    });
  }, true);
}

/* The user's menu in the sidebar footer (account, sign out): opens above the name, closes on a click elsewhere or ESC */
function initUserMenu() {
  const button = document.getElementById("user-menu-btn");
  const menu = document.getElementById("user-menu");
  if (!button || !menu) return;
  const set = (open) => { menu.hidden = !open; button.setAttribute("aria-expanded", String(open)); };
  button.addEventListener("click", e => { e.stopPropagation(); set(menu.hidden); });
  document.addEventListener("click", e => { if (!menu.hidden && !menu.contains(e.target)) set(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") set(false); });
}

/* Buttons with data-copy put that text on the clipboard (a whole IBAN shown as its last digits) */
function initCopy() {
  document.addEventListener("click", e => {
    const button = e.target.closest("[data-copy]");
    if (!button) return;
    const done = () => {
      button.classList.add("copied");
      setTimeout(() => button.classList.remove("copied"), 1200);
    };
    const value = button.dataset.copy;
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(value).then(done, () => fallbackCopy(value) && done());
    } else if (fallbackCopy(value)) done();
  });
}

function fallbackCopy(value) {
  const area = Object.assign(document.createElement("textarea"), { value });
  area.style.position = "fixed"; area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (e) { /* not allowed */ }
  area.remove();
  return ok;
}

/* Links with data-popup open their page in a window over this one (the transaction form): a click outside or ESC
   closes it; when the page inside saves or deletes, it tells this one, which reloads. Inside such a window
   (html.embedded) the buttons with data-close-embed close it. */
function initPopups() {
  // a full page of the app inside the pop-up (no matryoshka): a save left the window's page for a list or a detail,
  // or a link led out of it. After a save (its message is on the page) the window closes and the page under it
  // reloads; after a link the page under it goes there.
  if (window.self !== window.top && !document.documentElement.classList.contains("embedded")) {
    let ours = false;
    try { ours = window.parent.location.origin === window.location.origin; } catch (e) { /* another site's frame */ }
    if (ours) {
      const notes = [...document.querySelectorAll(".alert")].map(a => a.textContent.replace(/\s+/g, " ").trim()).filter(Boolean);
      document.documentElement.style.visibility = "hidden";
      window.parent.postMessage({ mfp: "popup-left", message: notes.join(" "), saved: notes.length > 0,
                                  url: window.location.pathname + window.location.search }, window.location.origin);
      return;
    }
  }
  if (document.documentElement.classList.contains("embedded")) {
    // a page of several steps (a file read, then its preview) stays in the window and ends where it was asked to:
    // every form of it carries the window's embed, next and from
    const here = new URLSearchParams(window.location.search);
    document.querySelectorAll("form").forEach(form => ["embed", "next", "from"].forEach(name => {
      if (!here.get(name) || form.querySelector(`[name="${name}"]`)) return;
      form.appendChild(Object.assign(document.createElement("input"), { type: "hidden", name, value: here.get(name) }));
    }));
    document.addEventListener("click", e => {
      if (e.target.closest("[data-close-embed]")) window.parent.postMessage({ mfp: "popup-close" }, window.location.origin);
      if (e.target.closest("[data-popup-back]")) window.parent.postMessage({ mfp: "popup-back" }, window.location.origin);
    });
    return;
  }
  let overlay = null;
  const close = () => { overlay?.remove(); overlay = null; document.documentElement.classList.remove("no-scroll"); };
  const open = (src, wide, title) => {
    overlay = document.createElement("div");
    overlay.className = "modal-overlay open popup-overlay";
    const box = document.createElement("div");
    box.className = "modal popup-box" + (wide ? " popup-wide" : "");
    const frame = Object.assign(document.createElement("iframe"), { src, title: title || "" });
    frame.className = "popup-frame";
    box.appendChild(frame);
    overlay.appendChild(box);
    overlay.addEventListener("click", ev => { if (ev.target === overlay) close(); });
    document.body.appendChild(overlay);
    document.documentElement.classList.add("no-scroll");
  };
  // F103: the edit of a transaction always opens in the window, from any page (Ctrl+click: a tab, as before);
  // saving closes it and the page under it shows the change
  const EDIT = /^\/transactions\/\d+\/edit$/;
  document.addEventListener("click", e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
    const link = e.target.closest("a[data-popup]");
    if (link) {
      e.preventDefault();
      open(link.dataset.popup, link.dataset.popupSize === "wide", link.title);
      return;
    }
    const edit = e.target.closest("a[href]");
    if (!edit || edit.target === "_blank") return;
    const url = new URL(edit.href, window.location.href);
    if (url.origin !== window.location.origin || !EDIT.test(url.pathname)) return;
    e.preventDefault();
    url.searchParams.set("embed", "1");
    url.searchParams.set("next", "/transactions/embed-done?reload=1");
    open(url.pathname + url.search, false, edit.title);
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && overlay) close(); });
  window.addEventListener("message", e => {
    if (e.origin !== window.location.origin || !e.data || !overlay) return;
    if (e.data.mfp === "popup-close") close();
    if (e.data.mfp === "popup-left") {
      close();
      if (!e.data.saved) { window.location.href = e.data.url; return; }
      try { sessionStorage.setItem("mfp-toast", e.data.message || ""); } catch (err) { /* private mode */ }
      window.location.reload();
    }
    if (e.data.mfp === "popup-back") { close(); openModal("add-chooser"); }  // back to the choice of the round +
    if (e.data.mfp === "tx-done") {
      close();
      // the register (or a page that asked for it) shows the change: reload it, the note comes after; elsewhere the note at once
      if (e.data.reload || document.getElementById("tx-table") || location.pathname.startsWith("/transactions")) {
        try { sessionStorage.setItem("mfp-toast", e.data.message || ""); } catch (err) { /* private mode */ }
        window.location.reload();
      } else {
        showToast(e.data.message);
      }
    }
  });
  try {
    const pending = sessionStorage.getItem("mfp-toast");
    if (pending !== null) { sessionStorage.removeItem("mfp-toast"); showToast(pending); }
  } catch (err) { /* private mode */ }
}

/* A note at the bottom of the page for a few seconds: what was done, and the way to the transactions */
function showToast(message) {
  document.querySelector(".toast")?.remove();
  const toast = Object.assign(document.createElement("div"), { className: "toast", role: "status" });
  toast.appendChild(Object.assign(document.createElement("span"), { textContent: message || TEXT.saved || "Fatto." }));
  if (!location.pathname.startsWith("/transactions")) {
    toast.appendChild(Object.assign(document.createElement("a"), { href: "/transactions/", className: "toast-link", textContent: TEXT.to_list || "Vai alla lista transazioni" }));
  }
  const close = Object.assign(document.createElement("button"), { type: "button", className: "toast-close", innerHTML: '<i class="bi bi-x"></i>' });
  close.setAttribute("aria-label", TEXT.cancel || "Chiudi");
  close.addEventListener("click", () => toast.remove());
  toast.appendChild(close);
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 7000);
}

/* The round +: a small window to choose a single transaction (a pop-up over the page) or a file to import */
function initAddChooser() {
  const bubble = document.getElementById("add-bubble");
  if (!bubble || !document.getElementById("add-chooser")) return;
  bubble.addEventListener("click", e => { e.preventDefault(); openModal("add-chooser"); });
  document.querySelectorAll("#add-chooser [data-popup]").forEach(a => a.addEventListener("click", () => closeModal("add-chooser")));
}

/* Tooltips: everything clickable says what it does when the pointer rests on it (a native tooltip, no info icons):
   its aria-label, or its text when the text is cut or is only an icon */
function initTooltips() {
  const describe = (el) => {
    if (el.title || el.closest(".kpi-window-menu") || el.matches(".info-tip")) return;
    const label = el.getAttribute("aria-label") || (el.textContent || "").replace(/\s+/g, " ").trim();
    if (label && label.length <= 120) el.title = label;
  };
  document.addEventListener("pointerover", e => {
    const el = e.target.closest?.("a[href], button, [role=button], select, summary, label.toggle-switch");
    if (el) describe(el);
  });
}

/* The «i» of an explanation: its note card opens on hover or focus, and stays open with a click (touch screens) */
function initInfoTips() {
  const card = Object.assign(document.createElement("div"), { className: "info-card", hidden: true });
  card.setAttribute("role", "tooltip");
  document.body.appendChild(card);
  let pinned = null;
  const show = (tip) => {
    card.textContent = tip.dataset.tip;
    card.hidden = false;
    const r = tip.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight;
    const left = Math.min(Math.max(8, r.left + r.width / 2 - w / 2), window.innerWidth - w - 8);
    const top = r.bottom + 8 + h > window.innerHeight ? r.top - h - 8 : r.bottom + 8;
    card.style.left = left + "px";
    card.style.top = top + "px";
  };
  const hide = () => { if (!pinned) card.hidden = true; };
  document.addEventListener("mouseover", e => { const tip = e.target.closest?.(".info-tip"); if (tip) show(tip); });
  document.addEventListener("mouseout", e => { if (e.target.closest?.(".info-tip")) hide(); });
  document.addEventListener("focusin", e => { if (e.target.matches?.(".info-tip")) show(e.target); });
  document.addEventListener("focusout", e => { if (e.target.matches?.(".info-tip")) hide(); });
  document.addEventListener("click", e => {
    const tip = e.target.closest?.(".info-tip");
    pinned?.classList.remove("on");
    if (tip && tip !== pinned) { e.preventDefault(); e.stopPropagation(); pinned = tip; tip.classList.add("on"); show(tip); }
    else { pinned = null; card.hidden = true; }
  }, true);
  window.addEventListener("scroll", () => { if (!card.hidden) { pinned = null; card.hidden = true; } }, true);
}

/* Lists you can search: every drop-down with more than a few choices gets a text box over it; typing filters the
   choices (groups kept), arrows and Enter pick one, and the real <select> underneath is what the form sends.
   data-no-search keeps a plain drop-down. */
const COMBO_MIN = 7;
function initCombos(root = document) {
  root.querySelectorAll("select:not([multiple]):not([data-no-search]):not([data-combo])").forEach(select => {
    const allowNew = select.hasAttribute("data-allow-new");  // a choice not in the list can be typed in (a category)
    if ((select.options.length < COMBO_MIN && !allowNew) || select.closest("template")) return;
    select.dataset.combo = "1";
    const box = document.createElement("div");
    box.className = "combo";
    const input = Object.assign(document.createElement("input"), { type: "text", className: select.className.replace("form-select", "form-control") + " combo-input", autocomplete: "off" });
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "false");
    if (select.id) { input.id = select.id; select.id = select.id + "-select"; }  // a <label for> now points to the box
    if (select.getAttribute("aria-label")) input.setAttribute("aria-label", select.getAttribute("aria-label"));
    const list = document.createElement("ul");
    list.className = "combo-list";
    list.setAttribute("role", "listbox");
    list.hidden = true;
    select.before(box);
    box.append(input, list, select);
    select.classList.add("combo-select");
    select.tabIndex = -1;
    let active = -1, items = [];
    const label = () => select.selectedOptions[0]?.textContent.trim() || "";
    const showValue = () => { input.value = label(); input.placeholder = label() || ""; input.disabled = select.disabled; };
    const render = (filter) => {
      const words = (filter || "").toLocaleLowerCase().split(/\s+/).filter(Boolean);
      list.replaceChildren();
      items = [];
      let group = null;
      [...select.options].forEach(option => {
        const text = option.textContent.trim();
        const parent = option.parentElement.tagName === "OPTGROUP" ? option.parentElement.label : "";
        const haystack = (text + " " + parent).toLocaleLowerCase();
        if (option.hidden || (words.length && !words.every(w => haystack.includes(w)))) return;
        if (parent && parent !== group) {
          group = parent;
          list.appendChild(Object.assign(document.createElement("li"), { className: "combo-group", textContent: parent }));
        }
        const li = Object.assign(document.createElement("li"), { className: "combo-option", textContent: text });
        li.setAttribute("role", "option");
        if (option.disabled) li.classList.add("disabled");
        if (option.selected) li.classList.add("selected");
        li.addEventListener("mousedown", e => { e.preventDefault(); if (!option.disabled) choose(option); });
        list.appendChild(li);
        items.push({ li, option });
      });
      const typed = (filter || "").trim();
      if (allowNew && typed && ![...select.options].some(o => o.value.toLocaleLowerCase() === typed.toLocaleLowerCase())) {
        const li = Object.assign(document.createElement("li"), { className: "combo-option combo-new", textContent: "＋ " + (TEXT.create_new || "Crea «{name}»").replace("{name}", typed) });
        li.setAttribute("role", "option");
        const option = Object.assign(document.createElement("option"), { value: typed, textContent: typed });
        option.dataset.kind = select.dataset.newKind || "both";
        option.dataset.created = "1";
        li.addEventListener("mousedown", e => { e.preventDefault(); select.appendChild(option); choose(option); });
        list.appendChild(li);
        items.push({ li, option, create: true });
      }
      if (!items.length) list.appendChild(Object.assign(document.createElement("li"), { className: "combo-empty", textContent: TEXT.no_match || "Nessun risultato" }));
      active = items.findIndex(i => i.option.selected);
      paint();
    };
    const paint = () => items.forEach((item, i) => {
      item.li.classList.toggle("active", i === active);
      if (i === active) item.li.scrollIntoView({ block: "nearest" });
    });
    const open = () => { if (select.disabled) return; list.hidden = false; input.setAttribute("aria-expanded", "true"); input.value = ""; render(""); };
    const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); showValue(); };
    const choose = (option) => {
      const changed = select.value !== option.value;
      select.value = option.value;
      close();
      if (changed) select.dispatchEvent(new Event("change", { bubbles: true }));
    };
    input.addEventListener("focus", open);
    input.addEventListener("click", () => { if (list.hidden) open(); });
    input.addEventListener("input", () => render(input.value));
    input.addEventListener("blur", close);
    input.addEventListener("keydown", e => {
      if (list.hidden && (e.key === "ArrowDown" || e.key === "Enter")) { open(); e.preventDefault(); return; }
      if (e.key === "ArrowDown") { active = Math.min(active + 1, items.length - 1); paint(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = Math.max(active - 1, 0); paint(); e.preventDefault(); }
      else if (e.key === "Enter") {
        const item = items[active] || (items.length === 1 ? items[0] : null);
        if (item) { if (item.create) select.appendChild(item.option); choose(item.option); }
        e.preventDefault();
      }
      else if (e.key === "Escape") { close(); input.blur(); }
    });
    // the page may change the choices or the value (a preview, a form filled by script): follow it
    new MutationObserver(() => { if (list.hidden) showValue(); else render(input.value); }).observe(select, { childList: true, subtree: true, attributes: true });
    select.addEventListener("change", () => { if (list.hidden) showValue(); });
    showValue();
  });
}
window.initCombos = initCombos;

/* Amount boxes take numbers only: digits, one decimal comma or point, a sign in front; letters are refused as typed
   and taken out of what is pasted */
function initNumberOnly() {
  const numeric = (el) => el.matches?.('input[inputmode="decimal"], input[inputmode="numeric"], input[type="number"]');
  document.addEventListener("keydown", e => {
    if (!numeric(e.target) || e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
    if (!/[0-9.,+\-−]/.test(e.key) || (e.target.inputMode === "numeric" && !/[0-9]/.test(e.key))) e.preventDefault();
  });
  document.addEventListener("input", e => {
    if (!numeric(e.target) || e.target.type === "number") return;
    const clean = e.target.value.replace(e.target.inputMode === "numeric" ? /[^0-9]/g : /[^0-9.,+\-−\s]/g, "");
    if (clean !== e.target.value) e.target.value = clean;
  });
}

/* A date that must be given starts on today (the calendar still opens, and it can be typed over) */
function initToday() {
  const today = new Date();
  const iso = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  document.querySelectorAll('input[type="date"][required]:not([data-no-today])').forEach(el => { if (!el.value) el.value = iso; });
}

/* A round button with two arrows, bottom right: shown while a long page is scrolled and its end is far below;
   a click goes to the end of the page */
function initToBottom() {
  const button = Object.assign(document.createElement("button"), { type: "button", className: "to-bottom", hidden: true });
  button.innerHTML = '<i class="bi bi-chevron-double-down"></i>';
  button.setAttribute("aria-label", TEXT.to_bottom || "Vai in fondo");
  button.title = TEXT.to_bottom || "Vai in fondo";
  document.body.appendChild(button);
  // a long page: «to the bottom» while far from it, «back to the top» once at its end
  let up = false;
  const update = () => {
    const page = document.documentElement.scrollHeight, left = page - (window.scrollY + window.innerHeight);
    const long = page > window.innerHeight * 1.5;
    up = long && left < 120;
    button.hidden = !(long && (up || left > window.innerHeight));
    button.querySelector("i").className = up ? "bi bi-chevron-double-up" : "bi bi-chevron-double-down";
    const label = up ? (TEXT.to_top || "Torna su") : (TEXT.to_bottom || "Vai in fondo");
    button.title = label;
    button.setAttribute("aria-label", label);
  };
  button.addEventListener("click", () => window.scrollTo({ top: up ? 0 : document.documentElement.scrollHeight, behavior: "smooth" }));
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();
}

/* Areas that scroll sideways (tables, rows of tabs): two arrows appear on the edges while there is more to see;
   a click scrolls by most of the width, and the area can be focused and moved with the arrow keys */
function initScrollArrows() {
  const boxes = () => document.querySelectorAll(".table-wrapper, .settings-nav, .tabs, .tab-bar, .statement-tabs, .report-tabs");
  const wire = (box) => {
    if (box.dataset.arrows) return;
    box.dataset.arrows = "1";
    const holder = document.createElement("div");
    holder.className = "scroll-arrows";
    box.parentNode.insertBefore(holder, box);
    holder.appendChild(box);
    const make = (dir) => {
      const btn = Object.assign(document.createElement("button"), { type: "button", className: `scroll-arrow scroll-arrow-${dir}`,
        title: dir === "left" ? (TEXT.scroll_left || "Scorri a sinistra") : (TEXT.scroll_right || "Scorri a destra") });
      btn.innerHTML = `<i class="bi bi-chevron-${dir}"></i>`;
      btn.addEventListener("click", () => box.scrollBy({ left: (dir === "left" ? -1 : 1) * box.clientWidth * 0.8, behavior: "smooth" }));
      holder.appendChild(btn);
      return btn;
    };
    const left = make("left"), right = make("right");
    const update = () => {
      const more = box.scrollWidth - box.clientWidth > 2;
      left.hidden = !more || box.scrollLeft <= 1;
      right.hidden = !more || box.scrollLeft + box.clientWidth >= box.scrollWidth - 1;
      if (more && !box.hasAttribute("tabindex")) box.tabIndex = 0;  // the arrow keys scroll it once focused
    };
    box.addEventListener("scroll", update, { passive: true });
    new ResizeObserver(update).observe(box);
    update();
  };
  boxes().forEach(wire);
}

/* The ← at the left of the title: back to the page seen before, when it was a page of the app */
function initBack() {
  const back = document.getElementById("nav-back");
  if (!back) return;
  let fromApp = false;
  try { fromApp = !!document.referrer && new URL(document.referrer).origin === window.location.origin; } catch (e) { /* no referrer */ }
  back.hidden = !(fromApp && window.history.length > 1);
  back.addEventListener("click", () => window.history.back());
}

/* Active menu item for pages the server does not mark (e.g. /transactions/duplicates): the longest matching link */
function initActiveNav() {
  if (document.querySelector(".sidebar .nav-item.active")) return;
  const path = window.location.pathname === "/" ? "/dashboard" : window.location.pathname;
  const best = [...document.querySelectorAll(".sidebar .nav-item[href]")]
    .filter(link => path.startsWith(link.getAttribute("href")))
    .sort((a, b) => b.getAttribute("href").length - a.getAttribute("href").length)[0];
  best?.classList.add("active");
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initSidebar();
  initNavSections();
  initAskPanel();
  initAddChooser();
  initResizableColumns();
  // Tags: chips picked from the tags already used, or new ones (Enter or comma)
  document.querySelectorAll("input[data-tag-input]").forEach(input => initTagInput(input, TEXT));
  initFlash();
  initAmounts();
  initConfirm();
  initPrivacy();
  initKeepScroll();
  initUserMenu();
  initBack();
  initCopy();
  initPopups();
  initPageFind();
  initTooltips();
  initInfoTips();
  initCombos();
  initNumberOnly();
  initToday();
  initToBottom();
  initScrollArrows();
  initActiveNav();
  initScrollReveal();
  initPageHead();
  initActionMenus();
  initPeriodPicker();
});

// UI-67: the period chip. The panel closes on a click outside or Escape (the focus back on its centre) and opens on the
// side where it fits; on a phone it is a sheet from the bottom over the dimmed page, closed by ✕, by the dimmed page or
// by Escape, with the focus kept inside it and the page under it still. The year arrows inside it change the grid
// only, no reload. In the grid one cell is in the Tab order: the arrows, Home and End move between the cells, PageUp
// and PageDown change its year, Enter and Space choose. On the chip ←/→ go to the period before or after (its ‹ ›
// links), PageUp/PageDown to the same part a year before or after; «p» outside the fields opens the panel of the
// period row. ‹ › are fetched ahead on hover or focus. ←/→, Home and End move between the segments of a scale.
// Every choice stays a link.
function initPeriodPicker() {
  // a page fetched ahead and shown now: the server shared nothing then, asking for it again shares its period
  if (document.querySelector("[data-period-unshared]")) {
    fetch(window.location.href, { method: "HEAD", cache: "no-store", credentials: "same-origin" }).catch(() => {});
  }
  const chips = document.querySelectorAll("[data-period-chip]");
  const scales = document.querySelectorAll("[data-period-scale]");
  if (!chips.length && !scales.length) return;
  const sheet = window.matchMedia("(max-width: 576px)");
  const opened = () => document.querySelectorAll("details.period-picker[open]");
  const close = (picker, focus) => { picker.open = false; if (focus) picker.querySelector("summary").focus(); };
  document.addEventListener("click", event => opened().forEach(picker => { if (!picker.contains(event.target)) picker.open = false; }));
  document.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    opened().forEach(picker => close(picker, true));
  });
  // crossing 576 px with a panel open would show a popover locked like a sheet, or a sheet without its lock: closed
  const onResize = () => opened().forEach(picker => close(picker, false));
  if (sheet.addEventListener) sheet.addEventListener("change", onResize); else if (sheet.addListener) sheet.addListener(onResize);
  // the sheet keeps the focus inside it
  document.addEventListener("focusin", event => opened().forEach(picker => {
    if (picker.dataset.locked && !picker.querySelector(".period-pop").contains(event.target)) focusPeriodChoice(picker, true);
  }));
  // «p» outside the fields: the period row in view and its panel open on the current choice (a scale: its segment)
  document.addEventListener("keydown", event => {
    if ((event.key || "").toLowerCase() !== "p" || event.ctrlKey || event.altKey || event.metaKey || event.repeat || event.defaultPrevented) return;
    const target = event.target;
    if (target instanceof Element && (target.closest("input, textarea, select, [contenteditable]") || target.isContentEditable)) return;
    if (document.documentElement.classList.contains("no-scroll")) return;  // a window over the page
    const row = document.querySelector(".period-row");
    const picker = row && row.querySelector("details.period-picker");
    const segment = row && !picker && (row.querySelector(".period-seg.is-active") || row.querySelector(".period-seg"));
    if (!picker && !segment) return;
    event.preventDefault();
    row.scrollIntoView({ block: "nearest" });
    if (segment) segment.focus();
    else if (picker.open) focusPeriodChoice(picker, sheet.matches);
    else picker.open = true;  // its toggle puts the focus on the current choice
  });
  // a page shown again from the browser's history: not loading any more, the panel left open by a choice closed
  window.addEventListener("pageshow", event => {
    chips.forEach(chip => chip.classList.remove("is-loading"));
    if (event.persisted) opened().forEach(picker => close(picker, false));
  });
  const plainClick = event => !(event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button);
  // ‹ ›: the page they lead to fetched ahead once, so the step feels immediate (not when the connection saves data)
  const fetched = new Set();
  const prefetch = link => {
    if (!link.href || fetched.has(link.href) || (navigator.connection && navigator.connection.saveData)) return;
    fetched.add(link.href);
    document.head.appendChild(Object.assign(document.createElement("link"), { rel: "prefetch", href: link.href }));
  };
  chips.forEach(chip => {
    const picker = chip.querySelector("details.period-picker");
    chip.addEventListener("click", event => {
      if (event.target.closest("a[href]") && plainClick(event)) chip.classList.add("is-loading");
    });
    chip.querySelectorAll("a[data-period-step]").forEach(step => {
      step.addEventListener("mouseenter", () => prefetch(step));
      step.addEventListener("focus", () => prefetch(step));
    });
    const stepHref = rel => (chip.querySelector(`a[data-period-step="${rel}"]`) || {}).href || "";
    chip.addEventListener("keydown", event => {
      if ((picker && picker.open) || event.altKey || event.ctrlKey || event.metaKey) return;
      let href;
      if (event.key === "ArrowLeft" || event.key === "ArrowRight") href = stepHref(event.key === "ArrowLeft" ? "prev" : "next");
      else if (event.key === "PageUp" || event.key === "PageDown") {
        // a year before or after; a chip with a list of options only (the single-choice pages): the option next to it
        const name = event.key === "PageUp" ? "yearPrev" : "yearNext";
        href = name in chip.dataset ? chip.dataset[name] : stepHref(event.key === "PageUp" ? "prev" : "next");
      } else return;
      if (!href) return;
      event.preventDefault();
      chip.classList.add("is-loading");
      window.location.href = href;
    });
    if (!picker) return;
    const pop = picker.querySelector(".period-pop");
    // ✕ and the dimmed page close the sheet; listened on themselves, since iOS sends no click from a plain <div> to
    // a listener on the document
    picker.querySelectorAll("[data-period-scrim], [data-period-close]").forEach(item =>
      item.addEventListener("click", event => { event.preventDefault(); close(picker, true); }));
    picker.addEventListener("toggle", () => {
      if (!picker.open) {
        if (!picker.dataset.locked) return;
        delete picker.dataset.locked;
        pop.removeAttribute("aria-modal");
        if (!document.querySelector(".modal-overlay.open, details.period-picker[open][data-locked]")) {
          document.documentElement.classList.remove("no-scroll");
        }
        return;
      }
      // one panel at a time (the «p» key opens one without a click outside the others)
      opened().forEach(other => { if (other !== picker) close(other, false); });
      if (sheet.matches) {
        picker.dataset.locked = "1";
        pop.setAttribute("aria-modal", "true");
        document.documentElement.classList.add("no-scroll");
      } else {
        pop.classList.remove("is-right");
        if (pop.getBoundingClientRect().right > document.documentElement.clientWidth - 8) pop.classList.add("is-right");
      }
      focusPeriodChoice(picker, sheet.matches);
    });
    pop.addEventListener("keydown", event => {
      // Space chooses like Enter (on a link it would scroll the page)
      if (event.key === " " && event.target.matches("a[href]")) { event.preventDefault(); event.target.click(); return; }
      if (event.key !== "Tab" || !picker.dataset.locked) return;
      // what Tab can reach: not the cells out of the roving order, not the inside of «Più anni» while it is closed
      const shown = item => (item.checkVisibility ? item.checkVisibility() : item.getClientRects().length > 0);
      const items = [...pop.querySelectorAll("a[href], button:not(:disabled), summary")].filter(item => item.tabIndex >= 0 && shown(item));
      if (!items.length) return;
      const first = items[0], last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    });
    const grid = chip.querySelector("[data-period-grid]");
    if (grid) {
      chip.querySelectorAll("[data-year-step]").forEach(button => button.addEventListener("click", () =>
        paintPeriodYear(chip, grid, Number(grid.dataset.year) + Number(button.dataset.yearStep))));
      initPeriodGrid(chip, grid);
    }
    chip.querySelectorAll("[data-more-years]").forEach(initPeriodYears);
  });
  scales.forEach(track => track.addEventListener("keydown", event => {
    const segments = [...track.querySelectorAll(".period-seg")];
    const at = segments.indexOf(document.activeElement);
    if (at < 0) return;
    const to = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: segments.length - 1 }[event.key];
    if (to === undefined || to < 0 || to >= segments.length) return;
    event.preventDefault();
    segments.forEach((segment, index) => { segment.tabIndex = index === to ? 0 : -1; });
    segments[to].focus();
  }));
}

// The focus on the panel's current choice (else the grid's cell in the Tab order, else its first entry), in view:
// in the list of a long panel, or in the sheet itself on a phone
function focusPeriodChoice(picker, inSheet) {
  const pop = picker.querySelector(".period-pop");
  const first = pop.querySelector('[aria-current="true"]') || pop.querySelector('.period-grid .period-cell[tabindex="0"]')
    || pop.querySelector(".period-quick a[href], .period-cell[href], button:not(:disabled):not([data-period-close])");
  if (!first) return;
  first.focus({ preventScroll: true });
  const list = first.closest(".period-list");
  if (inSheet) {
    const top = first.getBoundingClientRect().top - pop.getBoundingClientRect().top + pop.scrollTop;
    if (top + first.offsetHeight > pop.scrollTop + pop.clientHeight) pop.scrollTop = top - pop.clientHeight / 2;
  } else if (list) {
    list.scrollTop = first.offsetTop - list.offsetTop - list.clientHeight / 2;
  }
}

// The roving Tab stop of the panel's grid: one cell takes the focus from Tab (the choice, else today, else the first);
// the arrows move it (rows of a quarter, then the halves: a column of the months above the half under it), Home and
// End to the ends of the row, PageUp/PageDown show the year before or after with the focus kept on the same cell
function initPeriodGrid(chip, grid) {
  const rows = () => [...grid.querySelectorAll(".period-grid-row")].map(row => [...row.querySelectorAll(".period-cell")]);
  const rove = target => grid.querySelectorAll(".period-cell").forEach(cell => { cell.tabIndex = cell === target ? 0 : -1; });
  rove(grid.querySelector(".period-cell.is-current") || grid.querySelector(".period-cell.is-today") || grid.querySelector(".period-cell"));
  grid.addEventListener("focusin", event => { const cell = event.target.closest(".period-cell"); if (cell) rove(cell); });
  grid.addEventListener("keydown", event => {
    const cell = event.target.closest(".period-cell");
    if (!cell || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key === "PageUp" || event.key === "PageDown") {
      event.preventDefault();
      paintPeriodYear(chip, grid, Number(grid.dataset.year) + (event.key === "PageUp" ? -1 : 1));
      return;
    }
    const all = rows();
    const r = all.findIndex(row => row.includes(cell)), c = all[r].indexOf(cell);
    // a row of 4 (the quarter and its months) over the row of 3 (the halves and the whole year)
    const column = to => (all[to].length === all[r].length ? c : all[to].length < all[r].length ? Math.max(0, c - 1) : c + 1);
    const moves = {
      ArrowLeft: () => all[r][c - 1], ArrowRight: () => all[r][c + 1],
      ArrowUp: () => r > 0 && all[r - 1][column(r - 1)], ArrowDown: () => r < all.length - 1 && all[r + 1][column(r + 1)],
      Home: () => all[r][0], End: () => all[r][all[r].length - 1],
    };
    if (!moves[event.key]) return;
    event.preventDefault();
    const next = moves[event.key]();
    if (next) { rove(next); next.focus(); }
  });
}

// «Più anni»: ‹ 2024 › – ‹ 2026 ›, within the years offered and the second never before the first; the arrows change
// the hidden fields the form sends with Applica
function initPeriodYears(form) {
  const low = Number(form.dataset.low), high = Number(form.dataset.high);
  const field = which => form.querySelector(`[data-more-input="${which}"]`);
  const limits = which => (which === "from" ? [low, Number(field("to").value)] : [Number(field("from").value), high]);
  const paint = () => form.querySelectorAll("[data-more-stepper]").forEach(stepper => {
    const which = stepper.dataset.moreStepper, value = Number(field(which).value), [min, max] = limits(which);
    stepper.querySelector(".period-stepper-num").textContent = String(value);
    stepper.querySelectorAll("[data-more-step]").forEach(button => {
      button.disabled = Number(button.dataset.moreStep) < 0 ? value <= min : value >= max;
    });
  });
  paint();  // the years the browser may have restored in the hidden fields (back to the page), written and bounded
  form.addEventListener("click", event => {
    const button = event.target.closest("[data-more-step]");
    if (!button) return;
    const stepper = button.closest("[data-more-stepper]"), which = stepper.dataset.moreStepper, [min, max] = limits(which);
    field(which).value = String(Math.min(Math.max(Number(field(which).value) + Number(button.dataset.moreStep), min), max));
    paint();
    // the arrow switched off under the focus: the focus on the other one
    if (button.disabled) (stepper.querySelector("[data-more-step]:not(:disabled)") || form.querySelector('[type="submit"]')).focus();
  });
}
// The months, quarters, halves and whole year of `year` in the panel's grid: their links and their marks (the choice,
// the cells that hold it, today, the months still to come) — what the server draws for the year of the period
function paintPeriodYear(chip, grid, wanted) {
  const low = Number(grid.dataset.low), high = Number(grid.dataset.high);
  const year = Math.min(Math.max(wanted, low), high);
  const old = Number(grid.dataset.year);
  if (year === old) return;
  grid.dataset.year = String(year);
  chip.querySelector(".period-year-num").textContent = String(year);
  chip.querySelectorAll("[data-year-step]").forEach(button => {
    button.disabled = Number(button.dataset.yearStep) < 0 ? year <= low : year >= high;
  });
  const months = part => {
    if (part === "year") return [1, 12];
    if (part[0] === "M") return [Number(part.slice(1)), Number(part.slice(1))];
    if (part[0] === "Q") return [(Number(part[1]) - 1) * 3 + 1, Number(part[1]) * 3];
    return part === "H1" ? [1, 6] : [7, 12];
  };
  const chosen = Number(grid.dataset.sel) === year ? grid.dataset.selPart : null;
  const [from, to] = chosen ? months(chosen) : [0, -1];
  const [todayYear, todayMonth] = grid.dataset.today.split("-").map(Number);
  const base = grid.dataset.base;
  const two = n => String(n % 100).padStart(2, "0");
  grid.querySelectorAll(".period-cell").forEach(cell => {
    const part = cell.dataset.part;
    cell.href = `${base}${base.includes("?") ? "&" : "?"}${new URLSearchParams({ year, year_to: year, part })}`;
    cell.title = cell.title.replace(String(old), String(year)).replace(new RegExp(`([QH])${two(old)}\\b`), `$1${two(year)}`);
    if (part === "year") cell.textContent = cell.textContent.replace(String(old), String(year));
    const [first, last] = months(part);
    const current = part === chosen;
    cell.classList.toggle("is-current", current);
    if (current) cell.setAttribute("aria-current", "true"); else cell.removeAttribute("aria-current");
    cell.classList.toggle("is-holds", !current && to >= from && first <= from && to <= last);
    const month = part[0] === "M";
    cell.classList.toggle("is-today", month && year === todayYear && first === todayMonth);
    cell.classList.toggle("is-future", month && (year > todayYear || (year === todayYear && first > todayMonth)));
  });
}

// The small menus among the page's actions (Calendario, Righe e colonne): a click outside or Escape closes them
function initActionMenus() {
  const menus = () => document.querySelectorAll("details.action-menu[open], details.tx-manage[open]");
  document.addEventListener("click", event => menus().forEach(menu => { if (!menu.contains(event.target)) menu.open = false; }));
  document.addEventListener("keydown", event => { if (event.key === "Escape") menus().forEach(menu => { menu.open = false; }); });
}

// UI-59: when the tabs and the page's actions do not fit on one row, the actions keep only their icon (their name goes
// in the title); the one orange action keeps its name
function initPageHead() {
  const head = document.querySelector(".page-head");
  if (!head || !head.querySelector(".page-actions") || !window.ResizeObserver) return;
  let frame = 0;
  const check = () => {
    head.classList.remove("is-compact");
    const crowded = [...head.querySelectorAll(".report-tabs")].some(row => row.scrollWidth > row.clientWidth + 1);
    if (!crowded) return;
    head.classList.add("is-compact");
    head.querySelectorAll(".page-actions .btn:not(.btn-primary)").forEach(button => {
      if (!button.title) button.title = button.textContent.trim();
    });
  };
  new ResizeObserver(() => { cancelAnimationFrame(frame); frame = requestAnimationFrame(check); }).observe(head);
  check();
}

// A scrollable box shows its bar for a few seconds after it is scrolled (the CSS shows it under the pointer)
function initScrollReveal() {
  const SHOW_MS = 1200;  // as on a Mac: the bar goes soon after the scrolling stops
  const timers = new WeakMap();
  document.addEventListener('scroll', (event) => {
    let el = event.target;
    if (el === document) el = document.documentElement;  // the page itself
    if (!(el instanceof Element)) return;
    el.classList.add('scroll-show');
    clearTimeout(timers.get(el));
    timers.set(el, setTimeout(() => el.classList.remove('scroll-show'), SHOW_MS));
  }, true);  // scroll does not bubble: listen in the capture phase
}
