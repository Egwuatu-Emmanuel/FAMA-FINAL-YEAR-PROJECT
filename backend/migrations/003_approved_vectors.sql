-- Retrieval candidates for one model at a time. The caller must also filter
-- by model and dimension before applying a distance operator.
CREATE OR REPLACE VIEW fama_approved_vectors AS
SELECT c.source_id, c.version, c.chunk_id, c.location, c.passage,
       c.embedding, c.embedding_model, vector_dims(c.embedding) AS dimensions
FROM fama_chunks AS c
JOIN fama_sources AS s USING (source_id, version)
WHERE s.review_status = 'approved'
  AND c.embedding IS NOT NULL
  AND NULLIF(btrim(c.embedding_model), '') IS NOT NULL
  AND vector_norm(c.embedding) > 0;
