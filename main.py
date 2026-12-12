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

def fetch_orders(token: str) -> list[dict]:
    url = f"https://{STORE}about:sanitized"
    #url = f"https://{host}/admin/api/2026-10/graphql.json"
    headers = {
        "X-Shopify-Access-Token": token,
        "Content-Type": "application/json",
    }
    query = """
    {
      orders(first: 25) {
        edges {
          node {
            id
            name
            createdAt
            displayFinancialStatus
            totalPriceSet {
              shopMoney {
                amount
                currencyCode
              }
            }
          }
        }
      }
    }
    """
    response = httpx.post(url, headers=headers, json={"query": query}, timeout=30.0)
    response.raise_for_status()
    edges = response.json()["data"]["orders"]["edges"]
    return [
        {
            "order_id": e["node"]["id"],
            "order_name": e["node"]["name"],
            "created_at": e["node"]["createdAt"],
            "status": e["node"]["displayFinancialStatus"],
            "amount": float(e["node"]["totalPriceSet"]["shopMoney"]["amount"]),
            "currency": e["node"]["totalPriceSet"]["shopMoney"]["currencyCode"],
        }
        for e in edges
    ]

if __name__ == "__main__":
    token = get_shopify_token()
    orders = fetch_orders(token)