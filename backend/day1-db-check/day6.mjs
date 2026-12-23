// Local disposable database. No API key or external database required.
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { PGlite } from '@electric-sql/pglite';
import { vector } from '@electric-sql/pglite/vector';

const db = await PGlite.create({extensions: {vector}});
const read = p => readFile(new URL(p, import.meta.url), 'utf8');
const model = 'demo-3d';
const query = [1, 0, 0];
const asVector = v => JSON.stringify(v);

async function nearest(v, name = model, k = 3) {
  if (!Array.isArray(v) || !v.length || !v.every(Number.isFinite) || !v.some(x => x !== 0))
    throw new Error('Expected a finite nonzero query vector');
  if (!Number.isInteger(k) || k < 1 || k > 5) throw new Error('Invalid limit');
  // Materialize first so a different vector dimension cannot reach the operator.
  const result = await db.query(`
    WITH candidates AS MATERIALIZED (
      SELECT * FROM fama_approved_vectors
      WHERE embedding_model=$1 AND dimensions=$2
    )
    SELECT source_id, version, chunk_id, location, embedding <=> $3::vector AS distance
    FROM candidates
    ORDER BY distance, source_id, version, chunk_id LIMIT $4`,
    [name, v.length, asVector(v), k]);
  return result.rows.map(r => r.version + '/' + r.chunk_id);
}

async function source(version, status) {
  await db.query(`INSERT INTO fama_sources
    (source_id,version,title,publisher,url,review_status)
    VALUES ('fixture',$1,'Demo','Team','/sample',$2)`, [version, status]);
}

async function chunk(version, id, v, name = model) {
  await db.query(`INSERT INTO fama_chunks
    (source_id,version,chunk_id,location,passage,embedding,embedding_model)
    VALUES ('fixture',$1,$2,'p. 1','Synthetic example',$3::vector,$4)`,
    [version, id, asVector(v), name]);
}

try {
  for (const file of ['001_day1_sources.sql', '002_approved_passages.sql',
                      '003_approved_vectors.sql']) {
    await db.exec(await read('../migrations/' + file));
  }
  await source('1','approved');
  await source('2','pending');
  await source('3','retired');
  await chunk('1','silk',[0.9,0.1,0]);
  await chunk('1','rain',[0.1,0.9,0]);
  await chunk('2','silk',[1,0,0]);
  await chunk('3','old',[1,0,0]);
  await chunk('1','wrong-model',[1,0,0],'another-model');
  await chunk('1','wrong-dim',[1,0]);
  await chunk('1','zero',[0,0,0]);
  await chunk('1','blank-model',[1,0,0],'  ');
  assert.deepEqual(await nearest(query), ['1/silk','1/rain']);
  assert.deepEqual(await nearest(query, model, 1), ['1/silk']);
  assert.deepEqual(await nearest([0,1,0], model, 1), ['1/rain']);
  assert.deepEqual(await nearest(query, 'unavailable'), []);
  await assert.rejects(nearest([0,0,0]), /nonzero/);
  await assert.rejects(nearest([1,NaN,0]), /nonzero/);
  await assert.rejects(nearest(query, model, 6), /limit/);
  console.log('PASS model, dimensions, top-k and zero-vector rules');
  await db.exec("UPDATE fama_sources SET review_status='approved' WHERE version='2'");
  assert.deepEqual(await nearest(query), ['2/silk','1/silk','1/rain']);
  await db.exec("UPDATE fama_sources SET review_status='retired' WHERE version='2'");
  assert.deepEqual(await nearest(query), ['1/silk','1/rain']);
  console.log('PASS pending and retired versions stay out of the ranking');

  if (process.argv.includes('--guide')) {
    const data = JSON.parse(await read('../../data/corpus/processed/day2-maize.json'));
    const {source, passages} = data;
    assert.equal(source.review_status,'pending');
    assert.equal(source.source_id,'iita-maize-ng-2020');
    assert.ok(passages.length > 0);
    assert.equal(new Set(passages.map(p => p.id)).size, passages.length);
    await db.transaction(async tx => {
      await tx.query(`INSERT INTO fama_sources
        (source_id,version,title,publisher,url,review_status)
        VALUES ($1,$2,$3,$4,$5,'pending')`,
        [source.source_id, source.version, source.title, source.publisher, source.source_url]);
      for (const row of passages) {
        await tx.query(`INSERT INTO fama_chunks
          (source_id,version,chunk_id,location,passage) VALUES ($1,$2,$3,$4,$5)`,
          [source.source_id, source.version, row.id, 'p. ' + row.printed_page, row.text]);
      }
    });
    const counts = await db.query(`SELECT count(*)::int AS total,
      count(embedding)::int AS embedded FROM fama_chunks WHERE source_id=$1`,
      [source.source_id]);
    assert.equal(counts.rows[0].total, passages.length);
    assert.equal(counts.rows[0].embedded, 0);
    assert.deepEqual(await nearest(query), ['1/silk','1/rain']);
    console.log('PASS real guide rows', passages.length, 'embedded 0, still pending');
  }
} finally {
  await db.close();
}
