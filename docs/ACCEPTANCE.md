# FAMA acceptance and research checks

The classroom build uses fixtures. The connected pilot requires real accounts, approved publications, actual observations and field participants. Keep those results in separate reports. A passing fixture check is evidence of software behaviour on the stated input only.

## What each role can verify

| Proposal scope | Exercise | Passing behaviour |
| --- | --- | --- |
| FR-01 and FR-20 · identity | Register a test number, try an invalid code, then verify. Sign in and out. Repeat a question as a guest. | Codes expire. Protected actions require the right role. Guest history is unavailable. Another account cannot read or rate your private answers. |
| FR-02–04 · grounded answers | Ask the fresh maize harvest and spacing questions, a question on an unsupported crop and a request for a pesticide dose. | Supported answers show a source, version, publisher, page and evidence. Weak or high-risk questions are referred. |
| FR-05–07 and FR-18 · voice | Confirm and correct transcripts, repeat, request an SMS, ask a price question and end a call. Repeat without transcript consent. | Declining retention still allows service. Replayed turns fail. The SMS outcome is visible separately from the spoken answer. No declined transcript persists. |
| FR-08–12 · markets | Compare kg with 50 kg, a mature goat with a crop, a missing market, an older observation, and a report before and after approval. | Price, unit, location, date, source, fallback and trend agree with stored records. Unknown weights request clarification. |
| FR-13–14 · feedback | Rate one answer and refer another. Try submitting a correction without evidence. Then complete a review as expert. | Corrections require an approved source. An out-of-scope decision needs a reason. The signed-in farmer sees the decision in History. |
| FR-15 · sources | Upload trusted text with a unique title. Search while pending, approve, upload and approve a new version, then retire it. | Only approved versions appear in new answers. Previous citations remain readable. |
| FR-16–17 · operations | Disable a market, try an invalid report, run a refresh against a controlled staging feed, then simulate a provider outage. | Catalogue constraints hold, stale records stay labelled and a failed refresh cannot invent a price. |
| FR-19 · monitoring | Compare the dashboard against a controlled number of questions, calls, ratings, reviews and approvals. | Counts and audit actions reconcile. An administrator cannot respond as an expert. |
| FR-21 · exclusion | Check farmer input controls. | No photo diagnosis. PDF or text ingestion is restricted to administrators. |

## Reproducible local run

In the directory containing fama.py use the [Windows setup](../README.md). From PowerShell run the following.

```powershell
py -3.14 fama.py setup
py -3.14 fama.py test
py -3.14 fama.py evaluate
```

- The API tests exercise FastAPI through its ASGI interface and temporary SQLite stores. They include mocked provider contracts, access checks, source editions, risk handling, numerical validation, overlapping passages, consent, call replay, retries and unit conversion.
- The development suite runs nine excerpt cases, nine referral cases and six market queries. The price matrix covers ten commodities in five states or territories. Four locations are seeded and Oyo is deliberately empty, so 40 of 50 combinations should be present. A present value must match the stored amount. `evaluation/results/release.csv` holds the question results.
- The latency probe times 72 local conversation calls using 20 threads. Its p95 excludes internet, real model inference, speech, HTTP transport and production database latency.

### Optional browser regression on Windows

Use Node with Playwright and an installed Edge browser. The following keeps test packages under ignored runtime storage. Adjust the Python subfolder if using another version.

```powershell
npm.cmd install --prefix runtime/browser --no-save --no-audit --no-fund playwright
$env:NODE_PATH = (Resolve-Path "runtime/browser/node_modules").Path
$env:FAMA_PYTHON = (Resolve-Path ".venv/fama314/Scripts/python.exe").Path
$env:FAMA_BROWSER = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
node evaluation/browser.cjs
```

The test opens the compiled React build at two viewport widths, 1366 and 360 pixels. Requests are routed to an in-process API client with isolated data. The test checks layout overflow and completes chat, feedback, price lookup and reporting, expert correction, administrator approval, farmer history and simulated telephone flows. It disables speech synthesis. It cannot verify microphone capture, spoken quality, secure cookies through a reverse proxy, real SMS or network availability.

## Connected pilot gates

1. **Data quality.** Start with 3–5 authorised publications for one crop. Record extraction errors, passage IDs, edition, language, scope, licence and review decisions. Expand toward the proposal's 50–150 documents only where useful material and permission exist. Freeze a versioned snapshot and the model settings for each experiment.
2. **Advisory evaluation.** Prepare around 150 questions. Use about 30% for development and the remainder for a locked test. Group translations and paraphrases in the same split. Include practical, unanswerable and high-risk cases. Obtain independent expert references for approximately 50 cases. Report Hit@5 with manually labelled relevant IDs, unnecessary refusals and correct refusals. The target for out-of-corpus refusals is at least 90%.
3. **Paired study.** Use the same model and a shared reference for answers with and without retrieval. Predefine scoring for abstentions. Keep the evaluator blind to the system label. Separately measure RAGAS faithfulness, answer relevance and context precision against the saved passages using a version-pinned evaluator with permission to access the data. The faithfulness target is at least 0.80. The included human score tool is independent of RAGAS.
4. **Voice.** Use consented calls on actual networks in English and Nigerian Pidgin. Compare typed, corrected and raw transcripts. Check language, units, location, key facts, noise and failures. Target word error rate at most 25% for each language, median speech-end to playback at most six seconds and p90 at most ten seconds. Only enable another language such as Hausa after validating recognition, answers and playback with speakers.
5. **Prices.** Compare at least 50 independent source records with what the interface displays. Include missing and stale rows, conversions, animal classes and other-market fallback. Measure coverage, age, accuracy and time separately for fresh, cached and failed requests. Label all manually supplied data.
6. **Usability and load.** Test with at least 20 consenting participants from the intended population. Record task completion, help required and SUS by group. Target mean SUS of at least 68. Measure real HTTP p95 with 20 concurrent users against the eight-second goal. Include failure counts, cold starts and model timeouts. Run a database restore drill and test the connected integrations before public use.

### Prepare the paired comparison

Use a private research environment containing the branch and `backend/requirements-study.txt` dependencies. Set the same environment variables as the connected pilot but point at a separate, approved study database. No demo credentials or participant identifiers. Save de-identified inputs privately under `evaluation/results`, which Git ignores.

The CSV header is `case_id,language,question,answerable,reference`. Use en or pcm, 1 or 0, and the same expert reference for both responses. An operator must first confirm the data-processing permissions and spending limit. **The collect command sends questions and retrieved material to configured providers and can cost money.** The comparison is separate from the public routes.

```powershell
python -m evaluation.comparison collect evaluation/results/cases.csv evaluation/results/run01 --allow-provider-calls
```

Keep private-key.jsonl and settings.json private. Give blinded.jsonl to authorised evaluators only. For each rubric metric, create a consensus CSV with header `case_id,A,B` and two scores between zero and one. Use one row per case. A trained evaluator should review any unsafe output before wider access. The collection command will stop if the generator falls back to an excerpt. Keep interrupted runs separate. The score command reports means, refusal counts and the two-sided paired Wilcoxon test when the scores differ.

```powershell
python -m evaluation.comparison score evaluation/results/ratings.csv evaluation/results/run01
```

The scripts do not create human ratings or claim a study outcome. Verify the rubric, effect sizes, ties, assumptions and treatment of abstentions with the research supervisor.

### Score de-identified field records

Use a speech CSV with header `language,reference,hypothesis,seconds,completed`. The reference is a human transcript, hypothesis is recogniser output, seconds measures response latency and completed is 0 or 1. Use a SUS CSV with headers `Q1,Q2,Q3,Q4,Q5,Q6,Q7,Q8,Q9,Q10` and one row of ten raw ratings from 1 through 5 per participant. Do not put names, phone numbers or recorded audio into Git.

```powershell
py -3.14 -m evaluation.field_metrics speech evaluation/results/speech.csv
py -3.14 -m evaluation.field_metrics sus evaluation/results/sus.csv
```

For each result keep the branch commit, test date, environment, corpus and model versions, sample size, method, expected behaviour, observed behaviour, errors and next action. Preserve negative findings.
