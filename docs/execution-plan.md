# FAMA proposal analysis and execution plan

Start with an English text-to-retrieval prototype in Python and PostgreSQL with pgvector. A typed question gives the advisory team a reproducible way to check whether it found the right evidence. Once search works, the same advisory service can accept the text produced by the speech-to-text model and feed a cited answer to text-to-speech.

## What the proposal commits to

| Area | Proposal requirement | Reference |
| --- | --- | --- |
| Advice | Answer from approved agricultural material relevant to Nigerian farmers. Return each source's title, publisher, date and link. Decline and offer expert referral for weak evidence or high-risk questions. | Objective 3 and FR-02–04, FR-14–15 |
| Search | Use PostgreSQL with pgvector for semantic search, combine it with keyword search, and re-rank the merged results before generation. | §§3.6.4–3.6.5.1 and 3.8 |
| Channels | Support React web chat and a phone channel. Confirm the transcript, read the answer aloud, and optionally send an SMS summary. English and Nigerian Pidgin are planned, with Hausa conditional on measured quality. | Objective 4, FR-05–07, FR-18 and §3.6.5.2 |
| Market prices | Look up dated crop and livestock observations by commodity, unit and location. Cache and normalize API results, show the record's date and source, and label any stale or broader-location fallback. | Objective 5, FR-08–12, FR-17 and §3.6.5.3 |
| Evaluation | Measure advice quality and abstention, compare with the same model without retrieval, and assess speech, price-data quality and usability independently. | RQ3–RQ6 and §§3.7–3.9 |

The proposed stack is React with Vite and Tailwind, Python 3.12 with FastAPI, and PostgreSQL 16 with pgvector. Keep one backend with separate advisory, voice, prices and administration modules. The proposal leaves the answer model, speech models and provider choices open. Choose them after checking quality, latency and cost against the intended demo environment.

## How a question moves through FAMA

~~~text
Indexing   approved PDF → cleaned passages → embeddings and metadata in PostgreSQL

Web chat   typed question ────────────────┐
Phone      call audio → confirmed text ────┤
                                          ├─ farm advice → search → check evidence → cited answer or referral
                                          └─ market price → cache or API → dated observation or no data

Delivery   web displays the result, and the phone channel reads a shorter version aloud
~~~

A passage is a short extract from an approved guide. An embedding is a numeric representation of its meaning. Search compares the question embedding with the stored passage embeddings, while keyword search catches exact names that semantic search may miss. Generation then turns selected passages into an answer. The database stores the passage text and its reference so a citation can lead back to the guide.

## Build milestones

The steps below follow the proposal's two-week sprints. The first coding milestone is an early checkpoint inside Sprint 1.

| Sprint | Work | Completion check |
| --- | --- | --- |
| 0 · Setup | Record scope decisions, agree source review with the team, and set up the local PostgreSQL database. In parallel, check whether candidate speech services and price APIs can serve the target languages, commodities and markets. | A repeatable database setup, pilot corpus list, and a short record of provider feasibility. |
| 1 · Corpus and retrieval | Start with one crop, such as maize, and 3–5 approved text-readable PDFs. Extract and inspect the text, preserve page or section locations, split into passages, embed them, and store them in pgvector. Build exact vector search first, then keyword search, Reciprocal Rank Fusion and re-ranking. | A typed question returns ranked passages with source metadata. Re-running ingestion leaves a single copy of each passage for the same source version. Retired documents disappear from new results. |
| 2 · Grounded generation | Send selected evidence as context. Validate cited chunk IDs and resolve them to source metadata on the server. Add low-evidence abstention and a review handoff, then expose the advisory function through FastAPI. | A supported question returns a cited answer. Unanswerable, high-risk and invalid-citation cases produce the expected abstention or referral. |
| 3 · Web and accounts | Connect React chat to the shared advisory service. Add source cards, feedback, accounts and source administration. | A farmer can ask a question, inspect sources and report an answer. An administrator can retire a source and trigger re-indexing. |
| 4 · Phone channel | Start with simulated confirmed transcripts. Then add call handling, language selection, STT confidence and caller confirmation, text-to-speech and the optional SMS path. Test English and Pidgin first and evaluate Hausa against an agreed gate. | Typed and confirmed spoken versions of the same question use the same advisory service. A low-confidence transcript triggers a repeat prompt. |
| 5 · Price service | Build the first data adapter for a source with demonstrated coverage. Map commodity, unit, market and state, then add caching, dated fallbacks, and web or voice price delivery. | An available result is traceable to an observed price and its unit, location, date and source. Missing results produce a clear no-data response. |
| 6 · Moderation and hardening | Complete expert review and price-report moderation. Verify consent and retention behaviour for call data, source retirement and provider failures. Measure latency under load. | Review items and corrected answers follow the agreed workflow. Error and overload cases have documented responses. |
| 7 · Evaluation | Freeze the tested corpus and configurations. Run the held-out advisory comparison, expert review, recorded call tests, price checks and usability study. | Reproducible results mapped to the proposal's targets, including failures and performance by language. |

## First coding milestone

1. Register 3–5 usable guides. Record the publisher, title, date or version, URL, language, reuse permission and approval status. Choose ten development questions with hand-labelled expected passages, including paraphrases, exact crop or pest names and a few questions with no supporting passage.
2. Create database migrations for source documents and chunks. Give each source version and chunk a stable ID. Store page or section, text, token count and the embedding model/version alongside the data needed for lookup. Start with the proposal's overlapping 300–500-token passages and inspect tables and numbered steps for extraction errors. Match the embedding dimension to the schema and verify the model can encode the chosen chunk length without truncation.
3. Run a local text command that takes one question and prints up to five passage matches with their scores and source locations. Use the same embedding model for indexing and querying. Inspect the answerable cases by hand and record Hit@5, the share with a known relevant passage in the first five results.
4. Add keyword results and compare dense-only, keyword-only and combined rankings on the same development cases. Tune the number of final passages and a threshold on the development set after adding the re-ranker. Record separate results for missed evidence and correct declines once abstention is implemented. Measure search latency before deciding when to add the proposal's HNSW index.

## Advisory handoff

Give the advisory service a text question, the requested language and its channel. The voice service handles audio, checks the STT confidence when available and confirms the transcript with the caller before asking the advisory service. Preserve the confirmed text and any normalized or translated query as distinct values during processing, so the team can tell where a failure started. For Pidgin and, if enabled, Hausa, evaluate the proposal's English translation step with named crops, units and locations included in the test set.

An advisory response has a status, answer or decline message, and source objects with chunk ID, title, publisher, date or version, link and page or section. Suggested statuses are **answered**, **abstained**, **referral** and **temporarily unavailable**. Keep operational errors separate from weak evidence. Resolve source links from the database and discard citations outside the retrieved chunks. Review whether the cited text actually supports the claims, since a matching citation ID only verifies where it points.

## Design decisions to resolve

| Decision | Proposed implementation |
| --- | --- |
| High-risk questions | FR-04 calls for referral on high-risk questions. The algorithm in §3.6.5.1 permits an answer when an authoritative passage exists. Apply the stricter FR-04 behaviour for the prototype and confirm the final policy with the supervisor and extension experts. |
| Keyword ranking | Table 3.10 suggests PostgreSQL full-text search, and the pseudocode names BM25. Use PostgreSQL's built-in ranking as the first lexical baseline, label it accurately, and choose an exact BM25 implementation if the supervisor requires it. [PostgreSQL text-search ranking](https://www.postgresql.org/docs/16/textsearch-controls.html) · [pgvector hybrid search](https://github.com/pgvector/pgvector#hybrid-search) |
| Source coverage | Start with one crop and verify that the chosen passages answer the pilot questions. Expand toward the proposal's 50–150 documents and selected crop and livestock topics as suitable sources are approved. Preserve retired versions for older citations. |
| Voice and price readiness | Confirm provider availability, per-language speech quality, actual crop and livestock coverage, and usage limits before committing to hosting or paid APIs. Record the observation date separately from the fetch time when checking price freshness. |

## Evaluation for the final report

- Build toward the proposal's roughly 150 advisory questions. Reserve about 30% for development and 70% for held-out testing. Keep translated and paraphrased versions of a question in the same split. Include out-of-corpus questions and work with an expert on the proposed subset of about 50 reference answers and blind ratings.
- Report RAGAs faithfulness, answer relevance and context precision, plus abstention accuracy and the answer rate. The proposal's provisional targets are mean faithfulness of at least 0.80 and at least 90% of out-of-corpus questions correctly declined. Track unnecessary declines on answerable questions.
- For RQ3, run the same model on the same held-out questions with and without retrieval. Give the evaluator identical approved reference evidence for both answers so the comparison is meaningful, and agree the scoring rules for abstentions before testing. Report the RAG pipeline's faithfulness against its own retrieved passages separately. Use the proposal's paired Wilcoxon signed-rank test for the comparison. [Ragas faithfulness definition](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/)
- Compare performance on typed text, manually corrected transcripts and raw STT transcripts to pinpoint speech errors versus retrieval errors. Report WER by language and elapsed time from the end of speech to the start of playback. The proposal targets WER of at most 25% for English and Pidgin, and voice response time of at most 6 seconds at the median and 10 seconds at the 90th percentile.
- For the broader system, keep separate evidence for price coverage, record age, source fidelity after unit normalization, cache versus live latency, and usability. Store evaluation configurations and approved, de-identified fixtures separately from live service data.
