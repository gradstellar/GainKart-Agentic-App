// GainKart phone app. Talks to playground/app.py. No framework.
(() => {
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const rupee = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const store = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
                  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const state = { cfg: null, basket: store.get("gk.basket"), files: [], summary: store.get("gk.summary"),
    list: store.get("gk.list") || [], apps: store.get("gk.apps") };
  const listMode = () => state.cfg?.workflow === "ListParsingAgentWorkflow";

  // ---------------------------------------------------------------- helper: moods and one-liners
  document.querySelectorAll(".mascot").forEach((m) => (m.innerHTML = window.MASCOT));
  function mood(id, name, ms) {
    const m = $(id); m.className = "mascot " + name;
    clearTimeout(m._t); if (ms) m._t = setTimeout(() => (m.className = "mascot"), ms);
  }
  const pickOne = (a) => a[Math.floor(Math.random() * a.length)];
  function bubble(id, text) { const b = $(id); if (b.textContent === text) return; b.textContent = text; b.classList.remove("say"); void b.offsetWidth; b.classList.add("say"); }
  const QUIPS = ["Haggling politely…", "Judging that price…", "Comparing every gram…", "Reading the small print…", "Ignoring the shiny discount banner…",
    "Handling fee? For what handling?", "Looking behind the expensive ones…", "Asking for the best price, nicely…"];
  const FOOD = [[/egg|anda/, "🥚"], [/paneer|cheese|tofu/, "🧀"], [/milk|curd|dahi|yog|lassi/, "🥛"], [/bread|pav|bun|toast/, "🍞"], [/banana|kela/, "🍌"],
    [/chicken|meat|mutton/, "🍗"], [/fish|prawn/, "🐟"], [/rice|chawal/, "🍚"], [/oat|dal|lentil|soya|chana|rajma|cereal|muesli/, "🥣"], [/sweet potato|shakar/, "🍠"],
    [/potato|aloo/, "🥔"], [/onion|pyaz/, "🧅"], [/tomato|tamatar/, "🍅"], [/spinach|palak|lettuce|methi|leaf/, "🥬"], [/carrot|gajar/, "🥕"], [/apple/, "🍎"],
    [/mango|aam\b/, "🥭"], [/orange/, "🍊"], [/grape/, "🍇"], [/lemon|nimbu/, "🍋"], [/peanut|almond|badam|cashew|kaju|nut/, "🥜"], [/butter|ghee/, "🧈"], [/honey|shahad/, "🍯"],
    [/coffee/, "☕"], [/tea|chai/, "🍵"], [/water/, "💧"], [/atta|flour|maida/, "🌾"], [/chocolate|protein bar/, "🍫"], [/biscuit|cookie/, "🍪"], [/soap|shampoo|detergent/, "🧼"], [/oil|tel\b/, "🫒"]];
  const emoji = (text) => (FOOD.find(([re]) => re.test(text.toLowerCase())) || [0, "🛒"])[1];
  // ---------------------------------------------------------------- progress per app
  let laps = {};
  function setRace() {
    const box = $("#race"); box.hidden = !listMode(); box.innerHTML = ""; laps = {};
    if (!listMode()) return;
    state.apps.forEach((a) => {
      const s = state.cfg.stores[a] || {}, d = el("div", "lane", `${esc(s.label || a)}<span>ready</span><div class="tr"><i class="flag"></i><div class="fl"></div><div class="racer">${window.MASCOT.replaceAll("#D81E5B", esc(s.color || "#D81E5B"))}</div></div>`);
      d.style.setProperty("--c", s.color || ""); box.append(d); laps[a] = { d, n: 0 };
    });
  }
  function race(o) {
    const lap = laps[o.app]; if (!lap) return;
    const each = o.of / Object.keys(laps).length, note = lap.d.querySelector("span");
    if (["blocked", "login_needed", "wrong_location"].includes(o.item_status)) { lap.d.className = "lane out"; note.textContent = "sitting this one out"; return; }
    if (o.item_status !== "searching") lap.n++;
    lap.d.className = "lane " + (lap.n < each ? "go" : "home");
    note.textContent = lap.n < each ? `${lap.n} of ${each}` : "finished";
    lap.d.style.setProperty("--p", Math.min(1, lap.n / each));
  }

  // ---------------------------------------------------------------- tabs
  function go(tab) {
    document.querySelectorAll(".screen").forEach((s) => (s.hidden = s.dataset.tab !== tab));
    document.querySelectorAll(".tabbar button").forEach((b) => b.classList.toggle("on", b.dataset.go === tab));
    if (tab === "offers") loadHistory();
  }
  document.querySelectorAll(".tabbar button").forEach((b) => b.addEventListener("click", () => go(b.dataset.go)));
  const startTab = () => { if (location.hash && ["#basket", "#agent", "#verdict", "#offers"].includes(location.hash)) go(location.hash.slice(1)); else if (listMode()) go("list"); };

  // ---------------------------------------------------------------- my list (typed)
  function addLines(text) {
    const lines = text.split(/[\n;]|,(?!\d{3}\b)/).map((l) => l.trim()).filter(Boolean);
    if (!lines.length) return;
    state.list.push(...lines); store.set("gk.list", state.list); renderList(lines.length); mood("#m-list", "nod", 420);
  }
  function renderList(fresh = 0) {
    $("#l-count").textContent = state.list.length + (state.list.length === 1 ? " item" : " items");
    const box = $("#l-items"); box.innerHTML = "";
    state.list.forEach((line, i) => {
      const d = el("div", "item", `<span class="em" aria-hidden="true">${emoji(line)}</span><span>${esc(line)}${/\d|dozen|half|quarter/i.test(line) ? "" : "<small>no size given, so I'll match packs</small>"}</span>`);
      const x = el("button", "x", "✕"); x.type = "button"; x.setAttribute("aria-label", "Remove " + line);
      const drop = () => { state.list.splice(i, 1); store.set("gk.list", state.list); renderList(); };
      x.onclick = () => { box.querySelectorAll(".x").forEach((b) => (b.disabled = true)); if (reduce) return drop(); d.classList.add("bye"); setTimeout(drop, 210); };
      if (i >= state.list.length - fresh) { d.classList.add("new"); d.style.animationDelay = Math.min(i - state.list.length + fresh, 8) * 0.06 + "s"; }
      d.append(x); box.append(d);
    });
    if (!state.list.length) box.append(el("div", "empty", "Empty for now. Start with whatever you're out of."));
    $("#l-go").disabled = !state.list.length || !state.apps?.length;
  }
  function renderApps() {
    const live = state.cfg.live;
    state.apps = (state.apps || live.default_apps).filter((a) => live.apps.includes(a));
    const box = $("#l-apps"); box.innerHTML = "";
    live.apps.forEach((a) => {
      const s = state.cfg.stores[a] || {};
      const t = el("button", "appchip", `<span class="dot" style="background:${esc(s.color)}"></span>${esc(s.label || a)}`);
      t.type = "button"; t.style.setProperty("--c", s.color || ""); t.setAttribute("role", "switch"); t.setAttribute("aria-checked", String(state.apps.includes(a)));
      t.onclick = () => { const on = !state.apps.includes(a); state.apps = on ? [...state.apps, a] : state.apps.filter((x) => x !== a);
        store.set("gk.apps", state.apps); t.setAttribute("aria-checked", String(on)); notes(); renderList(); };
      box.append(t);
    });
    const notes = () => { $("#l-notes").innerHTML = live.apps.filter((a) => state.apps.includes(a) && live.app_notes?.[a])
      .map((a) => `<div>${esc(state.cfg.stores[a]?.label || a)}: ${esc(live.app_notes[a])}</div>`).join(""); };
    notes();
  }
  $("#l-form").addEventListener("submit", (e) => { e.preventDefault(); addLines($("#l-input").value); $("#l-input").value = ""; $("#l-input").focus(); });
  $("#l-input").addEventListener("paste", (e) => {
    const text = e.clipboardData.getData("text"); if (!text.includes("\n")) return;
    e.preventDefault(); addLines(text);
  });
  $("#l-go").addEventListener("click", () => { go("agent"); if (!$("#go").disabled) $("#go").click(); });
  function setMode() {
    const on = listMode();
    document.querySelector('[data-go="list"]').hidden = !on;
    document.querySelector('[data-go="basket"]').hidden = on;
    $("#upload").hidden = on;
    if (on) { think("Give me a list and I'll find the cheapest place to buy it."); renderApps(); renderList(); setRace(); }
  }

  // ---------------------------------------------------------------- basket
  function renderBasket(b) {
    const target = state.cfg?.profile?.protein_g_day_target || 140;
    $("#m-target").textContent = target;
    const box = $("#items"); box.innerHTML = "";
    if (!b) { $("#m-protein").textContent = "–"; $("#m-items").textContent = "–"; $("#m-source").textContent = "not made yet";
      box.append(el("div", "card muted", "Open <b>Your diet plan</b> and tap <b>Make my list</b>.")); return; }
    $("#m-protein").textContent = Math.round(b.protein_g_day || 0) + " g";
    $("#m-items").textContent = b.items.length;
    $("#m-source").textContent = { model: "your plan", sample: "sample list", given: "saved list" }[b.source] || b.source;
    const pct = Math.min(1, (b.protein_g_day || 0) / target);
    requestAnimationFrame(() => ($("#ring").style.strokeDashoffset = String(226 * (1 - pct))));
    b.items.forEach((it, i) => {
      const d = el("div", "item", `<span>${esc(it.name)}<small>${esc(it.qty)}</small></span><span class="p">${it.protein_g_week ? Math.round(it.protein_g_week) + " g protein" : ""}</span>`);
      d.style.animationDelay = i * 0.04 + "s"; box.append(d);
    });
  }
  $("#make-list").addEventListener("click", async () => {
    const btn = $("#make-list"); btn.disabled = true; btn.textContent = "Reading your plan…";
    try {
      const r = await fetch("/api/basket", { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ plan_text: $("#plan").value }) });
      const j = await r.json();
      state.basket = j.basket; store.set("gk.basket", j.basket); renderBasket(j.basket);
      $("#plan-box").open = false;
    } catch (e) { alertLine("Could not reach the laptop. Is `make playground` running?"); }
    btn.disabled = false; btn.textContent = "Make my list from this plan";
  });
  $("#to-agent").addEventListener("click", () => go("agent"));

  // ---------------------------------------------------------------- screenshots
  $("#files").addEventListener("change", (e) => { state.files.push(...e.target.files); e.target.value = ""; renderThumbs(); });
  function renderThumbs() {
    const t = $("#thumbs"); t.innerHTML = "";
    state.files.forEach((f, i) => {
      const fig = el("figure"); const img = el("img"); img.alt = f.name; img.src = URL.createObjectURL(f);
      const x = el("button", null, "✕"); x.type = "button"; x.setAttribute("aria-label", "Remove " + f.name);
      x.onclick = () => { state.files.splice(i, 1); renderThumbs(); };
      fig.append(img, x); t.append(fig);
    });
    if (state.files.length) $("#sample").checked = false;
  }

  // ---------------------------------------------------------------- the run
  function renderSteps() {
    const box = $("#steps"); box.innerHTML = "";
    (state.cfg?.steps || []).forEach((s) => {
      const d = el("div", "step wait", `<div class="st"></div><div><b>${esc(s.title)}</b><em id="em-${s.name}">${s.enabled === false ? "turned off" : "waiting"}</em></div><span class="ms" id="ms-${s.name}"></span>`);
      d.id = "step-" + s.name; box.append(d);
    });
  }
  function think(text) { bubble("#think", text); }
  function alertLine(text) { think(text); }

  $("#go").addEventListener("click", async () => {
    if (listMode()) {
      if (!state.list.length) { think("Your list is empty. Add items on the My list tab."); return; }
      if (!state.apps.length) { think("Pick at least one app on the My list tab."); return; }
    } else if (!state.files.length && !$("#sample").checked) { think("Add at least one screenshot, or tick 'Use sample carts'."); return; }
    renderSteps(); setRace(); mood("#m-agent", "run"); let ok = false;
    const btn = $("#go"); btn.disabled = true; btn.textContent = "Hunting…";
    const t0 = performance.now(); let running = true;
    (function tick() { if (!running) return; $("#timer").textContent = ((performance.now() - t0) / 1000).toFixed(1) + "s"; requestAnimationFrame(tick); })();
    const fd = new FormData();
    if (listMode()) { fd.append("list_text", state.list.join("\n")); fd.append("apps", state.apps.join(",")); }
    else if (state.basket) fd.append("basket", JSON.stringify({ ...state.basket, source: "given" }));
    fd.append("sample", !listMode() && $("#sample").checked ? "true" : "false");
    if (!listMode()) state.files.forEach((f) => fd.append("files", f, f.name));
    try {
      const r = await fetch("/api/runs", { method: "POST", body: fd });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "error " + r.status);
      const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = "";
      for (;;) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i; while ((i = buf.indexOf("\n")) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); if (line.trim()) { const ev = JSON.parse(line); await onEvent(ev); if (ev.step === "run") ok = !!ev.output.apps.length; } }
      }
    } catch (e) { think("The run stopped: " + e.message); }
    document.querySelectorAll(".lane.go").forEach((r) => r.classList.remove("go"));
    mood("#m-agent", ok ? "champ" : "sad", ok ? 4000 : 0);
    running = false; btn.disabled = false; btn.textContent = "Check again";
  });

  async function onEvent(ev) {
    if (ev.step === "run") {
      state.summary = ev.output; store.set("gk.summary", ev.output);
      store.set("gk.stale", false); if (!ev.output.apps.length) { renderVerdict(ev.output); return; }
      setTimeout(() => { go("verdict"); renderVerdict(ev.output); mood("#m-win", "champ", 700); }, reduce ? 0 : 900);
      return;
    }
    const d = $("#step-" + ev.step); if (!d) return;
    if (ev.status === "progress") { $("#em-" + ev.step).textContent = `${ev.output.done} of ${ev.output.of} searches done`; race(ev.output);
      if (ev.output.item_status === "searching") think(`${ev.why[0]}. ${pickOne(QUIPS)}`); return; }
    d.className = "step " + ({ running: "run", done: "done", failed: "failed", skipped: "skipped" }[ev.status] || "");
    const em = $("#em-" + ev.step);
    if (ev.status === "running") { em.textContent = "working…"; think(stepHint(ev.step)); }
    if (ev.why?.length) { const say = ev.why.filter((w) => !w.startsWith("Note:")); const last = say[say.length - 1] || ev.why[0]; em.textContent = ev.status === "failed" ? last : ev.step === "live_prices" ? say.join(" ") : say[0] || ev.why[0]; think(last); }
    if (ev.ms) $("#ms-" + ev.step).textContent = ev.ms < 1000 ? ev.ms + " ms" : (ev.ms / 1000).toFixed(1) + " s";
    if (!reduce && ev.status !== "running") await new Promise((r) => setTimeout(r, 450));   // let the eye follow
  }
  const stepHint = (s) => ({ parse_list: "Reading your list…", live_prices: "Opening the apps. This takes about 8 seconds an item…", basket: "Reading your diet plan…", read_carts: "Reading prices from your screenshots…",
    match: "Checking 200 g ×2 is the same as 400 g…", offers: "Applying your cards and the fees…",
    optimise: "Trying every 2-app split…", verdict: "Adding it all up…" }[s] || "Working…");

  // ---------------------------------------------------------------- verdict
  function countUp(node, to) {
    if (reduce) { node.textContent = rupee(to); return; }
    const t0 = performance.now();
    (function f(t) { const p = Math.min(1, (t - t0) / 1000); node.textContent = rupee(Math.round(to * (1 - Math.pow(1 - p, 3)))); if (p < 1) requestAnimationFrame(f); else node.textContent = rupee(to); })(t0);
  }
  function renderVerdict(s) {
    if (!s || !s.apps?.length) { $("#v-empty").hidden = false; $("#v-body").hidden = true; return; }
    $("#v-empty").hidden = true; $("#v-body").hidden = false; $("#v-stale").hidden = !store.get("gk.stale");
    const label = (a) => s.apps.find((x) => x.app === a)?.label || state.cfg?.stores?.[a]?.label || a;
    const split = s.split?.recommended ? s.split : null;
    const w = s.apps.find((a) => a.app === s.winner) || (split ? null : s.apps[0]);
    $("#v-title").textContent = split ? "Split: " + split.bills.map((b) => label(b.app)).join(" + ") : s.winner ? "Order on " + w.label : w.label + " comes closest";
    if (split) {
      $("#v-app").textContent = split.bills.map((b) => `${label(b.app)} ${rupee(b.total)}`).join(" + ");
      countUp($("#v-total"), split.total);
      $("#v-saved").textContent = split.saving ? `You save ${rupee(split.saving)} vs ${label(s.winner)} alone` : "No single app has the whole list";
    } else {
      $("#v-app").innerHTML = `<span class="dot" style="background:${esc(w.color)}"></span>${esc(w.label)}${w.card ? " · " + esc(w.card) : ""}`;
      countUp($("#v-total"), w.total);
      if (!s.winner) $("#v-saved").textContent = `${w.missing.length} item(s) missing`;
      else if (s.worst === s.winner) $("#v-saved").textContent = "The only app with the whole list";
      else $("#v-saved").innerHTML = `You save <span class="num">${rupee(s.saved_vs_worst)}</span> vs ${esc(s.apps.find((a) => a.app === s.worst)?.label || "")}` +
        (s.rupees_per_10g_protein ? ` · <span class="num">${rupee(s.rupees_per_10g_protein)}</span> per 10 g protein` : "");
    }
    $("#v-win").style.setProperty("--c", split ? "" : w.color || "");
    $("#v-say").textContent = s.verdict || "";
    const max = Math.max(...s.apps.map((a) => a.total));
    const bars = $("#v-bars"); bars.innerHTML = "";
    s.apps.forEach((a, i) => {
      const row = el("div", "bar" + (a.missing.length ? " miss" : ""),
        `<span><span class="dot" style="background:${esc(a.color)}"></span>${esc(a.label)}</span><div class="tr"><div class="fl" style="background:${esc(a.color)}"></div></div><span class="v">${rupee(a.total)}${a.missing.length ? "*" : ""}</span>`);
      bars.append(row);
      setTimeout(() => (row.querySelector(".fl").style.width = (a.total / max) * 100 + "%"), 60 + i * 120);
    });
    if (s.apps.some((a) => a.missing.length)) bars.append(el("small", "muted", "* missing some items, so not comparable"));
    const why = $("#v-why"); why.innerHTML = "";
    (s.why || []).forEach((t) => why.append(el("div", null, `<span>${esc(t)}</span>`)));
    (w?.why || []).filter((t) => !/screenshot/.test(t)).forEach((t) => why.append(el("div", null, `<span>${esc(t)}</span>`)));
    const bill = $("#v-bill"); bill.innerHTML = "";
    (split ? split.bills : [w]).forEach((b) => {
      if (split) bill.append(el("div", null, `<b>${esc(label(b.app))}</b>`));
      b.lines.forEach((l) => bill.append(el("div", l.amount < 0 ? "minus" : null, `<span>${esc(l.label)}</span><span>${l.amount < 0 ? "−" : ""}${rupee(Math.abs(l.amount))}</span>`)));
    });
    bill.append(el("div", "tot", `<span>To pay</span><span>${rupee(split ? split.total : w.total)}</span>`));
    const sp = $("#v-split");
    if (s.split && (s.split.saving > 0 || split)) {
      sp.hidden = false;
      const names = s.split.bills.map((b) => state.cfg?.stores?.[b.app]?.label || b.app).join(" + ");
      sp.innerHTML = `<b>${s.split.recommended ? "Split recommended" : "Split checked"}:</b> ${esc(names)} = <span class="num">${rupee(s.split.total)}</span>${s.split.saving > 0 ? `, saves <span class="num">${rupee(s.split.saving)}</span> more` : ""}.` +
        `<br><span class="muted">${s.split.bills.map((b) => `${esc(state.cfg?.stores?.[b.app]?.label || b.app)}: ${b.keys.length} items, ${rupee(b.total)}`).join(" · ")}</span>`;
    } else sp.hidden = true;
    renderPicks(s, split, w);
  }
  const PICK_STATUS = { no_match: "no matching product", no_results: "not found", out_of_stock: "out of stock", login_needed: "needs login on the laptop", blocked: "blocked the check", wrong_location: "searched the wrong place", error: "could not check" };
  function renderPicks(s, split, w) {
    $("#v-picks-box").hidden = !s.picks?.length;
    const box = $("#v-picks"); box.innerHTML = "";
    (s.picks || []).forEach((p) => {
      const buyAt = split ? split.bills.find((b) => b.keys.includes(p.key))?.app : w?.app;
      const card = el("div", "pick", `<b><span aria-hidden="true">${emoji(p.name)}</span> ${esc(p.name)} <small>${esc(p.assumed ? `${p.assumed} (you gave no size)` : p.qty)}</small></b>`);
      Object.entries(p.apps).forEach(([a, c]) => {
        const text = c.used ? `${esc(label2(a))}: ${c.packs > 1 ? c.packs + " × " : ""}${esc(c.name)}${c.pack ? " (" + esc(c.pack) + ")" : ""}` : `${esc(label2(a))}: ${esc(PICK_STATUS[c.status] || "left out")}`;
        card.append(el("div", "opt" + (c.used && a === buyAt ? " best" : ""), `<span>${text}</span><span class="num">${c.used ? rupee(c.cost) : "–"}</span>`));
      });
      if (Object.values(p.apps).some((c) => c.check)) card.append(el("div", "warn", "Pack sizes could not be compared. Check this one."));
      box.append(card);
    });
  }
  const label2 = (a) => state.cfg?.stores?.[a]?.label || a;

  // ---------------------------------------------------------------- offers + history
  function renderOffers(cfg) {
    const mk = (list, box, sub) => {
      box.innerHTML = "";
      list.forEach((c) => {
        const row = el("div", "cc", `<div class="chip"></div><div>${esc(c.name)}<small>${esc(sub(c))}</small></div>`);
        const t = el("button", "toggle"); t.type = "button"; t.setAttribute("role", "switch"); t.setAttribute("aria-checked", String(!!c.active)); t.setAttribute("aria-label", c.name);
        t.onclick = async () => { const on = t.getAttribute("aria-checked") !== "true"; t.setAttribute("aria-checked", String(on));
          await fetch("/api/toggles", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ id: c.id, active: on }) });
          if (state.summary) { store.set("gk.stale", true); $("#v-stale").hidden = false; } };
        row.append(t); box.append(row);
      });
    };
    const label = (a) => (a === "any" ? "any app" : cfg.stores[a]?.label || a);
    mk(cfg.cards, $("#cards"), (c) => c.offers.map((o) => `${o.kind === "cashback" ? "cashback " : ""}${o.percent ?? ""}${o.flat ? "₹" + o.flat : "%"} on ${label(o.app)}` +
      (o.cap ? `, up to ₹${o.cap}` : "") + (o.min_order ? `, min ₹${o.min_order}` : "") + (o.days ? `, ${o.days.join("/")}` : "")).join(" · "));
    mk(cfg.passes, $("#passes"), (p) => `${label(p.app)}: no ${p.waives.join(" or ").replace("_", " ")} fee`);
    const fees = $("#fees"); fees.innerHTML = "";
    Object.entries(cfg.stores).forEach(([k, s]) => fees.append(el("div", "cc",
      `<span class="dot" style="background:${esc(s.color)}"></span><div>${esc(s.label)}<small>handling ₹${s.handling_fee} · delivery ₹${s.delivery_fee} under ₹${s.free_delivery_above} · small cart ₹${s.small_cart_fee} under ₹${s.small_cart_below}</small></div>`)));
  }
  async function loadHistory() {
    try {
      const rows = await (await fetch("/api/runs")).json(); const box = $("#history"); box.innerHTML = "";
      if (!rows.length) box.append(el("div", "card muted", "No runs yet."));
      rows.slice(0, 8).forEach((r) => box.append(el("div", "cc", `<div>${esc(r.winner || "no winner")}<small>${esc(r.run_id)}</small></div><span class="r">${r.total ? rupee(r.total) : ""}</span>`)));
    } catch {}
  }

  // ---------------------------------------------------------------- start
  (async () => {
    try {
      state.cfg = await (await fetch("/api/config")).json();
      $("#plan").value = state.cfg.diet_plan;
      $("#hello").textContent = "GainKart · " + (state.cfg.backend !== "glimmer" ? "model off" : "MuseGlimmer");
      $("#agent-sub").textContent = state.cfg.agent + ", your bargain hunter";
      renderOffers(state.cfg); renderSteps(); setMode();
    } catch { think("Can't reach the laptop. Start it with `make playground`."); }
    renderBasket(state.basket); renderVerdict(state.summary); startTab();
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  })();
})();
