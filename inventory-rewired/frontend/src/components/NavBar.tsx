import { BarChart3, Boxes, RefreshCw } from "lucide-react";

type NavBarProps = {
  activeView: "summary" | "sku";
  onViewChange: (view: "summary" | "sku") => void;
  onRefresh: () => void;
  loading: boolean;
};

export function NavBar({ activeView, onViewChange, onRefresh, loading }: NavBarProps) {
  return (
    <header className="nav-shell">
      <div>
        <span className="eyebrow">Inventory Rewired</span>
        <h1>Executive Inventory Control Tower</h1>
      </div>
      <nav className="nav-actions" aria-label="Dashboard views">
        <button
          className={activeView === "summary" ? "active" : ""}
          onClick={() => onViewChange("summary")}
          title="Executive summary"
          type="button"
        >
          <BarChart3 size={18} />
          <span>Summary</span>
        </button>
        <button
          className={activeView === "sku" ? "active" : ""}
          onClick={() => onViewChange("sku")}
          title="SKU deep dive"
          type="button"
        >
          <Boxes size={18} />
          <span>SKU Dive</span>
        </button>
        <button onClick={onRefresh} disabled={loading} title="Run pipeline" type="button">
          <RefreshCw size={18} className={loading ? "spin" : ""} />
          <span>Run</span>
        </button>
      </nav>
    </header>
  );
}

