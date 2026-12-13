-- Everything in this check rolls back. This fixed ID is reserved for the check.
BEGIN;
DO $check$
DECLARE
    copies integer;
    nearest text;
    pass integer;
BEGIN
    IF EXISTS (SELECT FROM fama_sources WHERE source_id = '__day1_test__') THEN
        RAISE EXCEPTION 'Reserved test ID already exists. Use a clean practice database.';
    END IF;
    FOR pass IN 1..2 LOOP
        INSERT INTO fama_sources VALUES
            ('__day1_test__','v1','Practice notebook','FAMA','/demo-guide','demo')
            ON CONFLICT (source_id, version) DO NOTHING;
        INSERT INTO fama_chunks VALUES
            ('__day1_test__','v1','label','Harvest labels','Plot code and basket number','[1,0,0]','toy-3'),
            ('__day1_test__','v1','rain','Rainfall log','Gauge reading','[0,1,0]','toy-3')
            ON CONFLICT (source_id, version, chunk_id) DO NOTHING;
    END LOOP;
    SELECT count(*) INTO copies FROM fama_chunks WHERE source_id = '__day1_test__';
    IF copies <> 2 THEN RAISE EXCEPTION 'Expected two unique chunks, got %', copies; END IF;
    SELECT chunk_id INTO STRICT nearest FROM fama_chunks
        WHERE source_id = '__day1_test__' AND embedding_model = 'toy-3'
        ORDER BY embedding <-> '[0.9,0.1,0]'::vector LIMIT 1;
    IF nearest <> 'label' THEN RAISE EXCEPTION 'Unexpected nearest vector: %', nearest; END IF;
    UPDATE fama_sources SET review_status = 'retired' WHERE source_id = '__day1_test__';
    IF EXISTS (SELECT FROM fama_chunks JOIN fama_sources USING (source_id, version)
               WHERE source_id = '__day1_test__' AND review_status IN ('demo', 'approved')) THEN
        RAISE EXCEPTION 'A retired source remained visible';
    END IF;
END
$check$;
ROLLBACK;
