export type ScenarioSummary = {
  scenario: string;
  fill_rate: number;
  lost_units: number;
  stockout_events: number;
  avg_inventory_value: number;
  turnover: number;
  purchase_orders: number;
};

export type Improvements = {
  capital_reduction_pct: number;
  lost_sales_reduction_pct: number;
  cost_savings: number;
  target_reduction_met: boolean;
};

export type SkuSummary = {
  sku_id: string;
  sku_name: string;
  matrix_class: string;
  demand: number;
  fulfilled: number;
  lost_units: number;
  ending_stock: number;
  fill_rate: number;
  safety_stock: number;
  reorder_point: number;
  economic_order_quantity: number;
};

export type DailyLog = {
  date: string;
  scenario: string;
  sku_id: string;
  demand: number;
  fulfilled_units: number;
  lost_units: number;
  closing_stock: number;
  inventory_value: number;
  fulfilled_cogs: number;
  po_triggered: number;
};

export type Stratification = {
  sku_id: string;
  sku_name: string;
  category: string;
  total_units: number;
  total_revenue: number;
  revenue_share: number;
  cumulative_revenue_share: number;
  cv: number;
  matrix_class: string;
};

export type Policy = {
  sku_id: string;
  sku_name: string;
  category: string;
  matrix_class: string;
  expected_daily_demand: number;
  demand_std: number;
  avg_lead_time: number;
  std_lead_time: number;
  service_z: number;
  safety_stock: number;
  reorder_point: number;
  economic_order_quantity: number;
  unit_cost: number;
  unit_price: number;
};

export type DashboardData = {
  simulation: {
    summary: ScenarioSummary[];
    improvements: Improvements;
    sku_summary: SkuSummary[];
    daily_log: DailyLog[];
  };
  stratification: Stratification[];
  forecasts: unknown[];
  policies: Policy[];
  diagnostics: Record<string, number | string | boolean>;
};

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function getDashboard(): Promise<DashboardData> {
  return request<DashboardData>("/dashboard");
}

export function runPipeline(): Promise<DashboardData> {
  return request<DashboardData>("/pipeline/run", { method: "POST" });
}

