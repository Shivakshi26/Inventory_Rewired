"""Phase 3: stochastic demand forecasting."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .harmonization import DB_PATH, ensure_database
from .stratification import run_stratification


ALPHA_BY_XYZ = {"X": 0.25, "Y": 0.38, "Z": 0.55}


def exponential_smoothing(series: pd.Series, alpha: float) -> float:
    values = series.astype(float).tolist()
    if not values:
        return 0.0
    smoothed = values[0]
    for value in values[1:]:
        smoothed = alpha * value + (1 - alpha) * smoothed
    return float(smoothed)


def run_forecasting(db_path: Path = DB_PATH, training_days: int = 90) -> pd.DataFrame:
    ensure_database(db_path)
    stratification = run_stratification(db_path)
    class_by_sku = stratification.set_index("sku_id")["matrix_class"].to_dict()

    with sqlite3.connect(db_path) as connection:
        sales = pd.read_sql("select * from sales", connection, parse_dates=["date"])

    demand = sales.groupby(["date", "sku_id"], as_index=False)["units_sold"].sum()
    max_date = demand["date"].max()
    training_start = max_date - pd.Timedelta(days=training_days + 21 - 1)
    training_end = training_start + pd.Timedelta(days=training_days - 1)
    train = demand[(demand["date"] >= training_start) & (demand["date"] <= training_end)].copy()

    rows = []
    for sku_id, group in train.groupby("sku_id"):
        daily = group.sort_values("date")["units_sold"]
        xyz = class_by_sku.get(sku_id, "BY")[-1]
        alpha = ALPHA_BY_XYZ.get(xyz, 0.38)
        moving_average_7 = float(daily.tail(7).mean())
        moving_average_21 = float(daily.tail(21).mean())
        expected_daily_demand = 0.55 * exponential_smoothing(daily, alpha) + 0.45 * moving_average_21
        rows.append(
            {
                "sku_id": sku_id,
                "matrix_class": class_by_sku.get(sku_id, "BY"),
                "alpha": alpha,
                "moving_average_7": round(moving_average_7, 3),
                "moving_average_21": round(moving_average_21, 3),
                "expected_daily_demand": round(float(expected_daily_demand), 3),
                "demand_std": round(float(daily.std(ddof=1) if len(daily) > 1 else 0), 3),
                "training_start": training_start.date().isoformat(),
                "training_end": training_end.date().isoformat(),
            }
        )

    output = pd.DataFrame(rows)
    with sqlite3.connect(db_path) as connection:
        output.to_sql("forecasts", connection, if_exists="replace", index=False)
    return output


if __name__ == "__main__":
    print(run_forecasting().to_string(index=False))

