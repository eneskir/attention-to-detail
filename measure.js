// Lists what almost matches on a page: edges, gaps, sizes, colours, corners. Every line is a place to look at, not a mistake.
// Run it in the page with any browser tool, then call look.report(). look.py does this for you.
var look = (() => {
  const NEAR = 4;       // px: closer than this and not equal looks like a slip, further apart looks like a choice
  const LINES = 12;     // lines per heading
  const round = n => Math.round(n * 100) / 100;
  const name = e => {
    const part = x => x.id ? "#" + x.id : x.tagName.toLowerCase() + [...x.classList].slice(0, 2).map(c => "." + c).join("");
    const text = (e.innerText || e.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ").slice(0, 24);
    const twins = e.parentElement ? [...e.parentElement.children].filter(x => part(x) === part(e)) : [e];
    return (e.id || !e.parentElement ? "" : part(e.parentElement) + " > ") + part(e)
      + (twins.length > 1 ? `[${twins.indexOf(e) + 1}]` : "") + (text ? ` "${text}"` : "");
  };
  const seen = e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.opacity !== "0" && e.id !== "look-grid";
  };
  const clear = c => c === "transparent" || /, 0\)$/.test(c);
  const hasText = e => [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim());
  const drawn = e => {
    const s = getComputedStyle(e);
    return !clear(s.backgroundColor) || s.backgroundImage !== "none" || s.boxShadow !== "none"
      || ["Top", "Right", "Bottom", "Left"].some(k => parseFloat(s[`border${k}Width`]) > 0 && !clear(s[`border${k}Color`]))
      || /^(IMG|SVG|CANVAS|VIDEO|INPUT|SELECT|TEXTAREA|BUTTON)$/i.test(e.tagName);
  };
  const all = () => [...document.body.querySelectorAll("*")].filter(e => !e.closest("svg")?.contains(e.parentElement) && seen(e));
  const inkBox = e => {           // text: the box of the words, not of the line that holds them
    if (drawn(e) || !hasText(e)) return e.getBoundingClientRect();
    const range = document.createRange(); range.selectNodeContents(e); return range.getBoundingClientRect();
  };
  const section = (title, found) => found.length
    ? [`${title}: ${found.length}`, ...found.slice(0, LINES).map(x => "  " + x), ...(found.length > LINES ? [`  and ${found.length - LINES} more`] : [])] : [];

  const edges = (items, side) => {
    const groups = new Map();
    for (const { e, r } of items) {
      const at = Math.round((r[side] + (side === "top" ? scrollY : scrollX)) * 2) / 2;
      groups.set(at, [...(groups.get(at) || []), e]);
    }
    const sorted = [...groups].sort((a, b) => a[0] - b[0]), out = [];
    for (let i = 1; i < sorted.length; i++) {
      const [a, b] = [sorted[i - 1], sorted[i]];
      if (b[0] - a[0] <= NEAR && b[0] - a[0] >= 0.5 && Math.max(a[1].length, b[1].length) > 1) {
        const [many, few] = a[1].length >= b[1].length ? [a, b] : [b, a];
        out.push(`${side} ${few[0]}: ${few[1].slice(0, 2).map(name).join(", ")}, but ${many[0]} for ${many[1].length} others, such as ${name(many[1][0])}`);
      }
    }
    return out;
  };

  const rows = parents => {
    const gaps = [], sizes = [], lines = [];
    for (const parent of parents) {
      const kids = [...parent.children].filter(e => seen(e) && !/^(absolute|fixed)$/.test(getComputedStyle(e).position))
        .map(e => ({ e, r: e.getBoundingClientRect() }));
      if (kids.length < 2) continue;
      const across = kids.every((k, i) => !i || k.r.left >= kids[i - 1].r.right - 1);
      const down = kids.every((k, i) => !i || k.r.top >= kids[i - 1].r.bottom - 1);
      if (kids.length > 2 && across !== down) {
        const list = kids.slice(1).map((k, i) => round(across ? k.r.left - kids[i].r.right : k.r.top - kids[i].r.bottom));
        const usual = [...list].sort((a, b) => list.filter(x => x === b).length - list.filter(x => x === a).length)[0];
        list.forEach((gap, i) => { if (Math.abs(gap - usual) >= 0.5 && Math.abs(gap - usual) <= 8 && list.filter(x => Math.abs(x - usual) < 0.5).length > list.length / 2)
          gaps.push(`${gap} between ${name(kids[i].e)} and ${name(kids[i + 1].e)}, but ${usual} elsewhere in ${name(parent)}`); });
      }
      if (across && !down) {
        const middle = kids.map(k => round((k.r.top + k.r.bottom) / 2));
        const usual = [...middle].sort((a, b) => a - b)[Math.floor(middle.length / 2)];
        const tops = new Set(kids.map(k => Math.round(k.r.top * 2))), ends = new Set(kids.map(k => Math.round(k.r.bottom * 2)));
        if (tops.size > 1 && ends.size > 1) middle.forEach((m, i) => { if (Math.abs(m - usual) >= 0.75 && Math.abs(m - usual) <= NEAR)
          lines.push(`${name(kids[i].e)} is ${round(Math.abs(m - usual))} ${m > usual ? "lower" : "higher"} than its row`); });
      }
      const alike = new Map();
      for (const k of kids) { const key = k.e.tagName + k.e.className; alike.set(key, [...(alike.get(key) || []), k]); }
      for (const same of alike.values()) for (const side of across ? ["height"] : ["width", "height"]) {
        const list = same.map(k => round(k.r[side])), usual = [...list].sort((a, b) => a - b)[Math.floor(list.length / 2)];
        same.forEach((k, i) => { if (same.length > 2 && Math.abs(list[i] - usual) >= 0.5 && Math.abs(list[i] - usual) <= NEAR)
          sizes.push(`${side} ${list[i]}: ${name(k.e)}, but ${usual} for its neighbours`); });
      }
    }
    return { gaps, sizes, lines };
  };

  // Repeated things, such as cards or list rows: the same part should sit in the same place in each of them.
  const twins = parents => {
    const out = [], firstText = e => {
      const node = [...e.childNodes].find(n => n.nodeType === 3 && n.data.trim()); if (!node) return null;
      const range = document.createRange(); range.selectNodeContents(node); return range.getBoundingClientRect();
    };
    const compare = (group, say) => {
      if (group.length < 3) return null;
      const usual = [...group].sort((a, b) => a - b)[Math.floor(group.length / 2)];
      if (group.filter(v => Math.abs(v - usual) < 0.5).length <= group.length / 2) return null;
      const off = group.map(v => Math.abs(v - usual) >= 0.5 && Math.abs(v - usual) <= 8 ? round(v - usual) : 0);
      off.forEach((by, i) => by && say(i, by, round(usual))); return off;
    };
    const walk = (items, nodes, shift) => {
      const kids = nodes.map(n => [...n.children].filter(seen)), count = Math.min(...kids.map(k => k.length));
      if (kids.some(k => k.length !== count)) return;
      let known = shift;
      for (let i = 0; i < count; i++) {
        const same = kids.map(k => k[i]); if (same.some(e => e.tagName !== same[0].tagName)) return;
        const boxes = same.map(e => e.getBoundingClientRect()), home = items.map(e => e.getBoundingClientRect());
        const top = compare(boxes.map((b, k) => b.top - home[k].top), () => 0);
        if (top) { top.forEach((by, k) => { if (by && Math.abs(by - known[k]) >= 0.5) out.push(`${name(same[k])} starts ${Math.abs(by)} ${by > 0 ? "lower" : "higher"} than in the others`); }); known = top; }
        compare(boxes.map(b => b.height), (k, by, usual) => out.push(`${name(same[k])} is ${round(usual + by)} high, ${usual} in the others`));
        walk(items, same, known);
      }
    };
    for (const parent of parents) {
      const alike = new Map();
      for (const e of parent.children) if (seen(e)) alike.set(e.tagName + (e.classList[0] || ""), [...(alike.get(e.tagName + (e.classList[0] || "")) || []), e]);
      for (const items of alike.values()) {
        if (items.length < 3) continue;
        const text = items.map(firstText);
        if (text.every(Boolean) && items.every(e => e.children.length)) compare(text.map((b, i) => b.left - items[i].getBoundingClientRect().left),
          (i, by, usual) => out.push(`the text in ${name(items[i])} starts ${round(usual + by)} from its left, ${usual} in the others`));
        walk(items, items, items.map(() => 0));
      }
    }
    return out;
  };

  const centred = things => things.flatMap(e => {
    if (!/^(BUTTON|A)$/.test(e.tagName) && e.getAttribute("role") !== "button") return [];
    if (!drawn(e)) return [];
    const range = document.createRange(); range.selectNodeContents(e);
    const inner = range.getBoundingClientRect(), outer = e.getBoundingClientRect();
    if (!inner.width || inner.width > outer.width) return [];
    const x = round((inner.left + inner.right - outer.left - outer.right) / 2), y = round((inner.top + inner.bottom - outer.top - outer.bottom) / 2);
    const off = [Math.abs(x) >= 0.75 && Math.abs(x) <= 6 && `${Math.abs(x)} to the ${x > 0 ? "right" : "left"}`,
      Math.abs(y) >= 0.75 && Math.abs(y) <= 6 && `${Math.abs(y)} too ${y > 0 ? "low" : "high"}`].filter(Boolean);
    return off.length ? [`${name(e)}: what is inside sits ${off.join(" and ")}`] : [];
  });

  const corners = things => things.flatMap(e => {
    const s = getComputedStyle(e), inner = parseFloat(s.borderTopLeftRadius), r = e.getBoundingClientRect();
    if (!inner || !drawn(e)) return [];
    const outer = e.parentElement?.closest("*"); if (!outer || !drawn(outer)) return [];
    const round0 = parseFloat(getComputedStyle(outer).borderTopLeftRadius), o = outer.getBoundingClientRect();
    const gap = Math.max(r.left - o.left, r.top - o.top), even = Math.abs((r.left - o.left) - (r.top - o.top)) < 1;
    if (!round0 || !even || gap > round0 || inner >= r.height / 2) return [];
    const fit = Math.max(0, round(round0 - gap));
    return Math.abs(inner - fit) > 1 ? [`${name(e)}: ${inner} inside ${round0} with ${round(gap)} between them, ${fit} would run parallel`] : [];
  });

  const colour = text => (text.match(/[\d.]+/g) || []).map(Number);
  const values = things => {
    const counts = { "text size": new Map(), "corner": new Map(), "colour": new Map() };
    const add = (kind, value, e) => { const m = counts[kind]; if (!m.has(value)) m.set(value, []); if (!m.get(value).includes(e)) m.get(value).push(e); };
    for (const e of things) {
      const s = getComputedStyle(e);
      if (hasText(e)) { add("text size", round(parseFloat(s.fontSize)), e); add("colour", s.color, e); }
      if (drawn(e)) {
        const outer = e.parentElement, inner = parseFloat(s.borderTopLeftRadius), gap = outer ? e.getBoundingClientRect().left - outer.getBoundingClientRect().left : 0;
        const parallel = gap > 0 && drawn(outer) && Math.abs(parseFloat(getComputedStyle(outer).borderTopLeftRadius) - gap - inner) < 0.5;
        if (inner && !parallel) add("corner", round(parseFloat(s.borderTopLeftRadius)), e);
        if (!clear(s.backgroundColor)) add("colour", s.backgroundColor, e);
        if (parseFloat(s.borderTopWidth) && !clear(s.borderTopColor)) add("colour", s.borderTopColor, e);
      }
    }
    const near = [], used = [];
    for (const kind of ["text size", "corner"]) {
      const list = [...counts[kind]].sort((a, b) => a[0] - b[0]);
      if (list.length) used.push(`${kind}: ${list.map(([v, l]) => `${v} (${l.length})`).join(", ")}`);
      for (let i = 1; i < list.length; i++) if (list[i][0] - list[i - 1][0] <= 1)
        near.push(`${kind} ${list[i - 1][0]} (${list[i - 1][1].length}, ${name(list[i - 1][1][0])}) and ${list[i][0]} (${list[i][1].length}, ${name(list[i][1][0])})`);
    }
    const list = [...counts.colour];
    used.push(`colours: ${list.length}`);
    list.forEach(([a, x], i) => list.slice(i + 1).forEach(([b, y]) => {
      const [p, q] = [colour(a), colour(b)];
      if (p.length === q.length && p.length > 2 && (p[3] ?? 1) === (q[3] ?? 1) && Math.max(...[0, 1, 2].map(k => Math.abs(p[k] - q[k]))) <= 6)
        near.push(`colour ${a} (${x.length}, ${name(x[0])}) and ${b} (${y.length}, ${name(y[0])})`);
    }));
    return { near, used };
  };

  const cut = things => {
    const out = [], wide = document.documentElement;
    if (wide.scrollWidth > innerWidth) out.push(`the page is ${wide.scrollWidth - innerWidth} wider than the window`);
    for (const e of things) {
      const s = getComputedStyle(e);
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName)) continue;
      if (/hidden|clip/.test(s.overflowX) && e.scrollWidth > e.clientWidth + 1 && e.innerText?.trim()) out.push(`${name(e)}: ${e.scrollWidth - e.clientWidth} cut off at the side`);
      if (/hidden|clip/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 1 && e.innerText?.trim()) out.push(`${name(e)}: ${e.scrollHeight - e.clientHeight} cut off below`);
    }
    return out;
  };

  const images = things => things.filter(e => e.tagName === "IMG").flatMap(e => {
    if (!e.naturalWidth) return [`${name(e)} ${e.currentSrc.split("/").pop().slice(0, 40)}: did not load`];
    const r = e.getBoundingClientRect(), fit = getComputedStyle(e).objectFit, out = [];
    const bend = (r.width / r.height) / (e.naturalWidth / e.naturalHeight);
    if (fit === "fill" && Math.abs(bend - 1) > 0.01) out.push(`${name(e)}: ${bend > 1 ? "stretched wide" : "stretched tall"} by ${Math.round(Math.max(bend, 1 / bend) * 100 - 100)}%`);
    if (!/\.svg|image\/svg/.test(e.currentSrc) && r.width * devicePixelRatio > e.naturalWidth * 1.05) out.push(`${name(e)}: ${e.naturalWidth} px wide, shown on ${Math.round(r.width * devicePixelRatio)}, looks soft`);
    return out;
  });

  const blurred = things => things.filter(e => /^(svg|IMG|CANVAS)$/i.test(e.tagName) || parseFloat(getComputedStyle(e).borderTopWidth) > 0).flatMap(e => {
    const r = e.getBoundingClientRect(), off = v => { const p = v * devicePixelRatio; return Math.abs(p - Math.round(p)) > 0.1; };
    return off(r.left + scrollX) || off(r.top + scrollY) ? [`${name(e)} starts at ${round(r.left + scrollX)}, ${round(r.top + scrollY)}`] : [];
  });

  const words = () => {
    const text = document.body.innerText, out = [];
    const both = (a, b, what) => { if (a.test(text) && b.test(text)) out.push(what); };
    both(/\.\.\./, /…/, "three dots and the … sign are both used");
    both(/\w'\w/, /\w’\w/, "straight and curly apostrophes are both used");
    both(/"/, /[“”]/, "straight and curly quotation marks are both used");
    for (const e of all()) if (hasText(e) && /\S[  ]{2,}\S/.test([...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join("")) && /pre/.test(getComputedStyle(e).whiteSpace)) out.push(`${name(e)}: two spaces in a row`);
    return out;
  };

  const report = () => {
    const things = all(), boxes = things.filter(e => drawn(e) || hasText(e)).map(e => ({ e, r: inkBox(e) })).filter(x => x.r.width);
    const { gaps, sizes, lines } = rows(things), { near, used } = values(things);
    const out = [
      ...section("Edges that almost line up", [...edges(boxes, "left"), ...edges(boxes.filter(x => drawn(x.e)), "right")]),
      ...section("Uneven gaps", gaps), ...section("Different from its twins", twins(things)), ...section("Out of line in a row", lines), ...section("Almost the same size", sizes),
      ...section("Not in the middle", centred(things)), ...section("Corners inside corners", corners(things)),
      ...section("Almost the same value", near), ...section("Cut off", cut(things)), ...section("Pictures", images(things)),
      ...section("Between two pixels, may look blurred", blurred(things)), ...section("Words", words())];
    return [`${things.length} things at ${innerWidth} x ${innerHeight}, screen scale ${devicePixelRatio}. In use: ${used.join("; ")}.`,
      ...(out.length ? out : ["Nothing almost matches."])].join("\n");
  };

  const places = () => {
    const out = {};
    for (const e of all().filter(x => drawn(x) || hasText(x))) {
      const r = e.getBoundingClientRect(); let key = name(e).replace(/ ".*"$/, ""), n = 2;
      while (key in out) key = key.replace(/ \(\d+\)$/, "") + ` (${n++})`;
      out[key] = [r.left + scrollX, r.top + scrollY, r.width, r.height].map(round);
    }
    return out;
  };
  return { report, places };
})();
