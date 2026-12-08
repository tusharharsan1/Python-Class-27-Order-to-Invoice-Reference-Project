import logging
import os
import sys

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

logging.basicConfig(stream=sys.stderr, level=logging.INFO)  # stdout belongs to the protocol
log = logging.getLogger("catalog-mcp")

BASE = os.environ.get("CATALOG_URL", "http://localhost:8000")
mcp = MCPServer("catalog-mcp")


def fetch(path: str, **params):
    """The one place that calls the catalog. A failure becomes a message the model can read."""
    try:
        response = httpx.get(f"{BASE}/api/v1{path}", params=params)
    except httpx.HTTPError:
        raise ToolError(f"The catalog is not answering at {BASE}. Is it running?")
    if response.status_code == 404:
        return None
    if response.status_code != 200:
        raise ToolError(f"The catalog answered HTTP {response.status_code}.")
    return response.json()


def line(p: dict) -> str:
    return f"#{p['id']} {p['title']} | ${p['price']} | stock {p['stock']} | {p['category']}"


@mcp.tool()
def get_product(product_id: str) -> str:
    """Get one ShopNest product by its id (a UUID: the long id that the other tools show): title, price (in dollars), stock and category."""
    log.info("get_product %s", product_id)
    product = fetch(f"/products/{product_id}")
    return line(product) if product else "Not found."


@mcp.tool()
def search_products(keyword: str | None = None, min_price: float | None = None,
                    max_price: float | None = None, page: int = 0) -> str:
    """Search ShopNest products by a word in the title and/or a price range in dollars.
    Cheapest first, 10 per page (page counts from 0). It cannot filter by category."""
    params = {"sort_by": "price", "size": 10, "page": page}
    if keyword:
        params["keyword"] = keyword
    if min_price is not None:
        params["min_price"] = min_price
    if max_price is not None:
        params["max_price"] = max_price
    products = fetch("/products", **params)
    return "\n".join(line(p) for p in products) or "No products match."


@mcp.tool()
def low_stock_products(limit: int = 10) -> str:
    """List the ShopNest products with the least stock, lowest first. For the buying team: what to order next."""
    products = fetch("/products", sort_by="stock", size=min(limit, 50))
    return "\n".join(line(p) for p in products)


if __name__ == "__main__":
    mcp.run()
