"""Phase 4: optimization engine and replenishment policy."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path

import pandas as pd

from .forecasting import run_forecasting
from .harmonization import DB_PATH, ensure_database


SERVICE_LEVEL_Z = {
    "AX": 1.88,
    "AY": 1.75,
    "AZ": 1.65,
    "BX": 1.65,
    "BY": 1.55,
    "BZ": 1.45,
    "CX": 1.45,
    "CY": 1.34,
    "CZ": 1.28,
}


def run_optimization(db_path: Path = DB_PATH) -> pd.DataFrame:
    ensure_database(db_path)
    forecasts = run_forecasting(db_path)

    with sqlite3.connect(db_path) as connection:
        sku_master = pd.read_sql("select * from sku_master", connection)
        purchase_orders = pd.read_sql("select * from purchase_orders", connection)

    lead = purchase_orders.groupby("sku_id", as_index=False).agg(
        avg_lead_time=("lead_time_days", "mean"),
        std_lead_time=("lead_time_days", "std"),
        supplier_fill_rate=("quantity_received", lambda series: float(series.sum())),
    )
    ordered = purchase_orders.groupby("sku_id")["quantity_ordered"].sum()
    received = purchase_orders.groupby("sku_id")["quantity_received"].sum()
    lead["supplier_fill_rate"] = lead["sku_id"].map((received / ordered).fillna(1.0)).fillna(1.0).clip(upper=1)
    lead["std_lead_time"] = lead["std_lead_time"].fillna(1.0).clip(lower=0.5)

    policy = forecasts.merge(sku_master, on="sku_id", how="left").merge(lead, on="sku_id", how="left")
    policy["avg_lead_time"] = policy["avg_lead_time"].fillna(5.0)
    policy["std_lead_time"] = policy["std_lead_time"].fillna(1.2)
    policy["supplier_fill_rate"] = policy["supplier_fill_rate"].fillna(0.96)

    rows = []
    for _, row in policy.iterrows():
        demand = max(float(row["expected_daily_demand"]), 0.01)
        demand_std = max(float(row["demand_std"]), 0.01)
        lead_time = max(float(row["avg_lead_time"]), 1.0)
        lead_std = max(float(row["std_lead_time"]), 0.1)
        z = SERVICE_LEVEL_Z.get(str(row["matrix_class"]), 1.45)
        safety_stock = z * math.sqrt(lead_time * demand_std**2 + demand**2 * lead_std**2)
        reorder_point = demand * lead_time + safety_stock
        annual_demand = demand * 365
        annual_holding_cost = float(row["unit_cost"]) * float(row["holding_cost_rate"])
        eoq = math.sqrt((2 * annual_demand * float(row["ordering_cost"])) / max(annual_holding_cost, 0.01))
        rows.append(
            {
                "sku_id": row["sku_id"],
                "sku_name": row["sku_name"],
                "category": row["category"],
                "matrix_class": row["matrix_class"],
                "expected_daily_demand": round(demand, 3),
                "demand_std": round(demand_std, 3),
                "avg_lead_time": round(lead_time, 3),
                "std_lead_time": round(lead_std, 3),
                "service_z": z,
                "safety_stock": round(safety_stock, 2),
                "reorder_point": round(reorder_point, 2),
                "economic_order_quantity": round(eoq, 2),
                "supplier_fill_rate": round(float(row["supplier_fill_rate"]), 4),
                "unit_cost": round(float(row["unit_cost"]), 2),
                "unit_price": round(float(row["unit_price"]), 2),
            }
        )

    output = pd.DataFrame(rows)
    with sqlite3.connect(db_path) as connection:
        output.to_sql("inventory_policy", connection, if_exists="replace", index=False)
    return output


if __name__ == "__main__":
    print(run_optimization().to_string(index=False))

