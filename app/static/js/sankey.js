/* The money flow (Sankey) drawn on the block's real size (22 Nov 2026, UI-33; redrawn by meaning, UI-69).

   The server writes the figures in a <script type="application/json"> inside the .sankey-box (services/sankey.py):
   the income categories, the expense ones, the middle, each node with its `kind`. Here they are laid out on the
   box's width and height, and drawn again whenever the box changes size (Modifica, a narrower window, the side
   menu). The width decides how much is shown:

   - wide (three columns): up to 10 a side, on one line — the name next to the node, amount and share in a column
     at the outer edge, a caption over each column;
   - medium (two columns): up to 7 a side, the name and, under it, the amount;
   - categories under 2.5 % of the total go in «Altre (n)», which lists them in its tooltip;
   - one column, or a phone: the flow runs top to bottom (income above, expenses below), a list with the figures
     under it.

   Colours by meaning: the income in the income palette (--inc-N, as the doughnuts), the expenses in the expense
   one (--exp-N), the securities blue, the saving green, the middle, «Altre» and «Dai risparmi» grey; every colour
   is a variable of the theme, so the dark one follows by itself. The height is automatic (between 320 and 420 px,
   growing with the categories) unless the block is made taller in Modifica. */
(function () {
  const SVG = "http://www.w3.org/2000/svg";
  const NODE = 12;            // thickness of a category's node
  const TRUNK = 18;           // thickness of the middle
  const GAP = 8;              // between two nodes of a column (twice before the securities and the saving)
  const LINE = 17;            // a line of a two-line label (medium block): a row is 2 × 17 + 8 px
  const SLOT = 18, SLOT_GAP = 6;  // a one-line label (wide block): a row is 24 px, as the automatic height counts
  const MIN_SHARE = 2.5;      // a category under this share of the total goes in «Altre»
  const MIN_HEIGHT = 320, MAX_HEIGHT = 420;
  const TAIL = ["invest", "sold", "saving", "from_savings"];  // after the categories, apart
  let uid = 0;

  const el = (name, attrs = {}, text) => {
    const node = document.createElementNS(SVG, name);
    Object.entries(attrs).forEach(([k, v]) => v !== undefined && v !== null && node.setAttribute(k, v));
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
  const money = (value) => (window.formatMoney ? window.formatMoney(value) : value.toFixed(2));
  // whole euros, the way formatMoney writes the symbol and the grouping (it always gives two decimals)
  const whole = (value) => {
    const locale = document.documentElement.dataset.locale || "it-IT";
    const currency = document.documentElement.dataset.currency || "EUR";
    let symbol = "€";
    try {
      symbol = new Intl.NumberFormat(locale, { style: "currency", currency }).formatToParts(0).find(p => p.type === "currency").value;
    } catch (e) { /* an unknown currency: the euro sign */ }
    const number = new Intl.NumberFormat(locale, { maximumFractionDigits: 0, useGrouping: "always" }).format(Math.abs(Math.round(value)));
    return (value < -0.5 ? "-" : "") + symbol + " " + number;
  };
  const percent = (share) => `${Math.round(share)} %`;

  function colour(node, rank) {
    switch (node.kind) {
      case "income": return `var(--inc-${rank % 8 + 1}, var(--chart-${rank % 8 + 1}))`;
      case "expense": return `var(--exp-${rank % 8 + 1}, var(--chart-${rank % 8 + 1}))`;
      case "invest": case "sold": return "var(--chart-3)";
      case "saving": return "var(--clr-positive)";
      default: return "var(--clr-text-muted)";  // «Altre», «Dai risparmi» (striped, below)
    }
  }

  // the biggest categories of a side, at most `limit` and each at least MIN_SHARE of the total; the others (and an
  // «Altre» already made by the server) in one «Altre (n)», with the list of what it adds up; then the securities
  // and the saving (or what was taken from the savings), last
  function group(items, limit, other, total) {
    const plain = items.filter(i => i.kind === "income" || i.kind === "expense").sort((a, b) => b.amount - a.amount);
    const given = items.filter(i => i.kind === "other");
    const tail = items.filter(i => TAIL.includes(i.kind));
    let kept = plain.filter((i, n) => n < limit && i.amount / (total || 1) * 100 >= MIN_SHARE);
    let rest = plain.filter(i => !kept.includes(i));
    if (rest.length === 1 && !given.length && kept.length < limit) { kept = plain; rest = []; }  // one alone: its name
    const members = rest.map(i => ({ label: i.label, amount: i.amount }))
      .concat(...given.map(g => g.items || [{ label: g.label, amount: g.amount }]));
    const amount = rest.concat(given).reduce((sum, i) => sum + i.amount, 0);
    const out = kept.map((i, rank) => ({ ...i, rank }));
    if (amount > 0) {
      out.push({ label: `${other} (${members.length})`, amount: Math.round(amount * 100) / 100, kind: "other",
                 category: null, count: members.length, items: members.sort((a, b) => b.amount - a.amount),
                 share: amount / (total || 1) * 100 });
    }
    return out.concat(tail.map((i, n) => ({ ...i, apart: n === 0 && out.length > 0 })));
  }

  // the scale (pixels per euro) that fits `items` in `room`, each at least `slot` tall (its label's lines)
  function fit(items, room, slot, gap) {
    const total = items.reduce((s, i) => s + i.amount, 0) || 1;
    const free = room - gap * (items.length - 1) - (items.some(i => i.apart) ? gap : 0);
    let scale = free / total;
    for (let round = 0; round < 6; round++) {
      const small = items.filter(i => i.amount * scale < slot);
      const big = items.filter(i => i.amount * scale >= slot).reduce((s, i) => s + i.amount, 0);
      if (!big) break;
      scale = Math.max((free - small.length * slot) / big, 0.0001);
    }
    return scale;
  }

  function measure(svg, text, cls) {
    const probe = el("text", { class: cls, x: -9999, y: -9999 }, text);
    svg.appendChild(probe);
    const width = probe.getComputedTextLength();
    probe.remove();
    return width;
  }

  // where a click on a node goes: its transactions, the month's report for «Altre», the trades for the securities
  function target(box, node, side) {
    const d = box.dataset;
    if (node.kind === "other") return (side === "income" ? d.reportIncome : d.reportExpense) || null;
    if (node.kind === "invest" || node.kind === "sold") return d.investUrl || null;
    if (!node.category || d.tx === undefined) return null;
    const url = new URL(d.tx, location.href);
    url.searchParams.set("category", node.category);
    url.searchParams.set("type", side);
    url.searchParams.set("start", d.start);
    url.searchParams.set("end", d.end);
    return url.pathname + url.search;
  }

  const band = (x0, y0, x1, y1, t) => {
    const m = (x0 + x1) / 2;
    return `M${x0},${y0} C${m},${y0} ${m},${y1} ${x1},${y1} L${x1},${y1 + t} C${m},${y1 + t} ${m},${y0 + t} ${x0},${y0 + t} Z`;
  };
  const bandDown = (x0, y0, x1, y1, t) => {  // the same, running top to bottom (phone)
    const m = (y0 + y1) / 2;
    return `M${x0},${y0} C${x0},${m} ${x1},${m} ${x1},${y1} L${x1 + t},${y1} C${x1 + t},${m} ${x0 + t},${m} ${x0 + t},${y0} Z`;
  };

  // the gradients of the bands (full by the category, lighter by the middle) and the stripes of «Dai risparmi»
  function paints(svg, id) {
    const defs = el("defs");
    const stripes = el("pattern", { id: `${id}-stripes`, width: 6, height: 6, patternUnits: "userSpaceOnUse",
                                     patternTransform: "rotate(45)" });
    stripes.appendChild(el("rect", { width: 6, height: 6, class: "sankey-stripes-bg" }));
    stripes.appendChild(el("rect", { width: 3, height: 6, class: "sankey-stripes-fg" }));
    defs.appendChild(stripes);
    svg.appendChild(defs);
    let count = 0;
    return {
      fill(node) { return node.kind === "from_savings" ? `url(#${id}-stripes)` : node.colour; },
      gradient(node, x1, y1, x2, y2) {
        if (node.kind === "from_savings") return `url(#${id}-stripes)`;
        const gid = `${id}-g${count++}`;
        const g = el("linearGradient", { id: gid, gradientUnits: "userSpaceOnUse", x1, y1, x2, y2 });
        g.appendChild(el("stop", { offset: "0", style: `stop-color:${node.colour};stop-opacity:1` }));
        g.appendChild(el("stop", { offset: "1", style: `stop-color:${node.colour};stop-opacity:.4` }));
        defs.appendChild(g);
        return `url(#${gid})`;
      },
    };
  }

  // the texts of the page (translated), from the box's data-texts
  function texts(box) {
    if (!box._texts) {
      try { box._texts = JSON.parse(box.dataset.texts || "{}"); } catch (e) { box._texts = {}; }
    }
    return box._texts;
  }

  function shareText(box, data, node) {
    const t = texts(box);
    const of = data.middle.kind === "expense" ? t.of_expenses : t.of_income;
    return (of || "{share}").replace("{share}", percent(node.share ?? 0));
  }

  // a node of a side: one link (or group) holding its band, its node and its label, so that hover and focus
  // light up the whole path
  function item(box, data, node, side) {
    const t = texts(box);
    const href = target(box, node, side);
    const g = el(href ? "a" : "g", { class: `sankey-item sankey-${node.kind}`, href: href || undefined });
    if (href) {
      // what the link opens: the month's report for «Altre», the trades for the securities, else the transactions
      const opens = node.kind === "other" ? t.aria_report : (node.kind === "invest" || node.kind === "sold") ? t.aria_invest : t.aria_open;
      g.classList.add("sankey-link");
      g.setAttribute("aria-label", `${node.label}, ${whole(node.amount)}, ${shareText(box, data, node)}: ${opens || ""}`.replace(/: $/, ""));
    }
    g._node = node;
    g._hint = href ? (node.kind === "other" ? t.open_report : (node.kind === "invest" || node.kind === "sold") ? t.open_invest : t.open_tx) : "";
    return g;
  }

  // the tooltip of a node: name, amount with the decimals, share, the list of «Altre», what a click does
  function showTip(box, data, g, x, y) {
    const tip = box.querySelector(".sankey-tip");
    if (!tip || !g._node) return;
    const node = g._node, t = texts(box);
    tip.replaceChildren();
    const head = document.createElement("strong");
    head.textContent = node.label;
    const figure = document.createElement("div");
    figure.textContent = `${money(node.amount)} · ${shareText(box, data, node)}`;
    tip.append(head, figure);
    if (node.kind === "other" && node.items?.length) {
      const list = document.createElement("ul");
      node.items.slice(0, 8).forEach(i => {
        const li = document.createElement("li");
        li.append(Object.assign(document.createElement("span"), { textContent: i.label }),
                  Object.assign(document.createElement("span"), { textContent: whole(i.amount) }));
        list.appendChild(li);
      });
      if (node.items.length > 8) {
        const more = document.createElement("li");
        more.textContent = (t.more || "+{n}").replace("{n}", node.items.length - 8);
        list.appendChild(more);
      }
      tip.appendChild(list);
    }
    if (g._hint) tip.appendChild(Object.assign(document.createElement("div"), { className: "sankey-tip-hint", textContent: g._hint }));
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = `${clamp(x + 14, 0, Math.max(box.clientWidth - w, 0))}px`;
    tip.style.top = `${y + 14 + h > box.clientHeight ? Math.max(y - h - 10, 0) : y + 14}px`;
  }

  // hover, focus and touch: the path of a node lit, the others dimmed; Esc puts it back
  function interact(box, svg, data) {
    const tip = box.querySelector(".sankey-tip");
    let touch = false;
    const clear = () => {
      svg.classList.remove("is-focus");
      svg.querySelectorAll(".sankey-item.is-active").forEach(n => n.classList.remove("is-active"));
      if (tip) tip.hidden = true;
    };
    const light = (g, x, y) => {
      svg.querySelectorAll(".sankey-item.is-active").forEach(n => n !== g && n.classList.remove("is-active"));
      g.classList.add("is-active");
      svg.classList.add("is-focus");
      showTip(box, data, g, x, y);
    };
    const at = (e) => { const r = box.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const centre = (g) => {
      const r = g.getBoundingClientRect(), b = box.getBoundingClientRect();
      return [r.left - b.left + r.width / 2, r.top - b.top + r.height / 2];
    };
    svg.querySelectorAll(".sankey-item").forEach(g => {
      g.addEventListener("pointerdown", e => { touch = e.pointerType === "touch"; });
      g.addEventListener("pointermove", e => { if (!touch) light(g, ...at(e)); });
      g.addEventListener("pointerleave", () => { if (!touch) clear(); });
      g.addEventListener("focus", () => light(g, ...centre(g)));
      g.addEventListener("blur", clear);
      // a touch: the first lights the path, the second opens it
      g.addEventListener("click", e => {
        if (touch && !g.classList.contains("is-active")) { e.preventDefault(); light(g, ...centre(g)); }
      });
    });
    box._clear = clear;  // Esc (init)
  }

  // the list of the names and figures: read aloud on a wide block, under the drawing on a phone
  function fillLegend(box, data, left, right, visible) {
    const legend = box.parentElement.querySelector(".sankey-legend");
    if (!legend) return;
    const t = texts(box);
    legend.classList.toggle("sr-only", !visible);
    legend.replaceChildren();
    [[t.incomes || "", left, "income"], [t.expenses || "", right, "expense"]].forEach(([title, nodes, side]) => {
      if (!nodes.length) return;
      legend.appendChild(Object.assign(document.createElement("li"), { className: "sankey-legend-head", textContent: title }));
      nodes.forEach(n => {
        const li = document.createElement("li");
        li.dataset.kind = side;
        li.className = `sankey-legend-${n.kind}`;
        // links only where the list is seen: read aloud only, the drawing's links are the ones to tab to (no
        // stop on something invisible)
        const href = visible ? target(box, n, side) : null;
        const row = href ? Object.assign(document.createElement("a"), { href }) : document.createElement("span");
        row.className = "sankey-legend-row";
        const dot = Object.assign(document.createElement("span"), { className: `sankey-dot sankey-dot-${n.kind}` });
        if (n.kind !== "from_savings") dot.style.background = n.colour;
        row.append(dot, Object.assign(document.createElement("span"), { className: "sankey-legend-name", textContent: n.label }),
                   Object.assign(document.createElement("strong"), { textContent: whole(n.amount) }),
                   Object.assign(document.createElement("span"), { className: "sankey-legend-share", textContent: percent(n.share ?? 0) }));
        li.appendChild(row);
        legend.appendChild(li);
      });
    });
  }

  function draw(box) {
    const data = box._data;
    const width = Math.floor(box.clientWidth);
    if (!data || width < 50) return;
    const columns = width < 460 ? 1 : width < 820 ? 2 : 3;
    // a phone, or a block one column wide: top to bottom, the names in the list under it (side by side they would
    // be cut to a few letters)
    const down = columns === 1 || window.matchMedia("(max-width: 640px)").matches;
    const id = box._uid || (box._uid = `sankey${++uid}`);
    const svg = el("svg", { class: "sankey" + (box._drawn ? "" : " sankey-fade"), role: "img", "aria-label": box.dataset.label || "" });
    const tip = Object.assign(document.createElement("div"), { className: "sankey-tip", hidden: true });
    tip.setAttribute("aria-hidden", "true");
    box.replaceChildren(svg, tip);
    box._drawn = true;
    const total = data.middle.amount || 1;
    if (down) {
      const top = group(data.incomes, 4, data.other, total), bottom = group(data.expenses, 5, data.other, total);
      return drawDown(box, svg, top, bottom, data, width, id);
    }

    const oneLine = columns === 3;
    const slot = oneLine ? SLOT : 2 * LINE, gap = oneLine ? SLOT_GAP : GAP;
    let left = group(data.incomes, { 2: 7, 3: 10 }[columns], data.other, total);
    let right = group(data.expenses, { 2: 7, 3: 10 }[columns], data.other, total);
    // the height: what the card's height leaves (a block made taller: Modifica → altezza), or one that grows with
    // the categories, 320–420 px; worked out from the card's minimum, never from the drawing itself (it would grow
    // at every redraw)
    const card = box.closest(".card"), body = box.parentElement;
    const tall = box.closest(".fc-widget[data-height]:not([data-height='0'])");
    const style = getComputedStyle(body);
    const given = card && tall ? (parseFloat(getComputedStyle(card).minHeight) || 0)
      - (card.querySelector(".card-header")?.offsetHeight || 0)
      - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom) - 2 : 0;
    const rows = Math.max(left.length, right.length);
    const height = Math.round(given > 160 ? given : clamp(56 + rows * (slot + gap), MIN_HEIGHT, MAX_HEIGHT));
    const top = oneLine ? 40 : 26, bottom = 6, room = height - top - bottom;
    // as many rows as the height holds (at most 420 px: fewer, the rest in «Altre»)
    const fits = Math.max(Math.floor((room + gap) / (slot + gap)), 3);
    if (rows > fits) {
      const limit = (items) => Math.max(fits - items.filter(i => TAIL.includes(i.kind)).length - 1, 1);
      left = group(data.incomes, limit(data.incomes), data.other, total);
      right = group(data.expenses, limit(data.expenses), data.other, total);
    }
    const colourOf = (n) => colour(n, n.rank ?? 0);
    left.forEach(n => { n.colour = colourOf(n); });
    right.forEach(n => { n.colour = colourOf(n); });

    const amountText = (n) => oneLine ? `${whole(n.amount)} · ${percent(n.share ?? 0)}` : whole(n.amount);
    // room for the labels of a side: its longest name and its longest amount (a narrow block cuts the names)
    const cap = width * (oneLine ? 0.3 : 0.26);
    const widest = (items, cls, text) => Math.max(0, ...items.map(n => measure(svg, text(n), cls)));
    const sideRoom = (items) => {
      const names = widest(items, "sankey-label", n => n.label), amounts = widest(items, "sankey-amount", amountText);
      return { amounts, room: Math.min(cap, (oneLine ? names + amounts + 18 : Math.max(names, amounts)) + 12) };
    };
    const L = sideRoom(left), R = sideRoom(right);
    const scale = Math.min(fit(left, room, slot, gap), fit(right, room, slot, gap), room / total);
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    const paint = paints(svg, id);
    const xL = L.room, xR = width - R.room - NODE, xM = Math.round((xL + xR) / 2 - TRUNK / 2);
    const middleH = total * scale, middleY = top + (room - middleH) / 2;

    const column = (items, x) => {
      const used = items.reduce((s, n) => s + Math.max(n.amount * scale, slot), 0) + gap * (items.length - 1)
        + (items.some(i => i.apart) ? gap : 0);
      let y = top + Math.max((room - used) / 2, 0);
      return items.map(n => {
        if (n.apart) y += gap;  // the securities and the saving, a little apart from the categories
        const h = Math.max(n.amount * scale, 2);
        const placed = { ...n, x, y, h, slotH: Math.max(h, slot) };
        y += placed.slotH + gap;
        return placed;
      });
    };
    const nodesL = column(left, xL - NODE), nodesR = column(right, xR);

    const cut = (text, cls, max) => {  // a name too long for its room ends with «…» (the whole name in the tooltip)
      if (measure(svg, text, cls) <= max) return text;
      let s = text;
      while (s.length > 2 && measure(svg, s + "…", cls) > max) s = s.slice(0, -1);
      return s + "…";
    };
    const strong = (n) => n.kind === "saving" ? " sankey-label-saving" : "";
    const place = (n, side, yBand) => {
      const g = item(box, data, n, side);
      const isLeft = side === "income";
      const t = n.amount * scale;
      const from = isLeft ? n.x + NODE : xM + TRUNK, to = isLeft ? xM : n.x;
      const y0 = isLeft ? n.y : yBand, y1 = isLeft ? yBand : n.y;
      const fill = paint.gradient(n, isLeft ? from : to, 0, isLeft ? to : from, 0);
      g.appendChild(el("path", { d: band(from, y0, to, y1, Math.max(t, 2)), class: "sankey-band" + (n.kind === "saving" ? " sankey-band-saving" : ""),
                                 style: `fill:${fill}` }));
      g.appendChild(el("rect", { x: n.x, y: n.y, width: NODE, height: n.h, rx: 3, class: "sankey-node", style: `fill:${paint.fill(n)}` }));
      const centre = n.y + n.h / 2;
      const nameX = isLeft ? n.x - 8 : n.x + NODE + 8;
      const anchor = isLeft ? "end" : "start";
      const room = (isLeft ? L : R).room - 12 - (oneLine ? (isLeft ? L : R).amounts + 18 : 0);
      if (oneLine) {
        g.appendChild(el("text", { x: nameX, y: centre, "text-anchor": anchor, "dominant-baseline": "middle",
                                   class: "sankey-label" + strong(n) }, cut(n.label, "sankey-label", room)));
        g.appendChild(el("text", { x: isLeft ? 0 : width, y: centre, "text-anchor": isLeft ? "start" : "end",
                                   "dominant-baseline": "middle", class: "sankey-amount" + strong(n) }, amountText(n)));
      } else {
        const text = el("text", { x: nameX, y: centre - LINE / 2, "text-anchor": anchor, "dominant-baseline": "middle",
                                  class: "sankey-label" + strong(n) });
        text.appendChild(el("tspan", {}, cut(n.label, "sankey-label", room)));
        text.appendChild(el("tspan", { x: nameX, dy: LINE, class: "sankey-amount" + strong(n) }, amountText(n)));
        g.appendChild(text);
      }
      svg.appendChild(g);
      return t;
    };
    let yIn = middleY, yOut = middleY;
    nodesL.forEach(n => { yIn += place(n, "income", yIn); });
    nodesR.forEach(n => { yOut += place(n, "expense", yOut); });
    svg.appendChild(el("rect", { x: xM, y: middleY, width: TRUNK, height: Math.max(middleH, 1), rx: 3, class: "sankey-trunk" }));
    const head = el("text", { x: xM + TRUNK / 2, y: middleY - 10, "text-anchor": "middle", class: "sankey-label" });
    head.appendChild(el("tspan", {}, data.middle.label));
    head.appendChild(el("tspan", { class: "sankey-amount", dx: 6 }, whole(data.middle.amount)));
    svg.appendChild(head);
    if (oneLine) {  // what each column is
      const t = texts(box);
      svg.appendChild(el("text", { x: 0, y: 12, class: "sankey-caption" }, (t.incomes || "").toUpperCase()));
      svg.appendChild(el("text", { x: width, y: 12, "text-anchor": "end", class: "sankey-caption" },
                         (data.middle.kind === "expense" ? t.expenses_short : t.expenses || "").toUpperCase()));
    }
    fillLegend(box, data, nodesL.map(n => ({ ...n })), nodesR.map(n => ({ ...n })), false);
    interact(box, svg, data);
  }

  // a phone: income on top, the middle as a bar across, expenses at the bottom; the names in the list under it
  function drawDown(box, svg, top, bottom, data, width, id) {
    const total = data.middle.amount || 1;
    const height = Math.round(clamp(width * 0.8, 240, 340)), pad = 8, rowH = 14, midH = 18, midY = height / 2 - midH / 2;
    const scaleFor = (items) => (width - 2 * pad - GAP * (items.length - 1)) / total;
    const scale = Math.min(scaleFor(top), scaleFor(bottom));
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    const paint = paints(svg, id);
    const midW = total * scale, midX = (width - midW) / 2;
    const row = (items, y) => {
      const used = items.reduce((s, n) => s + n.amount * scale, 0) + GAP * (items.length - 1);
      let x = (width - used) / 2;
      return items.map(n => {
        const p = { ...n, x, y, w: Math.max(n.amount * scale, 2), colour: colour(n, n.rank ?? 0) };
        x += p.w + GAP;
        return p;
      });
    };
    const up = row(top, pad), down = row(bottom, height - pad - rowH);
    let xIn = midX, xOut = midX;
    const place = (n, side, xBand) => {
      const g = item(box, data, n, side);
      const t = n.amount * scale;
      const isTop = side === "income";
      const fill = paint.gradient(n, 0, isTop ? n.y + rowH : n.y, 0, isTop ? midY : midY + midH);
      g.appendChild(el("path", { d: isTop ? bandDown(n.x, n.y + rowH, xBand, midY, Math.max(t, 2)) : bandDown(xBand, midY + midH, n.x, n.y, Math.max(t, 2)),
                                 class: "sankey-band" + (n.kind === "saving" ? " sankey-band-saving" : ""), style: `fill:${fill}` }));
      g.appendChild(el("rect", { x: n.x, y: n.y, width: n.w, height: rowH, rx: 3, class: "sankey-node", style: `fill:${paint.fill(n)}` }));
      svg.appendChild(g);
      return t;
    };
    up.forEach(n => { xIn += place(n, "income", xIn); });
    down.forEach(n => { xOut += place(n, "expense", xOut); });
    svg.appendChild(el("rect", { x: midX, y: midY, width: Math.max(midW, 1), height: midH, rx: 3, class: "sankey-trunk" }));
    fillLegend(box, data, up, down, true);
    interact(box, svg, data);
  }

  function init(root = document) {
    root.querySelectorAll(".sankey-box").forEach(box => {
      if (box._observer) return;
      try { box._data = JSON.parse(box.querySelector("script[type='application/json']").textContent); } catch (e) { return; }
      let frame = 0;
      const redraw = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => draw(box)); };
      box._observer = new ResizeObserver(redraw);
      box._observer.observe(box);
      const card = box.closest(".card");
      if (card) box._observer.observe(card);  // a block made taller or shorter
      window.matchMedia("(max-width: 640px)").addEventListener("change", redraw);
      box.addEventListener("keydown", e => {  // Esc: the path no longer lit
        if (e.key === "Escape" && box._clear) { box._clear(); if (box.contains(document.activeElement)) document.activeElement.blur(); }
      });
      draw(box);
    });
  }
  window.initSankey = init;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => init());
  else init();
})();
