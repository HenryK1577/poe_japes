import pandas as pd
from datetime import datetime, timezone

import re

# TODO: Delete this? Doing this in init.sql now...

BRACKET_KV = re.compile(r"\[([^|\]]+)\|([^\]]+)\]")
BRACKET_ONE = re.compile(r"\[([^\]]+)\]")

def normalize_brackets(s: str):
    keys, labels = [], []

    def repl_kv(m):
        keys.append(m.group(1).strip())
        labels.append(m.group(2).strip())
        return m.group(2).strip()

    s2 = BRACKET_KV.sub(repl_kv, s)

    def repl_one(m):
        # no stable key available; treat content as label
        labels.append(m.group(1).strip())
        return m.group(1).strip()

    s3 = BRACKET_ONE.sub(repl_one, s2)
    return s3, keys, labels


def to_number(s: str):
    # handles "+53", "-12", "3.5"
    return float(s) if "." in s else int(s)


NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")

def parse_mod(raw: str):
    clean, keys, labels = normalize_brackets(raw)


    nums = NUM.findall(clean)
    num = to_number(nums[0]) if nums else None


    # family template: replace numbers with X, normalize spaces
    fam = NUM.sub("X", clean)
    fam = re.sub(r"\s+", " ", fam).strip()

    return {
        "raw": raw,
        "clean": clean,
        "keys": keys,
        "labels": labels,
        "nums": num,
        "family": fam,
    }


def extract_rows(fetched_json):
    '''
    Takes the result of a search_items() request and converts to rows
    '''
    rows = []
    timestamp_utcnow = pd.Timestamp.utcnow()

    for entry in fetched_json["result"]:



        listing = entry["listing"]
        item = entry["item"]

        row = {}

        row["id"] = entry["id"]
        row["raw_listing"] = listing
        row["raw_item"] = item

        indexed = listing.get("indexed")

        account = entry["listing"]["account"]
        row["seller"] = account.get("name")

        row["listing_date"] = (
            datetime.fromisoformat(indexed.replace("Z", "+00:00"))
            if indexed else None
        )

        row["fetched_date"] = timestamp_utcnow

        if row["listing_date"] is not None:
            delta = row["fetched_date"] - row["listing_date"]
            row["age_hours"] = delta.total_seconds() / 3600

            listing_epoch = row["listing_date"].timestamp()
            fetched_epoch = row["fetched_date"].timestamp()

            row["listing_epoch_hour"] = int(round(listing_epoch / 3600) * 3600) #Floor to previous epoch hour (in seconds)
            row["fetched_epoch_hour"] = int(round(fetched_epoch / 3600) * 3600)
        else:
            row["age_hours"] = None
            row["listing_epoch_hour"] = None
            row["fetched_epoch_hour"] = None

        row["typeline"] = item.get("typeLine")

        row["base_type"] = item.get("baseType")
        row["item_level"] = item.get("ilvl")
        row["quality"] = 0 #could look at this later but parsing is awkward

        row["rarity"] = item.get("rarity")

        price_info = listing.get("price")
        if price_info:
            row["price_amount"] = price_info.get("amount")
            row["price_currency"] = price_info.get("currency")
        else:
            row["price_amount"] = None
            row["price_currency"] = None
        row["price_normal"] = None #Placeholder column for other functions to fill

        defense_properties = item.get("properties")
        if defense_properties:
            for i, propdict in enumerate(defense_properties[1:]):
                name_raw = propdict.get("name") or ""
                clean_name, _, labels = normalize_brackets(name_raw)
                row[f"deftype_{i+1}"] = labels[0] if labels else clean_name
                vals = propdict.get("values") or []
                row[f"defval_{i+1}"] = vals[0][0] if vals else None

        explicit_mods = item.get("explicitMods", [])
        for i, raw_mod in enumerate(explicit_mods):
            parsed_mod = parse_mod(raw_mod)
            row[f"mod{i+1}_value"] = parsed_mod["nums"]
            row[f"mod{i+1}_family"] = parsed_mod["family"]
            

        rows.append(row)


    return rows