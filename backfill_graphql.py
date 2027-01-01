import os
from datetime import UTC, datetime, timedelta

import httpx
from dotenv import load_dotenv

from database import init_db, save_order
from schema import Customer, LineItem, ShopifyOrder

load_dotenv()

STORE_DOMAIN = os.environ["SHOPIFY_STORE_DOMAIN"]
CLIENT_ID = os.environ["SHOPIFY_CLIENT_ID"]
CLIENT_SECRET = os.environ["SHOPIFY_CLIENT_SECRET"]

TOKEN_URL = f"https://{STORE_DOMAIN}/admin/oauth/access_token"
GRAPHQL_URL = f"https://{STORE_DOMAIN}/admin/api/2025-10/graphql.json"

ORDERS_QUERY = """
query GetRecentOrders($query: String!, $cursor: String) {
  orders(first: 50, query: $query, after: $cursor) {
    pageInfo {
      hasNextPage
      endCursor
    }
    nodes {
      id
      name
      email
      createdAt
      currentTotalPriceSet {
        shopMoney {
          amount
          currencyCode
        }
      }
      customer {
        firstName
        lastName
        email
      }
      lineItems(first: 50) {
        nodes {
          title
          quantity
          originalUnitPriceSet {
            shopMoney {
              amount
            }
          }
        }
      }
    }
  }
}
"""

def get_admin_access_token(client: httpx.Client) -> str:
    response = client.post( TOKEN_URL,
        json={
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "client_credentials",
        },
    )
    response.raise_for_status()
    token = response.json()["access_token"]
    print("[Auth] Exchanged client credentials for fresh Shopify Admin access token.")
    return token

def parse_graphql_order(node: dict) -> ShopifyOrder:
    numeric_id = int(node["id"].split("/")[-1])
    money = node["currentTotalPriceSet"]["shopMoney"]

    customer_data = node.get("customer")
    customer = (
        Customer(
            first_name=customer_data.get("firstName"),
            last_name=customer_data.get("lastName"),
            email=customer_data.get("email"),
        )
        if customer_data
        else None
    )

    line_items = [
        LineItem(
            title=item["title"],
            quantity=item["quantity"],
            price=item["originalUnitPriceSet"]["shopMoney"]["amount"],
        )
        for item in node["lineItems"]["nodes"]
    ]

    return ShopifyOrder(
        id=numeric_id,
        name=node["name"],
        email=node.get("email"),
        current_total_price=money["amount"],
        currency=money["currencyCode"],
        customer=customer,
        line_items=line_items,
    )

def backfill_last_7_days() -> None:
    init_db()
    seven_days_ago = (datetime.now(UTC) - timedelta(days=7)).strftime("%Y-%m-%d")
    search_filter = f"created_at:>={seven_days_ago}"
    print(f"[GraphQL Backfill] Fetching orders matching: {search_filter}")

    cursor = None
    total_saved = 0

    with httpx.Client(timeout=30.0) as client:
        access_token = get_admin_access_token(client)
        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": access_token,
        }

        while True:
            response = client.post(
                GRAPHQL_URL,
                headers=headers,
                json={
                    "query": ORDERS_QUERY,
                    "variables": {"query": search_filter, "cursor": cursor},
                },
            )
            response.raise_for_status()
            payload = response.json()

            if "errors" in payload:
                raise RuntimeError(f"Shopify GraphQL error: {payload['errors']}")

            orders_block = payload["data"]["orders"]
            for node in orders_block["nodes"]:
                order = parse_graphql_order(node)
                save_order(order, source="graphql_backfill")
                total_saved += 1

            page_info = orders_block["pageInfo"]
            if not page_info["hasNextPage"]:
                break
            cursor = page_info["endCursor"]

    print(f"[GraphQL Backfill] Completed! Upserted {total_saved} order(s) from the past 7 days.")

if __name__ == "__main__":
    backfill_last_7_days()
