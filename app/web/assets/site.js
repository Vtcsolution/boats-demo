// The website copy: menu, photo gallery, enquiry form and the AI chat (widget on every page + the full chat page).
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// one visitor = one conversation, kept on this device
function visitor() {
  let id = localStorage.getItem("boats_chat");
  if (!/^[A-Za-z0-9_-]{16,36}$/.test(id || "")) {
    id = [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem("boats_chat", id);
  }
  return id;
}
const ID = visitor();
async function call(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  let d = null;
  try { d = await r.json(); } catch (e) { d = null; }
  if (!r.ok) throw new Error((d && typeof d.detail === "string" && d.detail) || "Something went wrong. Please try again.");
  return d;
}

// ---------------------------------------------------------------- menu and gallery
$("#burger").addEventListener("click", () => $("#nav").classList.toggle("open"));
$$(".thumb").forEach((t) => t.addEventListener("click", () => {
  $("#big").src = t.dataset.pic;
  $$(".thumb").forEach((x) => x.classList.toggle("on", x === t));
}));

// ---------------------------------------------------------------- chat
const page = $("#chat-page");                       // the full chat page, when we are on it
const ui = page ? { msgs: $("#page-msgs"), quick: $("#page-quick"), form: $("#page-form"), input: $("#page-in") }
  : { msgs: $("#chat-msgs"), quick: $("#chat-quick"), form: $("#chat-form"), input: $("#chat-in") };
const QUICK = ["Is it available?", "How much?", "Boat for 10 people", "كم السعر؟"];
const HELLO = "Hello, welcome to Abu Dhabi Boats Rental. I'm Maya. Ask me about any boat: \"Is it available?\" or \"How much?\"";
let last = 0, shown = new Set(), busy = false, open = Boolean(page), seen = Number(localStorage.getItem("boats_seen") || 0);

const time = (iso) => new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
function draw(m) {
  if (shown.has(m.id)) return;
  shown.add(m.id); last = Math.max(last, m.id);
  let el;
  if (m.kind === "boats" && m.data) {
    m.data.boats.forEach((b) => {
      el = document.createElement("a");
      el.className = "bcard"; el.href = `/yachts/${encodeURIComponent(b.slug)}`;
      el.innerHTML = `${b.photo ? `<img src="${esc(b.photo)}" alt="" loading="lazy">` : ""}<div><b>${esc(b.name)}</b>Up to ${b.guests} guests${b.length_ft ? ` · ${b.length_ft} ft` : ""}<span class="p"><br>${esc(b.price_text)}</span></div>`;
      ui.msgs.append(el);
    });
  } else if (m.text) {
    el = document.createElement("div");
    el.className = `msg ${m.role === "customer" ? "customer" : ""} ${m.kind === "notice" ? "notice" : ""}`;
    el.dir = "auto";
    el.innerHTML = `${esc(m.text)}<small>${time(m.at)}</small>`;
    ui.msgs.append(el);
  }
  ui.msgs.scrollTop = ui.msgs.scrollHeight;
}
function mark() {
  if (open) { seen = last; localStorage.setItem("boats_seen", String(last)); }
  const dot = $("#chat-dot");
  if (dot) dot.hidden = open || last <= seen;
}
async function load() {
  try {
    const d = await call(`/site/chat?id=${ID}&after=${last}`);
    d.messages.forEach(draw);
    mark();
  } catch (e) { /* quiet: we try again */ }
}
function typing(on) {
  const old = $(".typing", ui.msgs);
  if (old) old.remove();
  if (on) { const t = document.createElement("div"); t.className = "msg typing"; t.textContent = "Maya is typing..."; ui.msgs.append(t); ui.msgs.scrollTop = ui.msgs.scrollHeight; }
}
async function send(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true; ui.input.value = ""; ui.quick.hidden = true;
  const mine = document.createElement("div");
  mine.className = "msg customer"; mine.dir = "auto"; mine.textContent = text;
  ui.msgs.append(mine); typing(true);
  try {
    const d = await call("/site/chat", { id: ID, text });
    mine.remove(); typing(false);
    d.messages.forEach(draw);
  } catch (e) {
    typing(false);
    const n = document.createElement("div"); n.className = "msg notice"; n.textContent = e.message; ui.msgs.append(n);
  }
  busy = false; mark(); ui.input.focus();
}
function hello() {
  const el = document.createElement("div");
  el.className = "msg"; el.textContent = HELLO; ui.msgs.prepend(el);
  ui.quick.innerHTML = QUICK.map((q) => `<button type="button" dir="auto">${esc(q)}</button>`).join("");
  $$("button", ui.quick).forEach((b) => b.addEventListener("click", () => send(b.textContent)));
}
function openChat(text) {
  if (page) { if (text) send(text); return; }
  open = true; $("#chat-box").hidden = false; mark();
  ui.msgs.scrollTop = ui.msgs.scrollHeight;
  if (text) send(text); else ui.input.focus();
}
ui.form.addEventListener("submit", (ev) => { ev.preventDefault(); send(ui.input.value); });
if (page) { $("#chat-open").hidden = true; } else {
  $("#chat-open").addEventListener("click", () => ($("#chat-box").hidden ? openChat() : closeChat()));
  $("#chat-x").addEventListener("click", closeChat);
}
function closeChat() { open = false; $("#chat-box").hidden = true; }
$$("[data-chat]").forEach((b) => b.addEventListener("click", () => openChat(b.dataset.chat || "")));
hello();
load();
setInterval(() => { if (!busy && !document.hidden) load(); }, 7000);   // Sam's answers (confirmed, deposit, follow-ups) arrive by themselves

// ---------------------------------------------------------------- enquiry form
const enq = $("#enq"), form = $("#enq-form"), say = $("#enq-say");
let boatsLoaded = false;
async function openEnquiry(slug) {
  enq.hidden = false; say.hidden = true;
  form.date.min = new Date().toISOString().slice(0, 10);
  if (!boatsLoaded) {
    try {
      const d = await call("/site/boats");
      $("#enq-boat").innerHTML = '<option value="">Help me choose</option>' + d.boats.map((b) => `<option value="${esc(b.slug)}">${esc(b.name)} (up to ${b.guests})</option>`).join("");
      boatsLoaded = true;
    } catch (e) { /* the form still works without the list */ }
  }
  if (slug) form.boat.value = slug;
}
$$("[data-enquire]").forEach((b) => b.addEventListener("click", () => openEnquiry(b.dataset.enquire || "")));
$$("[data-close]").forEach((b) => b.addEventListener("click", () => { enq.hidden = true; }));
enq.addEventListener("click", (ev) => { if (ev.target === enq) enq.hidden = true; });
form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = Object.fromEntries(new FormData(form));
  const btn = $("button.gold", form);
  btn.disabled = true; say.hidden = true;
  try {
    await call("/site/enquiry", { id: ID, name: f.name, phone: f.phone, date: f.date, start: f.start || "", people: Number(f.people), hours: Number(f.hours || 0), boat: f.boat || "", trip: f.trip || "", notes: f.notes || "" });
    form.reset(); enq.hidden = true;
    await load(); openChat();
  } catch (e) { say.textContent = e.message; say.hidden = false; }
  btn.disabled = false;
});
