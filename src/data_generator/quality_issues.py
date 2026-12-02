"""Data quality issues added on top of the clean datasets.

Real exports are never clean. This step reproduces common problems, each one
seen in real systems. Every issue can be detected and fixed: a correct
cleaning step brings the data back to the clean version (except the missing
values, which are lost and must be handled as unknown).
"""

from datetime import date, datetime, timedelta

import pandas as pd

from .utils import END_DATE, SEED, START_DATE, make_rng

# CRM: the same person entered twice, with another user_id and an email
# typed with different capitals.
DUPLICATE_CONTACT_RATE = 0.01

# Shop database: accounts used by the team to test the checkout.
TEST_ACCOUNTS = [
    ("U900001", "Qa", "Test", "qa.test1@shop-internal.test", "M"),
    ("U900002", "Qa", "Test", "qa.test2@shop-internal.test", "F"),
]
TEST_ORDERS = 25
TEST_ORDER_AMOUNT = 1.00

# Shop database: some orders written by an older service with a French date format.
OTHER_DATE_FORMAT_RATE = 0.03
OTHER_DATE_FORMAT = "%d/%m/%Y %H:%M:%S"

# Tracking: values typed by hand in the campaign links, lost geolocation.
CHANNEL_TYPO_RATE = 0.02
MISSING_COUNTRY_RATE = 0.03
MISSING_DEVICE_RATE = 0.01

# Kafka: events delivered twice, or reaching the server late (phone offline).
DUPLICATE_EVENT_RATE = 0.01
LATE_EVENT_RATE = 0.005
LATE_DELAY_SECONDS = (10 * 60, 6 * 3600)

# Ad platforms: a few rows exported twice.
DUPLICATE_ADS_ROWS = 3

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def pick_rows(rng, df, rate):
    """Indexes of a random share of the rows, in file order."""
    return sorted(rng.sample(range(len(df)), round(len(df) * rate)))


def shift_time(value, seconds):
    return (datetime.strptime(value, TIME_FORMAT) + timedelta(seconds=seconds)).strftime(TIME_FORMAT)


def crm_issues(rng, df_crm):
    rows = []
    next_id = len(df_crm) + 1
    for i in pick_rows(rng, df_crm, DUPLICATE_CONTACT_RATE):
        contact = df_crm.iloc[i]
        email = contact["email"]
        email = email[0].upper() + email[1:] if rng.random() < 0.5 else email.upper()
        rows.append({**contact.to_dict(), "user_id": f"U{next_id:06d}", "email": email,
                     "signup_date": None, "customer_status": "lead"})
        next_id += 1

    for user_id, first_name, last_name, email, gender in TEST_ACCOUNTS:
        rows.append({"user_id": user_id, "first_name": first_name, "last_name": last_name,
                     "email": email, "signup_date": date(2024, 1, 1), "country": "Senegal",
                     "gender": gender, "customer_status": "customer"})

    return pd.concat([df_crm, pd.DataFrame(rows)], ignore_index=True)


def order_issues(rng, df_orders):
    test_orders = []
    n_days = (END_DATE - START_DATE).days
    for _ in range(TEST_ORDERS):
        day = START_DATE + timedelta(days=rng.randint(0, n_days))
        created_at = datetime(day.year, day.month, day.day, 9) + timedelta(seconds=rng.randint(0, 9 * 3600))
        test_orders.append({
            "order_id": f"ORD-{rng.getrandbits(40):010X}",
            "user_id": rng.choice(TEST_ACCOUNTS)[0],
            "session_id": None,   # placed directly in the back office
            "created_at": created_at.strftime(TIME_FORMAT),
            "amount": TEST_ORDER_AMOUNT,
            "status": "completed",
        })

    df = (pd.concat([df_orders, pd.DataFrame(test_orders)], ignore_index=True)
          .sort_values(["created_at", "order_id"], kind="mergesort")
          .reset_index(drop=True))

    for i in pick_rows(rng, df, OTHER_DATE_FORMAT_RATE):
        value = datetime.strptime(df.at[i, "created_at"], TIME_FORMAT)
        df.at[i, "created_at"] = value.strftime(OTHER_DATE_FORMAT)
    return df


def session_issues(rng, df_sessions):
    df = df_sessions.copy()
    typos = [str.upper, str.capitalize, lambda s: s + " ", lambda s: " " + s]
    for i in pick_rows(rng, df, CHANNEL_TYPO_RATE):
        df.at[i, "channel"] = rng.choice(typos)(df.at[i, "channel"])
    for i in pick_rows(rng, df, MISSING_COUNTRY_RATE):
        df.at[i, "country"] = None
    for i in pick_rows(rng, df, MISSING_DEVICE_RATE):
        df.at[i, "device"] = None
    return df


def event_issues(rng, df_events):
    df = df_events.copy()
    for i in pick_rows(rng, df, LATE_EVENT_RATE):
        df.at[i, "received_at"] = shift_time(df.at[i, "received_at"], rng.randint(*LATE_DELAY_SECONDS))

    duplicates = df.iloc[pick_rows(rng, df, DUPLICATE_EVENT_RATE)].copy()
    duplicates["received_at"] = [shift_time(v, rng.randint(1, 30)) for v in duplicates["received_at"]]

    return (pd.concat([df, duplicates], ignore_index=True)
            .sort_values(["received_at", "event_id"], kind="mergesort")
            .reset_index(drop=True))


def ads_issues(rng, df_ads):
    duplicated = rng.sample(range(len(df_ads)), DUPLICATE_ADS_ROWS)
    order = sorted(list(range(len(df_ads))) + duplicated)   # each copy right after its original
    return df_ads.iloc[order].reset_index(drop=True)


def add_quality_issues(data: dict, seed: int = SEED) -> dict:
    """Return a copy of the datasets with quality issues. `data` maps file names to DataFrames."""
    rng = make_rng(seed, "quality")
    dirty = dict(data)
    dirty["crm.csv"] = crm_issues(rng, data["crm.csv"])
    dirty["orders.csv"] = order_issues(rng, data["orders.csv"])
    dirty["sessions.csv"] = session_issues(rng, data["sessions.csv"])
    dirty["events.csv"] = event_issues(rng, data["events.csv"])
    dirty["ads.csv"] = ads_issues(rng, data["ads.csv"])
    return dirty
