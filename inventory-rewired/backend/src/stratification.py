"""Phase 2: ABC-XYZ SKU stratification."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from .harmonization import DB_PATH, ensure_database


def classify_abc(cumulative_share: float) -> str:
    if cumulative_share <= 0.80:
        return "A"
    if cumulative_share <= 0.95:
        return "B"
    return "C"


def classify_xyz(coefficient_of_variation: float) -> str:
    if coefficient_of_variation <= 0.50:
        return "X"
    if coefficient_of_variation <= 1.00:
        return "Y"
    return "Z"


def run_stratification(db_path: Path = DB_PATH) -> pd.DataFrame:
    ensure_database(db_path)
    with sqlite3.connect(db_path) as connection:
        sales = pd.read_sql("select * from sales", connection)
        sku_master = pd.read_sql("select * from sku_master", connection)

    daily = sales.groupby(["date", "sku_id"], as_index=False).agg(units_sold=("units_sold", "sum"), revenue=("revenue", "sum"))
    by_sku = daily.groupby("sku_id", as_index=False).agg(
        total_units=("units_sold", "sum"),
        total_revenue=("revenue", "sum"),
        mean_daily_demand=("units_sold", "mean"),
        std_daily_demand=("units_sold", "std"),
    )
    by_sku["std_daily_demand"] = by_sku["std_daily_demand"].fillna(0)
    by_sku["cv"] = by_sku["std_daily_demand"] / by_sku["mean_daily_demand"].replace(0, np.nan)
    by_sku["cv"] = by_sku["cv"].fillna(0)
    by_sku = by_sku.sort_values("total_revenue", ascending=False).reset_index(drop=True)
    by_sku["revenue_share"] = by_sku["total_revenue"] / by_sku["total_revenue"].sum()
    by_sku["cumulative_revenue_share"] = by_sku["revenue_share"].cumsum()
    by_sku["abc_class"] = by_sku["cumulative_revenue_share"].map(classify_abc)
    by_sku["xyz_class"] = by_sku["cv"].map(classify_xyz)
    by_sku["matrix_class"] = by_sku["abc_class"] + by_sku["xyz_class"]

    output = by_sku.merge(sku_master[["sku_id", "sku_name", "category"]], on="sku_id", how="left")
    with sqlite3.connect(db_path) as connection:
        output.to_sql("sku_stratification", connection, if_exists="replace", index=False)
    return output


def stratification_mapping(db_path: Path = DB_PATH) -> dict[str, str]:
    table = run_stratification(db_path)
    return dict(zip(table["sku_id"], table["matrix_class"]))


if __name__ == "__main__":
    print(run_stratification().to_string(index=False))

