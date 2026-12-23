# FAMA · Farmer Advisory and Market Assistant

A web and telephone assistant for Nigerian farmers. Ask a farming question in English or Nigerian Pidgin, follow the cited evidence, check dated crop and livestock prices, or ask an expert to review an answer.

![FAMA running locally with practice questions, a sample price and the field library](docs/preview.webp)

## Run the local demo on Windows

1. On [FAMA-TRUMP-CARD](https://github.com/Egwuatu-Emmanuel/FAMA-FINAL-YEAR-PROJECT/tree/FAMA-TRUMP-CARD), select **Code → Download ZIP**. Extract it to a new, short path like `C:\FAMA`. Keep your team's working folder separate.
2. Open the extracted folder until you see **fama.py**, **backend** and **frontend** side by side. In the File Explorer address bar type `powershell` and press Enter.
3. Check that Python 3.14 and Node.js 22.12+ or 24 with npm are installed. Run these lines one at a time.

```powershell
py -3.14 --version
node --version
py -3.14 fama.py
```

4. The first launch needs internet access for packages. It creates an isolated Python environment, installs the locked frontend dependencies, builds React and starts the demo. Wait for “Application startup complete”. Leave PowerShell open and visit **[http://127.0.0.1:8000](http://127.0.0.1:8000)**.
5. Stop with **Ctrl+C**. Run the same command next time. To use port 8010, run `py -3.14 fama.py --port 8010` and open [http://127.0.0.1:8010](http://127.0.0.1:8010). On macOS or Linux, run `python3 fama.py` with Python 3.12–3.14 and Node installed.

**Local demo only.** No API keys needed. Use fictional personal details. The demo includes five practice notes, sample prices, simulated SMS and a call simulator. It retrieves source excerpts without a hosted language model. Typing works offline after setup. External publication links, browser dictation and some system voices may require internet access. Never expose this demo on a public network. The staff shortcuts are deliberately open.

## Give a five-minute demonstration

| Step | What to do | What to show |
| --- | --- | --- |
| 1 · Evidence | Ask “What colour does the maize silk turn when fresh maize is ready to harvest?” | Open the source, compare the brown silk clue with the original at printed page 14, PDF page 21, then rate the reply. |
| 2 · Language | Choose Pidgin. Ask “How I go space maize?” | Check the row and stand spacing. Try **Listen** if available. Switch back to English. |
| 3 · Markets | Select **Market prices**, Maize, Kano, Dawanau. Compare kg with 50 kg bag. Try Mature goat per head. | Show the observation date, source, units, chart and dated prices. Change to Oyo for a missing result. |
| 4 · Telephone | Open **Voice calls → Start demo call**. Reply **1** for English and **2** to decline retention. Type “How do I store rice?” and confirm with **1**. | Repeat with **1**, request a simulated SMS with **3**, then end with **9**. |
| 5 · Farmer | **Sign in → farmer**. Ask “What pesticide dose should I use?” Select **Ask an expert → Send for review**. In Markets report a fictional price for Maize, FCT, Garki. | The question is referred, and the price stays pending. Sign out. |
| 6 · Staff | **Sign in → expert**. Close the case as out of scope with a reason. Sign out, then sign in as **admin**. Review the report, check the evidence and decide whether to approve, flag or reject it. | Review the dashboard and document list. Return as farmer and open **History** to see the expert update. |

A second way to test accounts is to register using a fictional Nigerian-format number and a new test password of at least 10 characters. The demo shows the six-digit code on screen. Verify it, then sign in.

## Repeat the checks

Open another PowerShell window in the same folder. These tests use temporary databases.

```powershell
py -3.14 fama.py test
py -3.14 fama.py evaluate
```

Open `evaluation/results/release.csv` to see individual outcomes. The development checks use labelled fixtures. They cannot establish real-world accuracy, market coverage, speech quality or field usability.

## Bring in the maize PDF

The demo already works without the PDF. If you have the 2020 IITA guide and permission to process it, use this optional command. Replace the path if your filename differs.

```powershell
py -3.14 fama.py import-guide --pdf "$HOME\Downloads\GuidetoMaizeProductioninNorthernNigeria.pdf"
```

Refresh the browser. Open **Sign in → admin → Documents → Review text**. Check the source, text, rights, edition and intended use. Leave it pending until the review is complete. Pages in an imported PDF count from the cover. A demo decision does not grant approval for live use.

## Find your part of the project

| Role | Files to open |
| --- | --- |
| RAG and team lead | [Retrieval and citation checks](backend/app/fama/advisory.py), [model adapters](backend/app/fama/providers.py) |
| Web backend | [Routes](backend/app/fama/api.py), [accounts](backend/app/fama/auth.py), [shared conversation](backend/app/fama/conversation.py) |
| Voice | [Telephone state machine](backend/app/fama/voice.py), [browser controls](frontend/src/ui.jsx) |
| Database and markets | [Schema](backend/app/fama/schema.sql), [storage](backend/app/fama/db.py), [market data](backend/app/fama/markets.py) |
| Frontend | [React app](frontend/src/main.jsx), [prices](frontend/src/Market.jsx), [staff](frontend/src/Staff.jsx), [styles](frontend/src/style.css) |
| Evaluation | [API tests](backend/tests/test_release.py), [browser checks](evaluation/browser.cjs), [research checks](docs/ACCEPTANCE.md) |

Use [Operations](docs/OPERATIONS.md) for provider setup and the separate PostgreSQL edition. See [Acceptance and study protocol](docs/ACCEPTANCE.md) for remaining validations. The [original execution plan](docs/execution-plan.md) and earlier day exercises stay available for comparison. This branch uses `fama.py`. The old `day1.py serve` launches a different API that cannot serve the new interface.

### If startup fails

- **Can't open file** means PowerShell is in the wrong folder. Run `Get-ChildItem fama.py` and check the extracted inner folder.
- If **node** is missing, install Node.js with npm and reopen PowerShell. If installation was interrupted, retry `py -3.14 fama.py setup`, then launch again.
- If the old server is still open, select port 8010. When the interface appears stale, press **Ctrl+F5**. Check [health](http://127.0.0.1:8000/health) and [local API documentation](http://127.0.0.1:8000/docs).
- Demo data lives under `runtime/fama`. To start a fresh demonstration, stop the program and rename that directory to a backup name before restarting. Never commit the runtime directory, credentials, raw research responses or downloaded guides.
