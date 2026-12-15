# StockPilot
An admin-only catalog, stock ledger and historical sales dashboard for a single brand. Python 3.13, FastAPI, PostgreSQL or SQLite, openpyxl, MCP Python SDK and browser JavaScript. Runs locally without a model key.

## Live demo

| Service | URL |
|---|---|
| Admin dashboard | https://stockpilot-ai-mxt0.onrender.com/ |
| Agent JSON base | https://stockpilot-ai-mxt0.onrender.com/api/agent/ |
| Inventory endpoint | https://stockpilot-ai-mxt0.onrender.com/api/agent/inventory |
| MCP (Streamable HTTP) | https://stockpilot-ai-mxt0.onrender.com/mcp/ |
| API documentation | https://stockpilot-ai-mxt0.onrender.com/docs |

Use the credentials supplied privately with the assessment. The first request may take a moment while the service wakes up.

1. Sign in as **admin** to try the evaluation steps below. Sign out and use **analyst** to verify read-only access.
2. Open **Connections** and paste the reader key. Choose **GET inventory JSON**, **List MCP tools**, then **MCP · low stock**. **Test reader restriction** should return a permission error.
3. For an external MCP client, copy [the sample configuration](mcp-server/mcp.json) privately, replace the local URL with the hosted MCP URL above (including the trailing slash) and set the bearer key. JSON and MCP requests without credentials return HTTP 401.

## Local setup
On Windows with Python installed, double-click start.cmd. On first run it creates a virtual environment, installs dependencies and seeds a demo store. Open http://127.0.0.1:8000 in your browser. See the newly generated private .env for your login. Never publish it. Use **admin**, **manager** or **analyst** as the username with the corresponding password. Copy READER_KEY into Connections to try the agent interface.

Manual setup from the repository root in PowerShell:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements.txt
    .venv/Scripts/python init.py
    .venv/Scripts/python -m uvicorn backend.app:app --port 8000

On Linux/macOS use .venv/bin/python instead. Initialize an empty database only once. The same process serves the frontend at /, JSON at /api/agent/, interactive API docs at /docs and Streamable HTTP MCP at /mcp/ (include the trailing slash). No separate frontend build. Run tests with python -m unittest discover -s tests in the activated environment.

## Evaluation path
1. Sign in as admin. Inventory → Import → sample-data/inventory.xlsx. Check NK-101 becomes 22. Export XLSX or CSV. Sales → Import accepts sample-data/sales.csv. Each sales import appends records, so importing twice counts twice. Historical sales never adjust current stock.
2. In Assistant try these commands one at a time. The deterministic parser supports these patterns with substituted values, not unrestricted language. Archives reserve their SKU, so use a fresh one on repeats.

       Add NK-210 Runner category Running price 4999 stock 12
       Show NK-210
       Increase NK-210 by 5
       Set NK-210 to 15
       Show inventory below 10
       Delete NK-210
       Upload inventory
       Export sales CSV
       Download low stock inventory
       Sales dashboard last 90 days
       Inventory chart

   Attach inventory.csv before Upload. Sales dashboards show revenue by month, category and top five SKUs. A month in a prompt means 30 days. Read commands return at most 100 rows. Prices are whole INR.
3. Try analyst login. Edits are forbidden. Use Connections with READER_KEY to inspect JSON, discover tools, call MCP and exercise the rejected write. Replace the example variable with a private key in your shell.

       curl.exe -H "Authorization: Bearer $env:READER_KEY" "http://127.0.0.1:8000/api/agent/inventory?below=10"
       curl.exe -H "Authorization: Bearer $env:READER_KEY" http://127.0.0.1:8000/api/agent/analytics

   See [agent roles](docs/auth-rbac.md), [architecture](docs/architecture.md), [onboarding](docs/setup-prompt.md) and [client config](mcp-server/mcp.json).
4. The sample contains six product names and reference prices from [Nike India](https://www.nike.com/in/men). SKUs, categories, quantities and sales are illustrative. No affiliation. Sales are generated over the 180 days ending on initialization day.

## Deployment
Follow the [Render and Neon deployment guide](docs/deployment.md). The Blueprint generates five credentials and detects the Render hostname. Set DATABASE_URL to your private Neon connection string. For a custom domain set PUBLIC_HOST. For local SQLite leave DATABASE_URL empty. Use one replica and one worker. Put behind HTTPS, restrict accepted hosts to the deployed domain and rate-limit login and uploads at the proxy. Forward Authorization and preserve /mcp/. Run the smoke checks above before submitting. The container generates sample data on first boot only.

This is an assessment implementation. Sessions are in memory and reset on restart. Dedicated production identity management, account recovery, distributed storage and arbitrary natural-language requests are outside this build. Use only demo data.
