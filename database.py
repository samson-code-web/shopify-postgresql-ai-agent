import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from schema import ShopifyOrder

load_dotenv()

engine = create_engine(os.environ["DATABASE_URL"])

def init_db() -> None:
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS orders (
                shopify_order_id BIGINT PRIMARY KEY,
                order_number VARCHAR(50) NOT NULL,
                customer_name VARCHAR(150),
                customer_email VARCHAR(255),
                total_price NUMERIC(10, 2) NOT NULL,
                currency VARCHAR(10) NOT NULL,
                source VARCHAR(20) NOT NULL DEFAULT 'webhook',
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS order_line_items (
                id SERIAL PRIMARY KEY,
                shopify_order_id BIGINT NOT NULL REFERENCES orders(shopify_order_id) ON DELETE CASCADE,
                title VARCHAR(255) NOT NULL,
                quantity INTEGER NOT NULL,
                price NUMERIC(10, 2) NOT NULL
            );
        """))
    print("[Database] Tables 'orders' and 'order_line_items' are ready.")

def save_order(order: ShopifyOrder, source: str = "webhook") -> None:

    order_id = order.id or int(order.name.lstrip("#"))
    first_name = order.customer.first_name if order.customer else ""
    last_name = order.customer.last_name if order.customer else ""
    full_name = f"{first_name} {last_name}".strip() or "Valued Customer"
    email = order.email or (order.customer.email if order.customer else None)

    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO orders (
                    shopify_order_id, order_number, customer_name, customer_email, total_price, currency, source
                )
                VALUES (:order_id, :order_number, :customer_name, :customer_email, :total_price, :currency, :source)
                ON CONFLICT (shopify_order_id) DO UPDATE SET
                    order_number = EXCLUDED.order_number,
                    customer_name = EXCLUDED.customer_name,
                    customer_email = EXCLUDED.customer_email,
                    total_price = EXCLUDED.total_price,
                    currency = EXCLUDED.currency,
                    source = EXCLUDED.source;
            """),
            {
                "order_id": order_id,
                "order_number": order.name,
                "customer_name": full_name,
                "customer_email": email,
                "total_price": order.current_total_price,
                "currency": order.currency,
                "source": source,
            },
        )

        conn.execute(
            text("DELETE FROM order_line_items WHERE shopify_order_id = :order_id;"),
            {"order_id": order_id},
        )
        for item in order.line_items:
            conn.execute(
                text("""
                    INSERT INTO order_line_items (shopify_order_id, title, quantity, price)
                    VALUES (:order_id, :title, :quantity, :price);
                """),
                {
                    "order_id": order_id,
                    "title": item.title,
                    "quantity": item.quantity,
                    "price": item.price,
                },
            )
    print(f"[Database] Saved order {order.name} (ID: {order_id}) via {source}.")
