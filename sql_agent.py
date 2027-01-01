import os
import re

from dotenv import load_dotenv
from groq import Groq
from sqlalchemy import create_engine, text

load_dotenv()

groq_client = Groq(api_key=os.environ["GROQ_API_KEY"])
readonly_engine = create_engine(os.environ["READONLY_DATABASE_URL"])

SCHEMA_CONTEXT = """
PostgreSQL Database Schema:
1. orders
   - shopify_order_id (BIGINT, PRIMARY KEY)
   - order_number (VARCHAR, e.g., '#1001')
   - customer_name (VARCHAR)
   - customer_email (VARCHAR)
   - total_price (NUMERIC)
   - currency (VARCHAR, e.g., 'CAD')
   - source (VARCHAR: 'webhook' or 'graphql_backfill')
   - created_at (TIMESTAMPTZ)

2. order_line_items
   - id (SERIAL, PRIMARY KEY)
   - shopify_order_id (BIGINT, FOREIGN KEY -> orders.shopify_order_id)
   - title (VARCHAR, product name)
   - quantity (INTEGER)
   - price (NUMERIC, unit price)
"""

def ask_store_database(question: str) -> dict:
    sql_query = generate_sql_from_question(question)
    rows = run_readonly_sql(sql_query)
    answer = summarize_answer(question, rows)
    return {"question": question, "sql": sql_query, "rows": rows, "answer": answer}

def generate_sql_from_question(question: str) -> str:
    completion = groq_client.chat.completions.create(
        model="openai/gpt-oss-120b",
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a senior PostgreSQL data analyst. Given the database schema below, "
                    "write ONE valid, read-only PostgreSQL SELECT query to answer the user's question. "
                    "Output ONLY raw SQL with no markdown backticks, no explanations, and no trailing semicolon.\n\n"
                    f"{SCHEMA_CONTEXT}"
                ),
            },
            {"role": "user", "content": question},
        ],
    )
    return validate_and_clean_sql(completion.choices[0].message.content)

def run_readonly_sql(sql_query: str) -> list[dict]:
    with readonly_engine.connect() as conn:
        result = conn.execute(text(sql_query))
        return [dict(row._mapping) for row in result]


def summarize_answer(question: str, rows: list[dict]) -> str:
    completion = groq_client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a helpful e-commerce store assistant. Answer the user's question clearly "
                    "and concisely using ONLY the PostgreSQL query results provided. Never guess or "
                    "invent numbers not present in the rows. If the rows list is empty, say no matching "
                    "records were found."
                ),
            },
            {
                "role": "user",
                "content": f"Question: {question}\nReturned Rows: {rows}",
            },
        ],
    )
    return completion.choices[0].message.content

def validate_and_clean_sql(raw_sql: str) -> str:
    cleaned = re.sub(r"^```(?:sql)?\s*|\s*```$", "", raw_sql.strip(), flags=re.IGNORECASE).strip()
    cleaned = cleaned.rstrip(";").strip()

    upper_sql = cleaned.upper()
    if not upper_sql.startswith(("SELECT", "WITH")):
        raise ValueError(f"Blocked unsafe query (must start with SELECT or WITH): {cleaned}")

    if ";" in cleaned:
        raise ValueError("Blocked stacked SQL statements containing ';'.")

    forbidden = ("INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", "GRANT", "REVOKE")
    for keyword in forbidden:
        if re.search(rf"\b{keyword}\b", upper_sql):
            raise ValueError(f"Blocked forbidden SQL keyword '{keyword}'.")

    if not re.search(r"\bLIMIT\b", upper_sql):
        cleaned = f"{cleaned} LIMIT 50"

    return cleaned

