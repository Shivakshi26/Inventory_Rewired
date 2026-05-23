# Raw Data

Place fragmented POS sales, inventory snapshots, SKU master data, and purchase order logs here.

The project currently includes `InventoryRewired_Dataset.xlsx`, copied from the workspace root. `src/harmonization.py` attempts to infer canonical tables from that workbook and falls back to deterministic sample operating data if the workbook schema is incomplete or named differently.

