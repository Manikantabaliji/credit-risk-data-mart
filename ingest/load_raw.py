"""Download the card portfolio dataset and load it into DuckDB as raw.card_accounts.

Source: "Default of Credit Card Clients" (Yeh & Lien, 2009), UCI Machine Learning
Repository, dataset 350. 30,000 credit card accounts at a Taiwanese bank with six
months of statements (Apr to Sep 2005) and a flag for default in Oct 2005.

The official UCI file is tried first. If it can't be reached, a public 24,000-row
mirror (PyCaret's copy of the same data) is used. Both are normalised to one schema.
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import duckdb
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "credit_risk.duckdb"

UCI_URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"
MIRROR_URL = "https://raw.githubusercontent.com/pycaret/datasets/main/data/common/credit.csv"


def fetch_uci() -> pd.DataFrame:
    resp = requests.get(UCI_URL, timeout=60)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        name = next(n for n in zf.namelist() if n.endswith(".xls"))
        # The UCI sheet has a two-row header; the second row holds column names.
        df = pd.read_excel(zf.open(name), header=1)
    df = df.rename(columns={"default payment next month": "default", "PAY_0": "PAY_1"})
    df["source"] = "uci"
    return df


def fetch_mirror() -> pd.DataFrame:
    resp = requests.get(MIRROR_URL, timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df.insert(0, "ID", range(1, len(df) + 1))
    df["source"] = "pycaret_mirror"
    return df


def normalise(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [c.lower() for c in df.columns]
    df = df.rename(columns={"id": "account_id", "default": "default_next_month"})
    expected = (
        ["account_id", "limit_bal", "sex", "education", "marriage", "age"]
        + [f"pay_{i}" for i in range(1, 7)]
        + [f"bill_amt{i}" for i in range(1, 7)]
        + [f"pay_amt{i}" for i in range(1, 7)]
        + ["default_next_month", "source"]
    )
    missing = set(expected) - set(df.columns)
    if missing:
        raise ValueError(f"Source file is missing columns: {sorted(missing)}")
    return df[expected]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    try:
        df = fetch_uci()
        print(f"Loaded {len(df):,} rows from UCI")
    except Exception as exc:  # network blocked, xlrd missing, etc.
        print(f"UCI download failed ({exc.__class__.__name__}); using mirror", file=sys.stderr)
        df = fetch_mirror()
        print(f"Loaded {len(df):,} rows from mirror")

    df = normalise(df)
    csv_path = RAW_DIR / "card_accounts.csv"
    df.to_csv(csv_path, index=False)

    con = duckdb.connect(str(DB_PATH))
    con.execute("create schema if not exists raw")
    con.execute("create or replace table raw.card_accounts as select * from df")
    n = con.execute("select count(*) from raw.card_accounts").fetchone()[0]
    con.close()
    print(f"raw.card_accounts: {n:,} rows -> {DB_PATH}")


if __name__ == "__main__":
    main()
