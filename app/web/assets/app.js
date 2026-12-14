// Sam's CRM: requests inbox, pipeline, chats, follow-ups, boats, settings, and the bell.
import { $, $$, api, esc, money, num, state, toast, ago, when, sampleChip, head, drawer, closeDrawer, press } from "./core.js";

const ICON = {
  dashboard: "M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-3H4zM14 7h6V4h-6z", requests: "M4 6h16v12H4zM4 7l8 6 8-6", pipeline: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z",
  chats: "M4 20l1.5-4.5A8 8 0 1 1 9 19zM9 10c0 3 2 5 5 5", followups: "M12 7v5l3 2M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18z",
  boats: "M3 17l2 3h14l2-3zM5 17V9l7-5v13M12 8l6 6h-6", settings: "M4 7h10M18 7h2M4 12h4M12 12h8M4 17h12M20 17h0M16 5v4M10 10v4M18 15v4", site: "M14 5h5v5M19 5l-8 8M11 6H6v12h12v-5",
};
const PAGES = [["dashboard", "Dashboard"], ["requests", "Requests"], ["pipeline", "Pipeline"], ["chats", "Chats"], ["followups", "Follow-ups"], ["boats", "Boats"], ["settings", "Settings"]];
const DRAW = { dashboard, requests, pipeline, chats, followups, boats, settings };
const STAGE_CHIP = { new: "cold", waiting: "warm", confirmed: "gold", deposit_paid: "good", done: "", lost: "bad" };
const STAGE_NAMES = { new: "New", waiting: "Waiting for owner", confirmed: "Confirmed", deposit_paid: "Deposit paid", done: "Done", lost: "Lost" };
const TRIP = { party: "Party", family: "Family", fishing: "Fishing", sunset: "Sunset", other: "Other" };
const main = $("#main");
let page = "dashboard";

function go(name, arg) {
  page = DRAW[name] ? name : "dashboard";
  history.replaceState(null, "", `?page=${page}`);
  $$("#nav button").forEach((b) => b.classList.toggle("on", b.dataset.page === page));
  $("#nav").classList.remove("open"); $("#shade").hidden = true; $("#notes").hidden = true;
  closeDrawer();
  main.innerHTML = '<p class="muted">Loading...</p>';
  window.scrollTo(0, 0);
  DRAW[page](main, arg).catch((e) => { main.innerHTML = `<p class="say bad">${esc(e.message)}</p>`; });
}
const redraw = () => DRAW[page](main).catch(() => {});
const stageChip = (x) => `<span class="chip ${STAGE_CHIP[x.stage] || ""}">${esc(x.stage_name)}</span>`;
const hours = (h) => (h ? `${Number(h)} h` : "");

// ------------------------------------------------------------------ one request: the card, its buttons, the drawer
const field = (label, value) => `<div><dt>${label}</dt><dd class="${value ? "" : "none"}">${esc(value || "not yet")}</dd></div>`;
function buttons(x) {
  const need = x.boat ? "" : 'disabled title="Choose a boat first (press Open)"';
  if (x.stage === "new" || x.stage === "waiting") {
    return `<button class="btn yes" data-act="confirmed" data-id="${x.id}" ${need}>Confirmed with owner</button>
      <button class="btn no" data-act="not_available" data-id="${x.id}" ${need}>Not available, suggest another boat</button>
      <div class="row">${x.stage === "new" ? `<button class="btn small" data-act="asked" data-id="${x.id}">I asked the owner</button>` : ""}<button class="btn small" data-open="${x.id}">Open</button></div>`;
  }
  if (x.stage === "confirmed") {
    return `<button class="btn pay" data-act="deposit" data-id="${x.id}">Deposit received</button>
      <div class="row"><button class="btn small" data-act="reminder" data-id="${x.id}">Send deposit reminder</button><button class="btn small" data-open="${x.id}">Open</button></div>`;
  }
  if (x.stage === "deposit_paid") return `<div class="row"><button class="btn small" data-act="done" data-id="${x.id}">Trip done</button><button class="btn small" data-open="${x.id}">Open</button></div>`;
  return `<div class="row"><button class="btn small" data-open="${x.id}">Open</button></div>`;
}
function reqCard(x) {
  return `<article class="req">
    <div class="req-top">${x.boat_photo ? `<img src="${esc(x.boat_photo)}" alt="">` : ""}<div class="who"><b>${esc(x.name || "No name yet")}</b>
      <span class="muted small">${esc(x.ref)} · ${esc(x.source)} · ${esc(ago(x.at))}</span>
      <div class="row" style="margin-top:6px;gap:5px">${stageChip(x)}${sampleChip(x.sample)}${x.lang === "ar" ? '<span class="chip">Arabic</span>' : ""}</div></div></div>
    <dl>${field("People", x.people ? String(x.people) : "")}${field("Date", x.day_words)}${field("Start time", x.start)}${field("Hours", hours(x.hours))}
      ${field("Boat", x.boat_name)}${field("Trip type", TRIP[x.trip] || "")}${field("Food", x.food)}${field("Phone", x.phone)}</dl>
    <div class="money"><div><span>Estimated price</span><b>${x.price ? money(x.price) : "—"}</b></div><div><span>Deposit (50%)</span><b>${x.deposit ? money(x.deposit) : "—"}</b></div></div>
    ${x.price_note ? `<p class="muted small" style="margin:-4px 14px 12px">${esc(x.price_note)}</p>` : ""}
    <div class="acts">${buttons(x)}</div></article>`;
}
const ACT_SAY = { confirmed: "The AI told the customer the boat is available and asked for the deposit.", not_available: "The AI said sorry and offered other boats.",
  deposit: "The AI thanked the customer: booking confirmed.", reminder: "Deposit reminder sent.", followup: "Follow-up sent.", asked: "Moved to Waiting for owner.", done: "Marked as done.", lost: "Marked as lost.", new: "Moved back to New." };
async function act(btn, id, action, after) {
  await press(btn, async () => {
    const x = await api(`/api/requests/${id}/action`, { action });
    toast(ACT_SAY[action] || "Done.");
    if (after) after(x); else redraw();
    pollBell();
  });
}
function wire(el, after) {
  $$("[data-act]", el).forEach((b) => b.addEventListener("click", () => act(b, b.dataset.id, b.dataset.act, after)));
  $$("[data-open]", el).forEach((b) => b.addEventListener("click", () => openReq(b.dataset.open)));
}
const bubble = (m) => (m.kind === "boats" && m.data ? `<div class="msg">${m.data.boats.map((b) => `Photo card: ${esc(b.name)} (${esc(b.price_text)})`).join("<br>")}</div>`
  : `<div class="msg ${m.role === "customer" ? "customer" : m.role === "team" ? "team" : ""} ${m.kind === "notice" ? "notice" : ""}" dir="auto">${esc(m.text)}<small>${m.role === "customer" ? "Customer" : m.role === "team" ? "Sam" : "AI"}${m.why ? ` · ${esc(m.why.replace("_", " "))}` : ""} · ${esc(when(m.at))}</small></div>`);

let fleetCache = null;
async function openReq(id) {
  const [x, fleet] = await Promise.all([api(`/api/requests/${id}`), fleetCache || api("/api/fleet")]);
  fleetCache = fleet;
  showReq(x);
}
function showReq(x) {
  const opt = (v, t, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(t)}</option>`;
  const box = drawer(`<p class="muted small" style="letter-spacing:.08em">${esc(x.ref)}</p><h2>${esc(x.name || "No name yet")}</h2><p class="muted">${esc(x.phone || "No phone yet")} · ${esc(x.source)} · ${stageChip(x)} ${sampleChip(x.sample)}</p>
    <div class="stack" style="margin-top:14px">
    <div id="d-card">${reqCard(x)}</div>
    ${x.missing.length ? `<p class="say">The AI still has to ask: ${esc(x.missing.join(", "))}.</p>` : ""}
    <details class="card"><summary><b>Change the details</b></summary><form id="d-edit" class="form" style="margin-top:12px">
      <label>Name<input name="name" value="${esc(x.name)}"></label><label>Phone<input name="phone" value="${esc(x.phone)}"></label>
      <label>People<input name="people" type="number" min="0" max="500" value="${x.people || ""}"></label><label>Date<input name="day" type="date" value="${esc(x.day)}"></label>
      <label>Start time<input name="start" type="time" value="${esc(x.start)}"></label><label>Hours<input name="hours" type="number" min="0" max="48" step="0.5" value="${x.hours || ""}"></label>
      <label>Boat<select name="boat">${opt("", "Not chosen", x.boat)}${fleetCache.boats.map((b) => opt(b.slug, `${b.name} (up to ${b.guests})`, x.boat)).join("")}</select></label>
      <label>Route<select name="area">${opt("", "Not set", x.area)}${opt("corniche", "Corniche / Lulu", x.area)}${opt("islands", "Islands", x.area)}</select></label>
      <label>Trip type<select name="trip">${opt("", "Not set", x.trip)}${Object.entries(TRIP).map(([k, t]) => opt(k, t, x.trip)).join("")}</select></label>
      <label>Food<input name="food" value="${esc(x.food)}" placeholder="No food, Live BBQ..."></label>
      <button class="btn primary">Save</button></form></details>
    <div class="card"><h3>Chat with the customer</h3><div class="thread" id="d-thread" style="margin-top:10px">${x.messages.map(bubble).join("") || '<p class="muted small">No messages. This request came from the enquiry form.</p>'}</div>
      <form id="d-say" class="row" style="margin-top:10px"><input name="text" placeholder="Write to the customer yourself" maxlength="800" style="flex:1;margin:0" dir="auto"><button class="btn">Send</button></form></div>
    <div class="card"><h3>More</h3><label style="margin-top:10px">Move to another step (no message is sent)<select id="d-stage">${Object.entries(STAGE_NAMES).map(([k, t]) => `<option value="${k}" ${k === x.stage ? "selected" : ""}>${t}</option>`).join("")}</select></label><div class="row" style="margin-top:10px">
      ${x.stage === "new" && x.followups < 2 ? `<button class="btn small" data-act="followup" data-id="${x.id}">Send follow-up ${x.followups + 1} now</button>` : ""}
      ${x.stage !== "lost" ? `<button class="btn small" data-act="lost" data-id="${x.id}">Mark as lost</button>` : `<button class="btn small" data-act="new" data-id="${x.id}">Reopen</button>`}
      ${x.stage === "deposit_paid" ? "" : `<button class="btn small" data-act="done" data-id="${x.id}">Mark as done</button>`}</div></div>
    <div class="card"><h3>History</h3><div class="history" style="margin-top:8px">${x.events.map((ev) => `<div><time>${esc(when(ev.at))}</time>${esc(ev.text)}</div>`).join("") || '<p class="muted small">Nothing yet.</p>'}</div></div></div>`);
  const again = (y) => { showReq(y); redraw(); };
  wire(box, again);
  $$("[data-open]", box).forEach((b) => b.remove());
  const t = $("#d-thread"); t.scrollTop = t.scrollHeight;
  $("#d-stage").addEventListener("change", async (ev) => { try { await api(`/api/requests/${x.id}/stage`, { stage: ev.target.value }); toast("Moved. No message was sent."); again(await api(`/api/requests/${x.id}`)); } catch (e) { toast(e.message); } });
  $("#d-edit").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const f = Object.fromEntries(new FormData(ev.target));
    press($("button", ev.target), async () => { again(await api(`/api/requests/${x.id}/edit`, { ...f, people: Number(f.people || 0), hours: Number(f.hours || 0) })); toast("Saved. The price is updated."); });
  });
  $("#d-say").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = ev.target.text.value.trim();
    if (text) press($("button", ev.target), async () => again(await api(`/api/requests/${x.id}/say`, { text })));
  });
}

// ------------------------------------------------------------------ dashboard
const TILE = { inbox: "M4 6h16v12H4zM4 7l8 6 8-6", check: "M5 12l5 5 9-10", clock: "M12 7v5l3 2M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18z", coin: "M12 3v18M16 7H10a2.5 2.5 0 0 0 0 5h4a2.5 2.5 0 0 1 0 5H8",
  phone: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A15 15 0 0 1 4 5a1 1 0 0 1 1-1z", x: "M6 6l12 12M18 6L6 18" };
const kpi = (icon, value, label, cls = "") => `<div class="kpi ${cls}"><span class="kpi-ic"><svg viewBox="0 0 24 24"><path d="${TILE[icon]}"/></svg></span><div><b>${value}</b><span>${esc(label)}</span></div></div>`;
async function dashboard(el) {
  const d = await api("/api/dashboard");
  const n = d.numbers, top = Math.max(1, ...d.boats.map((b) => b.count)), peak = Math.max(1, ...d.week.map((w) => w.count));
  const hour = new Date().getHours(), hello = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const guide = localStorage.getItem("boats_guide") === "off" ? "" : `<div class="card guide" id="guide"><div class="row"><h2>Start here: see it work in 2 minutes</h2><span class="grow"></span><button class="btn small" id="guide-x">Hide</button></div>
    <ol><li><b>Be a customer.</b> Open <a href="/chat" target="_blank">the chat</a> on your phone and ask: "Is it available? How much?" Or fill the Reserve form on the website.</li>
    <li><b>Watch the bell.</b> The AI asks your questions (people, date, time, hours, trip, food). The request lands here and the bell rings.</li>
    <li><b>Press a button.</b> After you check with the boat owner, press "Confirmed with owner" or "Not available". The AI sends the customer the right message.</li>
    <li><b>Deposit.</b> Press "Deposit received" and the AI confirms the booking. If the customer goes quiet, the AI follows up by itself.</li></ol></div>`;
  el.innerHTML = head(`${hello}, Sam`, "Your boat requests today, and what the AI is doing for you.", '<a class="btn small" href="/chat" target="_blank">Chat as a customer</a><a class="btn small primary" href="/" target="_blank">Open the website</a>') + guide
    + (d.ai ? "" : '<p class="say bad" style="margin:14px 0">The AI key is not set on the server yet, so the chat cannot answer.</p>')
    + `<div class="kpis">${kpi("inbox", num(n.today), "Requests today", "gold")}${kpi("phone", num(n.to_check), "To check with the owner", n.to_check ? "alert" : "")}${kpi("check", num(n.confirmed), "Confirmed bookings", "green")}${kpi("coin", money(n.value), "Booking value")}
      ${kpi("clock", num(n.waiting), "Waiting for owner")}${kpi("coin", money(n.deposits_due), "Deposits to collect")}${kpi("x", num(n.lost), "Lost")}${kpi("inbox", num(n.all), "All requests")}</div>
    <div class="grid cols-2 dash" style="margin-top:16px">
      <div class="card"><h2>New requests, last 7 days</h2><p class="muted small">How many customers asked each day.</p>
        <div class="week" role="img" aria-label="Requests per day, last 7 days">${d.week.map((w) => `<div title="${esc(w.date)}: ${w.count} requests"><b>${w.count}</b><i style="height:${Math.max(3, (w.count / peak) * 100)}%"></i><span>${esc(w.day)}</span></div>`).join("")}</div></div>
      <div class="card"><h2>Pipeline now</h2><p class="muted small" style="margin-bottom:12px">Requests in each step.</p>
        <div class="funnel">${d.stages.map((s) => `<div><b>${s.count}</b><span>${esc(s.name)}</span></div>`).join("")}</div>
        <p style="margin-top:12px"><button class="btn small" id="to-pipe">Open the pipeline</button></p></div>
      <div class="card"><h2>Upcoming trips</h2><p class="muted small">Confirmed boats, the next ones first.</p><div class="list">${d.coming.map((x) => `<div class="clickable" data-open="${x.id}">${x.boat_photo ? `<img class="mini" src="${esc(x.boat_photo)}" alt="">` : ""}
        <div class="who"><b>${esc(x.day_words)}${x.start ? ` · ${esc(x.start)}` : ""}</b><span class="muted small">${esc(x.name)} · ${esc(x.boat_name)} · ${x.people} people</span></div>${stageChip(x)}</div>`).join("") || '<p class="muted" style="padding-top:10px">No confirmed trips yet.</p>'}</div></div>
      <div class="card"><h2>Latest activity</h2><p class="muted small">What happened, newest first.</p><div class="history" style="margin-top:8px">${d.feed.map((f) => `<div class="clickable" data-open="${f.id}"><time>${esc(ago(f.at))} · ${esc(f.name)}</time>${esc(f.text)}</div>`).join("") || '<p class="muted">Nothing yet.</p>'}</div></div>
      <div class="card"><h2>Most asked boats</h2><p class="muted small" style="margin-bottom:12px">Which boats customers ask for most.</p>
        <div class="bars" role="img" aria-label="Most asked boats">${d.boats.map((b) => `<div class="bar-row" style="grid-template-columns:150px 1fr 30px" title="${esc(b.name)}: ${b.count} requests"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(b.name)}</span>
          <div class="track"><div class="fill" style="width:${(b.count / top) * 100}%"></div></div><span class="val">${b.count}</span></div>`).join("") || '<p class="muted">No requests yet.</p>'}</div></div>
      <div class="card"><h2>How a booking moves</h2><ol class="steps"><li><b>New:</b> the AI collected the details.</li><li><b>Waiting for owner:</b> you asked the boat owner.</li><li><b>Confirmed:</b> the boat is free, the AI asked for the 50% deposit.</li>
        <li><b>Deposit paid:</b> the booking is secured.</li><li><b>Done</b> or <b>Lost.</b></li></ol></div></div>
    <h2 style="margin:24px 0 10px">Check these with the boat owner</h2>
    <div class="reqs">${d.todo.map(reqCard).join("") || '<p class="muted">Nothing is waiting for you.</p>'}</div>`;
  if ($("#guide-x")) $("#guide-x").addEventListener("click", () => { localStorage.setItem("boats_guide", "off"); $("#guide").remove(); });
  $("#to-pipe").addEventListener("click", () => go("pipeline"));
  wire(el);
}

// ------------------------------------------------------------------ requests inbox
let reqTab = "open", reqView = localStorage.getItem("boats_view") || "cards", reqFind = "";
async function requests(el) {
  const d = await api("/api/requests");
  const tabs = [["open", "To do", (x) => ["new", "waiting", "confirmed"].includes(x.stage)], ["paid", "Deposit paid", (x) => x.stage === "deposit_paid"], ["closed", "Done and lost", (x) => ["done", "lost"].includes(x.stage)], ["all", "All", () => true]];
  el.innerHTML = head("Requests", "One card per customer. The AI fills it in from the chat or the website form. You check with the owner and press a button: the AI sends the message.",
    '<a class="btn small" href="/api/requests.csv" download>Export to Excel</a>')
    + `<div class="toolbar"><div class="tabs">${tabs.map(([k, t, f]) => `<button data-tab="${k}" class="${k === reqTab ? "on" : ""}">${t} <span>${d.requests.filter(f).length}</span></button>`).join("")}</div><span class="grow"></span>
      <input id="req-find" type="search" placeholder="Search name, phone, boat, reference" value="${esc(reqFind)}">
      <div class="seg"><button data-view="cards" class="${reqView === "cards" ? "on" : ""}">Cards</button><button data-view="table" class="${reqView === "table" ? "on" : ""}">Table</button></div></div><div id="req-list"></div>`;
  const list = () => {
    const q = reqFind.trim().toLowerCase();
    const rows = d.requests.filter(tabs.find((t) => t[0] === reqTab)[2]).filter((x) => !q || [x.name, x.phone, x.boat_name, x.ref, x.day_words].join(" ").toLowerCase().includes(q));
    $("#req-list").innerHTML = !rows.length ? '<div class="empty">Nothing here.</div>' : reqView === "cards" ? `<div class="reqs">${rows.map(reqCard).join("")}</div>`
      : `<div class="table-wrap"><table class="rows"><tr><th>Ref</th><th>Customer</th><th>Trip date</th><th>Boat</th><th class="num">People</th><th class="num">Price</th><th class="num">Deposit</th><th>Status</th><th></th></tr>${rows.map((x) => `<tr class="clickable" data-open="${x.id}">
        <td class="muted">${esc(x.ref)}</td><td><b>${esc(x.name || "No name yet")}</b><br><span class="muted small">${esc(x.phone || "No phone yet")}</span></td><td>${esc(x.day_words || "—")}<br><span class="muted small">${esc([x.start, hours(x.hours)].filter(Boolean).join(" · "))}</span></td>
        <td>${esc(x.boat_name || "Not chosen")}</td><td class="num">${x.people || "—"}</td><td class="num"><b>${x.price ? money(x.price) : "—"}</b></td><td class="num">${x.deposit ? money(x.deposit) : "—"}</td><td>${stageChip(x)} ${sampleChip(x.sample)}</td><td><span class="btn small">Open</span></td></tr>`).join("")}</table></div>`;
    wire($("#req-list"));
  };
  $$("[data-tab]", el).forEach((b) => b.addEventListener("click", () => { reqTab = b.dataset.tab; requests(el); }));
  $$("[data-view]", el).forEach((b) => b.addEventListener("click", () => { reqView = b.dataset.view; localStorage.setItem("boats_view", reqView); $$("[data-view]", el).forEach((x) => x.classList.toggle("on", x === b)); list(); }));
  $("#req-find").addEventListener("input", (ev) => { reqFind = ev.target.value; list(); });
  list();
}

// ------------------------------------------------------------------ pipeline: drag a card to another step
async function pipeline(el) {
  const d = await api("/api/requests");
  el.innerHTML = head("Pipeline", "Every request from first message to finished trip. Drag a card to another step, or press it to open. Dragging sends no message: the buttons do that.")
    + `<div class="board">${d.stages.map((s) => {
      const mine = d.requests.filter((x) => x.stage === s.key), sum = mine.reduce((t, x) => t + x.price, 0);
      return `<div class="col" data-stage="${s.key}"><h3><span>${esc(s.name)}</span><span class="count">${mine.length}</span></h3><p class="col-sum">${sum ? money(sum) : "&nbsp;"}</p>${mine.map((x) => `<button class="lead" draggable="true" data-open="${x.id}" data-drag="${x.id}"><b>${esc(x.name || "No name yet")}</b>
        <span>${esc(x.boat_name || "Boat not chosen")}</span><span>${esc(x.day_words || "No date yet")}${x.people ? ` · ${x.people} people` : ""}</span>
        <div class="row">${x.price ? `<span class="chip gold">${money(x.price)}</span>` : ""}${sampleChip(x.sample)}<span class="grow"></span><span class="muted small">${esc(x.ref)}</span></div></button>`).join("")}</div>`;
    }).join("")}</div>`;
  wire(el);
  let dragged = null;
  $$("[data-drag]", el).forEach((c) => {
    c.addEventListener("dragstart", (ev) => { dragged = c.dataset.drag; c.classList.add("dragging"); ev.dataTransfer.effectAllowed = "move"; });
    c.addEventListener("dragend", () => { c.classList.remove("dragging"); $$(".col", el).forEach((x) => x.classList.remove("over")); });
  });
  $$(".col", el).forEach((col) => {
    col.addEventListener("dragover", (ev) => { ev.preventDefault(); col.classList.add("over"); });
    col.addEventListener("dragleave", () => col.classList.remove("over"));
    col.addEventListener("drop", async (ev) => {
      ev.preventDefault();
      if (!dragged) return;
      try { await api(`/api/requests/${dragged}/stage`, { stage: col.dataset.stage }); toast("Moved. No message was sent to the customer."); } catch (e) { toast(e.message); }
      dragged = null; pipeline(el);
    });
  });
}

// ------------------------------------------------------------------ chats
async function chats(el) {
  const d = await api("/api/chats");
  el.innerHTML = head("Chats", "Every conversation the AI has with your customers, on the website and the chat page. You can step in any time.", '<a class="btn small" href="/chat" target="_blank">Chat as a customer</a>')
    + `<div class="card"><div class="list">${d.chats.map((c) => `<div class="clickable" data-open="${c.id}"><div class="who"><b>${esc(c.name)} ${sampleChip(c.sample)}</b>
      <span class="muted small" dir="auto">${c.role === "customer" ? "" : "AI: "}${esc(c.text)}</span></div><span class="chip">${esc(c.stage_name)}</span><span class="muted small">${esc(ago(c.at))}</span></div>`).join("") || '<p class="muted">No chats yet. Open the chat and say hello.</p>'}</div></div>`;
  wire(el);
}

// ------------------------------------------------------------------ follow-ups
async function followups(el) {
  const d = await api("/api/followups");
  el.innerHTML = head("Follow-ups", "The AI chases quiet customers for you, so no request is forgotten.")
    + `<div class="card"><h2>How it works</h2><ol class="steps"><li>A customer stops replying: the AI writes again after <b>2 hours</b>, and one last time after <b>1 day</b>.</li>
      <li>You press "Confirmed with owner": if no deposit comes, the AI reminds them after <b>3 hours</b> and after <b>1 day</b>.</li>
      <li>The customer replies: the follow-ups stop by themselves.</li></ol></div>
    <div class="grid cols-2" style="margin-top:14px"><div class="card"><h2>Coming next</h2><div class="list">${d.due.map((x) => `<div class="clickable" data-open="${x.id}"><div class="who"><b>${esc(x.name)} ${sampleChip(x.sample)}</b><span class="muted small">${esc(x.what)}</span></div>
        <span class="chip warm">${x.sample ? "sample" : esc(x.when)}</span></div>`).join("") || '<p class="muted">Nothing is due.</p>'}</div>
        <p class="muted small" style="margin-top:8px">Sample requests are not messaged. Open one and press "Send follow-up now" to see the message.</p></div>
      <div class="card"><h2>Sent by the AI</h2><div class="list">${d.sent.map((x) => `<div class="clickable" data-open="${x.id}"><div class="who"><b>${esc(x.name)} · ${esc(x.what)}</b><span class="muted small" dir="auto">${esc(x.text)}</span></div>
        <span class="muted small">${esc(ago(x.at))}</span></div>`).join("") || '<p class="muted">Nothing sent yet.</p>'}</div></div></div>`;
  wire(el);
}

// ------------------------------------------------------------------ boats
let boatPlace = "";
async function boats(el) {
  const d = await api("/api/fleet");
  fleetCache = d;
  boatPlace = boatPlace || d.places[0].key;
  const rows = d.boats.filter((b) => b.location === boatPlace);
  el.innerHTML = head("Boats", "The boats and prices the AI knows. The Abu Dhabi list is copied from your website. The AI never says a price that is not here.")
    + `<div class="tabs" style="margin-bottom:14px">${d.places.map((p) => `<button data-place="${p.key}" class="${p.key === boatPlace ? "on" : ""}">${esc(p.name)}${p.on ? "" : " (off)"}</button>`).join("")}</div>
    <div class="card"><div class="list">${rows.map((b) => `<div class="boat-row">${b.photo ? `<img src="${esc(b.photo)}" alt="">` : ""}<div class="who"><b>${esc(b.name)}</b>
      <span class="muted small">${esc(b.code)} · up to ${b.guests} guests${b.length_ft ? ` · ${b.length_ft} ft` : ""} · ${esc(b.min_text)}</span></div><span style="max-width:46%;text-align:right" class="small"><b>${esc(b.price_text)}</b></span></div>`).join("")
      || '<p class="muted">No boats here yet. Add them in Settings.</p>'}</div></div>`;
  $$("[data-place]", el).forEach((b) => b.addEventListener("click", () => { boatPlace = b.dataset.place; boats(el); }));
}

// ------------------------------------------------------------------ settings
async function settings(el) {
  const d = await api("/api/settings");
  fleetCache = null;
  const place = (key) => (d.places.find((p) => p.key === key) || {}).name || key;
  el.innerHTML = head("Settings", "Your locations, extra boats, and what is connected.")
    + `<div class="stack">
    <div class="card"><h2>Locations</h2><p class="muted small">Each location has its own boats and prices. The AI only offers boats from locations that are on.</p>
      ${d.places.map((p) => `<div class="conn"><div class="who"><b>${esc(p.name)}</b><span>${p.boats} boats</span></div><span class="chip ${p.on ? "good" : ""}">${p.on ? "On" : "Off"}</span>
        ${p.key === "abu-dhabi" ? "" : `<button class="btn small" data-place="${p.key}" data-on="${p.on ? "0" : "1"}">${p.on ? "Turn off" : "Turn on"}</button>`}</div>`).join("")}</div>
    <div class="card"><h2>Add a boat</h2><p class="muted small">For Dubai later, or a new Abu Dhabi boat. It shows on the website demo and the AI can offer it at once.</p>
      <form id="boat-form" class="form" style="margin-top:12px"><label>Location<select name="place">${d.places.map((p) => `<option value="${p.key}" ${p.key === "dubai" ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select></label>
        <label>Boat name<input name="name" required maxlength="80"></label><label>Guests<input name="guests" type="number" min="1" max="500" required></label>
        <label>Length (ft)<input name="length_ft" type="number" min="0" max="500"></label><label>Price per hour (AED)<input name="per_hour" type="number" min="1" required></label>
        <label>Minimum hours<input name="min_hours" type="number" min="1" max="24" value="2"></label><button class="btn primary">Add boat</button></form>
      <div class="list" style="margin-top:12px">${d.added.map((b) => `<div><div class="who"><b>${esc(b.name)}</b><span class="muted small">${esc(place(b.place))} · up to ${b.guests} guests · ${money(b.per_hour)} / hour · minimum ${b.min_hours} h</span></div>
        <button class="btn small" data-del="${b.id}">Remove</button></div>`).join("")}</div></div>
    <div class="card"><h2>Connections</h2>
      <div class="conn"><div class="who"><b>AI assistant</b><span>Answers the chat, writes the customer messages and follow-ups</span></div><span class="chip ${d.ai ? "good" : ""}">${d.ai ? "Connected" : "Not connected"}</span></div>
      <div class="conn"><div class="who"><b>Website chat</b><span>The chat button on every page and the chat page</span></div><span class="chip good">Working</span></div>
      <div class="conn"><div class="who"><b>Your WhatsApp number</b><span>The same AI on your real WhatsApp. Added when you go live.</span></div><span class="chip">Not connected</span></div></div>
    <div class="card"><h2>Sample bookings</h2><p class="muted small">The 6 sample requests are made fresh every day. Press to reset them now.</p><p style="margin-top:10px"><button class="btn" id="samples">Reset the samples</button></p></div></div>`;
  $$("[data-place]", el).forEach((b) => b.addEventListener("click", () => press(b, async () => { await api("/api/settings/place", { key: b.dataset.place, on: b.dataset.on === "1" }); settings(el); })));
  $$("[data-del]", el).forEach((b) => b.addEventListener("click", () => press(b, async () => { await api(`/api/settings/boat/${b.dataset.del}/delete`, {}); settings(el); })));
  $("#boat-form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const f = Object.fromEntries(new FormData(ev.target));
    press($("button", ev.target), async () => {
      await api("/api/settings/boat", { place: f.place, name: f.name, guests: Number(f.guests), length_ft: Number(f.length_ft || 0), per_hour: Number(f.per_hour), min_hours: Number(f.min_hours || 2) });
      toast("Boat added."); settings(el);
    });
  });
  $("#samples").addEventListener("click", (ev) => press(ev.target, async () => { await api("/api/settings/samples", {}); toast("Sample bookings are fresh."); }));
}

// ------------------------------------------------------------------ the bell
let lastNote = null, audio = null;
function ring() {
  try {
    audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    [[880, 0], [1175, 0.18]].forEach(([f, t]) => {
      const o = audio.createOscillator(), g = audio.createGain();
      o.type = "sine"; o.frequency.value = f; o.connect(g); g.connect(audio.destination);
      g.gain.setValueAtTime(0.0001, audio.currentTime + t); g.gain.exponentialRampToValueAtTime(0.25, audio.currentTime + t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + t + 0.5);
      o.start(audio.currentTime + t); o.stop(audio.currentTime + t + 0.55);
    });
  } catch (e) { /* no sound on this device */ }
  const b = $("#bell"); b.classList.remove("ring"); void b.offsetWidth; b.classList.add("ring");
}
let noteData = { items: [] };
async function pollBell() {
  if (!state.me || !state.me.in) return;
  try {
    const d = await api("/api/notices");
    noteData = d;
    $("#bell-n").hidden = !d.unread; $("#bell-n").textContent = d.unread > 9 ? "9+" : d.unread;
    document.title = d.unread ? `(${d.unread}) Abu Dhabi Boats CRM` : "Abu Dhabi Boats CRM";
    if (lastNote !== null && d.last > lastNote) {
      ring(); toast(d.items[0].title);
      if (["dashboard", "requests", "pipeline", "chats"].includes(page) && $("#drawer").hidden) redraw();
    }
    lastNote = d.last;
  } catch (e) { /* signed out or offline */ }
}
$("#bell").addEventListener("click", async () => {
  const pop = $("#notes");
  if (!pop.hidden) { pop.hidden = true; return; }
  pop.innerHTML = `<div class="row" style="padding:6px 8px"><b>Notifications</b><span class="grow"></span></div>` + (noteData.items.map((n) => `<button class="${n.read ? "" : "new"}" data-req="${n.req}"><b>${esc(n.title)}</b>
    <span>${esc(n.text)}</span><span>${esc(ago(n.at))}</span></button>`).join("") || '<p class="muted" style="padding:10px">Nothing yet. New requests show here.</p>');
  pop.hidden = false;
  $$("[data-req]", pop).forEach((b) => b.addEventListener("click", () => { pop.hidden = true; if (Number(b.dataset.req)) openReq(b.dataset.req).catch((e) => toast(e.message)); }));
  if (noteData.unread) { noteData = await api("/api/notices/read", {}); $("#bell-n").hidden = true; document.title = "Abu Dhabi Boats CRM"; }
});

// ------------------------------------------------------------------ shell
function showLogin() { $("#app").hidden = true; $("#login").hidden = false; }
state.onLogin = showLogin;
async function start() {
  state.me = await api("/api/me");
  $("#go-link").href = state.me.greatodeal_url;
  $("#go-wa").href = `https://wa.me/${state.me.greatodeal_whatsapp}`;
  if (!state.me.in) { showLogin(); return; }
  $("#login").hidden = true; $("#app").hidden = false;
  $("#nav").innerHTML = PAGES.map(([k, t]) => `<button data-page="${k}"><svg viewBox="0 0 24 24"><path d="${ICON[k]}"/></svg>${t}</button>`).join("")
    + `<div class="me"><span>S</span><div><b>Sam</b><small>Owner · Abu Dhabi Boats</small></div></div><a class="ext" href="/" target="_blank"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8"><path d="${ICON.site}"/></svg>Website demo</a>`;
  $$("#nav button").forEach((b) => b.addEventListener("click", () => go(b.dataset.page)));
  go(new URLSearchParams(location.search).get("page") || "dashboard");
  pollBell();
}
setInterval(pollBell, 12000);
$("#login-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const say = $("#login-say"); say.hidden = true;
  try { await api("/api/login", { email: $("#login-email").value, password: $("#login-password").value }); await start(); } catch (e) { say.textContent = e.message; say.hidden = false; }
});
$("#logout").addEventListener("click", async () => { await api("/api/logout", {}); state.me = null; showLogin(); });
$("#menu-btn").addEventListener("click", () => { $("#nav").classList.toggle("open"); $("#shade").hidden = !$("#nav").classList.contains("open"); });
$("#shade").addEventListener("click", () => { $("#nav").classList.remove("open"); $("#shade").hidden = true; });
$("#drawer-x").addEventListener("click", closeDrawer);
start().catch(() => showLogin());
