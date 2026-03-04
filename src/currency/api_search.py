import time
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

currency_to_id = {
    "Chaos Orb": 287,
    "Divine Orb": 291, #DIVINE ORB
    "Exalted Orb": 290, #EXALTED ORB
    "Fracturing Orb": 294,
    "Orb of Augmentation": 284,
    "Orb of Transmutation": 283,
    "Regal Orb": 289,
    "Vaal Orb": 288,
    "Orb of Annulment": 292,
    "Mirror of Kalandra": 295,
}

id_to_currency = {v: k for k, v in currency_to_id.items()}


divine_trades = [287, 290, 294, 288, 292, 295] #some currency is generally exchanged for divines
exalt_trades = [284, 283, 289] #some currency is generally exchanged for exalts (you would need far too many to convert to a divine outright)

BASE_URL = "https://poe2scout.com/api/currencyExchange/PairHistory"
LEAGUE = "fate of the vaal"
MAX_PER_REQUEST = 360

DEFAULT_HEADERS = {
    "User-Agent": "henry-poe2-price-research/0.1 (hrk44y@umsystem.edu)",
    "Accept": "application/json",
}

def convert_currency_id_name(input: int | str):
    if isinstance(input, int):
        try:
            converted = id_to_currency[input]
            return converted
        except Exception as e:
            print(f"Error converting currency id->name: {e}")
            return None
    elif isinstance(input, str):
        try:
            converted = currency_to_id[input]
            return converted
        except Exception:
            print(f"Error converting currency name-> id: {e}")
            return None
    else:
        print(f"Invalid input; must be int (currency id) or str (currency name)")
        return None

def floor_to_hour(dt: datetime) -> datetime:
    # dt must be timezone-aware
    return dt.replace(minute=0, second=0, microsecond=0)

def fetch_pair_history(item1_id: int, item2_id: int, limit: int,
    end_epoch: Optional[int] = None, session: Optional[requests.Session] = None) -> Optional[Dict[str, Any]]:
    params = {
        "league": LEAGUE,
        "currencyOneItemId": item1_id,
        "currencyTwoItemId": item2_id,
        "limit": limit,
    }
    if end_epoch is not None and end_epoch > 0:
        params["endEpoch"] = end_epoch

    s = session or requests
    try:
        resp = s.get(BASE_URL, params=params, headers=DEFAULT_HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"Error fetching pair history (item1_id = {item1_id}, item2_id={item2_id}): {e}")
        return None

    history = data.get("History") or []
    if not history:
        return None

    return data

def fetch_n_history_points_for_pair(
    item1_id: int,
    item2_id: int,
    total_points: int,
    max_per_request: int = MAX_PER_REQUEST,
    sleep_s: float = 5,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []

    # Start from the most recent full hour (in UTC), except endEpoch param is non-inclusive, so add 1 second
    floored = floor_to_hour(datetime.now(timezone.utc))
    end_epoch = int(floored.timestamp()) + 1

    with requests.Session() as sess:
        remaining = total_points

        while remaining > 0:
            batch_size = min(max_per_request, remaining)

            data = fetch_pair_history(
                item1_id = item1_id,
                item2_id=item2_id,
                limit=batch_size,
                end_epoch=end_epoch,
                session=sess,
            )
            if data is None:
                break

            for pair_entry in data["History"]:
                pair_entry["Data"]["CurrencyOneData"]["CurrencyOneName"] = id_to_currency.get(item1_id)
                pair_entry["Data"]["CurrencyTwoData"]["CurrencyTwoName"] = id_to_currency.get(item2_id)

            history = data.get("History") or []
            if not history:
                break

            out.extend(history)
            remaining -= len(history)

            # Advance pagination anchor using the oldest point returned.
            # Adjust "Epoch" to whatever the real field is in the API response.
            oldest = min(h.get("Epoch", end_epoch) for h in history if isinstance(h, dict))
            if not isinstance(oldest, int):
                # If the API uses another field name/type, inspect one row and update this logic.
                break

            # Move just before oldest to avoid duplicates
            end_epoch = oldest - 1

            time.sleep(sleep_s)

    return out

def fetch_all_pairs(total_points_per_pair: int) -> List[Dict[str, Any]]:
    results = []

    for id_2 in divine_trades:
        history = fetch_n_history_points_for_pair(291, id_2, total_points_per_pair)
        results.extend(history)
        print(f"Divine -> {convert_currency_id_name(id_2)}: fetched {len(history)} points")

    for id_2 in exalt_trades:
        history = fetch_n_history_points_for_pair(290, id_2, total_points_per_pair)
        results.extend(history)
        print(f"Exalted -> {convert_currency_id_name(id_2)}: fetched {len(history)} points")

    return results