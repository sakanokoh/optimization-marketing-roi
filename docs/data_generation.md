# Data generation

No real marketing data is available, so the six sources are simulated. Each file reproduces the export of the system that would hold it in a company:

| File | Source system |
| --- | --- |
| `crm.csv` | CRM |
| `ads.csv` | ad platforms |
| `budget.csv` | marketing finance |
| `sessions.csv` | website tracking |
| `events.csv` | website tracking |
| `orders.csv` | shop database |

The simulated period is Q4 2025, from 2025-10-01 to 2025-12-31.

The data is first generated clean and consistent. Quality issues are then added on top of it, as found in real exports (see [Quality issues](#quality-issues)).

## Code

```
src/data_generator/
  utils.py              seed, period, paths, countries, helpers
  generate_crm.py       crm.csv
  generate_ads.py       ads.csv, budget.csv
  generate_traffic.py   sessions.csv, events.csv, orders.csv
  quality_issues.py     quality issues added to the clean data
  __main__.py           entry point, run with python -m data_generator
```

`__main__.py` runs the steps in this order:

1. CRM contacts;
2. ad performance and budgets;
3. website traffic, built from the ad clicks and the CRM contacts;
4. update of `customer_status` in the CRM from the orders;
5. quality issues (skipped with `--no-issues`).

## Reproducibility

With the same seed and options, the generation produces byte-identical files on any machine:

- each step draws from its own `random.Random` instance, seeded from the global seed and the step name (`"42-crm"`, `"42-ads"`, `"42-traffic"`, `"42-quality"`). Changing one step does not change the output of the others, and the clean data is the same with or without quality issues;
- ids (sessions, visitors, orders) come from the seeded generator, never from `uuid.uuid4()`;
- names come from fixed lists in the code rather than from a fake data library, whose output changes between versions;
- output paths are resolved from the script location, not from the current directory.

## crm.csv

| Column | Description |
| --- | --- |
| user_id | `U000001`, ... |
| first_name, last_name | from West African name lists, first name consistent with gender |
| email | `first.last<n>@example.com` |
| signup_date | account creation date; empty for a contact without an account |
| country | 16 West African countries, weighted (Senegal 20 %, Côte d'Ivoire 12 %, ...) |
| gender | `M` or `F` |
| customer_status | `lead` or `customer`, as of the end of the quarter |

- 70 % of contacts have an account, created between 2024-01-01 and 2025-12-31.
- 35 % of the accounts created before the quarter belong to existing customers.
- A lead who places a completed order during the quarter becomes a customer.

## ads.csv

One row per campaign, channel and day.

| Column | Description |
| --- | --- |
| campaign_id, campaign_name | `C1` to `C4` |
| channel | `google`, `facebook`, `instagram`, `linkedin` |
| date | day |
| impressions | times the ad was shown |
| clicks | clicks on the ad |
| cost | amount spent that day, EUR |

| Campaign | Dates | Channels | Goal |
| --- | --- | --- | --- |
| C1 Winter Sale | Dec 1 - Dec 31 | google, facebook, instagram | sales during the end-of-year sales period |
| C2 New Product | Oct 15 - Dec 31 | google, facebook, instagram, linkedin | launch and sell a new product |
| C3 Retargeting | Oct 1 - Dec 31 | google, facebook | bring back people who visited without buying |
| C4 Brand Awareness | Oct 1 - Nov 30 | facebook, instagram, linkedin | make the brand known, not direct sales |

| Channel | Daily impressions (avg) | CTR | CPM (EUR) |
| --- | --- | --- | --- |
| google | 27,000 | 2.0 - 4.0 % | 14 |
| facebook | 21,000 | 1.0 - 2.5 % | 10 |
| instagram | 18,000 | 1.5 - 3.5 % | 12 |
| linkedin | 7,500 | 0.5 - 1.5 % | 35 |

Impressions vary by ±30 % from one day to the next and drop by 20 % on weekends. `clicks = impressions × CTR` and `cost = impressions / 1000 × CPM` (±10 %).

## budget.csv

| Column | Description |
| --- | --- |
| campaign_id, channel | campaign and channel |
| total_budget | budget planned for the whole campaign, EUR |

The planned budget equals the actual spend multiplied by 1.00 to 1.20, rounded up to the next 100 EUR.

## sessions.csv

One row per visit.

| Column | Description |
| --- | --- |
| session_id | visit id |
| visitor_id | browser cookie id; a person keeps the same one across visits |
| user_id | filled only when the visitor is logged in |
| started_at, ended_at | first event, time the visitor left the last page |
| channel | `google`, `facebook`, `instagram`, `linkedin` (paid), `organic`, `direct` (unpaid) |
| campaign_id | campaign of the clicked ad, empty for unpaid traffic |
| device | `mobile` or `desktop` |
| country | contact's country if known, otherwise drawn at random |
| landing_page | `/landing/<campaign>`, `/blog` (organic) or `/` (direct) |

Visits are generated day by day, in chronological order, so that what a visitor did before can change what they do next.

Traffic sources:

- paid: 85 to 95 % of the ad clicks of the day become a session; the others never reach the site (slow page, user going back);
- unpaid, new visits: 900 to 1,300 organic and 400 to 700 direct sessions per day;
- unpaid, return visits: a visitor who leaves without buying comes back 1 to 7 days later with a probability that depends on how far they went: 5 % after the landing page only, 20 % after viewing a product, 40 % after adding to the cart. They come back by typing the URL (direct, 60 %) or through a search engine (organic, 40 %).

Visitors:

- the visitor pool holds the 50,000 CRM contacts and 200,000 anonymous visitors;
- C3 Retargeting only reaches people who visited in the last 30 days without buying;
- for the other sources, 30 % of sessions come from a CRM contact (50 % for direct traffic), the others from anonymous visitors;
- a CRM contact is identified only if their account exists on the day of the visit;
- two visits of the same person never overlap: they are at least 15 minutes apart;
- the share of mobile traffic depends on the channel, from 40 % on linkedin to 90 % on instagram.

## events.csv

One row per action.

| Column | Description |
| --- | --- |
| event_id | sequential, follows the time of the event |
| session_id, visitor_id, user_id | same values as the session |
| event_timestamp | time of the action, `YYYY-MM-DD HH:MM:SS` |
| received_at | time the tracking server received the event, 0 to 5 seconds later |
| event_type | `page_view`, `add_to_cart`, `begin_checkout`, `purchase` |
| page_url | page where the event happened |
| order_id, revenue | only on `purchase` events |

The file is in arrival order (`received_at`), as events reach the server.

Journey of a visit:

| Step | New visit | Return visit |
| --- | --- | --- |
| landing page → product pages (1 to 3, `/products/p001` to `/products/p040`) | 55 % | 85 % |
| product page → add to cart | 30 % | 45 % |
| cart → checkout | 60 % | 60 % |

At checkout, a logged-in visitor buys with a probability that depends on the source: C3 75 %, C1 65 %, C2 55 %, C4 25 %, organic 60 %, direct 70 %. It is multiplied by 0.5 on linkedin, 0.85 on instagram and 0.9 on facebook, and by 1.3 for a customer. Anonymous visitors cannot pay, an account is required.

Each page adds a few seconds to a few minutes to the clock, so the events of a visit are always in order.

## orders.csv

| Column | Description |
| --- | --- |
| order_id | `ORD-` followed by 10 hexadecimal characters |
| user_id | buyer |
| session_id | visit during which the order was placed |
| created_at | order time, `YYYY-MM-DD HH:MM:SS` |
| amount | EUR, median around 60, capped at 500 |
| status | `completed` or `refunded` (4 %) |

For 5 % of orders the `purchase` event is missing from `events.csv`: the tracking was blocked by the browser while the order went through.

## Consistency rules

The clean data satisfies these rules:

- every event belongs to an existing session and carries the same `visitor_id` and `user_id` as that session;
- the events of a session lie between `started_at` and `ended_at`;
- two sessions of the same visitor never overlap;
- every C3 session comes from a visitor who already visited the site;
- every order belongs to a session that reached `begin_checkout`;
- every `purchase` event refers to an existing order;
- every order is placed by a logged-in contact, on or after their signup date;
- every contact with a completed order is a `customer` in the CRM;
- paid sessions per campaign, channel and day never exceed the ad clicks;
- the spend never exceeds the planned budget;
- all dates fall between 2025-10-01 and 2025-12-31.

## Quality issues

Each issue below happens in real systems. Except for the missing values, all of them can be fixed exactly: once cleaned, the data is identical to the clean version and satisfies the rules above.

| File | Issue | Share | Cause | How to fix |
| --- | --- | --- | --- | --- |
| `crm.csv` | same person entered twice, new `user_id`, email with different capitals, no signup date | 1 % of contacts | contact created twice | compare emails in lowercase and keep the first `user_id` |
| `crm.csv` | test accounts `qa.test1@shop-internal.test`, `qa.test2@shop-internal.test` | 2 contacts | accounts used by the team | remove the `@shop-internal.test` emails |
| `orders.csv` | test orders of 1.00 EUR, without session | 25 orders | checkout tests in the back office | remove the orders of the test accounts |
| `orders.csv` | `created_at` as `DD/MM/YYYY HH:MM:SS` | 3 % of orders | written by an older service | parse both formats |
| `sessions.csv` | `channel` with capitals or spaces (`Google`, `FACEBOOK`, `instagram `) | 2 % of sessions | values typed by hand in campaign links | trim and lowercase |
| `sessions.csv` | `country` empty | 3 % of sessions | geolocation failed | keep as unknown |
| `sessions.csv` | `device` empty | 1 % of sessions | device not detected | keep as unknown |
| `events.csv` | same event twice, same `event_id`, received up to 30 seconds later | 1 % of events | message delivered twice | keep one row per `event_id` |
| `events.csv` | event received 10 minutes to 6 hours late, so out of order in the file | 0.5 % of events | phone offline | order by `event_timestamp`, not by file order |
| `ads.csv` | row exported twice | 3 rows | export run twice | remove exact duplicates |

## Number of rows with the default settings

| File | Clean data | With quality issues |
| --- | --- | --- |
| crm.csv | 50,000 | 50,502 |
| ads.csv | 772 | 775 |
| budget.csv | 12 | 12 |
| sessions.csv | 532,814 | 532,814 |
| events.csv | 1,352,731 | 1,366,258 |
| orders.csv | 8,577 | 8,602 |