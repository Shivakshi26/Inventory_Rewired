# Inventory Rewired

Inventory Rewired is a complete operations research and executive-dashboard project for 90-day inventory harmonization, ABC-XYZ SKU stratification, stochastic forecasting, SS/ROP/EOQ optimization, and a 21-day inventory simulation.

## Project Structure

```text
inventory-rewired/
├── backend/
│   ├── data/
│   │   ├── raw/InventoryRewired_Dataset.xlsx
│   │   └── inventory_rewired.db
│   ├── notebooks/
│   ├── src/
│   │   ├── harmonization.py
│   │   ├── stratification.py
│   │   ├── forecasting.py
│   │   ├── optimization.py
│   │   └── simulation.py
│   ├── api.py
│   ├── requirements.txt
│   └── run_pipeline.py
└── frontend/
    ├── public/
    ├── src/
    │   ├── components/
    │   ├── pages/
    │   ├── services/
    │   ├── App.tsx
    │   └── index.css
    ├── package.json
    └── tsconfig.json
```

## Methodology

1. **Data Harmonization**: cleans raw workbook/CSV-style data, aligns dates, fills anomalies, and writes SQLite tables.
2. **ABC-XYZ Stratification**: ranks SKU value by revenue contribution and volatility by demand coefficient of variation.
3. **Forecasting**: calculates expected daily demand and demand standard deviation using moving averages and exponential smoothing.
4. **Optimization**: computes safety stock, reorder point, service level, and economic order quantity per SKU.
5. **Simulation**: simulates 21 operating days against a historical baseline and optimized replenishment policy.
6. **Executive Dashboard**: exposes KPIs through FastAPI and visualizes fill rate, capital reduction, Pareto priority, and SKU policy details in React.

## Backend Setup

```powershell
cd inventory-rewired\backend
..\..\venv\Scripts\python.exe -m pip install -r requirements.txt
..\..\venv\Scripts\python.exe run_pipeline.py
..\..\venv\Scripts\python.exe -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

The harmonizer first tries `backend/data/raw/InventoryRewired_Dataset.xlsx`. If required source tables cannot be inferred, it generates a deterministic 3-store, 10-SKU operating dataset so every pipeline phase still runs.

## Frontend Setup

```powershell
cd inventory-rewired\frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The frontend proxies `/api/*` to `http://127.0.0.1:8000`.

## API Endpoints

- `GET /health`
- `POST /pipeline/run`
- `GET /dashboard`
- `GET /simulation`
- `GET /policies`
- `GET /skus`

## Boardroom Outputs

The dashboard focuses on:

- Fill rate improvement
- Working-capital reduction
- Lost-sales reduction
- Cost-savings estimate
- Pareto priority and ABC-XYZ classification
- SKU-level safety stock, ROP, EOQ, and simulation service levels
