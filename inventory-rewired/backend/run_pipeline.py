"""Run the full Inventory Rewired backend pipeline from the command line."""

from src.forecasting import run_forecasting
from src.harmonization import harmonize_data
from src.optimization import run_optimization
from src.simulation import run_simulation
from src.stratification import run_stratification


def main() -> None:
    data = harmonize_data()
    stratification = run_stratification()
    forecasts = run_forecasting()
    policies = run_optimization()
    simulation = run_simulation()
    print("Pipeline complete")
    print(f"Diagnostics: {data.diagnostics}")
    print(f"SKUs classified: {len(stratification)}")
    print(f"Forecasts produced: {len(forecasts)}")
    print(f"Policies optimized: {len(policies)}")
    print(f"Simulation summary: {simulation['summary']}")
    print(f"Improvements: {simulation['improvements']}")


if __name__ == "__main__":
    main()
