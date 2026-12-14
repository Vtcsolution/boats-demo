"""The website demo: a copy of the front end of abudhabiboatsrental.com (same words, boats, photos and prices), with the AI chat on every page.

Plain HTML made here, so it loads fast on a phone. Nothing on this copy talks to his real website.
"""

from html import escape as e

from . import boats
from .config import settings

NAV = (("/", "Home"), ("/yachts", "Fleet"), ("/services", "Services"), ("/f1", "F1"), ("/contact", "Contact"), ("/yachts-for-sale", "Yachts for Sale"))
EXPERIENCES = (
    ("Onboard Chef Experience", "Gourmet menus prepared onboard, from live BBQ to elegant buffets, tailored to your taste and vessel.", ("Live BBQ, AED 120–150 / person", "Buffet, AED 150–250 / person", "Menu, AED 120–250 / person")),
    ("Island Hopping", "Discover Abu Dhabi's hidden islands, swim, relax and explore. Includes cooler box, ice & water.", ("2 to 8 hours", "From AED 1,000 to AED 8,000", "Capacity 8 to 15 persons")),
    ("Half Day Island Experience", "Cruise the coastline, swim at a secluded island, then unwind on the sand. Tent, chairs, table, live BBQ, fruit platter, speaker & cooler box included.",
     ("Duration 6 hours", "From AED 3,500, speedboat (8 pax)", "From AED 8,500, 55ft yacht (15 pax)", "From AED 25,000, 82ft yacht (30 pax)")),
    ("Water Sports", "Add excitement to your charter, perfect for guests who love adventure on crystal clear waters.", ("Jet Ski", "Seabob", "Banana Ride", "Donut Ride")),
    ("Fishing in Abu Dhabi", "Private fishing adventure onboard a fully equipped boat, comfort meets performance.", ("Yacht, AED 1,200 / hour (15 pax)", "Speedboat, AED 400 / hour (8 pax)")),
    ("Sunset & Night Cruising", "Experience the magic of the sea as the sun sets or the city lights come alive.", ("Duration 2 hours", "AED 800, AED 2,000", "Capacity 8 to 15 persons", "Yacht & speedboat options")),
)
STANDARD = (("A Decade at Sea", "Trusted across Abu Dhabi and beyond."), ("Licensed Captains", "Five-star trained crew, fully insured."), ("A Curated Fleet", "55ft to 120ft, immaculately maintained."),
            ("Transparent Pricing", "Clear hourly and bespoke packages."), ("VIP & Hotel Trusted", "Quiet, discreet, dependable."), ("24/7 Concierge", "A real person on WhatsApp, around the clock."))
INCLUDE = ("Unlimited soft drinks, water & ice", "Professional licensed captain & crew", "Cruises through Bateen, Corniche, English & Dolphin Islands", "5+ hour cruises, 1 hour jet ski free")
TERMS = (
    ("1. Bookings", ("1.1 Booking Confirmation. All bookings are subject to availability and will be confirmed upon receipt of full or partial payment, as specified.",
                     "1.2 Payment. We accept various forms of payment, including bank transfers and cash. A 50% payment must be made upon booking, with the remaining balance payable before the trip.",
                     "1.3 Cancellation and Refunds. Cancellations must be made in writing. Refunds are subject to our cancellation policy: cancellations 14 days or more prior to the rental date receive a 50% refund of the payment, excluding applicable taxes; cancellations 7 days or more prior to the rental date receive a 30% refund of the payment, excluding applicable taxes; cancellations 72 hours or less prior to the rental date receive no refund. Rescheduling is possible only two weeks or more in advance, and only due to weather conditions or unforeseen operational circumstances, as determined by Luxury Concierge Services.")),
    ("2. Damage and Responsibility", ("Any damage to the furniture, tools, equipment, or body of the yacht caused by the tenant or guests will be charged to the renter, based on the repair or replacement value. If damage results from misuse or negligence, the renter will be obligated to cover the full cost.",
                                      "In the event of the sinking of the yacht due to harmful acts or negligence by the renter, the renter must compensate the owner for the loss. Confirming the exact number of passengers at the time of booking is mandatory. Additional guests may result in extra charges.")),
    ("3. Indemnification", ("You agree to indemnify and hold harmless Luxury Concierge Services (LCS), its owners, and staff from any claims, damages, losses, or expenses arising from your actions, negligence, or misuse of the yacht.",)),
)
WA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1.5-4.5A8 8 0 1 1 9 19zM9 10c0 3 2 5 5 5"/></svg>'


def _page(title: str, path: str, body: str, hero: bool = False) -> str:
    nav = "".join(f'<a href="{h}"{" class=on" if (h == path or (h != "/" and path.startswith(h + "/"))) else ""}>{e(t)}</a>' for h, t in NAV)
    s = settings()
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="#fbf8f2">
<title>{e(title)} | Abu Dhabi Boats Rental (demo)</title>
<link rel="icon" href="/assets/img/logo.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,500&family=Inter:wght@300;400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/site.css?v=2">
</head>
<body class="{'has-hero' if hero else ''}">
<div class="demo-strip">Demo copy made for Abu Dhabi Boats Rental. Sample bookings only. <a href="/crm">Open Sam's CRM</a></div>
<header class="hdr">
  <a class="brand" href="/"><img src="/assets/img/logo.png" alt="Luxury Concierge"></a>
  <nav id="nav" class="nav">{nav}<span class="lang">EN</span></nav>
  <button class="pill gold reserve" data-enquire>Reserve</button>
  <button id="burger" class="burger" aria-label="Menu"><span></span><span></span><span></span></button>
</header>
<main>{body}</main>
<footer class="ftr">
  <div class="wrap ftr-grid">
    <div><img src="/assets/img/logo.png" alt="" class="ftr-logo"><p>Abu Dhabi Boats Rental is operated by Luxury Concierge Services L.L.C. FZE</p></div>
    <div><h4>Navigate</h4><a href="/">Home</a><a href="/yachts">Our Yachts</a><a href="/services">Services</a><a href="/f1">Abu Dhabi F1</a><a href="/contact">Contact</a><a href="/terms">Terms &amp; Conditions</a></div>
    <div><h4>Concierge</h4><a href="/chat">WhatsApp +971 56 220 6230</a><span>anis@luxx-services.com</span><span>Instagram</span><span>Facebook</span></div>
  </div>
  <div class="wrap ftr-low"><span>© 2026 Luxury Concierge Services. All rights reserved.</span><span>Abu Dhabi</span></div>
  <div class="wrap ftr-demo">This is a demo copy built by <a href="{e(s.greatodeal_url)}" target="_blank" rel="noopener">Greatodeal</a>. It is not the live website and takes no real bookings.</div>
</footer>

<button id="chat-open" class="chat-open" aria-label="Chat with us">{WA}<i id="chat-dot" hidden></i></button>
<section id="chat-box" class="chat-box" hidden aria-label="Chat">
  <div class="chat-top"><img src="/assets/img/logo.png" alt=""><div><b>Abu Dhabi Boats Rental</b><span>Maya, AI assistant · replies in seconds</span></div><a href="/chat" class="chat-full" title="Open the full chat">Full screen</a><button id="chat-x" aria-label="Close">×</button></div>
  <div id="chat-status" class="chat-status" hidden></div>
  <div id="chat-msgs" class="chat-msgs"></div>
  <div id="chat-quick" class="chat-quick"></div>
  <form id="chat-form" class="chat-send"><input id="chat-in" placeholder="Type a message" autocomplete="off" maxlength="800" dir="auto"><button aria-label="Send"><svg viewBox="0 0 24 24"><path d="M3 20l18-8L3 4v6l12 2-12 2z"/></svg></button></form>
</section>

<div id="enq" class="modal" hidden>
  <div class="book" role="dialog" aria-modal="true" aria-labelledby="book-title">
    <button type="button" class="modal-x" data-close aria-label="Close">×</button>
    <aside class="book-side">
      <img src="/assets/img/logo.png" alt="" class="book-logo">
      <p class="eyebrow">Reserve</p><h2 id="book-title">Your day <em>at sea</em></h2>
      <div id="book-boat" class="book-boat"><img id="book-pic" src="/assets/img/hero-main.jpg" alt=""><div><b id="book-name">We help you choose</b><span id="book-rate">Tell us your group and we suggest the right boat.</span></div></div>
      <div class="book-est"><div><span>Estimated price</span><b id="est-total">—</b></div><div><span>Deposit (50%)</span><b id="est-dep">—</b></div><p id="est-note">Choose a boat, people and hours to see the estimate.</p></div>
      <ol class="book-next"><li>We check availability with the boat owner.</li><li>We confirm to you on WhatsApp.</li><li>A 50% deposit secures your date.</li></ol>
    </aside>
    <form id="enq-form" class="book-main" novalidate>
      <div class="book-steps"><span class="on" data-dot="1"><i>1</i>Your trip</span><span data-dot="2"><i>2</i>Your details</span><span data-dot="3"><i>3</i>Done</span></div>
      <section data-step="1">
        <div class="fields">
          <label>Date<input name="date" type="date" required></label>
          <label>Start time<input name="start" type="time" value="16:00"></label>
          <label>Guests<span class="stepper"><button type="button" data-step-btn="people" data-by="-1" aria-label="Fewer guests">−</button><input name="people" type="number" min="1" max="500" value="10" required inputmode="numeric"><button type="button" data-step-btn="people" data-by="1" aria-label="More guests">+</button></span></label>
          <label>Hours<span class="stepper"><button type="button" data-step-btn="hours" data-by="-1" aria-label="Fewer hours">−</button><input name="hours" type="number" min="1" max="48" value="3" required inputmode="numeric"><button type="button" data-step-btn="hours" data-by="1" aria-label="More hours">+</button></span></label>
          <label class="full">Boat<select name="boat" id="enq-boat"><option value="">Help me choose</option></select></label>
          <div class="full"><span class="flabel">Occasion</span><div class="chips" data-chips="trip"><button type="button" data-v="party">Party</button><button type="button" data-v="family">Family</button><button type="button" data-v="fishing">Fishing</button><button type="button" data-v="sunset">Sunset</button><button type="button" data-v="other">Other</button></div></div>
          <div class="full"><span class="flabel">Food on board</span><div class="chips" data-chips="food"><button type="button" data-v="No food">No food</button><button type="button" data-v="Live BBQ">Live BBQ</button><button type="button" data-v="Buffet">Buffet</button><button type="button" data-v="Menu">Menu</button></div></div>
        </div>
        <p class="say" data-say="1" hidden></p>
        <button type="button" class="pill gold wide" id="book-next">Continue</button>
      </section>
      <section data-step="2" hidden>
        <div class="fields">
          <label class="full">Full name<input name="name" required maxlength="80" autocomplete="name"></label>
          <label class="full">Phone / WhatsApp<input name="phone" required maxlength="30" inputmode="tel" autocomplete="tel" placeholder="+971 5x xxx xxxx"></label>
          <label class="full">Anything we should know? <textarea name="notes" rows="3" maxlength="500" placeholder="Birthday, route, special requests"></textarea></label>
        </div>
        <p class="say" data-say="2" hidden></p>
        <div class="book-row"><button type="button" class="pill line" id="book-back">Back</button><button class="pill gold" id="book-send">Send enquiry</button></div>
        <p class="tiny">By clicking ‘Book,’ you agree to our <a href="/terms">Terms &amp; Conditions</a>. Demo: nothing is sent to the real website.</p>
      </section>
      <section data-step="3" hidden class="book-done">
        <svg class="tick" viewBox="0 0 52 52" aria-hidden="true"><circle cx="26" cy="26" r="24"/><path d="M15 27l8 8 15-16"/></svg>
        <h3>Enquiry received</h3><p>Your reference is <b id="done-ref"></b></p>
        <p class="muted" id="done-sum"></p>
        <p class="muted">Our team is checking availability with the boat owner and will confirm shortly. You can follow it in the chat.</p>
        <button type="button" class="pill gold wide" id="done-chat">Open the chat</button>
      </section>
    </form>
  </div>
</div>
<script type="module" src="/assets/site.js?v=2"></script>
</body>
</html>"""


def _head(eyebrow: str, a: str, b: str, sub: str = "") -> str:
    return f'<section class="phead"><p class="eyebrow">{e(eyebrow)}</p><h1>{e(a)} <em>{e(b)}</em></h1><span class="rule"></span>{f"<p>{e(sub)}</p>" if sub else ""}</section>'


def _boat_card(b: dict) -> str:
    c = boats.card(b)
    size = f"{b['length_ft']} ft" if b["length_ft"] else "—"
    code = f'<span class="tag code">{e(b["code"])}</span>' if b["code"] else ""
    count = f'<span class="tag count">{b["photo_count"]} photos</span>' if b["photo_count"] else ""
    img = f'<img src="{e(c["photo"])}" alt="{e(b["name"])}" loading="lazy">' if c["photo"] else ""
    return f"""<article class="yacht">
  <a class="yacht-img" href="/yachts/{e(b['slug'])}">{img}{code}<span class="tag size">{e(size)}</span>{count}</a>
  <div class="yacht-body"><h3>{e(b['name'])}</h3>
    <div class="stats"><div><span>Guests</span><b>{b['guests']}</b></div><div><span>Cabins</span><b>{b['cabins'] or '—'}</b></div><div><span>Length</span><b>{e(size)}</b></div></div>
    <p class="label">Pricing</p><p class="price">{e(b['price_text'])}</p><p class="min">{e(b['min_text'])}</p>
    <div class="yacht-btns"><a class="pill line" href="/yachts/{e(b['slug'])}">View details</a><button class="pill gold" data-enquire="{e(b['slug'])}">Book now</button></div></div>
</article>"""


def _terms_block() -> str:
    return "".join(f"<h3>{e(t)}</h3>" + "".join(f"<p>{e(p)}</p>" for p in ps) for t, ps in TERMS)


def home(db) -> str:  # noqa: ANN001
    cards = "".join(f'<a class="exp" href="/services"><span class="no">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p><span class="more">Explore →</span></a>' for i, (t, d, _) in enumerate(EXPERIENCES, 1))
    std = "".join(f'<div class="std"><span class="no">· {i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></div>' for i, (t, d) in enumerate(STANDARD, 1))
    body = f"""<section class="hero slides"><img class="on" src="/assets/img/hero-main.jpg" alt="" fetchpriority="high"><img data-src="/assets/img/luxx-004-0.jpg" alt=""><img data-src="/assets/img/luxx-001-0.jpg" alt=""><img data-src="/assets/img/luxx-marine-105-0.jpg" alt=""><img data-src="/assets/img/luxx-006-0.jpg" alt="">
  <div class="hero-in"><p class="eyebrow lined">Abu Dhabi · Private Yachting</p><h1>Where Luxury Becomes <em>Personal</em></h1>
    <p>Our team is here to help you choose the perfect yacht for your occasion, group size and celebration.</p>
    <div class="hero-btns"><button class="pill gold" data-chat>Chat With Us</button><button class="pill line" data-enquire>Send An Enquiry</button></div></div></section>
<section class="wrap house"><p class="eyebrow">— The House</p><h2>An elite lifestyle house, at <em>sea level.</em></h2>
  <p>Abu Dhabi Boats Rental, operated by Luxury Concierge Services, offers premium yacht experiences for tourists, residents and corporate clients, with a fleet ranging from 55ft to 120ft.</p>
  <p>Flexible charters from 2 hours to a full day: sightseeing cruises, swimming stops, private celebrations, Formula 1 yacht charters and New Year's Eve fireworks experiences. Backed by over 10 years of experience across Abu Dhabi, Dubai and Phuket.</p>
  <a class="text-link" href="/yachts">Discover the Fleet →</a></section>
<section class="wrap"><p class="eyebrow">— Experiences</p><h2>Curated voyages, <em>tailored for you</em></h2><div class="exp-grid">{cards}</div></section>
<section class="wrap"><p class="eyebrow">— The Standard</p><h2>Quiet luxury, <em>delivered</em></h2><div class="std-grid">{std}</div></section>
<section class="cta"><p class="eyebrow">— Reserve</p><h2>Sail Beyond <em>Ordinary</em></h2><p>Tell us the date. We will deliver the yacht, the crew, and the moment.</p>
  <div class="hero-btns"><button class="pill gold" data-enquire>Reserve Now</button><button class="pill line" data-chat>WhatsApp Concierge</button></div>
  <p class="tiny">By clicking ‘Book,’ you agree to our <a href="/terms">Terms &amp; Conditions</a>.</p></section>
<section class="wrap know"><p class="eyebrow">Good To Know</p><h2>Terms &amp; <em>Conditions</em></h2><div class="terms">{_terms_block()}</div><a class="text-link" href="/terms">Read Full Terms</a></section>"""
    return _page("Luxury Concierge Services, Private Yacht Experiences", "/", body, hero=True)


def yachts(db) -> str:  # noqa: ANN001
    rows = "".join(_boat_card(b) for b in boats.fleet(db))
    maps = f"""<div class="maps">
  <div class="map"><img src="/assets/img/map-cruise.jpg" alt="Abu Dhabi cruise map" loading="lazy"><h3>Abu Dhabi Cruise Map</h3><ul><li>1 Bateen Marina</li><li>2 Emirates Palace</li><li>3 Etihad Towers</li><li>4 Qasr Al Watan</li><li>5 Marina Mall</li><li>6 Corniche</li><li>7 Dolphins Island</li><li>8 Bahraini Island</li><li>Swimming spots: Massnoua Island, Dolphins Island, Bahraini Island</li></ul></div>
  <div class="map"><img src="/assets/img/map-yas.jpg" alt="Yas Marina tour" loading="lazy"><h3>Yas Marina Tour</h3><p class="min">2 hours cruise</p><ul><li>2 hours cruise: Yas Marina, Al Zeina, Al Muneera, Al Bandar, Back to Marina</li><li>4 hours cruise: Yas Marina, Al Zeina, Al Muneera, Raha, Yas Beach</li></ul></div></div>"""
    inc = "".join(f"<li>{e(x)}</li>" for x in INCLUDE)
    body = (_head("The Collection", "Our", "Yachts", "A curated fleet from 55ft to 120ft across Abu Dhabi. Hourly rates, package pricing and full crew included.")
            + f'<section class="wrap"><div class="fleet">{rows}</div></section><section class="wrap">{maps}</section>'
            + f'<section class="cta soft"><p class="eyebrow">All Charters Include</p><h2>Five-star inclusions, <em>every voyage</em></h2><ul class="inc">{inc}</ul><button class="pill gold" data-enquire>Request a Tailored Quote</button></section>')
    return _page("Our Yachts", "/yachts", body)


def yacht(db, slug: str) -> str | None:  # noqa: ANN001
    b = next((x for x in boats.fleet(db) if x["slug"] == slug), None)
    if b is None:
        return None
    size = f"{b['length_ft']} ft" if b["length_ft"] else "—"
    pics = [f"/assets/img/{p}" for p in b["photos"]]
    thumbs = "".join(f'<button class="thumb{" on" if i == 0 else ""}" data-pic="{e(p)}"><img src="{e(p)}" alt="" loading="lazy"></button>' for i, p in enumerate(pics)) if len(pics) > 1 else ""
    notes = "".join(f"<p>{e(n)}</p>" for n in b["notes"])
    about = f'<div class="box"><p class="eyebrow">The Experience</p><p>{e(b["about"])}</p></div>' if b["about"] else ""
    label = b["code"] or b["name"]
    body = f"""<section class="wrap detail"><a class="back" href="/yachts">← Back to the fleet</a>
  <div class="detail-grid"><div class="gallery">{f'<img id="big" src="{e(pics[0])}" alt="{e(b["name"])}">' if pics else '<div class="nopic"></div>'}<div class="thumbs">{thumbs}</div></div>
  <div><p class="eyebrow">{e(b['code'])}</p><h1>{e(b['name'])}</h1><span class="rule left"></span>
    <div class="box rate"><p class="label">Rate</p><p class="big">{e(b['price_text'])}</p><p class="min">{e(b['min_text'])}</p></div>
    <div class="facts"><div><span>Guests</span><b>{b['guests']}</b></div><div><span>Cabins</span><b>{b['cabins'] or '—'}</b></div><div><span>Length</span><b>{e(size)}</b></div><div><span>Minimum</span><b>{e(b['min_text'] or '—')}</b></div></div>
    {about}<div class="notes">{notes}</div>
    <button class="pill gold wide" data-enquire="{e(b['slug'])}">Book {e(label)}</button>
    <button class="pill line wide" data-chat="Is {e(b['name'])} available? How much is it?">Ask about this boat in chat</button>
    <p class="tiny">By clicking ‘Book,’ you agree to our <a href="/terms">Terms &amp; Conditions</a>.</p></div></div></section>"""
    return _page(b["name"], "/yachts", body)


def services(db) -> str:  # noqa: ANN001
    cards = "".join(f'<article class="svc"><span class="no">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p><ul>{"".join(f"<li>{e(x)}</li>" for x in lines)}</ul><button class="text-link" data-chat="I would like to ask about: {e(t)}">Enquire →</button></article>'
                    for i, (t, d, lines) in enumerate(EXPERIENCES, 1))
    body = (_head("Tailored Experiences at Sea", "Exclusive", "Services", "Only the yacht service experiences listed on the original website, refined for private charters across Abu Dhabi.")
            + f'<section class="wrap"><div class="svc-grid">{cards}</div></section>'
            + '<section class="cta soft"><p class="eyebrow">Included Standards</p><h2>Professionally crewed, <em>fully insured</em></h2><p>Every yacht is maintained to premium standards with licensed captains and crew, transparent pricing, and VIP-level service.</p></section>')
    return _page("Exclusive Services", "/services", body)


def f1(db) -> str:  # noqa: ANN001
    pick = [b for b in boats.fleet(db) if b["slug"] in ("luxx-001", "luxx-002", "luxx-004", "luxx-marine-105")]
    body = f"""<section class="hero short"><img src="/assets/img/luxx-004-0.jpg" alt="">
  <div class="hero-in"><p class="eyebrow lined">Once a year · The world comes to Yas Marina</p><h1>Abu Dhabi <em>Grand Prix</em></h1>
    <p>Experience Formula 1 from Your Private Yacht. VIP Berths at Yas Marina Circuit. Reserve Early.</p>
    <div class="hero-btns"><button class="pill gold" data-enquire>Reserve Your F1 Yacht</button><a class="pill line" href="/yachts">View Fleet</a></div>
    <p class="tiny">By clicking ‘Book,’ you agree to our <a href="/terms">Terms &amp; Conditions</a>.</p></div></section>
<section class="wrap"><p class="eyebrow">F1 Fleet</p><h2>Curated <em>race-week yachts</em></h2><div class="fleet">{''.join(_boat_card(b) for b in pick)}</div></section>
<section class="cta"><p class="eyebrow">Reservations</p><h2>Race week sells out <em>months</em> in advance.</h2><button class="pill gold" data-chat="I want a yacht for the Abu Dhabi Grand Prix">WhatsApp Reservations</button></section>"""
    return _page("Abu Dhabi Grand Prix", "/f1", body, hero=True)


def for_sale(db) -> str:  # noqa: ANN001
    body = (_head("Private Acquisition", "Yachts for", "Sale", "A private selection of yachts available for purchase, supported by discreet concierge guidance.")
            + '<section class="cta soft"><p>Tell us what you are looking for and our team will send you the current selection.</p><button class="pill gold" data-chat="I am interested in buying a yacht">Ask our concierge</button></section>')
    return _page("Yachts for Sale", "/yachts-for-sale", body)


def contact(db) -> str:  # noqa: ANN001
    body = (_head("Concierge Desk", "Speak with our", "team", "Available 24/7 across Abu Dhabi. WhatsApp is our fastest channel.")
            + """<section class="wrap"><div class="contact">
  <div class="box"><p class="label">Primary</p><h3>WhatsApp Concierge</h3><p class="big">+971 56 220 6230</p><button class="pill gold" data-chat>Open Chat</button></div>
  <div class="box"><p class="label">Direct Line</p><p class="big">+971 56 705 3380</p></div>
  <div class="box"><p class="label">Email</p><p class="big">anis@luxx-services.com</p></div>
  <div class="box"><p class="label">Service Area</p><p class="big">Abu Dhabi, UAE</p><p class="label" style="margin-top:14px">Social</p><p>Instagram · Facebook</p></div>
</div><div class="center"><button class="pill line" data-enquire>Send An Enquiry</button></div></section>""")
    return _page("Contact", "/contact", body)


def terms(db) -> str:  # noqa: ANN001
    body = _head("Legal", "Terms &", "Conditions") + f'<section class="wrap know"><div class="terms">{_terms_block()}</div><p class="muted">Operated by Luxury Concierge Services L.L.C. FZE, Abu Dhabi.</p></section>'
    return _page("Terms & Conditions", "/terms", body)


def chat_page(db) -> str:  # noqa: ANN001
    body = """<section class="wa-page"><div class="wa-phone" id="chat-page">
  <div class="chat-top"><a href="/" class="wa-back" aria-label="Back">←</a><img src="/assets/img/logo.png" alt=""><div><b>Abu Dhabi Boats Rental</b><span>Maya, AI assistant · online</span></div></div>
  <div id="page-status" class="chat-status" hidden></div>
  <div id="page-msgs" class="chat-msgs"></div><div id="page-quick" class="chat-quick"></div>
  <form id="page-form" class="chat-send"><input id="page-in" placeholder="Type a message" autocomplete="off" maxlength="800" dir="auto"><button aria-label="Send"><svg viewBox="0 0 24 24"><path d="M3 20l18-8L3 4v6l12 2-12 2z"/></svg></button></form>
</div><p class="wa-note">This is how the AI answers your customers on WhatsApp. Ask it anything: "Is it available?", "How much?", or write in Arabic.<br>Every chat lands in <a href="/crm">Sam's CRM</a> as a request.</p></section>"""
    return _page("Chat", "/chat", body)


PAGES = {"": home, "yachts": yachts, "services": services, "f1": f1, "yachts-for-sale": for_sale, "contact": contact, "terms": terms, "chat": chat_page}
