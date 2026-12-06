# FAMA Farmer Advisory and Market Assistant

FAMA is a proposed web and telephone service for Nigerian smallholder farmers. Its advisory feature answers questions from approved agricultural guides and cites the passages it uses. Its price feature looks up dated records for a commodity and location through a separate service.

Read the [proposal analysis and execution plan](docs/execution-plan.md) for milestones and acceptance checks. The first coding milestone is to index a few approved guides for one crop and retrieve the right passage with a typed question. The same search will later receive a confirmed speech-to-text transcript.

## Project layout

~~~text
fama/
├── backend/
│   ├── app/
│   │   ├── api/                  FastAPI routes for web chat and webhooks
│   │   ├── services/
│   │   │   ├── advisory/         Ingestion, search, citations, and abstention
│   │   │   ├── voice/            Call turns, transcript confirmation, and playback
│   │   │   ├── prices/           Location lookups, source mapping, and cache
│   │   │   └── admin/            Source management, expert review, and moderation
│   │   └── adapters/             Clients for models, telephony, and price APIs
│   ├── migrations/              PostgreSQL and pgvector schema changes
│   └── tests/                   Backend unit and integration tests
├── frontend/                    React web client
├── data/
│   └── corpus/                  Source register and local corpus files
├── evaluation/                  Research datasets, metrics, and run records
└── docs/                        Proposal analysis and execution plan
~~~

Open the advisory folder, corpus register, and backend migrations first. Add files within those folders as each milestone needs them.
