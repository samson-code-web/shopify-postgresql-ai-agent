import streamlit as st
from groq import APIError
from sqlalchemy.exc import SQLAlchemyError

from sql_agent import ask_store_database

st.set_page_config(page_title="Shopify AI Store Analyst", page_icon="🛍️", layout="centered")
st.title("🛍️ AI Store Analyst")
st.caption("Ask questions about your orders, revenue, and top-selling products in plain English.")

with st.sidebar:
    st.header("Sample Questions")
    st.markdown(
        "- How many orders do we have and what is the total revenue?\n"
        "- Which products have sold the most units?\n"
        "- Show all orders and customer emails from this week.\n"
        "- How many orders came from webhook vs graphql_backfill?"
    )

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask a question about your store data..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user" , avatar="💬"):
        st.markdown(prompt)

    with st.chat_message("assistant"), st.spinner("Thinking..."):
        try:
            result = ask_store_database(prompt)
            st.markdown(result["answer"])
            st.session_state.messages.append({"role": "assistant", "content": result["answer"]})
        except (APIError, SQLAlchemyError, ValueError) as exc:
            st.error(f"Could not process query: {exc}")
