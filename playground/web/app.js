// GainKart phone app. Talks to playground/app.py. No framework.
(() => {
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const rupee = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const store = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } },
                  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} } };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const state = { cfg: null, basket: store.get("gk.basket"), files: [], summary: store.get("gk.summary") };

  // ---------------------------------------------------------------- tabs
  function go(tab) {
    document.querySelectorAll(".screen").forEach((s) => (s.hidden = s.dataset.tab !== tab));
    document.querySelectorAll(".tabbar button").forEach((b) => b.classList.toggle("on", b.dataset.go === tab));
    if (tab === "offers") loadHistory();
  }
  document.querySelectorAll(".tabbar button").forEach((b) => b.addEventListener("click", () => go(b.dataset.go)));
  if (location.hash && ["#basket", "#agent", "#verdict", "#offers"].includes(location.hash)) go(location.hash.slice(1));

  // ---------------------------------------------------------------- basket
  function renderBasket(b) {
    const target = state.cfg?.profile?.protein_g_day_target || 140;
    $("#m-target").textContent = target;
    const box = $("#items"); box.innerHTML = "";
    if (!b) { $("#m-protein").textContent = "–"; $("#m-items").textContent = "–"; $("#m-source").textContent = "not made yet";
      box.append(el("div", "card muted", "Open <b>Your diet plan</b> and tap <b>Make my list</b>.")); return; }
    $("#m-protein").textContent = Math.round(b.protein_g_day || 0) + " g";
    $("#m-items").textContent = b.items.length;
    $("#m-source").textContent = { model: "your plan (Pehelwan)", sample: "sample list", given: "saved list" }[b.source] || b.source;
    const pct = Math.min(1, (b.protein_g_day || 0) / target);
    requestAnimationFrame(() => ($("#ring").style.strokeDashoffset = String(226 * (1 - pct))));
    b.items.forEach((it, i) => {
      const d = el("div", "item", `<span>${esc(it.name)}<small>${esc(it.qty)}</small></span><span class="p">${it.protein_g_week ? Math.round(it.protein_g_week) + " g protein" : ""}</span>`);
      d.style.animationDelay = i * 0.04 + "s"; box.append(d);
    });
  }
  $("#make-list").addEventListener("click", async () => {
    const btn = $("#make-list"); btn.disabled = true; btn.textContent = "Pehelwan is reading your plan…";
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
  function think(text) { $("#think").innerHTML = "<b>Pehelwan ›</b> " + esc(text); }
  function alertLine(text) { think(text); }

  $("#go").addEventListener("click", async () => {
    if (!state.files.length && !$("#sample").checked) { think("Add at least one screenshot, or tick 'Use sample carts'."); return; }
    renderSteps();
    const btn = $("#go"); btn.disabled = true; btn.textContent = "Dangal in progress…";
    const t0 = performance.now(); let running = true;
    (function tick() { if (!running) return; $("#timer").textContent = ((performance.now() - t0) / 1000).toFixed(1) + "s"; requestAnimationFrame(tick); })();
    const fd = new FormData();
    if (state.basket) fd.append("basket", JSON.stringify({ ...state.basket, source: "given" }));
    fd.append("sample", $("#sample").checked ? "true" : "false");
    state.files.forEach((f) => fd.append("files", f, f.name));
    try {
      const r = await fetch("/api/runs", { method: "POST", body: fd });
      const reader = r.body.getReader(); const dec = new TextDecoder(); let buf = "";
      for (;;) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i; while ((i = buf.indexOf("\n")) >= 0) { const line = buf.slice(0, i); buf = buf.slice(i + 1); if (line.trim()) await onEvent(JSON.parse(line)); }
      }
    } catch (e) { think("Lost the connection to the laptop: " + e.message); }
    running = false; btn.disabled = false; btn.textContent = "Start dangal again";
  });

  async function onEvent(ev) {
    if (ev.step === "run") {
      state.summary = ev.output; store.set("gk.summary", ev.output);
      renderVerdict(ev.output);
      if (ev.output.winner) setTimeout(() => go("verdict"), reduce ? 0 : 900);
      return;
    }
    const d = $("#step-" + ev.step); if (!d) return;
    d.className = "step " + ({ running: "run", done: "done", failed: "failed", skipped: "skipped" }[ev.status] || "");
    const em = $("#em-" + ev.step);
    if (ev.status === "running") { em.textContent = "working…"; think(stepHint(ev.step)); }
    if (ev.why?.length) { const say = ev.why.filter((w) => !w.startsWith("Note:")); em.textContent = say[0] || ev.why[0]; think(say[say.length - 1] || ev.why[0]); }
    if (ev.ms) $("#ms-" + ev.step).textContent = ev.ms < 1000 ? ev.ms + " ms" : (ev.ms / 1000).toFixed(1) + " s";
    if (!reduce && ev.status !== "running") await new Promise((r) => setTimeout(r, 450));   // let the eye follow
  }
  const stepHint = (s) => ({ basket: "Reading your diet plan…", read_carts: "Reading prices from your screenshots…",
    match: "Checking 200 g ×2 is the same as 400 g…", offers: "Applying your cards and the fees…",
    optimise: "Trying every 2-app split…", verdict: "Writing it in simple words…" }[s] || "Working…");

  // ---------------------------------------------------------------- verdict
  function countUp(node, to) {
    if (reduce) { node.textContent = rupee(to); return; }
    const t0 = performance.now();
    (function f(t) { const p = Math.min(1, (t - t0) / 1000); node.textContent = rupee(Math.round(to * (1 - Math.pow(1 - p, 3)))); if (p < 1) requestAnimationFrame(f); else node.textContent = rupee(to); })(t0);
  }
  function renderVerdict(s) {
    if (!s || !s.apps?.length) { $("#v-empty").hidden = false; $("#v-body").hidden = true; return; }
    $("#v-empty").hidden = true; $("#v-body").hidden = false;
    const w = s.apps.find((a) => a.app === s.winner);
    $("#v-title").textContent = w ? "Order on " + w.label : "No full cart";
    if (w) {
      $("#v-app").innerHTML = `<span class="dot" style="background:${esc(w.color)}"></span>${esc(w.label)}${w.card ? " · " + esc(w.card) : ""}`;
      countUp($("#v-total"), w.total);
      $("#v-saved").innerHTML = `You save <span class="num">${rupee(s.saved_vs_worst)}</span> vs ${esc(s.apps.find((a) => a.app === s.worst)?.label || "")}` +
        (s.rupees_per_10g_protein ? ` · <span class="num">${rupee(s.rupees_per_10g_protein)}</span> per 10 g protein` : "");
    }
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
    (w?.lines || []).forEach((l) => bill.append(el("div", l.amount < 0 ? "minus" : null, `<span>${esc(l.label)}</span><span>${l.amount < 0 ? "−" : ""}${rupee(Math.abs(l.amount))}</span>`)));
    if (w) bill.append(el("div", "tot", `<span>To pay</span><span>${rupee(w.total)}</span>`));
    const sp = $("#v-split");
    if (s.split && s.split.saving > 0) {
      sp.hidden = false;
      const names = s.split.bills.map((b) => state.cfg?.stores?.[b.app]?.label || b.app).join(" + ");
      sp.innerHTML = `<b>${s.split.recommended ? "Split recommended" : "Split checked"}:</b> ${esc(names)} = <span class="num">${rupee(s.split.total)}</span>, saves <span class="num">${rupee(s.split.saving)}</span> more.` +
        `<br><span class="muted">${s.split.bills.map((b) => `${esc(state.cfg?.stores?.[b.app]?.label || b.app)}: ${b.keys.length} items, ${rupee(b.total)}`).join(" · ")}</span>`;
    } else sp.hidden = true;
  }

  // ---------------------------------------------------------------- offers + history
  function renderOffers(cfg) {
    const mk = (list, box, sub) => {
      box.innerHTML = "";
      list.forEach((c) => {
        const row = el("div", "cc", `<div class="chip"></div><div>${esc(c.name)}<small>${esc(sub(c))}</small></div>`);
        const t = el("button", "toggle"); t.type = "button"; t.setAttribute("role", "switch"); t.setAttribute("aria-checked", String(!!c.active)); t.setAttribute("aria-label", c.name);
        t.onclick = async () => { const on = t.getAttribute("aria-checked") !== "true"; t.setAttribute("aria-checked", String(on));
          await fetch("/api/toggles", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ id: c.id, active: on }) }); };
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
      $("#hello").textContent = "GainKart · " + (state.cfg.backend === "fake" ? "model off" : "MuseGlimmer");
      $("#agent-sub").textContent = state.cfg.agent + " · in the akhada";
      renderOffers(state.cfg); renderSteps();
    } catch { think("Can't reach the laptop. Start it with `make playground`."); }
    renderBasket(state.basket); renderVerdict(state.summary);
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  })();
})();
