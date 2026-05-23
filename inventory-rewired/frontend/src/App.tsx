import { AlertTriangle } from "lucide-react";
import { useEffect, useState } from "react";
import { NavBar } from "./components/NavBar";
import { ExecutiveSummary } from "./pages/ExecutiveSummary";
import { SkuDeepDive } from "./pages/SkuDeepDive";
import { DashboardData, getDashboard } from "./services/api";

export default function App() {
  const [activeView, setActiveView] = useState<"summary" | "sku">("summary");
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadDashboard() {
    setLoading(true);
    setError(null);
    try {
      setData(await getDashboard());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load dashboard");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadDashboard();
  }, []);

  return (
    <div className="app-shell">
      <NavBar activeView={activeView} onViewChange={setActiveView} onRefresh={loadDashboard} loading={loading} />
      {loading && !data ? <div className="status-panel">Running inventory engine...</div> : null}
      {error ? (
        <div className="status-panel error">
          <AlertTriangle size={20} />
          <span>{error}</span>
        </div>
      ) : null}
      {data ? activeView === "summary" ? <ExecutiveSummary data={data} /> : <SkuDeepDive data={data} /> : null}
    </div>
  );
}

