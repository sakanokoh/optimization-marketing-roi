"""Website traffic: sessions and events (tracking) and orders (shop database).

Two systems record the same activity, as in a real company:
- the website tracking sends sessions and events. Later on, events go
  through Kafka in real time;
- the shop database stores orders. It is the source of truth for revenue.

Visits are generated day by day, in chronological order, so that a visitor's
history can influence what happens next:
- a visitor who leaves without buying may come back a few days later,
  typing the URL (direct) or through a search engine (organic);
- the retargeting campaign (C3) only reaches people who already visited.

simulate_session() builds one visit. It will be reused by the Kafka producer.
"""

from collections import defaultdict
from datetime import datetime, timedelta

import pandas as pd

from .generate_ads import daterange
from .utils import END_DATE, SEED, START_DATE, make_rng, make_uuid, random_country

# Unpaid traffic per day from new visits: search engines (organic) and
# typed URL / bookmarks (direct). Return visits come on top of it.
UNPAID_DAILY_SESSIONS = {"organic": (900, 1300), "direct": (400, 700)}

# Share of ad clicks that turn into a session (slow page, user goes back...).
CLICK_TO_SESSION = (0.85, 0.95)

# Share of sessions coming from a contact known by the CRM.
KNOWN_VISITOR_SHARE = {"direct": 0.50}
DEFAULT_KNOWN_SHARE = 0.30
ANONYMOUS_VISITORS_PER_USER = 4   # size of the anonymous visitor pool

# The retargeting campaign shows ads to people who visited the site in the
# last 30 days without buying.
RETARGETING_CAMPAIGN = "C3"
RETARGETING_WINDOW_DAYS = 30

# Funnel step probabilities. A returning visitor already knows what they
# want, so they go further.
FUNNEL_RATES = {
    "new":       {"product_view": 0.55, "add_to_cart": 0.30, "checkout": 0.60},
    "returning": {"product_view": 0.85, "add_to_cart": 0.45, "checkout": 0.60},
}
# checkout -> purchase, for a logged-in user. Depends on the traffic source.
PURCHASE_RATE = {"C1": 0.65, "C2": 0.55, "C3": 0.75, "C4": 0.25,
                 "organic": 0.60, "direct": 0.70}
CHANNEL_QUALITY = {"google": 1.0, "facebook": 0.9, "instagram": 0.85, "linkedin": 0.5,
                   "organic": 1.0, "direct": 1.0}
CUSTOMER_BOOST = 1.3          # people who already bought buy more easily

# Chance to come back after a visit without purchase, depending on how far
# the visitor went, then delay and way of coming back.
RETURN_RATE = {"landing": 0.05, "product_view": 0.20, "add_to_cart": 0.40}
RETURN_DELAY_DAYS = (1, 7)
RETURN_CHANNELS = {"direct": 0.60, "organic": 0.40}

TRACKING_LOSS_RATE = 0.05     # purchase events lost (ad blockers)
REFUND_RATE = 0.04
RECEIVE_DELAY_SECONDS = (0, 5)  # time for an event to reach the tracking server

MOBILE_SHARE = {"google": 0.60, "facebook": 0.75, "instagram": 0.90, "linkedin": 0.40,
                "organic": 0.60, "direct": 0.50}

# A visit never lasts more than 12 minutes (sum of the longest page times).
# Two visits of the same person are kept at least this far apart.
SESSION_GAP = timedelta(minutes=15)
LAST_START_SECOND = 23 * 3600 - 1   # visits start before 23:00

PRODUCTS = [f"p{n:03d}" for n in range(1, 41)]
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

SESSION_COLUMNS = ["session_id", "visitor_id", "user_id", "started_at", "ended_at",
                   "channel", "campaign_id", "device", "country", "landing_page"]
EVENT_COLUMNS = ["session_id", "visitor_id", "user_id", "event_timestamp", "received_at",
                 "event_type", "page_url", "order_id", "revenue"]
ORDER_COLUMNS = ["order_id", "user_id", "session_id", "created_at", "amount", "status"]


def simulate_session(rng, start, channel, campaign_id, visitor,
                     is_customer=False, returning=False):
    """Simulate one visit starting at `start` (datetime).

    visitor = (visitor_id, user_id, signup_date, country);
    user_id, signup_date and country are None for an anonymous visitor.
    Returns (session, events, order); order is None when nothing was bought.
    """
    visitor_id, crm_user_id, signup_date, country = visitor
    day = start.date()

    # the user is identified only if logged in, i.e. has an account on that day
    logged_in = signup_date is not None and signup_date <= day
    user_id = crm_user_id if logged_in else None

    session_id = make_uuid(rng)
    device = "mobile" if rng.random() < MOBILE_SHARE[channel] else "desktop"
    country = country or random_country(rng)
    rates = FUNNEL_RATES["returning" if returning else "new"]

    if campaign_id:
        landing_page = f"/landing/{campaign_id}"
    else:
        landing_page = "/" if channel == "direct" else "/blog"

    t = start
    events = []

    def add_event(event_type, page_url, min_s, max_s, order_id=None, revenue=None):
        nonlocal t
        received = t + timedelta(seconds=rng.randint(*RECEIVE_DELAY_SECONDS))
        events.append((session_id, visitor_id, user_id, t.strftime(TIME_FORMAT),
                       received.strftime(TIME_FORMAT), event_type, page_url, order_id, revenue))
        t += timedelta(seconds=rng.randint(min_s, max_s))   # time spent on the page

    add_event("page_view", landing_page, 5, 60)
    order = None

    if rng.random() < rates["product_view"]:
        viewed = rng.sample(PRODUCTS, rng.randint(1, 3))
        for product in viewed:
            add_event("page_view", f"/products/{product}", 10, 120)

        if rng.random() < rates["add_to_cart"]:
            add_event("add_to_cart", f"/products/{viewed[-1]}", 2, 10)

            if rng.random() < rates["checkout"]:
                add_event("begin_checkout", "/checkout", 30, 240)

                rate = PURCHASE_RATE[campaign_id or channel] * CHANNEL_QUALITY[channel]
                if is_customer:
                    rate *= CUSTOMER_BOOST

                # an account is required to pay
                if logged_in and rng.random() < rate:
                    order_id = f"ORD-{rng.getrandbits(40):010X}"
                    amount = round(min(rng.lognormvariate(4.1, 0.5), 500.0), 2)
                    status = "refunded" if rng.random() < REFUND_RATE else "completed"
                    order = (order_id, user_id, session_id, t.strftime(TIME_FORMAT), amount, status)

                    if rng.random() >= TRACKING_LOSS_RATE:
                        add_event("purchase", "/checkout/confirmation", 5, 30, order_id, amount)

    # the session ends when the visitor leaves the last page
    session = (session_id, visitor_id, user_id, start.strftime(TIME_FORMAT),
               t.strftime(TIME_FORMAT), channel, campaign_id, device, country, landing_page)
    return session, events, order


def furthest_step(session_events):
    """How far a visit went in the funnel: landing, product_view or add_to_cart."""
    types = {e[5] for e in session_events}
    if "add_to_cart" in types:
        return "add_to_cart"
    if len(session_events) > 1:
        return "product_view"
    return "landing"


def generate_traffic(df_ads: pd.DataFrame, df_crm: pd.DataFrame, seed: int = SEED):
    rng = make_rng(seed, "traffic")

    # each CRM contact browses with one visitor_id (cookie)
    signup = pd.to_datetime(df_crm["signup_date"]).dt.date
    known_visitors = [
        (make_uuid(rng), uid, None if pd.isna(s) else s, country)
        for uid, s, country in zip(df_crm["user_id"], signup, df_crm["country"])
    ]
    anonymous_visitors = [
        (make_uuid(rng), None, None, None)
        for _ in range(len(df_crm) * ANONYMOUS_VISITORS_PER_USER)
    ]

    # visitor_ids of the customers; it grows as people buy during the quarter
    customers = {v[0] for v, status in zip(known_visitors, df_crm["customer_status"])
                 if status == "customer"}

    # number of paid sessions per day, from the ad clicks
    paid_by_day = defaultdict(list)
    for row in df_ads.itertuples(index=False):
        day = pd.Timestamp(row.date).date()
        n_sessions = int(row.clicks * rng.uniform(*CLICK_TO_SESSION))
        paid_by_day[day].append((row.channel, row.campaign_id, n_sessions))

    returns_by_day = defaultdict(list)   # day -> [(visitor, channel)]
    audience = {}                        # visitor_id -> (visitor, last visit day), non-buyers
    busy = defaultdict(list)             # visitor_id -> [(start, end)] for the current day
    sessions, events, orders = [], [], []

    def pick_visitor(source, audience_today):
        if source == RETARGETING_CAMPAIGN and audience_today:
            return rng.choice(audience_today)
        if rng.random() < KNOWN_VISITOR_SHARE.get(source, DEFAULT_KNOWN_SHARE):
            return rng.choice(known_visitors)
        return rng.choice(anonymous_visitors)

    def pick_start(day, visitor_id):
        """Start time that does not overlap another visit of the same person."""
        midnight = datetime(day.year, day.month, day.day)
        for _ in range(20):
            start = midnight + timedelta(seconds=rng.randint(0, LAST_START_SECOND))
            if all(start >= end + SESSION_GAP or start + SESSION_GAP <= begin
                   for begin, end in busy[visitor_id]):
                return start
        return None

    def run(day, channel, campaign_id, visitor, returning):
        visitor_id = visitor[0]
        start = pick_start(day, visitor_id)
        if start is None:   # the person has no free slot left that day
            return

        session, session_events, order = simulate_session(
            rng, start, channel, campaign_id, visitor,
            is_customer=visitor_id in customers, returning=returning)
        sessions.append(session)
        events.extend(session_events)
        busy[visitor_id].append((start, datetime.strptime(session[4], TIME_FORMAT)))

        if order:
            orders.append(order)
            if order[5] == "completed":
                customers.add(visitor_id)
            audience.pop(visitor_id, None)   # buyers leave the retargeting audience
            return

        audience[visitor_id] = (visitor, day)
        if rng.random() < RETURN_RATE[furthest_step(session_events)]:
            return_day = day + timedelta(days=rng.randint(*RETURN_DELAY_DAYS))
            if return_day <= END_DATE:
                return_channel = rng.choices(list(RETURN_CHANNELS),
                                             weights=list(RETURN_CHANNELS.values()))[0]
                returns_by_day[return_day].append((visitor, return_channel))

    for day in daterange(START_DATE, END_DATE):
        busy.clear()
        # retargeting audience: visitors of the previous 30 days who did not buy
        audience_today = [v for v, last in audience.values()
                          if (day - last).days <= RETARGETING_WINDOW_DAYS]

        for channel, campaign_id, n_sessions in paid_by_day.get(day, []):
            for _ in range(n_sessions):
                run(day, channel, campaign_id, pick_visitor(campaign_id, audience_today), False)

        for channel, (low, high) in UNPAID_DAILY_SESSIONS.items():
            for _ in range(rng.randint(low, high)):
                run(day, channel, None, pick_visitor(channel, audience_today), False)

        for visitor, channel in returns_by_day.pop(day, []):
            run(day, channel, None, visitor, True)

    df_sessions = (pd.DataFrame(sessions, columns=SESSION_COLUMNS)
                   .sort_values(["started_at", "session_id"], kind="mergesort")
                   .reset_index(drop=True))

    # event_id follows the time of the event; the file is in arrival order
    df_events = (pd.DataFrame(events, columns=EVENT_COLUMNS)
                 .sort_values(["event_timestamp", "session_id"], kind="mergesort")
                 .reset_index(drop=True))
    df_events.insert(0, "event_id", range(1, len(df_events) + 1))
    df_events = (df_events.sort_values(["received_at", "event_id"], kind="mergesort")
                 .reset_index(drop=True))

    df_orders = (pd.DataFrame(orders, columns=ORDER_COLUMNS)
                 .sort_values(["created_at", "order_id"], kind="mergesort")
                 .reset_index(drop=True))

    return df_sessions, df_events, df_orders
