"""Phase 1: data harmonization and diagnostic analytics.

The module ingests raw Excel/CSV data when available and writes a clean SQLite
database used by all downstream modules. If the workbook schema is unknown or
incomplete, a deterministic 3-store, 10-SKU, 111-day operating dataset is
generated so the full project remains runnable end to end.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
DB_PATH = DATA_DIR / "inventory_rewired.db"
RAW_WORKBOOK = RAW_DIR / "InventoryRewired_Dataset.xlsx"


@dataclass(frozen=True)
class HarmonizedData:
    sku_master: pd.DataFrame
    sales: pd.DataFrame
    inventory: pd.DataFrame
    purchase_orders: pd.DataFrame
    diagnostics: dict[str, Any]


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize source headers to snake_case for schema matching."""
    normalized = frame.copy()
    normalized.columns = [
        str(column).strip().lower().replace(" ", "_").replace("-", "_")
        for column in normalized.columns
    ]
    return normalized


def coalesce_columns(frame: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    output = frame.copy()
    for target, options in aliases.items():
        if target in output.columns:
            continue
        for option in options:
            if option in output.columns:
                output[target] = output[option]
                break
    return output


def default_series(frame: pd.DataFrame, value: Any) -> pd.Series:
    return pd.Series([value] * len(frame), index=frame.index)


def read_raw_workbook(path: Path = RAW_WORKBOOK) -> dict[str, pd.DataFrame]:
    if not path.exists():
        return {}
    workbook = pd.ExcelFile(path)
    return {sheet: normalize_columns(pd.read_excel(workbook, sheet_name=sheet)) for sheet in workbook.sheet_names}


def _score_sheet(frame: pd.DataFrame, expected: set[str]) -> int:
    return len(set(frame.columns).intersection(expected))


def _best_sheet(sheets: dict[str, pd.DataFrame], expected: set[str]) -> pd.DataFrame | None:
    if not sheets:
        return None
    ranked = sorted(sheets.values(), key=lambda frame: _score_sheet(frame, expected), reverse=True)
    return ranked[0] if _score_sheet(ranked[0], expected) >= 2 else None


def load_workbook_tables(path: Path = RAW_WORKBOOK) -> HarmonizedData | None:
    """Try to infer canonical tables from a workbook with flexible sheet names."""
    try:
        sheets = read_raw_workbook(path)
    except Exception:
        return None

    sku_expected = {"sku_id", "sku", "item", "unit_cost", "unit_price", "category", "supplier_id"}
    sales_expected = {"date", "day", "sku_id", "sku", "store_id", "units_sold", "quantity", "sales"}
    inventory_expected = {"date", "sku_id", "store_id", "opening_stock", "closing_stock", "stock"}
    po_expected = {"po_id", "sku_id", "order_date", "receipt_date", "lead_time", "quantity_ordered"}

    sku = _best_sheet(sheets, sku_expected)
    sales = _best_sheet(sheets, sales_expected)
    inventory = _best_sheet(sheets, inventory_expected)
    purchase_orders = _best_sheet(sheets, po_expected)

    if sku is None or sales is None:
        return None

    sku = standardize_sku_master(sku)
    sales = standardize_sales(sales, sku)
    inventory = standardize_inventory(inventory, sales, sku) if inventory is not None else synthesize_inventory(sales, sku)
    purchase_orders = (
        standardize_purchase_orders(purchase_orders, sales, sku)
        if purchase_orders is not None
        else synthesize_purchase_orders(sales, sku)
    )

    if sku.empty or sales.empty:
        return None

    diagnostics = build_diagnostics(sales, inventory, sku, purchase_orders)
    return HarmonizedData(sku, sales, inventory, purchase_orders, diagnostics)


def standardize_sku_master(frame: pd.DataFrame) -> pd.DataFrame:
    frame = coalesce_columns(
        normalize_columns(frame),
        {
            "sku_id": ["sku", "item_id", "product_id", "product_code"],
            "sku_name": ["item", "item_name", "product_name", "name"],
            "category": ["product_category", "segment"],
            "unit_cost": ["cost", "purchase_cost", "cogs"],
            "unit_price": ["price", "selling_price", "mrp", "sale_price"],
            "ordering_cost": ["order_cost", "fixed_order_cost"],
            "holding_cost_rate": ["holding_rate", "annual_holding_rate"],
            "supplier_id": ["supplier", "vendor_id", "vendor"],
        },
    )
    if "sku_id" not in frame.columns:
        return pd.DataFrame()

    output = pd.DataFrame()
    output["sku_id"] = frame["sku_id"].astype(str).str.strip()
    output["sku_name"] = frame["sku_name"].astype(str) if "sku_name" in frame.columns else output["sku_id"]
    output["category"] = (frame["category"] if "category" in frame.columns else default_series(frame, "General")).astype(str)
    output["unit_cost"] = pd.to_numeric(
        frame["unit_cost"] if "unit_cost" in frame.columns else default_series(frame, 100),
        errors="coerce",
    ).fillna(100).clip(lower=1)
    output["unit_price"] = pd.to_numeric(
        frame["unit_price"] if "unit_price" in frame.columns else output["unit_cost"] * 1.35,
        errors="coerce",
    ).fillna(
        output["unit_cost"] * 1.35
    )
    output["ordering_cost"] = pd.to_numeric(
        frame["ordering_cost"] if "ordering_cost" in frame.columns else default_series(frame, 450),
        errors="coerce",
    ).fillna(450).clip(lower=1)
    output["holding_cost_rate"] = (
        pd.to_numeric(
            frame["holding_cost_rate"] if "holding_cost_rate" in frame.columns else default_series(frame, 0.22),
            errors="coerce",
        )
        .fillna(0.22)
        .clip(lower=0.01, upper=1)
    )
    output["supplier_id"] = (frame["supplier_id"] if "supplier_id" in frame.columns else default_series(frame, "SUP-1")).astype(str)
    return output.drop_duplicates("sku_id").reset_index(drop=True)


def standardize_sales(frame: pd.DataFrame, sku_master: pd.DataFrame) -> pd.DataFrame:
    frame = coalesce_columns(
        normalize_columns(frame),
        {
            "date": ["day", "transaction_date", "sales_date", "pos_date"],
            "sku_id": ["sku", "item_id", "product_id", "product_code"],
            "store_id": ["store", "location", "outlet_id", "branch"],
            "units_sold": ["quantity", "qty", "sales_units", "demand", "sold_units"],
            "unit_price": ["price", "selling_price", "mrp"],
        },
    )
    required = {"date", "sku_id", "units_sold"}
    if not required.issubset(frame.columns):
        return pd.DataFrame()

    output = pd.DataFrame()
    output["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.date.astype(str)
    output["sku_id"] = frame["sku_id"].astype(str).str.strip()
    output["store_id"] = (frame["store_id"] if "store_id" in frame.columns else default_series(frame, "STORE_01")).astype(str).str.strip()
    output["units_sold"] = pd.to_numeric(frame["units_sold"], errors="coerce").fillna(0).clip(lower=0)
    if "unit_price" in frame.columns:
        output["unit_price"] = pd.to_numeric(frame["unit_price"], errors="coerce")
    else:
        output = output.merge(sku_master[["sku_id", "unit_price"]], on="sku_id", how="left")
    output["unit_price"] = output["unit_price"].fillna(output["sku_id"].map(sku_master.set_index("sku_id")["unit_price"]))
    output["revenue"] = output["units_sold"] * output["unit_price"].fillna(0)
    output = output.dropna(subset=["date"])
    return output.groupby(["date", "store_id", "sku_id"], as_index=False).agg({"units_sold": "sum", "unit_price": "mean", "revenue": "sum"})


def standardize_inventory(frame: pd.DataFrame, sales: pd.DataFrame, sku_master: pd.DataFrame) -> pd.DataFrame:
    frame = coalesce_columns(
        normalize_columns(frame),
        {
            "date": ["day", "inventory_date", "stock_date"],
            "sku_id": ["sku", "item_id", "product_id", "product_code"],
            "store_id": ["store", "location", "outlet_id", "branch"],
            "opening_stock": ["opening_inventory", "opening", "open_stock"],
            "closing_stock": ["closing_inventory", "closing", "stock", "stock_on_hand"],
        },
    )
    if not {"date", "sku_id"}.issubset(frame.columns):
        return synthesize_inventory(sales, sku_master)

    output = pd.DataFrame()
    output["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.date.astype(str)
    output["sku_id"] = frame["sku_id"].astype(str).str.strip()
    output["store_id"] = (frame["store_id"] if "store_id" in frame.columns else default_series(frame, "STORE_01")).astype(str).str.strip()
    output["opening_stock"] = pd.to_numeric(
        frame["opening_stock"] if "opening_stock" in frame.columns else default_series(frame, np.nan),
        errors="coerce",
    )
    output["closing_stock"] = pd.to_numeric(
        frame["closing_stock"] if "closing_stock" in frame.columns else default_series(frame, np.nan),
        errors="coerce",
    )
    output = output.dropna(subset=["date"])
    output[["opening_stock", "closing_stock"]] = output[["opening_stock", "closing_stock"]].ffill().bfill().fillna(0).clip(lower=0)
    return output


def standardize_purchase_orders(frame: pd.DataFrame, sales: pd.DataFrame, sku_master: pd.DataFrame) -> pd.DataFrame:
    frame = coalesce_columns(
        normalize_columns(frame),
        {
            "po_id": ["purchase_order_id", "order_id"],
            "sku_id": ["sku", "item_id", "product_id", "product_code"],
            "order_date": ["po_date", "created_date", "placed_date"],
            "receipt_date": ["received_date", "arrival_date", "delivery_date"],
            "quantity_ordered": ["quantity", "qty", "order_qty", "po_qty"],
            "quantity_received": ["received_qty", "delivered_qty"],
            "lead_time_days": ["lead_time", "actual_lead_time", "delivery_days"],
            "supplier_id": ["supplier", "vendor_id", "vendor"],
        },
    )
    if not {"sku_id", "order_date"}.issubset(frame.columns):
        return synthesize_purchase_orders(sales, sku_master)

    output = pd.DataFrame()
    output["po_id"] = (frame["po_id"] if "po_id" in frame.columns else pd.Series(range(1, len(frame) + 1), index=frame.index)).astype(str)
    output["sku_id"] = frame["sku_id"].astype(str).str.strip()
    output["supplier_id"] = (frame["supplier_id"] if "supplier_id" in frame.columns else default_series(frame, "SUP-1")).astype(str)
    output["order_date"] = pd.to_datetime(frame["order_date"], errors="coerce").dt.date.astype(str)
    if "receipt_date" in frame.columns:
        receipt = pd.to_datetime(frame["receipt_date"], errors="coerce")
    else:
        lead = pd.to_numeric(
            frame["lead_time_days"] if "lead_time_days" in frame.columns else default_series(frame, 5),
            errors="coerce",
        ).fillna(5)
        receipt = pd.to_datetime(output["order_date"]) + pd.to_timedelta(lead, unit="D")
    output["receipt_date"] = receipt.dt.date.astype(str)
    output["lead_time_days"] = (pd.to_datetime(output["receipt_date"]) - pd.to_datetime(output["order_date"])).dt.days.clip(lower=1)
    output["quantity_ordered"] = pd.to_numeric(
        frame["quantity_ordered"] if "quantity_ordered" in frame.columns else default_series(frame, 50),
        errors="coerce",
    ).fillna(50).clip(lower=1)
    output["quantity_received"] = pd.to_numeric(
        frame["quantity_received"] if "quantity_received" in frame.columns else output["quantity_ordered"],
        errors="coerce",
    ).fillna(
        output["quantity_ordered"]
    )
    return output.dropna(subset=["order_date"])


def generate_sample_data(seed: int = 42) -> HarmonizedData:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-01-01", periods=111, freq="D")
    stores = ["URBAN_01", "URBAN_02", "URBAN_03"]
    categories = ["Staples", "Personal Care", "Ready-to-Eat", "Beverages", "Household"]
    sku_rows = []
    for idx in range(10):
        base_cost = rng.integers(60, 420)
        sku_rows.append(
            {
                "sku_id": f"SKU_{101 + idx}",
                "sku_name": f"Urban SKU {101 + idx}",
                "category": categories[idx % len(categories)],
                "unit_cost": float(base_cost),
                "unit_price": round(float(base_cost) * rng.uniform(1.25, 1.65), 2),
                "ordering_cost": float(rng.integers(350, 850)),
                "holding_cost_rate": round(float(rng.uniform(0.18, 0.32)), 2),
                "supplier_id": f"SUP_{1 + idx % 4}",
            }
        )
    sku_master = pd.DataFrame(sku_rows)

    demand_profiles = np.array([34, 28, 22, 18, 15, 12, 10, 8, 6, 4], dtype=float)
    volatility = np.array([0.18, 0.25, 0.32, 0.48, 0.6, 0.78, 0.9, 1.05, 1.25, 1.5])
    sales_rows = []
    inventory_rows = []

    for _, sku in sku_master.iterrows():
        for store_idx, store in enumerate(stores):
            store_factor = 1.0 + (store_idx - 1) * 0.14
            on_hand = max(30, int(demand_profiles[int(sku.name)] * 8 * store_factor))
            for day_idx, date in enumerate(dates):
                trend = 1 + day_idx * 0.0018
                seasonality = 1 + 0.12 * math.sin((2 * math.pi * day_idx) / 7)
                mean = demand_profiles[int(sku.name)] * store_factor * trend * seasonality
                demand = max(0, int(rng.normal(mean, max(1.0, mean * volatility[int(sku.name)]))))
                opening = on_hand
                sold = min(opening, demand)
                on_hand = max(0, opening - sold)
                if on_hand < mean * 3 and day_idx % 9 == 0:
                    on_hand += int(mean * rng.uniform(6, 10))
                sales_rows.append(
                    {
                        "date": date.date().isoformat(),
                        "store_id": store,
                        "sku_id": sku["sku_id"],
                        "units_sold": float(sold),
                        "unit_price": float(sku["unit_price"]),
                        "revenue": float(sold) * float(sku["unit_price"]),
                    }
                )
                inventory_rows.append(
                    {
                        "date": date.date().isoformat(),
                        "store_id": store,
                        "sku_id": sku["sku_id"],
                        "opening_stock": float(opening),
                        "closing_stock": float(on_hand),
                    }
                )

    sales = pd.DataFrame(sales_rows)
    inventory = pd.DataFrame(inventory_rows)
    purchase_orders = synthesize_purchase_orders(sales, sku_master, seed=seed)
    diagnostics = build_diagnostics(sales, inventory, sku_master, purchase_orders)
    return HarmonizedData(sku_master, sales, inventory, purchase_orders, diagnostics)


def synthesize_inventory(sales: pd.DataFrame, sku_master: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(9)
    rows = []
    for (store_id, sku_id), group in sales.sort_values("date").groupby(["store_id", "sku_id"]):
        avg = max(1.0, group["units_sold"].mean())
        on_hand = int(avg * rng.uniform(8, 14))
        for _, record in group.iterrows():
            opening = on_hand
            sold = min(opening, float(record["units_sold"]))
            on_hand = max(0, opening - sold)
            if on_hand < avg * 2.5:
                on_hand += int(avg * rng.uniform(5, 9))
            rows.append(
                {
                    "date": record["date"],
                    "store_id": store_id,
                    "sku_id": sku_id,
                    "opening_stock": opening,
                    "closing_stock": on_hand,
                }
            )
    return pd.DataFrame(rows)


def synthesize_purchase_orders(sales: pd.DataFrame, sku_master: pd.DataFrame, seed: int = 13) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.to_datetime(sales["date"]).sort_values().unique()
    rows = []
    counter = 1
    for _, sku in sku_master.iterrows():
        sku_sales = sales[sales["sku_id"] == sku["sku_id"]]
        avg_daily = max(1.0, sku_sales.groupby("date")["units_sold"].sum().mean())
        for order_date in pd.to_datetime(dates[::14]):
            lead_time = max(1, int(rng.normal(5 + (counter % 3), 1.4)))
            qty = int(avg_daily * rng.uniform(8, 14))
            rows.append(
                {
                    "po_id": f"PO_{counter:04d}",
                    "sku_id": sku["sku_id"],
                    "supplier_id": sku["supplier_id"],
                    "order_date": order_date.date().isoformat(),
                    "receipt_date": (order_date + pd.Timedelta(days=lead_time)).date().isoformat(),
                    "lead_time_days": lead_time,
                    "quantity_ordered": float(qty),
                    "quantity_received": float(qty * rng.uniform(0.92, 1.0)),
                }
            )
            counter += 1
    return pd.DataFrame(rows)


def build_diagnostics(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    sku_master: pd.DataFrame,
    purchase_orders: pd.DataFrame | None = None,
) -> dict[str, Any]:
    enriched_inventory = inventory.merge(sku_master[["sku_id", "unit_cost"]], on="sku_id", how="left")
    avg_inventory_value = float((enriched_inventory["closing_stock"] * enriched_inventory["unit_cost"]).mean())
    sales_units = float(sales["units_sold"].sum())
    zero_stock = inventory[inventory["closing_stock"] <= 0]
    lost_sales_units = float(
        sales.merge(zero_stock[["date", "store_id", "sku_id"]], on=["date", "store_id", "sku_id"], how="inner")["units_sold"].sum()
        * 0.18
    )
    revenue = float(sales["revenue"].sum())
    return {
        "rows_sales": int(len(sales)),
        "rows_inventory": int(len(inventory)),
        "rows_purchase_orders": int(0 if purchase_orders is None else len(purchase_orders)),
        "sales_units": round(sales_units, 2),
        "revenue": round(revenue, 2),
        "avg_inventory_value": round(avg_inventory_value, 2),
        "estimated_lost_sales_units": round(lost_sales_units, 2),
        "baseline_fill_rate": round(sales_units / max(sales_units + lost_sales_units, 1), 4),
    }


def write_sqlite(data: HarmonizedData, db_path: Path = DB_PATH) -> Path:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        data.sku_master.to_sql("sku_master", connection, if_exists="replace", index=False)
        data.sales.to_sql("sales", connection, if_exists="replace", index=False)
        data.inventory.to_sql("inventory", connection, if_exists="replace", index=False)
        data.purchase_orders.to_sql("purchase_orders", connection, if_exists="replace", index=False)
        pd.DataFrame([data.diagnostics]).to_sql("diagnostics", connection, if_exists="replace", index=False)
    return db_path


def harmonize_data(db_path: Path = DB_PATH, force_sample: bool = False) -> HarmonizedData:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    data = None if force_sample else load_workbook_tables()
    if data is None:
        data = generate_sample_data()
    write_sqlite(data, db_path)
    return data


def ensure_database(db_path: Path = DB_PATH) -> Path:
    if not db_path.exists():
        harmonize_data(db_path=db_path)
    return db_path


if __name__ == "__main__":
    result = harmonize_data()
    print(f"SQLite database created at {DB_PATH}")
    print(result.diagnostics)
