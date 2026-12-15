# Reusable brand onboarding
Use the following instruction with an operator who has the supplied files.

> From the project root, configure a fresh DB_PATH, use the supplied HTTPS brand URL as the workspace identity and load the supplied product and sales workbooks with init.py. Start the shared service. Verify the brand domain in Overview and compare the first SKU in Inventory with the authenticated agent response. Discover the MCP tools and check get_inventory.

Exact PowerShell example, after installing dependencies:

    $env:DB_PATH="second-brand.db"
    python init.py --brand https://www.nike.com/in/men --catalog sample-data/catalog.csv --sales sample-data/sales.csv
    python -m uvicorn backend.app:app --port 8000

Replace the URL and files together. The URL identifies the store. The supplied catalog provides product data, with no crawling. Required headers are sku,name,category,price,stock. Sales use sku,date,units,price with ISO dates. Use uppercase SKUs, integer amounts and positive units. CSV and first-sheet XLSX are supported. File limits are 2 MB and 5000 data rows. Inventory updates can also use sku,stock on an initialized store.

Use a new database path for each run. Credentials are reused when .env already exists. For separate deployments use distinct secrets. Omitting all arguments loads the bundled brand with generated sales. The server automatically exposes both interfaces for the configured database.
