import { Banknote, CheckCircle2, PackageCheck, TrendingDown } from "lucide-react";
import { DailyInventoryChart, ParetoChart, ScenarioComparison } from "../components/Charts";
import { KpiCard } from "../components/KpiCard";
import type { DashboardData } from "../services/api";

const currency = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const percent = new Intl.NumberFormat("en-IN", { style: "percent", maximumFractionDigits: 1 });

export function ExecutiveSummary({ data }: { data: DashboardData }) {
  const optimized = data.simulation.summary.find((item) => item.scenario === "Optimized policy");
  const baseline = data.simulation.summary.find((item) => item.scenario === "Historical baseline");
  const improvements = data.simulation.improvements;

  return (
    <main className="page-grid">
      <section className="kpi-grid">
        <KpiCard
          icon={PackageCheck}
          label="Optimized Fill Rate"
          value={optimized ? percent.format(optimized.fill_rate) : "0%"}
          detail={`Baseline ${baseline ? percent.format(baseline.fill_rate) : "0%"}`}
          tone="green"
        />
        <KpiCard
          icon={TrendingDown}
          label="Capital Reduction"
          value={`${improvements.capital_reduction_pct.toFixed(1)}%`}
          detail={improvements.target_reduction_met ? "10% objective met" : "Below target"}
          tone={improvements.target_reduction_met ? "green" : "amber"}
        />
        <KpiCard
          icon={Banknote}
          label="Projected Value"
          value={currency.format(improvements.cost_savings)}
          detail="Working capital plus avoided lost sales"
          tone="blue"
        />
        <KpiCard
          icon={CheckCircle2}
          label="Lost Sales Reduction"
          value={`${improvements.lost_sales_reduction_pct.toFixed(1)}%`}
          detail={`${optimized?.stockout_events ?? 0} optimized stockout events`}
          tone="green"
        />
      </section>

      <ScenarioComparison data={data.simulation.summary} />
      <ParetoChart data={data.stratification} />
      <DailyInventoryChart data={data.simulation.daily_log} />

      <section className="panel wide">
        <div className="panel-heading">
          <h2>Boardroom Readout</h2>
          <span>Methodology to value realization</span>
        </div>
        <div className="readout-grid">
          <div>
            <strong>Data foundation</strong>
            <p>{Number(data.diagnostics.rows_sales).toLocaleString("en-IN")} POS rows harmonized into SQLite with inventory and supplier lead-time history.</p>
          </div>
          <div>
            <strong>Decision engine</strong>
            <p>ABC-XYZ classes select service levels, then SS, ROP, and EOQ are calculated per SKU using stochastic demand and lead-time variance.</p>
          </div>
          <div>
            <strong>Simulation</strong>
            <p>21 simulated operating days compare the historical baseline with the optimized continuous-review replenishment policy.</p>
          </div>
        </div>
      </section>
    </main>
  );
}
