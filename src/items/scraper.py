import json
import logging
from psycopg2.extras import Json, execute_values
from datetime import datetime, timezone
from src.items.api_search import search_items
from src.db.connection import get_db_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

def floor_to_hour(dt: datetime) -> datetime:
    # dt must be timezone-aware
    return dt.replace(minute=0, second=0, microsecond=0)

def require(d: dict, key: str, *, context: str):
    if key not in d or d[key] is None:
        raise KeyError(f"Missing {key} ({context})")
    return d[key]

def insert_raw_items(items: list[dict]):
    if not items:
        logger.debug("No items to insert")
        return

    logger.info("Inserting %s items into database", len(items))

    fetched_dt = floor_to_hour(datetime.now(timezone.utc))

    rows = []
    for obj in items:
        listing_id = require(obj, "id", context="obj")
        listing = obj.get("listing") or {}
        item = obj.get("item") or {}

        # seller w/ fallback
        account = require(listing, "account", context="listing")
        seller = require(account, "name", context="account")

        indexed = require(listing, "indexed", context="listing") # ISO string like "...Z". Add fallback here?
        listing_dt = datetime.fromisoformat(indexed.replace("Z", "+00:00"))
        listing_dt = floor_to_hour(listing_dt.astimezone(timezone.utc))

        rows.append((
            listing_id,
            seller,
            listing_dt,
            fetched_dt,
            Json(listing),
            Json(item)
        ))

    if not rows:
        return

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO item_snapshots_raw (
                    listing_id,
                    seller,
                    listing_epoch_hr,
                    fetched_epoch_hr,
                    raw_listing,
                    raw_item
                ) VALUES %s
                ON CONFLICT (listing_id) DO UPDATE
                SET
                  seller =           EXCLUDED.seller,
                  listing_epoch_hr = EXCLUDED.listing_epoch_hr,
                  fetched_epoch_hr = GREATEST(EXCLUDED.fetched_epoch_hr, item_snapshots_raw.fetched_epoch_hr),
                  raw_listing =      EXCLUDED.raw_listing,
                  raw_item =         EXCLUDED.raw_item;
                """,
                rows,
                page_size=200
            )
        conn.commit()
        logger.debug("Successfully committed %s rows", len(rows))
    except Exception as e:
        logger.exception("Database error: %s", e)
        raise
    finally:
        conn.close()

def main():
    logger.info("Starting item scraper")
    results = search_items()
    if results and results.get("result"):
        insert_raw_items(results["result"])
        logger.info("Inserted %s items into database", len(results["result"]))
    else:
        logger.warning("No items found") 
    
if __name__ == "__main__": 
    main()