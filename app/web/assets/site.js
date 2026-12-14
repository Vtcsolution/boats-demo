// The website copy: animations, menu, photo gallery, booking form and the AI chat (widget on every page + the full chat page).
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const aed = (n) => `AED ${Number(n || 0).toLocaleString("en-US")}`;
const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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

// ---------------------------------------------------------------- animations
// things rise gently into view as you scroll; cards in a row follow one another
if (!calm && "IntersectionObserver" in window) {
  const seen = new IntersectionObserver((items) => items.forEach((it) => { if (it.isIntersecting) { it.target.classList.add("in"); seen.unobserve(it.target); } }), { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
  $$(".phead > *, .house > *, .wrap > .eyebrow, .wrap > h2, .exp, .std, .svc, .yacht, .map, .box, .cta > *, .terms, .gallery, .inc li").forEach((el) => {
    if (el.closest(".modal, .chat-box")) return;
    const row = [...el.parentElement.children].indexOf(el) % 4;
    el.classList.add("reveal"); el.style.transitionDelay = `${row * 90}ms`;
    seen.observe(el);
  });
}
// the hero photos fade into one another with a slow zoom
const slides = $$(".hero.slides > img");
if (slides.length > 1 && !calm) {
  let at = 0;
  setInterval(() => {
    const next = slides[(at + 1) % slides.length];
    const show = () => { slides[at].classList.remove("on"); next.classList.add("on"); at = (at + 1) % slides.length; };
    if (next.dataset.src) { next.onload = show; next.src = next.dataset.src; delete next.dataset.src; } else show();
  }, 5500);
}
// the top bar gets a shadow once you scroll
const hdr = $(".hdr");
const onScroll = () => hdr.classList.toggle("down", window.scrollY > 30);
window.addEventListener("scroll", onScroll, { passive: true }); onScroll();

// ---------------------------------------------------------------- menu and gallery
$("#burger").addEventListener("click", () => { $("#nav").classList.toggle("open"); $("#burger").classList.toggle("open"); });
$$(".thumb").forEach((t) => t.addEventListener("click", () => {
  const big = $("#big");
  big.classList.add("swap");
  setTimeout(() => { big.src = t.dataset.pic; big.classList.remove("swap"); }, 160);
  $$(".thumb").forEach((x) => x.classList.toggle("on", x === t));
}));

// ---------------------------------------------------------------- chat
const page = $("#chat-page");                       // the full chat page, when we are on it
const ui = page ? { msgs: $("#page-msgs"), quick: $("#page-quick"), form: $("#page-form"), input: $("#page-in"), status: $("#page-status") }
  : { msgs: $("#chat-msgs"), quick: $("#chat-quick"), form: $("#chat-form"), input: $("#chat-in"), status: $("#chat-status") };
const QUICK = ["Is it available?", "How much?", "Boat for 10 people", "كم السعر؟"];
const HELLO = "Hello, welcome to Abu Dhabi Boats Rental. I'm Maya. Ask me about any boat: \"Is it available?\" or \"How much?\"";
const STEP = { new: "We are checking availability", waiting: "We are checking with the boat owner", confirmed: "Available: deposit needed", deposit_paid: "Booking confirmed", done: "Trip finished", lost: "Closed" };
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
function status(s) {
  if (!ui.status) return;
  ui.status.hidden = !s;
  if (s) ui.status.innerHTML = `<b>${esc(s.ref)}</b><span class="st-${esc(s.stage)}">${esc(STEP[s.stage] || s.stage_name)}</span>`;
}
async function load() {
  try {
    const d = await call(`/site/chat?id=${ID}&after=${last}`);
    d.messages.forEach(draw);
    status(d.status);
    mark();
  } catch (e) { /* quiet: we try again */ }
}
function typing(on) {
  const old = $(".typing", ui.msgs);
  if (old) old.remove();
  if (on) { const t = document.createElement("div"); t.className = "msg typing"; t.innerHTML = "<i></i><i></i><i></i>"; ui.msgs.append(t); ui.msgs.scrollTop = ui.msgs.scrollHeight; }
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
  load();
}
function hello() {
  const el = document.createElement("div");
  el.className = "msg"; el.textContent = HELLO; ui.msgs.prepend(el);
  ui.quick.innerHTML = QUICK.map((q) => `<button type="button" dir="auto">${esc(q)}</button>`).join("");
  $$("button", ui.quick).forEach((b) => b.addEventListener("click", () => send(b.textContent)));
}
function openChat(text) {
  if (page) { if (text) send(text); return; }
  open = true; $("#chat-box").hidden = false; $("#chat-open").classList.add("is-open"); mark();
  ui.msgs.scrollTop = ui.msgs.scrollHeight;
  if (text) send(text); else ui.input.focus();
}
function closeChat() { open = false; $("#chat-box").hidden = true; $("#chat-open").classList.remove("is-open"); }
ui.form.addEventListener("submit", (ev) => { ev.preventDefault(); send(ui.input.value); });
if (page) { $("#chat-open").hidden = true; } else {
  $("#chat-open").addEventListener("click", () => ($("#chat-box").hidden ? openChat() : closeChat()));
  $("#chat-x").addEventListener("click", closeChat);
}
$$("[data-chat]").forEach((b) => b.addEventListener("click", () => openChat(b.dataset.chat || "")));
hello();
load();
setInterval(() => { if (!busy && !document.hidden) load(); }, 7000);   // Sam's answers (confirmed, deposit, follow-ups) arrive by themselves

// ---------------------------------------------------------------- booking form: two steps, a live estimate, straight into the CRM
const enq = $("#enq"), form = $("#enq-form");
let fleet = null, pick = { trip: "", food: "" }, quoteTimer;
const sayAt = (n, text) => { const el = $(`[data-say="${n}"]`); el.textContent = text || ""; el.hidden = !text; };
function step(n) {
  $$("[data-step]", form).forEach((s) => { s.hidden = s.dataset.step !== String(n); });
  $$("[data-dot]", form).forEach((d) => { d.classList.toggle("on", Number(d.dataset.dot) === n); d.classList.toggle("was", Number(d.dataset.dot) < n); });
  $(".book").scrollTop = 0; form.scrollTop = 0;
}
function side() {
  const b = fleet && fleet.find((x) => x.slug === form.boat.value);
  $("#book-pic").src = (b && b.photo) || "/assets/img/hero-main.jpg";
  $("#book-name").textContent = b ? b.name : "We help you choose";
  $("#book-rate").textContent = b ? `${b.price_text} · up to ${b.guests} guests` : "Tell us your group and we suggest the right boat.";
}
function quote() {
  clearTimeout(quoteTimer);
  quoteTimer = setTimeout(async () => {
    const q = new URLSearchParams({ boat: form.boat.value, people: form.people.value || 0, hours: form.hours.value || 0, food: pick.food });
    try {
      const d = await call(`/site/quote?${q}`);
      const box = $(".book-est");
      box.classList.remove("pop"); void box.offsetWidth; box.classList.add("pop");
      $("#est-total").textContent = d.ok ? aed(d.total) : "—";
      $("#est-dep").textContent = d.ok ? aed(d.deposit) : "—";
      $("#est-note").textContent = [d.ok ? d.words : d.say, d.note, d.food].filter(Boolean).join(". ") || "";
    } catch (e) { /* the form works without the estimate */ }
  }, 250);
}
async function openEnquiry(slug) {
  enq.hidden = false; document.body.classList.add("locked");
  step(1); sayAt(1, ""); sayAt(2, "");
  form.date.min = new Date().toISOString().slice(0, 10);
  if (!fleet) {
    try {
      fleet = (await call("/site/boats")).boats;
      $("#enq-boat").innerHTML = '<option value="">Help me choose</option>' + fleet.map((b) => `<option value="${esc(b.slug)}">${esc(b.name)} (up to ${b.guests})</option>`).join("");
    } catch (e) { fleet = null; }
  }
  if (slug) form.boat.value = slug;
  side(); quote();
}
function closeEnquiry() { enq.hidden = true; document.body.classList.remove("locked"); }
$$("[data-enquire]").forEach((b) => b.addEventListener("click", () => openEnquiry(b.dataset.enquire || "")));
$$("[data-close]").forEach((b) => b.addEventListener("click", closeEnquiry));
enq.addEventListener("click", (ev) => { if (ev.target === enq) closeEnquiry(); });
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && !enq.hidden) closeEnquiry(); });
// a link like /yachts/luxx-014?reserve=luxx-014 opens the form straight away
{ const want = new URLSearchParams(location.search).get("reserve"); if (want !== null) openEnquiry(want); }
$$("[data-step-btn]", form).forEach((b) => b.addEventListener("click", () => {
  const input = form[b.dataset.stepBtn];
  input.value = Math.max(Number(input.min), Math.min(Number(input.max), Number(input.value || 0) + Number(b.dataset.by)));
  quote();
}));
$$("[data-chips]", form).forEach((group) => $$("button", group).forEach((b) => b.addEventListener("click", () => {
  const key = group.dataset.chips, on = pick[key] !== b.dataset.v;
  pick[key] = on ? b.dataset.v : "";
  $$("button", group).forEach((x) => x.classList.toggle("on", on && x === b));
  if (key === "food") quote();
})));
["boat", "people", "hours"].forEach((n) => form[n].addEventListener("input", () => { side(); quote(); }));
$("#book-next").addEventListener("click", () => {
  const b = fleet && fleet.find((x) => x.slug === form.boat.value);
  if (!form.date.value) return sayAt(1, "Please choose a date.");
  if (!(Number(form.people.value) >= 1)) return sayAt(1, "Please tell us how many guests.");
  if (b && Number(form.people.value) > b.guests) return sayAt(1, `${b.name} takes up to ${b.guests} guests. Choose a bigger boat or "Help me choose".`);
  sayAt(1, ""); step(2); form.name.focus();
  return null;
});
$("#book-back").addEventListener("click", () => step(1));
form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (form.name.value.trim().length < 2) return sayAt(2, "Please write your name.");
  if (form.phone.value.replace(/\D/g, "").length < 7) return sayAt(2, "Please write a phone number we can reach on WhatsApp.");
  const btn = $("#book-send");
  btn.disabled = true; btn.textContent = "Sending..."; sayAt(2, "");
  try {
    const d = await call("/site/enquiry", { id: ID, name: form.name.value, phone: form.phone.value, date: form.date.value, start: form.start.value || "", people: Number(form.people.value),
      hours: Number(form.hours.value || 0), boat: form.boat.value || "", trip: pick.trip, food: pick.food, notes: form.notes.value || "" });
    $("#done-ref").textContent = d.ref;
    $("#done-sum").textContent = `${form.people.value} guests · ${new Date(form.date.value).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}${d.price ? ` · estimate ${aed(d.price)}, deposit ${aed(d.deposit)}` : ""}`;
    step(3); load();
  } catch (e) { sayAt(2, e.message); }
  btn.disabled = false; btn.textContent = "Send enquiry";
  return null;
});
$("#done-chat").addEventListener("click", () => { closeEnquiry(); if (page) return; openChat(); });
