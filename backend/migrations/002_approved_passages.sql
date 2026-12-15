-- Join on both keys so approval of one revision cannot expose another.
CREATE OR REPLACE VIEW fama_approved_passages AS
SELECT c.source_id, c.version, c.chunk_id, c.location, c.passage,
       s.publisher, s.title, s.url
FROM fama_chunks c
JOIN fama_sources s USING (source_id, version)
WHERE s.review_status = 'approved';
