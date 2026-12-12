import httpx
import os

STORE = os.getenv("SHOPIFY_STORE")
CLIENT_ID = os.getenv("SHOPIFY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SHOPIFY_CLIENT_SECRET")

#host = "".join([STORE, ".", "myshopify", ".", "com"])

def get_shopify_token() -> str:
    url = f"https://{STORE}about:sanitized"
    #url = f"https://{host}/admin/oauth/access_token"
    payload = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials",
    }
    response = httpx.post(url, json=payload, timeout=30.0)
    response.raise_for_status()
    return response.json()["access_token"]
