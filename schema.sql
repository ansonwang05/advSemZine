CREATE TABLE IF NOT EXISTS users (
  id            BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email         TEXT        NOT NULL,
  password_hash TEXT,                              -- NULL for sample profiles, so they can't sign in
  first_name    TEXT        NOT NULL,
  gender        TEXT        NOT NULL DEFAULT '',
  seeking       TEXT        NOT NULL DEFAULT '',
  birthdate     DATE        NOT NULL,
  city          TEXT        NOT NULL DEFAULT '',
  job           TEXT        NOT NULL DEFAULT '',
  bio           TEXT        NOT NULL DEFAULT '',
  interests     TEXT[]      NOT NULL DEFAULT '{}',
  color_a       TEXT        NOT NULL,              -- avatar gradient colors
  color_b       TEXT        NOT NULL,
  is_sample     BOOLEAN     NOT NULL DEFAULT FALSE,
  likes_back    BOOLEAN     NOT NULL DEFAULT FALSE, -- sample profiles that like anyone who likes them
  links         INTEGER     NOT NULL DEFAULT 0 CHECK (links >= 0), -- pretend currency for messaging AI profiles
  pretend_spent_cents INTEGER NOT NULL DEFAULT 0,  -- pretend dollars "spent" on links, to show how it adds up
  deleted_at    TIMESTAMPTZ,                       -- set when the user deletes their account; removed for good 30 days later
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Emails are unique regardless of upper/lower case.
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower ON users (lower(email));

-- One row per "like" or "pass". A match is two people who liked each other.
CREATE TABLE IF NOT EXISTS swipes (
  user_id    BIGINT      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  target_id  BIGINT      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  liked      BOOLEAN     NOT NULL,               -- true = like, false = pass
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, target_id)
);

CREATE TABLE IF NOT EXISTS messages (
  id           BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sender_id    BIGINT      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipient_id BIGINT      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body         TEXT        NOT NULL,
  cost         INTEGER     NOT NULL DEFAULT 0,     -- links spent on this message (0 = free)
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_messages_pair ON messages (sender_id, recipient_id);

-- Adds the newer columns to databases created before they existed.
ALTER TABLE users ADD COLUMN IF NOT EXISTS links INTEGER NOT NULL DEFAULT 0 CHECK (links >= 0);
ALTER TABLE messages ADD COLUMN IF NOT EXISTS cost INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS pretend_spent_cents INTEGER NOT NULL DEFAULT 0;
