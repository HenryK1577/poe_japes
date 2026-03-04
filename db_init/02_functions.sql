
-- Parse "base" features
-- #region parse base
CREATE OR REPLACE FUNCTION parse_base(current_version int)
RETURNS int
LANGUAGE plpgsql
SET search_path = poe, public
AS $$
DECLARE c int;
BEGIN
  INSERT INTO item_snapshots_parsed (
    listing_id, seller, listing_epoch_hr, fetched_epoch_hr,
    typeline, base_type, item_level, rarity,
    price_currency_code, price_currency_id, price_currency_amt,
    parser_version
  )
  SELECT
    r.listing_id,
    r.seller,
    r.listing_epoch_hr,
    r.fetched_epoch_hr,
    COALESCE(r.raw_item->>'typeLine',''),
    COALESCE(r.raw_item->>'baseType',''),
    COALESCE(NULLIF(r.raw_item->>'ilvl','')::numeric, 0),
    CASE (r.raw_item->>'frameType')
      WHEN '0' THEN 'Normal'
      WHEN '1' THEN 'Magic'
      WHEN '2' THEN 'Rare'
      WHEN '3' THEN 'Unique'
      ELSE 'Unknown'
    END,

    NULLIF(r.raw_listing->'price'->>'currency','') AS price_currency_code,
    cm.currency_id AS price_currency_id,
    NULLIF(r.raw_listing->'price'->>'amount','')::numeric AS price_currency_amt,

    current_version
  FROM item_snapshots_raw r
  LEFT JOIN poe.currency_map cm
    ON cm.trade_code = NULLIF(r.raw_listing->'price'->>'currency','')
  WHERE r.parser_version < current_version
  ON CONFLICT (listing_id) DO UPDATE
  SET
    seller = EXCLUDED.seller,
    listing_epoch_hr = EXCLUDED.listing_epoch_hr,
    fetched_epoch_hr = EXCLUDED.fetched_epoch_hr,
    typeline = EXCLUDED.typeline,
    base_type = EXCLUDED.base_type,
    item_level = EXCLUDED.item_level,
    rarity = EXCLUDED.rarity,
    price_currency_code = EXCLUDED.price_currency_code,
    price_currency_id = EXCLUDED.price_currency_id,
    price_currency_amt = EXCLUDED.price_currency_amt,
    parser_version = EXCLUDED.parser_version;

  GET DIAGNOSTICS c = ROW_COUNT;
  RETURN c;
END;
$$;
-- #endregion


-- Parse "defense" features
-- #region parse defenses
CREATE OR REPLACE FUNCTION parse_defenses(current_version int)
RETURNS int
LANGUAGE plpgsql
SET search_path = poe, public
AS $$
DECLARE c int;
BEGIN
  INSERT INTO item_snapshots_defenses(
    listing_id, defense_index, 
    defense_type, defense_value
  )
  SELECT
    r.listing_id,
    (p.ord::int-1) AS defense_index,
    CASE
      WHEN p.prop->>'name' ILIKE '%Evasion%' THEN 'evasion'
      WHEN p.prop->>'name' ILIKE '%Armour%' THEN 'armour'
      WHEN p.prop->>'name' ILIKE '%Energy Shield%' THEN 'energy_shield'
      ELSE 'other'
    END,
    NULLIF(p.prop #>> '{values,0,0}', '')::numeric
  FROM item_snapshots_raw r
  CROSS JOIN LATERAL jsonb_array_elements(
    COALESCE(r.raw_item->'properties','[]'::jsonb)
  ) WITH ORDINALITY AS p(prop, ord)
  WHERE r.parser_version < current_version
    AND (
      p.prop->>'name' ILIKE '%Evasion%'
      OR p.prop->>'name' ILIKE '%Armour%'
      OR p.prop->>'name' ILIKE '%Energy Shield%'
    )
    AND NULLIF(p.prop #>> '{values,0,0}', '') IS NOT NULL
  ON CONFLICT (listing_id, defense_index) DO UPDATE
  SET
    defense_type  = EXCLUDED.defense_type,
    defense_value = EXCLUDED.defense_value;

  GET DIAGNOSTICS c = ROW_COUNT;
  RETURN c;
END;
$$;
-- #endregion

-- Parse explicit mods
-- #region parse explicits
CREATE OR REPLACE FUNCTION poe.parse_mods_explicit(current_version int)
RETURNS int
LANGUAGE plpgsql
SET search_path = poe, public
AS $$
DECLARE c int;
BEGIN
  INSERT INTO poe.item_snapshots_mods (
    listing_id, mod_index, mod_text, mod_template, is_pct, mod_value
  )
  SELECT
    r.listing_id,
    m.ord::int AS mod_index,
    m.mod_text,

    /* mod_template: [a|b] -> b, [b] -> b, numbers -> #, lowercase, normalize whitespace */
    trim(
      regexp_replace(
        lower(
          regexp_replace(
            regexp_replace(
              m.mod_text,
              '\[([^\]|]*\|)?([^\]]+)\]',
              '\2',
              'g'
            ),
            '[+-]?\d+(?:\.\d+)?',
            '#',
            'g'
          )
        ),
        '\s+',
        ' ',
        'g'
      )
    ) AS mod_template,

    (COALESCE(m.mod_text,'') LIKE '%\%%') AS is_pct,
    NULLIF((regexp_match(m.mod_text, '([+-]?\d+(?:\.\d+)?)'))[1], '')::numeric AS mod_value
  FROM poe.item_snapshots_raw r
  CROSS JOIN LATERAL jsonb_array_elements_text(
    COALESCE(r.raw_item->'explicitMods', '[]'::jsonb)
  ) WITH ORDINALITY AS m(mod_text, ord)
  WHERE r.parser_version < current_version

  ON CONFLICT (listing_id, mod_index) DO UPDATE
  SET
    mod_text     = EXCLUDED.mod_text,
    mod_template = EXCLUDED.mod_template,
    is_pct       = EXCLUDED.is_pct,
    mod_value    = EXCLUDED.mod_value;

  GET DIAGNOSTICS c = ROW_COUNT;
  RETURN c;
END;
$$;
-- #endregion

-- Parser orchestrator
-- #region master parse
CREATE OR REPLACE FUNCTION parse_new_snapshots(current_version int DEFAULT 1)
RETURNS int
LANGUAGE plpgsql
SET search_path = poe, public
AS $$
DECLARE
  c_base int := 0;
  c_def  int := 0;
  c_mod  int := 0;
  c_mark int := 0;
BEGIN
  c_base := parse_base(current_version);
  c_def  := parse_defenses(current_version);
  c_mod  := parse_mods_explicit(current_version);

  UPDATE item_snapshots_raw r
  SET parser_version = current_version
  WHERE r.parser_version < current_version
    AND r.raw_item IS NOT NULL;

  GET DIAGNOSTICS c_mark = ROW_COUNT;

  -- Return number of raw rows newly marked parsed (or return c_base+c_def+c_mod if you prefer)
  RETURN c_mark;
END;
$$;
-- #endregion

-- view for converting price
-- #region conversion view

CREATE OR REPLACE VIEW v_items_priced_divine AS
SELECT
  p.*,
  CASE
    WHEN p.price_currency_id IS NULL OR p.price_currency_amt IS NULL THEN NULL
    WHEN p.price_currency_id = 291 THEN p.price_currency_amt

    WHEN p.price_currency_id IN (283, 284, 289) THEN
      (p.price_currency_amt / ex_src_to_ex.exchange_rate) / ex_ex_to_div.exchange_rate
    ELSE
      p.price_currency_amt / ex_src_to_div.exchange_rate

    
  END AS price_divine_amt_calc
FROM item_snapshots_parsed p

LEFT JOIN LATERAL (
  SELECT x.exchange_rate, x.fetched_epoch_hr
  FROM currency_exchange_snapshots x
  WHERE x.currency_one_id = 291
    AND x.currency_two_id = p.price_currency_id
    AND x.fetched_epoch_hr <= p.fetched_epoch_hr
    AND x.exchange_rate IS NOT NULL
    AND x.exchange_rate <> 0
    AND x.fetched_epoch_hr >= p.fetched_epoch_hr - INTERVAL '6 hours'
  ORDER BY x.fetched_epoch_hr DESC
  LIMIT 1
) ex_src_to_div ON TRUE

LEFT JOIN LATERAL (
  SELECT x.exchange_rate, x.fetched_epoch_hr
  FROM currency_exchange_snapshots x
  WHERE x.currency_one_id = 290
    AND x.currency_two_id = p.price_currency_id
    AND x.fetched_epoch_hr <= p.fetched_epoch_hr
    AND x.exchange_rate IS NOT NULL
    AND x.exchange_rate <> 0
    AND x.fetched_epoch_hr >= p.fetched_epoch_hr - INTERVAL '6 hours'
  ORDER BY x.fetched_epoch_hr DESC
  LIMIT 1
) ex_src_to_ex ON TRUE

LEFT JOIN LATERAL (
  SELECT x.exchange_rate, x.fetched_epoch_hr
  FROM currency_exchange_snapshots x
  WHERE x.currency_one_id = 291
    AND x.currency_two_id = 290
    AND x.fetched_epoch_hr <= p.fetched_epoch_hr
    AND x.exchange_rate IS NOT NULL
    AND x.exchange_rate <> 0
    AND x.fetched_epoch_hr >= p.fetched_epoch_hr - INTERVAL '6 hours'
  ORDER BY x.fetched_epoch_hr DESC
  LIMIT 1
) ex_ex_to_div ON TRUE

WHERE EXISTS (
  SELECT 1
  FROM currency_map cm
  WHERE cm.currency_id = p.price_currency_id
);




-- #endregion




-- Convert parsed item prices into divine
-- #region divine conversion

-- #endregion
