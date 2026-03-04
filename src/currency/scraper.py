import json
import logging
from psycopg2.extras import Json, execute_values
from datetime import datetime, timezone
from src.currency.api_search import fetch_all_pairs
from src.db.connection import get_db_connection
from decimal import Decimal, InvalidOperation

CURRENCY_HOURLY_EPOCHS_TO_SCRAPE = 100

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

def require(d: dict, key: str, *, context: str):
    if key not in d or d[key] is None:
        raise KeyError(f"Missing {key} ({context})")
    return d[key]

def insert_pairs(items: list[dict]):
    if not items:
        logger.debug("No currency pairs to insert")
        return

    logger.info("Inserting %s items into database", len(items))

    rows = []
    for obj in items:
        curr1_data = require(obj["Data"], "CurrencyOneData", context="Data")
        curr2_data = require(obj["Data"], "CurrencyTwoData", context="Data")

        curr1_id = require(curr1_data, "CurrencyItemId", context="CurrencyOneData")
        curr2_id = require(curr2_data, "CurrencyItemId", context="CurrencytwoData")

        fetched_epoch_hr = require(obj, "Epoch", context="obj")
        fetched_epoch_hr = datetime.fromtimestamp(fetched_epoch_hr, tz=timezone.utc)

        curr1_name = curr1_data.get("CurrencyOneName") or None
        curr2_name = curr2_data.get("CurrencyTwoName") or None

        curr1_rel_price = curr1_data.get("RelativePrice") or None
        curr1_stock_val = curr1_data.get("StockValue") or None
        curr1_vol = curr1_data.get("VolumeTraded") or None
        curr1_highest = curr1_data.get("HighestStock") or None

        curr2_rel_price = curr2_data.get("RelativePrice") or None
        curr2_stock_val = curr2_data.get("StockValue") or None
        curr2_vol = curr2_data.get("VolumeTraded") or None
        curr2_highest = curr2_data.get("HighestStock") or None

        exchange_rate = (Decimal(str(curr2_vol)) / Decimal(str(curr1_vol))
                 if curr1_vol not in (None, 0) and curr2_vol not in (None, 0)
                 else None)

        rows.append((
            curr1_id,
            curr2_id,
            fetched_epoch_hr,
            curr1_name,
            curr2_name,
            curr1_rel_price,
            curr1_stock_val,
            curr1_vol,
            curr1_highest,
            curr2_rel_price,
            curr2_stock_val,
            curr2_vol,
            curr2_highest,
            exchange_rate
        ))

    if not rows:
        return
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO currency_exchange_snapshots (
                currency_one_id,
                currency_two_id,
                fetched_epoch_hr,
                currency_one_name,
                currency_two_name,
                currency_one_relative_price,
                currency_one_stock_value,
                currency_one_volume,
                currency_one_highest_stock,
                currency_two_relative_price,
                currency_two_stock_value,
                currency_two_volume,
                currency_two_highest_stock,
                exchange_rate
                ) VALUES %s
                ON CONFLICT (currency_one_id, currency_two_id, fetched_epoch_hr) DO UPDATE
                SET
                     currency_one_relative_price =
                        COALESCE(EXCLUDED.currency_one_relative_price,
                                currency_exchange_snapshots.currency_one_relative_price),

                    currency_one_stock_value =
                        COALESCE(EXCLUDED.currency_one_stock_value,
                                currency_exchange_snapshots.currency_one_stock_value),

                    currency_one_volume =
                        COALESCE(EXCLUDED.currency_one_volume,
                                currency_exchange_snapshots.currency_one_volume),

                    currency_one_highest_stock =
                        COALESCE(EXCLUDED.currency_one_highest_stock,
                                currency_exchange_snapshots.currency_one_highest_stock),

                    currency_two_relative_price =
                        COALESCE(EXCLUDED.currency_two_relative_price,
                                currency_exchange_snapshots.currency_two_relative_price),

                    currency_two_stock_value =
                        COALESCE(EXCLUDED.currency_two_stock_value,
                                currency_exchange_snapshots.currency_two_stock_value),

                    currency_two_volume =
                        COALESCE(EXCLUDED.currency_two_volume,
                                currency_exchange_snapshots.currency_two_volume),

                    currency_two_highest_stock =
                        COALESCE(EXCLUDED.currency_two_highest_stock,
                                currency_exchange_snapshots.currency_two_highest_stock);

                """,
                rows,
                page_size= 200
            )
        conn.commit()
        logger.debug("Successfully commited %s rows", len(rows))
    except Exception as e:
        logger.exception("Database error: %s", e)
        raise
    finally:
        conn.close()


def main():
    logger.info("Starting currency scraper")
    results = fetch_all_pairs(CURRENCY_HOURLY_EPOCHS_TO_SCRAPE)
    if results:
        insert_pairs(results)
        logger.info("Inserted %s pairs into database", len(results))
    else:
        logger.warning("No pairs found")
        return

if __name__ == "__main__":
    main()









