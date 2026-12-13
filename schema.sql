CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT,                          -- NULL for sample profiles, so they can't sign in
  first_name    TEXT    NOT NULL,
  gender        TEXT    NOT NULL DEFAULT '',
  seeking       TEXT    NOT NULL DEFAULT '',
  birthdate     TEXT    NOT NULL DEFAULT '',   -- YYYY-MM-DD
  city          TEXT    NOT NULL DEFAULT '',
  job           TEXT    NOT NULL DEFAULT '',
  bio           TEXT    NOT NULL DEFAULT '',
  interests     TEXT    NOT NULL DEFAULT '[]', -- JSON list of strings
  color_a       TEXT    NOT NULL,              -- avatar gradient colors
  color_b       TEXT    NOT NULL,
  is_sample     INTEGER NOT NULL DEFAULT 0,
  likes_back    INTEGER NOT NULL DEFAULT 0,    -- sample profiles that like anyone who likes them
  created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- One row per "like" or "pass". A match is two people who liked each other.
CREATE TABLE IF NOT EXISTS swipes (
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  target_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  liked      INTEGER NOT NULL,                 -- 1 = like, 0 = pass
  created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  PRIMARY KEY (user_id, target_id)
);

CREATE TABLE IF NOT EXISTS messages (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  sender_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body         TEXT    NOT NULL,
  created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_messages_pair ON messages (sender_id, recipient_id);
