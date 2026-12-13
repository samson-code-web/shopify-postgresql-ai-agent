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

    token = response.json()
    return token.get('access_token',{})

x = get_shopify_token()
print(x)