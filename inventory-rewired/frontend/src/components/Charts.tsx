import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import type { DailyLog, ScenarioSummary, SkuSummary, Stratification } from "../services/api";

const palette = ["#2563eb", "#059669", "#d97706", "#dc2626", "#7c3aed", "#0891b2"];

export function ScenarioComparison({ data }: { data: ScenarioSummary[] }) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Scenario Comparison</h2>
        <span>Baseline vs optimized simulation</span>
      </div>
      <ResponsiveContainer width="100%" height={290}>
        <BarChart data={data} margin={{ top: 14, right: 20, bottom: 10, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="scenario" tickLine={false} axisLine={false} />
          <YAxis tickLine={false} axisLine={false} />
          <Tooltip />
          <Legend />
          <Bar dataKey="fill_rate" name="Fill rate" fill="#059669" radius={[5, 5, 0, 0]} />
          <Bar dataKey="turnover" name="Turnover" fill="#2563eb" radius={[5, 5, 0, 0]} />
          <Bar dataKey="stockout_events" name="Stockouts" fill="#dc2626" radius={[5, 5, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </section>
  );
}

export function ParetoChart({ data }: { data: Stratification[] }) {
  const chartData = data
    .slice()
    .sort((a, b) => b.total_revenue - a.total_revenue)
    .map((row) => ({
      sku: row.sku_id,
      revenue: Number(row.total_revenue.toFixed(0)),
      cumulative: Number((row.cumulative_revenue_share * 100).toFixed(1)),
      class: row.matrix_class
    }));

  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Pareto Priority Map</h2>
        <span>ABC value and XYZ volatility</span>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <ComposedChart data={chartData} margin={{ top: 14, right: 18, bottom: 10, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="sku" tickLine={false} axisLine={false} />
          <YAxis yAxisId="left" tickLine={false} axisLine={false} />
          <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tickLine={false} axisLine={false} />
          <Tooltip />
          <Legend />
          <Bar yAxisId="left" dataKey="revenue" name="Revenue" radius={[5, 5, 0, 0]}>
            {chartData.map((_, index) => (
              <Cell key={index} fill={palette[index % palette.length]} />
            ))}
          </Bar>
          <Line yAxisId="right" type="monotone" dataKey="cumulative" name="Cumulative %" stroke="#111827" strokeWidth={2} />
        </ComposedChart>
      </ResponsiveContainer>
    </section>
  );
}

export function DailyInventoryChart({ data }: { data: DailyLog[] }) {
  const chartData = Object.values(
    data.reduce<Record<string, { date: string; baseline: number; optimized: number }>>((acc, row) => {
      acc[row.date] ??= { date: row.date.slice(5), baseline: 0, optimized: 0 };
      if (row.scenario === "Historical baseline") acc[row.date].baseline += row.inventory_value;
      if (row.scenario === "Optimized policy") acc[row.date].optimized += row.inventory_value;
      return acc;
    }, {})
  );

  return (
    <section className="panel wide">
      <div className="panel-heading">
        <h2>Capital Tied Up Over 21 Days</h2>
        <span>Inventory value trajectory</span>
      </div>
      <ResponsiveContainer width="100%" height={290}>
        <LineChart data={chartData} margin={{ top: 14, right: 20, bottom: 10, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="date" tickLine={false} axisLine={false} />
          <YAxis tickLine={false} axisLine={false} />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="baseline" name="Baseline" stroke="#dc2626" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="optimized" name="Optimized" stroke="#059669" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </section>
  );
}

export function SkuRiskChart({ data }: { data: SkuSummary[] }) {
  const chartData = data
    .slice()
    .sort((a, b) => b.lost_units - a.lost_units)
    .map((row) => ({
      sku: row.sku_id,
      fillRate: Number((row.fill_rate * 100).toFixed(1)),
      endingStock: row.ending_stock,
      lostUnits: row.lost_units
    }));

  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>SKU Service Risk</h2>
        <span>Fill rate and lost units</span>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={chartData} margin={{ top: 14, right: 18, bottom: 10, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="sku" tickLine={false} axisLine={false} />
          <YAxis tickLine={false} axisLine={false} />
          <Tooltip />
          <Legend />
          <Bar dataKey="fillRate" name="Fill rate %" fill="#059669" radius={[5, 5, 0, 0]} />
          <Bar dataKey="lostUnits" name="Lost units" fill="#dc2626" radius={[5, 5, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </section>
  );
}
