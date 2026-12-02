"""Generate all raw datasets in one run.

    python -m data_generator
    python -m data_generator --seed 7 --users 5000 --output test_data
    python -m data_generator --no-issues      # clean data, without quality issues
"""

import argparse

# from generate_ads import generate_ads
from .generate_ads import generate_ads
# from generate_crm import generate_crm, update_customer_status
from .generate_crm import generate_crm, update_customer_status
# from generate_traffic import generate_traffic
from .generate_traffic import generate_traffic
# from quality_issues import add_quality_issues
from .quality_issues import add_quality_issues
# from utils import RAW_DATA_DIR, SEED, save_csv
from .utils import RAW_DATA_DIR, SEED, save_csv


def main():
    parser = argparse.ArgumentParser(description="Generate the marketing raw datasets.")
    parser.add_argument("--seed", type=int, default=SEED,
                        help="random seed; same seed = same files (default: %(default)s)")
    parser.add_argument("--users", type=int, default=50000,
                        help="number of CRM contacts (default: %(default)s)")
    parser.add_argument("--output", default=RAW_DATA_DIR,
                        help="output folder (default: raw_data/)")
    parser.add_argument("--no-issues", action="store_true",
                        help="write the clean data, without quality issues")
    args = parser.parse_args()

    # order matters: traffic needs the ads (clicks) and the CRM (visitors),
    # and the CRM status is updated from the orders at the end
    df_crm = generate_crm(n_users=args.users, seed=args.seed)
    df_ads, df_budget = generate_ads(seed=args.seed)
    df_sessions, df_events, df_orders = generate_traffic(df_ads, df_crm, seed=args.seed)
    df_crm = update_customer_status(df_crm, df_orders)

    data = {"crm.csv": df_crm, "ads.csv": df_ads, "budget.csv": df_budget,
            "sessions.csv": df_sessions, "events.csv": df_events, "orders.csv": df_orders}

    # quality issues are added last, so the clean data stays the same with or without them
    if not args.no_issues:
        data = add_quality_issues(data, seed=args.seed)

    for name, df in data.items():
        path = save_csv(df, name, args.output)
        print(f"{name:<13} {len(df):>9} rows -> {path}")


if __name__ == "__main__":
    main()
