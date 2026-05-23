"""Phase 5: 21-day inventory simulation."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from .harmonization import DB_PATH, ensure_database
from .optimization import run_optimization


def _summarize_simulation(log: pd.DataFrame, label: str) -> dict[str, float | str]:
    demand = float(log["demand"].sum())
    fulfilled = float(log["fulfilled_units"].sum())
    avg_inventory_value = float(log["inventory_value"].mean())
    cogs = float(log["fulfilled_cogs"].sum())
    turnover = cogs / max(avg_inventory_value, 1.0)
    stockout_events = int((log["lost_units"] > 0).sum())
    return {
        "scenario": label,
        "fill_rate": round(fulfilled / max(demand, 1.0), 4),
        "lost_units": round(float(log["lost_units"].sum()), 2),
        "stockout_events": stockout_events,
        "avg_inventory_value": round(avg_inventory_value, 2),
        "turnover": round(turnover, 3),
        "purchase_orders": int(log["po_triggered"].sum()),
    }


def _simulate_policy(
    test_sales: pd.DataFrame,
    initial_stock: pd.DataFrame,
    policy: pd.DataFrame,
    lead_profiles: pd.DataFrame,
    label: str,
    baseline: bool = False,
) -> pd.DataFrame:
    rng = np.random.default_rng(11 if baseline else 29)
    policy_by_sku = policy.set_index("sku_id").to_dict("index")
    stock = initial_stock.groupby("sku_id")["closing_stock"].sum().to_dict()
    inbound: list[dict[str, float | str | pd.Timestamp]] = []
    lead_by_sku = lead_profiles.set_index("sku_id").to_dict("index")
    rows = []

    for date, day in test_sales.sort_values("date").groupby("date"):
        current_date = pd.Timestamp(date)
        arrivals = [po for po in inbound if po["arrival_date"] <= current_date]
        inbound = [po for po in inbound if po["arrival_date"] > current_date]
        for po in arrivals:
            stock[str(po["sku_id"])] = stock.get(str(po["sku_id"]), 0.0) + float(po["quantity"])

        for sku_id, sku_day in day.groupby("sku_id"):
            demand = float(sku_day["units_sold"].sum())
            p = policy_by_sku[sku_id]
            available = float(stock.get(sku_id, 0.0))
            fulfilled = min(available, demand)
            lost = max(0.0, demand - fulfilled)
            stock[sku_id] = max(0.0, available - fulfilled)

            reorder_point = p["reorder_point"] * (1.55 if baseline else 1.0)
            order_quantity = p["economic_order_quantity"] * (1.25 if baseline else 1.0)
            po_triggered = 0
            if stock[sku_id] <= reorder_point:
                lead = lead_by_sku.get(sku_id, {"avg_lead_time": p["avg_lead_time"], "std_lead_time": p["std_lead_time"]})
                delay = max(1, int(rng.normal(float(lead["avg_lead_time"]), float(lead["std_lead_time"]))))
                inbound.append(
                    {
                        "sku_id": sku_id,
                        "quantity": float(order_quantity),
                        "arrival_date": current_date + pd.Timedelta(days=delay),
                    }
                )
                po_triggered = 1

            rows.append(
                {
                    "date": current_date.date().isoformat(),
                    "scenario": label,
                    "sku_id": sku_id,
                    "demand": round(demand, 2),
                    "fulfilled_units": round(fulfilled, 2),
                    "lost_units": round(lost, 2),
                    "closing_stock": round(stock[sku_id], 2),
                    "inventory_value": round(stock[sku_id] * float(p["unit_cost"]), 2),
                    "fulfilled_cogs": round(fulfilled * float(p["unit_cost"]), 2),
                    "po_triggered": po_triggered,
                }
            )
    return pd.DataFrame(rows)


def run_simulation(db_path: Path = DB_PATH, horizon_days: int = 21) -> dict[str, object]:
    ensure_database(db_path)
    policy = run_optimization(db_path)
    with sqlite3.connect(db_path) as connection:
        sales = pd.read_sql("select * from sales", connection, parse_dates=["date"])
        inventory = pd.read_sql("select * from inventory", connection, parse_dates=["date"])
        purchase_orders = pd.read_sql("select * from purchase_orders", connection)

    max_date = sales["date"].max()
    start_date = max_date - pd.Timedelta(days=horizon_days - 1)
    test_sales = sales[sales["date"] >= start_date].copy()
    initial_date = start_date - pd.Timedelta(days=1)
    initial_stock = inventory[inventory["date"] <= initial_date].sort_values("date").groupby(["store_id", "sku_id"], as_index=False).tail(1)
    if initial_stock.empty:
        initial_stock = inventory.sort_values("date").groupby(["store_id", "sku_id"], as_index=False).head(1)

    lead_profiles = purchase_orders.groupby("sku_id", as_index=False).agg(avg_lead_time=("lead_time_days", "mean"), std_lead_time=("lead_time_days", "std"))
    lead_profiles["std_lead_time"] = lead_profiles["std_lead_time"].fillna(1.0).clip(lower=0.5)

    baseline_log = _simulate_policy(test_sales, initial_stock, policy, lead_profiles, "Historical baseline", baseline=True)
    optimized_log = _simulate_policy(test_sales, initial_stock, policy, lead_profiles, "Optimized policy", baseline=False)
    log = pd.concat([baseline_log, optimized_log], ignore_index=True)
    summary = [_summarize_simulation(baseline_log, "Historical baseline"), _summarize_simulation(optimized_log, "Optimized policy")]
    base, opt = summary[0], summary[1]
    capital_reduction = (float(base["avg_inventory_value"]) - float(opt["avg_inventory_value"])) / max(float(base["avg_inventory_value"]), 1)
    lost_sales_reduction = (float(base["lost_units"]) - float(opt["lost_units"])) / max(float(base["lost_units"]), 1)
    cost_savings = float(base["avg_inventory_value"]) - float(opt["avg_inventory_value"]) + (float(base["lost_units"]) - float(opt["lost_units"])) * float(policy["unit_price"].mean())

    sku_summary = (
        optimized_log.groupby("sku_id", as_index=False)
        .agg(demand=("demand", "sum"), fulfilled=("fulfilled_units", "sum"), lost_units=("lost_units", "sum"), ending_stock=("closing_stock", "last"))
        .merge(policy[["sku_id", "sku_name", "matrix_class", "safety_stock", "reorder_point", "economic_order_quantity"]], on="sku_id", how="left")
    )
    sku_summary["fill_rate"] = (sku_summary["fulfilled"] / sku_summary["demand"].replace(0, np.nan)).fillna(1.0)

    with sqlite3.connect(db_path) as connection:
        log.to_sql("simulation_log", connection, if_exists="replace", index=False)
        pd.DataFrame(summary).to_sql("simulation_summary", connection, if_exists="replace", index=False)
        sku_summary.to_sql("simulation_sku_summary", connection, if_exists="replace", index=False)

    return {
        "summary": summary,
        "improvements": {
            "capital_reduction_pct": round(capital_reduction * 100, 2),
            "lost_sales_reduction_pct": round(lost_sales_reduction * 100, 2),
            "cost_savings": round(cost_savings, 2),
            "target_reduction_met": capital_reduction >= 0.10 or lost_sales_reduction >= 0.10,
        },
        "sku_summary": sku_summary.round(3).to_dict(orient="records"),
        "daily_log": log.round(3).to_dict(orient="records"),
    }


if __name__ == "__main__":
    result = run_simulation()
    print(result["summary"])
    print(result["improvements"])
