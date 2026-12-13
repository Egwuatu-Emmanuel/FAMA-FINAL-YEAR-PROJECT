BEGIN;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS fama_sources (
    source_id text NOT NULL,
    version text NOT NULL,
    title text NOT NULL,
    publisher text NOT NULL,
    url text NOT NULL,
    review_status text NOT NULL CHECK (review_status IN ('demo','pending','approved','retired')),
    PRIMARY KEY (source_id, version)
);
CREATE TABLE IF NOT EXISTS fama_chunks (
    source_id text NOT NULL,
    version text NOT NULL,
    chunk_id text NOT NULL,
    location text NOT NULL,
    passage text NOT NULL,
    embedding vector,
    embedding_model text,
    CHECK ((embedding IS NULL) = (embedding_model IS NULL)),
    PRIMARY KEY (source_id, version, chunk_id),
    FOREIGN KEY (source_id, version) REFERENCES fama_sources (source_id, version)
);
COMMIT;
