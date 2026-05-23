"""FastAPI server for Inventory Rewired executive dashboard."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.forecasting import run_forecasting
from src.harmonization import DB_PATH, harmonize_data
from src.optimization import run_optimization
from src.simulation import run_simulation
from src.stratification import run_stratification


app = FastAPI(title="Inventory Rewired API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def table_as_records(table_name: str, db_path: Path = DB_PATH) -> list[dict]:
    with sqlite3.connect(db_path) as connection:
        return pd.read_sql(f"select * from {table_name}", connection).to_dict(orient="records")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/pipeline/run")
def run_pipeline() -> dict[str, object]:
    data = harmonize_data()
    stratification = run_stratification()
    forecasts = run_forecasting()
    policies = run_optimization()
    simulation = run_simulation()
    return {
        "diagnostics": data.diagnostics,
        "stratification_count": len(stratification),
        "forecast_count": len(forecasts),
        "policy_count": len(policies),
        "simulation": simulation,
    }


@app.get("/dashboard")
def dashboard() -> dict[str, object]:
    simulation = run_simulation()
    return {
        "simulation": simulation,
        "stratification": table_as_records("sku_stratification"),
        "forecasts": table_as_records("forecasts"),
        "policies": table_as_records("inventory_policy"),
        "diagnostics": table_as_records("diagnostics")[0],
    }


@app.get("/skus")
def skus() -> list[dict]:
    run_simulation()
    return table_as_records("simulation_sku_summary")


@app.get("/policies")
def policies() -> list[dict]:
    run_optimization()
    return table_as_records("inventory_policy")


@app.get("/simulation")
def simulation() -> dict[str, object]:
    return run_simulation()
