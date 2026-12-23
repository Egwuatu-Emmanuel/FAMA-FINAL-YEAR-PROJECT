CREATE TABLE IF NOT EXISTS users(
 id TEXT PRIMARY KEY, phone TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('farmer','expert','admin')), created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS challenges(
 phone TEXT PRIMARY KEY, password TEXT NOT NULL, digest TEXT NOT NULL, attempts INTEGER NOT NULL, expires BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
 token TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), expires BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS docs(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, publisher TEXT NOT NULL, version TEXT NOT NULL, link TEXT NOT NULL,
 topic TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','approved','retired')),
 created TEXT NOT NULL, UNIQUE(title,publisher,version)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_edition ON docs(title,publisher) WHERE status='approved';
CREATE TABLE IF NOT EXISTS passages(
 id TEXT PRIMARY KEY, doc TEXT NOT NULL REFERENCES docs(id), page INTEGER NOT NULL,
 seq INTEGER NOT NULL, body TEXT NOT NULL, pidgin TEXT NOT NULL, model TEXT, embedding VECTOR(768),
 UNIQUE(doc,seq)
);
CREATE TABLE IF NOT EXISTS messages(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL,
 lang TEXT NOT NULL, kind TEXT NOT NULL, refs TEXT NOT NULL, score REAL NOT NULL, created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_idx ON messages(owner,created);
CREATE TABLE IF NOT EXISTS feedback(
 message TEXT PRIMARY KEY REFERENCES messages(id), rating INTEGER CHECK(rating BETWEEN 1 AND 5), comment TEXT
);
CREATE TABLE IF NOT EXISTS reviews(
 id TEXT PRIMARY KEY, message TEXT UNIQUE NOT NULL REFERENCES messages(id), status TEXT NOT NULL,
 reason TEXT NOT NULL, note TEXT, citation TEXT, expert TEXT REFERENCES users(id), updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS catalog(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('commodity','unit','state','market')),
 label TEXT NOT NULL, parent TEXT NOT NULL, active INTEGER NOT NULL, UNIQUE(kind,label,parent)
);
CREATE TABLE IF NOT EXISTS prices(
 id TEXT PRIMARY KEY, commodity TEXT NOT NULL, unit TEXT NOT NULL, state TEXT NOT NULL,
 market TEXT NOT NULL, kobo BIGINT NOT NULL CHECK(kobo>0), observed TEXT NOT NULL, fetched TEXT NOT NULL,
 source TEXT NOT NULL, link TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('pending','approved','flagged','rejected')),
 reporter TEXT NOT NULL, note TEXT NOT NULL, UNIQUE(commodity,unit,state,market,observed,source,reporter)
);
CREATE INDEX IF NOT EXISTS latest_idx ON prices(commodity,unit,state,status,observed);
CREATE TABLE IF NOT EXISTS syncs(started TEXT NOT NULL, finished TEXT NOT NULL, source TEXT NOT NULL, added INTEGER NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(at TEXT NOT NULL, channel TEXT NOT NULL, kind TEXT NOT NULL, reference TEXT);
CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, started TEXT NOT NULL, lang TEXT, consent TEXT NOT NULL, sms TEXT, outcome TEXT);
CREATE TABLE IF NOT EXISTS transcripts(call_id TEXT REFERENCES calls(id), question TEXT, answer TEXT, expires BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS audit(at TEXT NOT NULL, actor TEXT NOT NULL, event TEXT NOT NULL, target TEXT NOT NULL);
