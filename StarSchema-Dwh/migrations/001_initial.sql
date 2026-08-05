CREATE TABLE IF NOT EXISTS dim_tenant (
  tenant_id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_key TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  region TEXT
);
CREATE TABLE IF NOT EXISTS dim_outlet (
  outlet_id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL REFERENCES dim_tenant(tenant_id),
  source_key TEXT NOT NULL,
  name TEXT NOT NULL,
  city TEXT,
  UNIQUE (tenant_id, source_key)
);
CREATE TABLE IF NOT EXISTS dim_item (
  item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL REFERENCES dim_tenant(tenant_id),
  source_key TEXT NOT NULL,
  name TEXT NOT NULL,
  category TEXT,
  UNIQUE (tenant_id, source_key)
);
CREATE TABLE IF NOT EXISTS dim_date (
  date_key TEXT PRIMARY KEY,
  year INTEGER NOT NULL,
  month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
  day INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31)
);
CREATE TABLE IF NOT EXISTS stg_sale_event (
  event_id TEXT PRIMARY KEY,
  tenant_id INTEGER NOT NULL REFERENCES dim_tenant(tenant_id),
  outlet_id INTEGER NOT NULL REFERENCES dim_outlet(outlet_id),
  item_id INTEGER NOT NULL REFERENCES dim_item(item_id),
  date_key TEXT NOT NULL REFERENCES dim_date(date_key),
  quantity NUMERIC NOT NULL CHECK (quantity > 0),
  gross_amount NUMERIC NOT NULL CHECK (gross_amount >= 0),
  discount_amount NUMERIC NOT NULL CHECK (discount_amount >= 0),
  net_amount NUMERIC NOT NULL CHECK (net_amount >= 0),
  occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_sales_daily (
  date_key TEXT NOT NULL REFERENCES dim_date(date_key),
  tenant_id INTEGER NOT NULL REFERENCES dim_tenant(tenant_id),
  outlet_id INTEGER NOT NULL REFERENCES dim_outlet(outlet_id),
  item_id INTEGER NOT NULL REFERENCES dim_item(item_id),
  order_count INTEGER NOT NULL,
  quantity NUMERIC NOT NULL,
  gross_amount NUMERIC NOT NULL,
  discount_amount NUMERIC NOT NULL,
  net_amount NUMERIC NOT NULL,
  PRIMARY KEY (date_key, tenant_id, outlet_id, item_id)
);
CREATE INDEX IF NOT EXISTS idx_fact_sales_tenant_date
  ON fact_sales_daily(tenant_id, date_key);
CREATE TABLE IF NOT EXISTS pipeline_watermark (
  stream TEXT PRIMARY KEY,
  high_watermark TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pipeline_run (
  run_id TEXT PRIMARY KEY,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('running','succeeded','failed')),
  rows_loaded INTEGER NOT NULL DEFAULT 0,
  message TEXT
);

