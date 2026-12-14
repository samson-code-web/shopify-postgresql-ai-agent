import duckdb
import httpx
import os
import polars as pl
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("SHOPIFY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SHOPIFY_CLIENT_SECRET")


def get_shopify_token() -> str:
    if not CLIENT_ID or not CLIENT_SECRET:
        raise ValueError("Missing SHOPIFY_CLIENT_ID or SHOPIFY_CLIENT_SECRET in .env")

    url = "https://samson-data-lab." + "myshopify" + ".com/admin/oauth/access_token"
    payload = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials",
    }
    response = httpx.post(url, data=payload, timeout=30.0)
    if response.status_code != 200:
        print("Shopify error response:", response.status_code, response.text)
    response.raise_for_status()
    return response.json()["access_token"]

def fetch_products(token: str) -> list[dict]:
    url = "https://samson-data-lab." + "myshopify" + ".com/admin/api/2026-10/graphql.json"
    headers = {
        "X-Shopify-Access-Token": token,
        "Content-Type": "application/json",
    }
    query = """
    {
      products(first: 25) {
        edges {
          node {
            id
            title
            status
            vendor
            totalInventory
            createdAt
          }
        }
      }
    }
    """
    response = httpx.post(url, headers=headers, json={"query": query}, timeout=30.0)
    response.raise_for_status()
    print('here is response man ',response.text)
    edges = response.json()["data"]["products"]["edges"]
    return [
        {
            "product_id": e["node"]["id"],
            "title": e["node"]["title"],
            "status": e["node"]["status"],
            "vendor": e["node"]["vendor"],
            "inventory": int(e["node"]["totalInventory"]),
            "created_at": e["node"]["createdAt"],
        }
        for e in edges

    ]


if __name__ == "__main__":
    t = get_shopify_token()
    products = fetch_products(t)

    df = pl.DataFrame(products)
    print("Polars DataFrame:\n", df)

    summary = duckdb.sql("""
        SELECT
            vendor,
            COUNT(*) AS product_count,
            SUM(inventory) AS total_stock
        FROM df
        GROUP BY vendor
        ORDER BY total_stock DESC
    """).pl()

    print("\nDuckDB Vendor Summary:\n", summary)
