import { readFile } from 'node:fs/promises';
import { PGlite } from '@electric-sql/pglite';
import { vector } from '@electric-sql/pglite/vector';

const db = await PGlite.create({ extensions: { vector } });
try {
  const schema = await readFile(new URL('../migrations/001_day1_sources.sql', import.meta.url), 'utf8');
  await db.exec(schema);
  await db.exec(schema);
  const check = await readFile(new URL('../tests/day1_db.sql', import.meta.url), 'utf8');
  await db.exec(check);
  const { rows } = await db.query('SELECT version() AS engine');
  console.log(rows[0].engine);
  console.log('PASS: portable SQL check, repeat insert, vector lookup and source retirement.');
} finally {
  await db.close();
}
