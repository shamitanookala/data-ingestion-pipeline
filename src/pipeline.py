# -*- coding: utf-8 -*-
"""
Spyder Editor

This is a temporary script file.
"""

import pandas as pd
import sqlite3
import re
from datetime import datetime

CSV_PATH =r"C:\Users\sbnoo\OneDrive\Desktop\Shamita\John Hancock\input.csv"

DB_PATH = r"C:\Users\sbnoo\OneDrive\Desktop\Shamita\John Hancock\output.db"

df = pd.read_csv(r"C:\Users\sbnoo\OneDrive\Desktop\Shamita\John Hancock\input.csv")

print(df.head())

# ----------------------------
# CLEANING HELPERS
# ----------------------------

def clean_number(x):
    """Convert messy currency/number formats into float"""
    if pd.isna(x):
        return None

    x = str(x)

    # remove currency symbols and spaces
    x = re.sub(r"[^\d,.\-]", "", x)

    # handle comma decimal formats (EU style)
    if x.count(",") == 1 and x.count(".") == 0:
        x = x.replace(",", ".")

    # handle thousands separators like 1,234.56 or 1 234,56
    x = x.replace(" ", "").replace(",", "")

    try:
        return float(x)
    except:
        return None


def clean_quantity(x):
    try:
        return int(float(x))
    except:
        return None


def valid_email(email):
    if pd.isna(email):
        return False
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(pattern, str(email)))


def parse_date(x):
    try:
        return pd.to_datetime(x, errors="coerce", utc = True, format="mixed").tz_convert(None)
    except:
        return None


# ----------------------------
# VALIDATION LOGIC
# ----------------------------

def validate_row(row):
    reasons = []

    if pd.isna(row.get("order_id")):
        reasons.append("Missing order_id")

    if not valid_email(row.get("email")):
        reasons.append("Invalid email")

    if row.get("quantity") is None or row["quantity"] <= 0:
        reasons.append("Invalid quantity")

    if row.get("unit_price") is None:
        reasons.append("Invalid unit_price")

    # date checks
    order_date = row.get("order_date")
    ship_date = row.get("ship_date")

    if order_date is None:
        reasons.append("Invalid order_date")

    if ship_date is None:
        reasons.append("Invalid ship_date")

    if pd.notna(order_date) and pd.notna(ship_date):
        if ship_date < order_date:
            reasons.append("ship_date before order_date")

    return reasons


# ----------------------------
# PIPELINE
# ----------------------------

def main():
    print("Starting pipeline...")

    # Load CSV
    df = pd.read_csv(CSV_PATH, encoding="utf-8", encoding_errors="replace")
    df.columns = df.columns.str.strip()

    df["ingested_at"] = datetime.now()

    cleaned_rows = []
    rejected_rows = []

    for _, row in df.iterrows():

        # normalize fields
        row["quantity"] = clean_quantity(row.get("quantity"))
        row["unit_price"] = clean_number(row.get("unit_price"))
        row["order_date"] = parse_date(row.get("order_date"))
        row["ship_date"] = parse_date(row.get("ship_date"))

        issues = validate_row(row)

        if issues:
            rejected_rows.append({
                "order_id": row.get("order_id"),
                "raw_row": str(row.to_dict()),
                "rejection_reason": "; ".join(issues),
                "rejected_at": datetime.now()
            })
        else:
            cleaned_rows.append(row)

    clean_df = pd.DataFrame(cleaned_rows)
    rejected_df = pd.DataFrame(rejected_rows)

    print(f"Valid rows: {len(clean_df)}")
    print(f"Rejected rows: {len(rejected_df)}")

    # ----------------------------
    # LOAD TO SQLITE
    # ----------------------------
    conn = sqlite3.connect(DB_PATH)

    clean_df.to_sql("final_table", conn, if_exists="replace", index=False)

    if not rejected_df.empty:
        rejected_df.to_sql("rejected_records", conn, if_exists="replace", index=False)

    conn.close()

    print("Pipeline complete. Data loaded into SQLite database.")


if __name__ == "__main__":
    main()