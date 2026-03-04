import time
import requests
from typing import Dict, Any, List, Tuple, Optional

SEARCH_URL = "https://www.pathofexile.com/api/trade2/search/poe2/Fate%20of%20the%20Vaal"
FETCH_BASE = "https://www.pathofexile.com/api/trade2/fetch"
REALM = "poe2"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:144.0) Gecko/20100101 Firefox/144.0",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Referer": "https://www.pathofexile.com/trade2/search/poe2/Fate%20of%20the%20Vaal",
    "Origin": "https://www.pathofexile.com",
}

DEFAULT_PAYLOAD = {
  "query": {
    "status": {
      "option": "securable"
    },
    "stats": [
      {
        "type": "and",
        "filters": []
      }
    ],
    "filters": {
      "type_filters": {
        "filters": {
          "category": { "option": "armour.boots" },
          "rarity": { "option": "magic" },
          "ilvl": { "min": 70 },
          "quality": { "max": 0 }
        }
      },
      "misc_filters": {
        "filters": {
          "corrupted": { "option": "false" },
          "identified": { "option": "true" },
          "twice_corrupted": { "option": "false" },
          "veiled": { "option": "false" },
          "foreseeing": { "option": "false" },
          "fractured_item": { "option": "false" },
          "sanctified": { "option": "false" },
          "mutated": { "option": "false" },
          "desecrated": { "option": "false" },
          "mirrored": { "option": "false" }
        }
      }
    }
  },
  "sort": {
    "indexed": "desc"
  }
}

def chunked(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

def seek_ids(session: requests.Session) -> Tuple[str, List[str]]:
    '''
    Makes the initial search request to get the query ID and list of item IDs. 
    The query ID is needed for subsequent fetch requests, and the item IDs are
    used to specify which items to fetch.
    '''
    r = session.post(SEARCH_URL, json=DEFAULT_PAYLOAD, headers=DEFAULT_HEADERS)
    if not r.ok:
        raise RuntimeError(f"search failed: {r.status_code} {r.text[:300]}")
    data = r.json()
    return data["id"], data["result"]  # query id, listing ids


def search_items():
    session = requests.Session()

    query_id, ids = seek_ids(session)

    if not ids:
        return None

    return fetch_all(session, query_id, ids)

def fetch_all(session: requests.Session, query_id: str, ids: List[str]) -> Dict[str, Any]:
    combined = {"result": []}

    for ids10 in chunked(ids, 10):
        url = f"{FETCH_BASE}/{','.join(ids10)}?query={query_id}&realm={REALM}"
        r = session.get(url, headers={k: v for k, v in DEFAULT_HEADERS.items() if k != "Content-Type"})
        if not r.ok:
            raise RuntimeError(f"fetch failed: {r.status_code} {r.text[:300]}")

        data = r.json()
        combined["result"].extend(data.get("result", [])) #Improved this method but the parsing is such a mess I'd rather just make this slightly worse than tweak them

        time.sleep(2.5)

    return combined