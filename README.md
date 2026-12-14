# Abu Dhabi Boats Rental demo

A client demo for Sam, Abu Dhabi Boats Rental (abudhabiboatsrental.com). Live at boats-demo.greatodeal.tech, port 8450. Sample bookings only; his live website is never touched.

## What is in it

1. **Website demo** (`/`): a copy of his front end: same colours, fonts, logo, 25 boats, photos, prices and sections. Pages: Home, Fleet, each boat, Services, F1, Contact, Yachts for Sale, Terms.
2. **AI chat**: a chat button on every page and a WhatsApp-style chat page (`/chat`). English and Arabic. It answers only from `knowledge/boats.json` and `knowledge/faq.md`, asks Sam's questions one by one, suggests a boat, gives the price and the 50% deposit. It never confirms availability: it says "I'll check availability with our team and confirm shortly."
3. **CRM for Sam** (`/crm`, demo login): Dashboard, Requests inbox, Pipeline, Chats, Follow-ups, Boats, Settings, and a bell that rings on a new request.

## How the pieces fit

| File | Job |
|---|---|
| `knowledge/boats.json`, `knowledge/faq.md` | Everything the AI may say. Change a price here and the site, the AI and the CRM all follow. |
| `app/boats.py` | Adds up every price from the boat's own rate. Nothing is guessed. |
| `app/chat.py`, `app/tools.py`, `app/prompts.py` | The AI chat (Claude), its tools, and the check that cuts any "it is available" before Sam said so. |
| `app/desk.py` | Sam's buttons and the messages the AI sends: confirmed, not available, deposit received, follow-ups (2 hours, 1 day), deposit reminders (3 hours, 1 day). |
| `app/site.py` | The website copy. |
| `app/seed.py` | 6 sample requests and 4 sample chats, made fresh every day. |
| `app/quiz.py` | 10 customer questions to the real AI: real prices only, never confirms availability. |

## Run it

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # set DEMO_PASSWORD, SECRET_KEY and ANTHROPIC_API_KEY
.venv/bin/uvicorn app.main:app --port 8450
.venv/bin/python -m pytest -q
.venv/bin/python -m app.quiz
```

## Server

First time: `bash /var/www/boats-demo/deploy/setup.sh`, then `certbot --nginx -d boats-demo.greatodeal.tech`.
Updates: `bash /var/www/boats-demo/deploy/update.sh`.

## Sample only

- The 6 requests and 4 chats marked "Sample".
- Messages reach the customer in the website chat. His real WhatsApp number is not connected.
- No payment is taken: "Deposit received" is a button Sam presses.
- The enquiry form saves into this demo only.
