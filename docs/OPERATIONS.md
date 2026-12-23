# FAMA operations guide

Use [the local demo](../README.md) for a presentation. This guide covers a separate, connected pilot. Plan for provider charges, source licences, approval of data processing and real users' consent before connecting it.

## 1. Pick the right environment

| Component | Local demonstration | Connected pilot |
| --- | --- | --- |
| Web | React and Vite compiled by the launcher | Static assets built in the Docker image and served by FastAPI |
| Storage | SQLite under runtime/fama | PostgreSQL 16 with pgvector in a named volume |
| Advisory | BM25, phrase and coverage ranking, cited excerpts | Same search plus OpenAI embeddings, vector retrieval, fusion, optional Cohere reranking and OpenAI generation |
| Phone | Simulated keypad and transcripts, optional browser dictation and playback | Signed Twilio webhooks, Gather and Say, SMS with status callbacks |
| Identity | Fictional numbers, visible verification code and three shortcuts | Nigerian mobile sign-up with SMS verification. Staff access granted by an operator |
| Prices | Labelled, invented observations in four states or territories | WFP crop records via HDX, optional contracted JSON feed, moderated reports |

Production mode has no demo accounts, displayed OTP, simulated calls, sample notes or sample prices. The launcher refuses production settings. Use separate directories and databases. A demo never needs your credentials.

## 2. Prepare a private staging installation

Use a host with Docker Compose v2, a domain you control and a reverse proxy that terminates HTTPS. Start with an isolated host. Read the settings before starting a connected service. The live worker tries to refresh the WFP feed on startup.

1. From the branch root copy `.env.example` to `.env`. Use a secret manager on a shared server. Keep all secrets off GitHub, out of screenshots and out of chat.
2. Generate different random values for `DB_PASSWORD` and `FAMA_SECRET`. Generate each separately with `py -3.14 -c "import secrets; print(secrets.token_urlsafe(48))"`. The database password must be safe in a URL. The app requires at least 32 characters for the signing secret. Changing that secret invalidates current sessions and verification codes.
3. Set `FAMA_ORIGIN` to the exact public origin, such as `https://fama.example.org`, with no path, port rewrite or trailing slash. Configure a valid TLS certificate. Proxy only that host to `127.0.0.1:8080`. Preserve the original Host, path and query string. Restrict incoming forwarded headers to your trusted proxy. Set proxy request limits and avoid logging cookies, query strings, request bodies or call details. Buffer uploads and send Content-Length. The app rejects chunked writes.
4. Set up the approved services below. Start the stack. PowerShell commands work from the directory containing compose.yaml.

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail 50 web
```

5. Visit `https://YOUR-HOST/health` and check for `{"status":"ok"}`. Open the site. Confirm the demo label and quick-role buttons are absent. The application and database should be the only running project services. PostgreSQL must have no public port.
6. Register and verify separate staff test accounts using authorised Nigerian phones. On the server replace the example placeholders below with their verified numbers in +234 format. Verify the person and assigned role first. Each change clears that account's sessions.

```powershell
docker compose exec web python -m backend.app.fama.manage admin YOUR_ADMIN_NUMBER
docker compose exec web python -m backend.app.fama.manage expert YOUR_EXPERT_NUMBER
```

Use the same command with `farmer` to remove staff access. The administrator manages the catalogue, prices and guides. Only an expert can send a correction.

**Operating limits.** Use exactly one web worker and one instance. Call state, guest feedback and request throttles are process-local. A restart ends in-progress calls. Move those to a shared transactional store before scaling out. Limit database connections and concurrency at the proxy, apply provider spending caps, isolate the operator account, rotate credentials, monitor database growth and test encrypted backups and restoration. The bundled Compose database account bootstraps the extension and schema. Restrict application privileges and separate migrations from routine queries before a public launch. Schema setup creates missing objects. It does not migrate a legacy Day 1 database.

## 3. Index approved evidence

- Configure `OPENAI_API_KEY` for embeddings and cited generation. Defaults are text-embedding-3-small with 768 dimensions and `FAMA_CHAT_MODEL=gpt-4.1-mini`. An optional `COHERE_API_KEY` enables rerank-v3.5. Without OpenAI the service uses keyword retrieval and extracts. Check model access and processing terms with your own accounts.
- The administrator opens **Documents → Add a guide or new edition**. Record the publisher, exact source title, publication date or version, HTTPS link and tags including crop or animal. Upload trusted, licensed PDF or UTF-8 text up to 5 MB. PDFs must be text-readable, at most 150 pages, without encryption or embedded attachments. Extraction has size and basic content checks. Use a separate malware scan and resource limits for untrusted files.
- **Review text** shows the extracted passages. Check numbers, table rows, units and page breaks against the original. Keep a private source register including language, owner, use rights, review date, reviewer, expiry and permission for model processing. The upload stores extracted text. Keep the original edition securely with its publisher link. This system does not perform OCR or photo diagnosis.
- Until approved, a document cannot enter a public answer. **Approve this edition** indexes it and retires a previous edition of the same publisher and title in one transaction. **Reindex edition** refreshes vectors after configuration changes. **Retire** removes the source from new results while earlier citations stay in saved history. Review use rights before any reindex. A failed embedding request rolls back approval.
- Passages contain up to 300 words with a 60-word overlap inside the same physical page. Word count approximates the design token window. Keyword scoring runs in Python on approved passages. The connected database supplies cosine search through pgvector. Reciprocal rank fusion shortlists up to 30 candidates, then reranking and a relevance threshold select up to five. Tune `FAMA_THRESHOLD` on the development split only. Default 0.58 is a score cutoff, never a calibrated probability.
- The model returns individual claims with passage IDs and literal supporting quotes. The server checks membership, quotes and numerical consistency and supplies the citation metadata. A missing model or network failure can return a labelled excerpt. Weak evidence, unsafe wording or invalid citations trigger a referral. Matching text alone cannot guarantee correctness. Have an extension specialist check relevance, interpretation and safety. Language detection and crop filters are heuristic.

## 4. Connect telephone and SMS

1. Select a Twilio account with verified inbound voice routing for your intended callers and approved outbound SMS delivery to the destination network. Confirm number availability, restrictions, rates and delivery with your provider before spending money.
2. Configure `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` for SMS and `FAMA_CALL_NUMBER` for the displayed dial-in number. For inbound voice configure **POST** to `https://YOUR-HOST/api/phone/incoming`. Leave the query string intact on subsequent turns. Twilio signatures and account identity are checked on voice and SMS callbacks.
3. Test a consented call in each supported language. Choose **1** for English or **2** for Nigerian Pidgin. **1** allows transcript retention and **2** declines. Confirm the transcribed question or choose **2** to retry. The answer menu offers **1** repeat, **2** new question, **3** SMS and **9** end. **4** submits a referred question for review when the caller consented. This queues a review without promising a callback.
4. Visit **Admin desk → Overview** to inspect consent and SMS outcomes. A submitted SMS has yet to receive delivery confirmation. The sender includes a status callback at `/api/phone/sms/{call-id}`. Test an unavailable sender, a silent caller, low confidence, repeated menu selections and a failed delivery.

The gateway uses English recognition and speech synthesis with Pidgin prompts and response text. Pidgin speech accuracy and pronunciation need local testing. Browser recognition uses en-NG when available. Browser or carrier processing may occur externally. Hausa stays disabled pending field evidence. The call flow is synchronous. Measure real gateway timeout behaviour and add a wait-and-poll step before production if provider latency exceeds the call budget.

## 5. Configure market data

**Primary feed.** [WFP food prices for Nigeria via HDX](https://data.humdata.org/dataset/wfp-food-prices-for-nigeria) supplies the configured crop adapter. It resolves the CSV through the package API. It accepts mapped commodities, NGN, retail, actual observations in kg from the past 400 days. Coverage and freshness vary. Rice varieties and maize colours remain separate. Confirm data rights, schema and availability at staging. If a source fails the service keeps its previous dated observations.

**Livestock and additional crops.** Set `FAMA_PRICE_FEED` to a trusted HTTPS JSON endpoint and `FAMA_PRICE_SOURCE` to its public attribution page. Arrange an approved provider or organisation-controlled adapter for the following contract. Keep credentials out of source links. This illustrative record is fictional.

```json
{
  "observations": [
    {
      "commodity": "Mature goat",
      "unit": "head",
      "state": "Kano",
      "market": "Dawanau",
      "currency": "NGN",
      "date": "2026-01-15",
      "ngn": "73000.50"
    }
  ]
}
```

- Register additional commodity classes under **Catalogue** first. Use the exact active names for commodity, state and unit. Use FCT for Abuja. Crop units are kg, 50 kg bag and 100 kg bag. Livestock is sold per head within one class. No unspecified bag conversion. Never infer an animal's class.
- Successful feeds are cached for 24 hours. Maintenance checks every five minutes, with a 15-minute retry interval after an unsuccessful refresh. A price lookup can trigger a background refresh. **Sync market prices** requests an immediate run. Check each source's timestamp, state and accepted row count. Reload the catalogue after new markets are discovered.
- Storage uses integer kobo. Weights are converted by mass only. A state-level query returns one latest observation. An explicitly requested market can fall back to another market in the same state, labelled on screen. An observation older than `FAMA_PRICE_DAYS` (45 by default) is labelled stale. The latest date wins, with feeds ahead of reports for tied dates. Trends need three different dates with the same commodity, source, state, market and original unit.
- Farmer reports are pending until an administrator approves them. Flag a suspicious observation for further checking or reject it. When sources are missing the answer states that no approved price is available.

## 6. Safeguards and retention

Accounts use Argon2id, expiring verification challenges with attempt limits, and a revocable, opaque one-hour session in an HttpOnly SameSite=Strict cookie. The connected cookie requires HTTPS. This design uses a server session instead of the proposed JWT refresh flow. All writes from the web client use a same-origin custom header. Add edge request limits and abuse monitoring before accepting public traffic.

Guest replies stay in memory for up to 30 minutes for feedback. A guest rating saves an empty message record. Explicitly reporting a question shares the exchange with the expert. Signed-in questions persist in history and corrections appear there. Phone records retain outcome metadata. FAMA stores no call audio. With consent, confirmed transcripts and phone referral content are purged or redacted after 30 days during maintenance. Set provider retention independently. Establish documented deletion, retention and access procedures for accounts, histories, reports, backups and provider logs before collecting real data. Keep all field records out of Git.

To stop without deleting the named volume use `docker compose stop`. Record the deployed Git commit and verify a backup before changing code. For rollback restore the previous application image and compatible database backup in a staging environment first.
