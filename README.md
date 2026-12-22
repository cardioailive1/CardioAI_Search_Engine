# CardioAI Search Engine

A public search engine for CardioAI products, with agents behind it that find leads 24/7, follow up, close and make sure every invoice gets paid.

- `backend/` Express API, agent scheduler, PostgreSQL
- `frontend/` the site: search, product pages, quotes, invoices, and the dashboard at `/app`. The API serves it, so there is one address and no CORS setup.
- `render.yaml` creates one web service (`cardioai-search`) and one database

Design: dark and light themes (toggle top right, remembered per browser), CardioAI blue, sky and coral, Archivo type.

## Deploy on Render

1. Merge this into the repository's main branch.
2. In Render choose **New > Blueprint** and pick the repository.
3. Enter `ADMIN_EMAIL` and `ADMIN_PASSWORD` (12+ characters) in Render. Every other key can be added later.
4. Open the service address, go to **Sign in**, and fill in **Settings > Postal address**. Sales emails wait until it is there.

## Turn on each part

| Key | What it turns on |
|---|---|
| `NEXGEN_API_KEY` (create it at nexgenaiconsole.com > API Keys) | Powers the agents with your own NexGen models: search answers, written emails, articles, the agent builder. `ANTHROPIC_API_KEY` works as a backup. Without either, agents use plain templates. |
| `BRAVE_SEARCH_API_KEY` | The Web tab and the Scout agent. Paid per search; `DAILY_WEB_SEARCHES` caps it. |
| `RESEND_API_KEY`, `EMAIL_FROM` | Sending email. Verify a sending domain or subdomain in Resend first. Until then emails wait in the Outbox. |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` | Card payments. Point a Stripe webhook at `<address>/api/hooks/stripe` for `checkout.session.completed` and `checkout.session.async_payment_succeeded`. |

Google Ads lead forms, Zapier and email replies connect through the addresses in **Settings**.

## Search engine optimisation

- Home, product and published article pages are sent with their own title, description, canonical address, share preview, structured data and readable text.
- `/sitemap.xml` updates itself when you add a product or publish an article. `/robots.txt` points to it.
- Sign-in, dashboard, quote, invoice, unsubscribe and search result pages are marked `noindex`.
- After deploying: if you use your own domain, set `APP_URL` to it. Add the site in Google Search Console (put the code in `GOOGLE_SITE_VERIFICATION`) and submit `sitemap.xml`.

## What agents do without asking

| Agent | On its own | Waits for you |
|---|---|---|
| Scout, Qualifier, Indexer | Everything | |
| Outreach, Closer | Nothing by default. Set to automatic, they email only people who contacted you first. | Emails to companies Scout found or you imported, always. Quotes, always. |
| Collector | Issues monthly invoices, sends reminders, confirms Stripe payments | Phone calls for long-overdue invoices |
| Ad Manager | Drafts ads. Set to automatic, it publishes and pauses them in this search engine. | Google Ads budget and publishing |
| Content Writer | Drafts | Publishing |

## Healthcare guardrails

- Emails, ads and articles that claim FDA clearance, certification, guarantees, diagnosis or prevention, accuracy figures (sensitivity, AUC, percent accurate) or that a product replaces a clinician are blocked. A blocked email is cancelled and cannot be approved; a blocked ad cannot be saved; a flagged article cannot be published until reworded. The agents are also told these rules in their instructions.
- The public enquiry form rejects Social Security numbers, medical record numbers, dates of birth and patient IDs. Patient data never belongs here.
- Marketing email carries your postal address and an unsubscribe link, honours a daily cap, and stops for anyone who unsubscribed or asked to stop by reply.
- Product facts live under **Products** in the dashboard. Agents only use what is written there, so check it before turning agents to automatic. No prices are set; products show "Ask for a price" until you add plans.

Rules for unsolicited business email differ by country. Check the ones for the places you sell to before approving cold email.

## Run locally

```bash
cd backend && npm install && node ../frontend/build.js
DATABASE_URL=postgres://localhost/cardioai ADMIN_EMAIL=you@example.com ADMIN_PASSWORD=at-least-12-chars npm start
# http://localhost:4000

TEST_DATABASE_URL=postgres://localhost/empty_test_db npm test   # wipes that database
```
