import base64
import hashlib
import hmac
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from pydantic import ValidationError

from ai_agent import draft_thank_you_email
from database import init_db, save_order
from email_service import send_gmail
from schema import ShopifyOrder

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)


def verify_shopify_hmac(raw_body: bytes, hmac_header: str | None) -> bool:
    secret = os.environ["SHOPIFY_WEBHOOK_SECRET"]
    if not hmac_header:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    computed_hmac = base64.b64encode(digest).decode("utf-8")
    return hmac.compare_digest(computed_hmac, hmac_header)


def process_order_in_background(order: ShopifyOrder) -> None:
    save_order(order, source="webhook")

    recipient = order.email or (order.customer.email if order.customer else None)
    if not recipient:
        print(f"[Background] Order {order.name} has no email address; skipping email.")
        return

    print(f"[Background] Drafting AI thank-you email for {order.name}...")
    email_body = draft_thank_you_email(order)
    subject = f"Thank you for your order {order.name}!"
    send_gmail(to_email=recipient, subject=subject, body=email_body)


@app.post("/webhook/shopify-order")
async def receive_order( request: Request , background_tasks: BackgroundTasks,
    x_shopify_hmac_sha256: str | None = Header(default=None),):

    raw_body = await request.body()
    if not verify_shopify_hmac(raw_body, x_shopify_hmac_sha256):
        raise HTTPException(status_code=401, detail="Invalid Shopify HMAC signature")

    try:
        order = ShopifyOrder.model_validate_json(raw_body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    background_tasks.add_task(process_order_in_background, order)
    return {"status": "accepted", "order_number": order.name}
