-- 01_schema.sql
CREATE SCHEMA IF NOT EXISTS poe;
SET search_path = poe, public;
ALTER ROLE admin_todo SET search_path TO poe, public;


-- item_snapshots_raw table + index
-- #region raw tables
CREATE TABLE IF NOT EXISTS item_snapshots_raw (
  listing_id          text NOT NULL,
  seller              text NOT NULL,
  listing_epoch_hr    timestamptz NOT NULL,
  fetched_epoch_hr    timestamptz NOT NULL,
  raw_listing         jsonb,
  raw_item            jsonb,
  parser_version      integer NOT NULL DEFAULT 0,
  PRIMARY KEY (listing_id)
);

CREATE INDEX IF NOT EXISTS snapshots_raw_fetched_epoch_hr_idx
  ON item_snapshots_raw (fetched_epoch_hr DESC);
-- #endregion


-- item_snapshots_parsed table + index
-- #region parsed tables
CREATE TABLE IF NOT EXISTS item_snapshots_parsed (
    listing_id          text NOT NULL,
    seller              text NOT NULL,
    price_currency_code text NOT NULL,
    price_currency_id   integer,
    price_currency_amt  numeric NOT NULL,
    price_divine_amt    numeric,
    listing_epoch_hr    timestamptz NOT NULL,
    fetched_epoch_hr    timestamptz NOT NULL,
    typeline            text NOT NULL,
    base_type           text NOT NULL,
    item_level          numeric NOT NULL,
    rarity              text NOT NULL,
    parser_version      integer NOT NULL,
    PRIMARY KEY (listing_id)
);

CREATE INDEX IF NOT EXISTS item_snapshots_parsed_fetched_epoch_hr_idx
  ON item_snapshots_parsed (fetched_epoch_hr DESC);

CREATE INDEX IF NOT EXISTS isp_time_idx
  ON item_snapshots_parsed (fetched_epoch_hr);

CREATE INDEX IF NOT EXISTS isp_price_ccy_idx
  ON item_snapshots_parsed (price_currency_id);

-- #endregion


-- item_snapshot_mods table + indices; N:1 relatonship with entries of item_snapshots_parsed
-- #region item mod tables
CREATE TABLE IF NOT EXISTS item_snapshots_mods (
    listing_id       text NOT NULL,
    mod_index        integer NOT NULL,
    mod_text         text,
    mod_template     text,
    is_pct           boolean NOT NULL,
    mod_value        numeric,
    PRIMARY KEY(listing_id, mod_index),
    FOREIGN KEY(listing_id) 
        REFERENCES item_snapshots_parsed (listing_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS item_snapshots_mods_mod_text_idx
  ON poe.item_snapshots_mods (mod_template);

-- #endregion


-- item_snapshot_defense table + index; N:1 relationship with entries of item_snapshots_parsed
-- #region item defense tables
CREATE TABLE IF NOT EXISTS item_snapshots_defenses (
    listing_id       text NOT NULL,
    defense_index    integer NOT NULL,
    defense_type     text NOT NULL,
    defense_value    numeric NOT NULL,
    PRIMARY KEY(listing_id, defense_index),
    FOREIGN KEY(listing_id)
        REFERENCES item_snapshots_parsed(listing_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS item_snapshot_defenses_type_idx
  ON item_snapshots_defenses (defense_type);
-- #endregion


-- currency_exhcange_snapshots table + index
-- #region currency snapshot tables
CREATE TABLE IF NOT EXISTS currency_exchange_snapshots(
    currency_one_id                integer NOT NULL,
    currency_two_id                integer NOT NULL,

    fetched_epoch_hr               timestamptz NOT NULL,

    currency_one_name              text,
    currency_two_name              text,

    currency_one_relative_price    numeric,
    currency_one_stock_value       numeric,
    currency_one_volume            numeric,
    currency_one_highest_stock     numeric,

    currency_two_relative_price    numeric,
    currency_two_stock_value       numeric,
    currency_two_volume            numeric,
    currency_two_highest_stock     numeric,

    exchange_rate                  numeric,
    PRIMARY KEY (currency_one_id, currency_two_id, fetched_epoch_hr)
);

CREATE INDEX IF NOT EXISTS ces_pair_time_idx
  ON currency_exchange_snapshots (currency_one_id, currency_two_id, fetched_epoch_hr DESC);

-- #endregion


-- mapping from trade "shorthand" currency names to internal IDs
--#region currency map
CREATE TABLE IF NOT EXISTS currency_map (
  trade_code   text PRIMARY KEY,   
  currency_id  int  NOT NULL,      
  display_name text                 
);

INSERT INTO poe.currency_map (trade_code, currency_id, display_name) VALUES
  ('chaos', 287, 'Chaos Orb'),
  ('divine', 291, 'Divine Orb'),
  ('exalted', 290, 'Exalted Orb'),
  ('annul', 292, 'Orb of Annulment'),
  ('vaal', 288, 'Vaal Orb'),
  ('transmute', 283, 'Orb of Transmutation'),
  ('regal', 289, 'Regal Orb'),
  ('augment', 284, 'Orb of Augmentation')
  ON CONFLICT (trade_code) DO UPDATE
  SET currency_id = EXCLUDED.currency_id,
      display_name = EXCLUDED.display_name;

-- #endregion

