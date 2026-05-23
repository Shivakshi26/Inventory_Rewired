import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { SkuRiskChart } from "../components/Charts";
import type { DashboardData } from "../services/api";

const number = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });

export function SkuDeepDive({ data }: { data: DashboardData }) {
  const [query, setQuery] = useState("");
  const rows = useMemo(() => {
    const lowered = query.trim().toLowerCase();
    return data.simulation.sku_summary
      .slice()
      .sort((a, b) => a.matrix_class.localeCompare(b.matrix_class) || b.demand - a.demand)
      .filter((row) => !lowered || row.sku_id.toLowerCase().includes(lowered) || row.sku_name.toLowerCase().includes(lowered));
  }, [data.simulation.sku_summary, query]);

  return (
    <main className="page-grid">
      <SkuRiskChart data={data.simulation.sku_summary} />
      <section className="panel wide">
        <div className="panel-heading table-heading">
          <div>
            <h2>SKU Policy Workbench</h2>
            <span>Safety stock, reorder points, EOQ, and simulation service levels</span>
          </div>
          <label className="search-box">
            <Search size={18} />
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search SKU" />
          </label>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>SKU</th>
                <th>Class</th>
                <th>Demand</th>
                <th>Fill Rate</th>
                <th>Lost</th>
                <th>Safety Stock</th>
                <th>ROP</th>
                <th>EOQ</th>
                <th>Ending Stock</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.sku_id}>
                  <td>
                    <strong>{row.sku_id}</strong>
                    <span>{row.sku_name}</span>
                  </td>
                  <td>
                    <mark>{row.matrix_class}</mark>
                  </td>
                  <td>{number.format(row.demand)}</td>
                  <td>{number.format(row.fill_rate * 100)}%</td>
                  <td>{number.format(row.lost_units)}</td>
                  <td>{number.format(row.safety_stock)}</td>
                  <td>{number.format(row.reorder_point)}</td>
                  <td>{number.format(row.economic_order_quantity)}</td>
                  <td>{number.format(row.ending_stock)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

