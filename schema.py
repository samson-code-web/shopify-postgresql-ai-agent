from pydantic import BaseModel


class Customer(BaseModel):
    first_name: str | None = "Valued Customer"
    last_name: str | None = ""
    email: str | None = None


class LineItem(BaseModel):
    title: str
    quantity: int = 1
    price: str = "0.00"


class ShopifyOrder(BaseModel):
    id: int | None = None
    name: str
    email: str | None = None
    current_total_price: str
    currency: str = "CAD"
    customer: Customer | None = None
    line_items: list[LineItem] = []
