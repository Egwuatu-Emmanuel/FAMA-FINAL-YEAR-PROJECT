import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { PGlite } from '@electric-sql/pglite';
import { vector } from '@electric-sql/pglite/vector';

const read = name => readFile(new URL(name, import.meta.url), 'utf8');

async function importPassages(db, {source, passages}) {
  const {source_id, version, title, publisher, source_url} = source;
  return db.transaction(async tx => {
    // A repeat import must preserve the reviewer's decision.
    await tx.query(
      `INSERT INTO fama_sources (source_id, version, title, publisher, url, review_status)
       VALUES ($1, $2, $3, $4, $5, 'pending')
       ON CONFLICT (source_id, version) DO NOTHING`,
      [source_id, version, title, publisher, source_url]);
    for (const row of passages) {
      const location = row.section + ', printed page ' + row.printed_page + ', PDF page ' + row.pdf_page;
      const result = await tx.query(
        `INSERT INTO fama_chunks (source_id, version, chunk_id, location, passage)
         VALUES ($1, $2, $3, $4, $5)
         ON CONFLICT (source_id, version, chunk_id) DO NOTHING RETURNING chunk_id`,
        [source_id, version, row.id, location, row.text]);
      if (result.rows.length === 0) {
        const prior = await tx.query(
          `SELECT location, passage FROM fama_chunks
           WHERE source_id=$1 AND version=$2 AND chunk_id=$3`, [source_id, version, row.id]);
        assert.equal(prior.rows[0].passage, row.text, 'Passage changed. Register a new revision.');
        assert.equal(prior.rows[0].location, location, 'Location changed. Register a new revision.');
      }
    }
  });
}

const fixture = {
  source: {source_id:'fixture', version:'1', title:'Test', publisher:'Team', source_url:'/fixture'},
  passages: [{id:'a', section:'Field log', printed_page:1, pdf_page:2, text:'Test entry.'}]
};
const db = await PGlite.create({extensions: {vector}});
try {
  await db.exec(await read('../migrations/001_day1_sources.sql'));
  await db.exec(await read('../migrations/002_approved_passages.sql'));
  const count = async sql => (await db.query(sql)).rows[0].n;
  const approved = () => count('SELECT count(*)::int AS n FROM fama_approved_passages');
  await importPassages(db, fixture);
  await importPassages(db, fixture);
  assert.equal(await count("SELECT count(*)::int AS n FROM fama_chunks WHERE source_id='fixture'"), 1);
  assert.equal(await approved(), 0);
  await db.exec("UPDATE fama_sources SET review_status='approved' WHERE source_id='fixture'");
  assert.equal(await approved(), 1);

  // The same source ID and chunk ID are legal across different editions.
  const revision = {
    source: {...fixture.source, version: '2'},
    passages: [{...fixture.passages[0], text: 'Revised test entry.'}]
  };
  await importPassages(db, revision);
  const visible = async () => (await db.query(
    "SELECT version, passage FROM fama_approved_passages WHERE source_id='fixture' ORDER BY version"
  )).rows;
  assert.deepEqual(await visible(), [{version: '1', passage: 'Test entry.'}]);
  await db.exec("UPDATE fama_sources SET review_status='retired' WHERE source_id='fixture' AND version='1'");
  assert.deepEqual(await visible(), []);
  await db.exec("UPDATE fama_sources SET review_status='approved' WHERE source_id='fixture' AND version='2'");
  await importPassages(db, revision);
  assert.deepEqual(await visible(), [{version: '2', passage: 'Revised test entry.'}]);

  // A conflicting row must also roll back the successful first insert.
  const conflict = {
    source: revision.source,
    passages: [
      {...revision.passages[0], id: 'temporary'},
      {...revision.passages[0], text: 'Overwritten without a new version.'}
    ]
  };
  await assert.rejects(importPassages(db, conflict), /Passage changed/);
  assert.equal(await count("SELECT count(*)::int AS n FROM fama_chunks WHERE chunk_id='temporary'"), 0);
  assert.equal(await count("SELECT count(*)::int AS n FROM fama_chunks WHERE source_id='fixture'"), 2);
  assert.deepEqual(await visible(), [{version: '2', passage: 'Revised test entry.'}]);
  console.log('PASS - revisions stay separate, conflicting re-import rolled back.');

  await db.exec("UPDATE fama_sources SET review_status='retired' WHERE source_id='fixture'");
  await importPassages(db, fixture);
  assert.equal(await approved(), 0);
  console.log('PASS - test document visible counts: pending 0, approved 1, retired 0.');

  if (process.argv.includes('--guide')) {
    const guide = JSON.parse(await read('../../data/corpus/processed/day2-maize.json'));
    assert.equal(guide.source.source_id, 'iita-maize-ng-2020');
    assert.equal(guide.source.review_status, 'pending', 'This lab expects the Day 2 pending guide.');
    assert.ok(guide.passages.length > 0);
    const total = () => count("SELECT count(*)::int AS n FROM fama_chunks WHERE source_id='iita-maize-ng-2020'");
    assert.equal(new Set(guide.passages.map(row => row.id)).size, guide.passages.length);
    await importPassages(db, guide);
    const first = await total();
    await importPassages(db, guide);
    const second = await total();
    assert.equal(first, guide.passages.length);
    assert.equal(first, second);
    assert.equal(await approved(), 0);
    console.log('PASS - first load', first, 'second load', second, 'approved rows 0.');
  }
} finally {
  await db.close();
}
