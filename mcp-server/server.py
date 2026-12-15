from contextvars import ContextVar
from mcp.server.fastmcp import FastMCP
from backend.core import read,change
import os
agent_context=ContextVar('actor')
from mcp.server.transport_security import TransportSecuritySettings
domain=os.getenv('PUBLIC_HOST') or os.getenv('RENDER_EXTERNAL_HOSTNAME')
security=TransportSecuritySettings(enable_dns_rebinding_protection=True,
    allowed_hosts=['127.0.0.1:*','localhost:*']+([domain] if domain else []),
    allowed_origins=['http://127.0.0.1:*','http://localhost:*']+(['https://'+domain] if domain else []))
mcp=FastMCP('StockPilot',transport_security=security,host=os.getenv('MCP_HOST','127.0.0.1'),stateless_http=True,json_response=True,streamable_http_path='/')

@mcp.tool()
def get_inventory(below:int=1000001)->list[dict]:
    """Active products with stock strictly below the threshold."""
    return read(below=below)

@mcp.tool()
def get_sales_report(days:int=30)->dict:
    """Revenue and units grouped by month, SKU and category."""
    return read('analytics',days)

@mcp.tool()
def update_stock(sku:str,stock:int)->dict:
    """Set absolute stock. Requires operator permission."""
    return change(agent_context.get(),'stock',sku,value=stock)
