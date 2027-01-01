-- D1 schema for the ONE WORLD marketplace (database `oneworld`)
-- Dumped from sqlite_master on 2026-12-16 via the Cloudflare API. Recreate with:
--   wrangler d1 execute oneworld --remote --file=schema.sql

CREATE TABLE _cf_KV (
        key TEXT PRIMARY KEY,
        value BLOB
      ) WITHOUT ROWID;

CREATE TABLE ai_usage (
  id        TEXT PRIMARY KEY,
  ts        TEXT NOT NULL,
  kind      TEXT NOT NULL,
  ip_hash   TEXT,
  lang      TEXT,
  neurons   REAL NOT NULL DEFAULT 0,
  ok        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE clicks (
  id             TEXT PRIMARY KEY,
  product_id     TEXT NOT NULL,
  vendor_id      TEXT NOT NULL,
  ts             TEXT NOT NULL,
  lang           TEXT,
  ua             TEXT,
  ip_hash        TEXT,
  ref            TEXT,
  converted      INTEGER NOT NULL DEFAULT 0,
  order_ref      TEXT,
  order_amount   REAL,
  order_currency TEXT,
  commission     REAL,
  converted_at   TEXT
, is_bot INTEGER NOT NULL DEFAULT 0, commission_currency TEXT);

CREATE TABLE contact_messages (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL,
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL,
  read_at    TEXT
);

CREATE TABLE login_attempts (
  ip_hash TEXT NOT NULL,
  ts      TEXT NOT NULL,
  kind    TEXT NOT NULL
);

CREATE TABLE media (
  id         TEXT PRIMARY KEY,
  mime       TEXT NOT NULL,
  data       TEXT NOT NULL,
  byte_size  INTEGER NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE pageviews (id TEXT PRIMARY KEY, path TEXT NOT NULL, lang TEXT, ts TEXT NOT NULL, ua TEXT, ip_hash TEXT, ref TEXT, is_bot INTEGER NOT NULL DEFAULT 0);

CREATE TABLE product_details (
  product_id TEXT PRIMARY KEY,
  image2     TEXT,
  image3     TEXT,
  video_url  TEXT,
  specs_ar   TEXT,
  specs_en   TEXT,
  FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE products (
  id          TEXT PRIMARY KEY,
  vendor_id   TEXT NOT NULL,
  slug        TEXT NOT NULL UNIQUE,
  title_ar    TEXT,
  title_en    TEXT NOT NULL,
  desc_ar     TEXT,
  desc_en     TEXT,
  price       REAL NOT NULL,
  currency    TEXT NOT NULL,
  buy_url     TEXT NOT NULL,
  category    TEXT NOT NULL,
  ships_from  TEXT NOT NULL,
  image_url   TEXT,
  status      TEXT NOT NULL DEFAULT 'pending',
  review_note TEXT,
  reviewed_at TEXT,
  created_at  TEXT NOT NULL, commission_pct REAL, price_verified INTEGER NOT NULL DEFAULT 0, ai_disclosure TEXT NOT NULL DEFAULT 'unknown',
  FOREIGN KEY (vendor_id) REFERENCES vendors(id)
);

CREATE TABLE reviews (
  id           TEXT PRIMARY KEY,
  token        TEXT NOT NULL UNIQUE,
  click_id     TEXT NOT NULL UNIQUE,
  product_id   TEXT NOT NULL,
  vendor_id    TEXT NOT NULL,
  rating       INTEGER,
  body         TEXT,
  name         TEXT,
  created_at   TEXT NOT NULL,
  submitted_at TEXT
);

CREATE TABLE settings (
  k TEXT PRIMARY KEY,
  v TEXT NOT NULL
);

CREATE TABLE vendors (
  id              TEXT PRIMARY KEY,
  email           TEXT NOT NULL UNIQUE,
  password_hash   TEXT NOT NULL,
  store_name      TEXT NOT NULL,
  slug            TEXT NOT NULL UNIQUE,
  country         TEXT NOT NULL,
  commission_rate REAL NOT NULL,
  status          TEXT NOT NULL DEFAULT 'active',
  created_at      TEXT NOT NULL
, track_param TEXT, track_value TEXT, track_sub_param TEXT, store_desc TEXT, store_url TEXT, commission_accepted_at TEXT, commission_accepted_rate REAL);

CREATE INDEX idx_ai_usage_ip ON ai_usage(ip_hash, ts);

CREATE INDEX idx_ai_usage_ts ON ai_usage(ts);

CREATE INDEX idx_clicks_product ON clicks(product_id);

CREATE INDEX idx_clicks_vendor_ts ON clicks(vendor_id, ts DESC);

CREATE INDEX idx_contact_created ON contact_messages(created_at DESC);

CREATE INDEX idx_login_attempts ON login_attempts(ip_hash, ts);

CREATE INDEX idx_pageviews_ts ON pageviews(ts);

CREATE INDEX idx_products_category ON products(category);

CREATE INDEX idx_products_status_created ON products(status, created_at DESC);

CREATE INDEX idx_products_vendor ON products(vendor_id);

CREATE INDEX idx_reviews_product ON reviews(product_id, submitted_at DESC);

CREATE INDEX idx_reviews_vendor ON reviews(vendor_id);

