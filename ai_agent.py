import os

from dotenv import load_dotenv
from groq import Groq

from schema import ShopifyOrder

load_dotenv()
groq_client = Groq(api_key=os.environ["GROQ_API_KEY"])


def draft_thank_you_email(order: ShopifyOrder) -> str:
    first_name = order.customer.first_name if order.customer else "Valued Customer"
    items_summary = (
        ", ".join(f"{item.quantity}x {item.title}" for item in order.line_items)
        or "your items"
    )

    user_prompt = (
        f"Order Number: {order.name}\n"
        f"Customer Name: {first_name}\n"
        f"Order Total: ${order.current_total_price} {order.currency}\n"
        f"Items Purchased: {items_summary}"
    )

    completion = groq_client.chat.completions.create(
        model="openai/gpt-oss-120b",
        temperature=0.5,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a friendly customer experience assistant for our online store. "
                    "Write a warm, concise, personalized thank-you email to the customer above "
                    "for their recent order. Mention the specific items they purchased and thank "
                    "them for their support. Sign off simply as 'Warm regards, The Store Team' "
                    "with no placeholder brackets or fake contact info. Output ONLY the email body."
                ),
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
    )
    return completion.choices[0].message.content
