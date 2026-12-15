# Access model
POST /api/login with JSON user and password returns a random bearer token valid for eight hours or until logout or restart. The UI keeps it in memory. Human tokens cannot authenticate agents. Credentials are configured as secrets, one per identity.

| Identity | Read | Write |
|---|---|---|
| admin | All including audit | Products, archives, stock and sales imports |
| manager | Products, stock, sales, reports | Product create/edit, stock and inventory import including full catalog upsert |
| analyst | Products, stock, sales, reports | None |
| reader | Agent catalog, stock, sales and reports | None |
| operator | Same as reader | Set stock by SKU |

Agent login uses a pre-issued bearer API key on each request. GET /api/agent/me verifies it. Use products, inventory, sales or analytics under /api/agent/. PATCH /api/agent/inventory/NK-101 with JSON {"stock":20} requires OPERATOR_KEY. Missing or invalid credentials return 401. Insufficient permission returns 403.

The MCP middleware validates the same keys before dispatch. The SDK exposes get_inventory, get_sales_report and update_stock. Forbidden writes return an MCP tool error. Replace the placeholder in a private client configuration with a key, or use the client's secret injection feature. Rotate exposed secrets and restart. Keep credentials out of Git and videos.
