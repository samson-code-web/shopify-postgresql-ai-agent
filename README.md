# Shopify Order Intelligence

A small Python data application that receives Shopify order webhooks, stores order and line-item data in PostgreSQL, can backfill recent orders through the Shopify Admin GraphQL API, and provides AI-assisted customer emails and natural-language store analysis.

This repository is a learning/prototype project with a useful end-to-end shape. It is not a turnkey, production-hardened commerce platform; review the operational and security notes below before connecting a live store or real customer data.

## DEMO

![a conversation with ai assistant](assets/chat-sample.png)

![an example of how the assistant block any sql injection ](assets/sql-injection-attempt.png)

## Who this project is for

- **Store owners:** See how order events can be stored, followed by an AI-drafted customer email, and explored through a simple analyst interface.
- **Recruiters and reviewers:** Explore a compact Python project combining an HTTP API, third-party integrations, relational persistence, and automated linting.
- **Data engineers:** Review two ingestion paths, PostgreSQL tables, order upserts, source labeling, GraphQL pagination, and a natural-language SQL workflow.

## What it does

- Accepts Shopify order webhook requests at `POST /webhook/shopify-order` and verifies Shopify's HMAC signature before accepting the payload.
- Validates the order payload, then schedules background processing to upsert the order and its line items in PostgreSQL.
- Drafts a thank-you email with Groq and sends it through Gmail SMTP when the order or its customer has an email address.
- Backfills orders created in the last seven days through Shopify Admin GraphQL, following cursors across result pages.
- Provides a Streamlit chat interface that turns a question into SQL intended to be read-only, runs it against a separate database URL, and asks Groq to summarize the returned rows. Actual read-only access must be enforced by PostgreSQL permissions.
- GitHub Actions runs Ruff and attempts a Docker build on pull requests targeting `main`. The repository currently has no Dockerfile, so this CI build step is out of sync and will fail until the workflow or Dockerfile is updated.

## Architecture and data flow

```text
Shopify order webhook ──HMAC + schema validation──> FastAPI
                                                    │
Shopify Admin GraphQL ──7-day paginated backfill────┤
                                                    ▼
                                               PostgreSQL
                                                    ▲
Streamlit chat ──Groq-generated SELECT── read-only DB connection
       │                                            │
       └──────────── Groq summarizes query results ─┘

Webhook background processing ──> Groq drafts thank-you ──> Gmail SMTP
```

The webhook and backfill share the same order persistence function. Repeated ingestion of an order updates the `orders` row by Shopify order ID and replaces its line-item rows, rather than inserting another copy of that order.

## Technology

- Python 3.14, FastAPI, Pydantic, and Uvicorn
- PostgreSQL and SQLAlchemy
- Shopify Admin GraphQL API and `httpx`
- Groq API for email drafting and natural-language analytics
- Gmail SMTP for email delivery
- Streamlit for the analyst chat UI
- Ruff and GitHub Actions

## Data model

The API creates these two tables on startup using `CREATE TABLE IF NOT EXISTS`:

| Table | Contents |
|---|---|
| `orders` | Shopify order ID (primary key), order number, customer name/email, total, currency, ingestion source, and database insertion timestamp. |
| `order_line_items` | Product title, quantity, unit price, and a foreign key to `orders`; deleting an order cascades to its line items. |

The `source` field distinguishes `webhook` and `graphql_backfill` ingestion. The `created_at` column is set by PostgreSQL when this application inserts the row; it is **not** populated from Shopify's original order creation timestamp. The backfill requests up to 50 orders per page and up to 50 line items per order. It reads product title, quantity, and original unit price; it does not persist Shopify's `createdAt` value.

## Requirements

- Python 3.14 is the version configured in GitHub Actions; install a compatible Python version and the dependencies in `requirements.txt` for local use.
- A PostgreSQL database that the application can reach. The project does not provision PostgreSQL or create application roles for you.
- A Groq API key for the imported AI modules; Shopify credentials for GraphQL backfill; a matching webhook signing secret to receive webhooks; Gmail credentials only if you want to send emails.

## Configuration

Create a root-level `.env` file for local development. Do not commit real credentials; `.gitignore` excludes `.env` files. Use placeholders only in examples, and use URL-encoded credentials if a database password contains reserved URL characters.

```dotenv
# SQLAlchemy PostgreSQL connection URLs (use real database host, names, and credentials)
DATABASE_URL=postgresql+psycopg2://app_user:change-me@localhost:5432/shopify_orders
READONLY_DATABASE_URL=postgresql+psycopg2://readonly_agent:change-me@localhost:5432/shopify_orders

# Shopify: store domain without https://; credentials are used by GraphQL backfill
SHOPIFY_STORE_DOMAIN=your-store.myshopify.com
SHOPIFY_CLIENT_ID=replace-me
SHOPIFY_CLIENT_SECRET=replace-me
SHOPIFY_WEBHOOK_SECRET=replace-me

# Groq is used for email drafting and analyst SQL/answers
GROQ_API_KEY=replace-me

# Gmail SMTP is only needed when sending a customer email
GMAIL_USER=you@example.com
GMAIL_APP_PASSWORD=replace-me
```

`DATABASE_URL` is needed by the API and persistence modules. `READONLY_DATABASE_URL` is needed by the analyst UI. Configure the latter to use a distinct PostgreSQL login that cannot write to the order tables; the application does not create that role or grant its permissions. After the API has created its tables, an administrator can apply grants like these, substituting the database name, role, password, and table owner for the values used in your environment:

```sql
CREATE ROLE readonly_agent LOGIN PASSWORD 'replace-with-a-strong-unique-password';
GRANT CONNECT ON DATABASE shopify_orders TO readonly_agent;
GRANT USAGE ON SCHEMA public TO readonly_agent;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_agent;
ALTER DEFAULT PRIVILEGES FOR ROLE app_user IN SCHEMA public
    GRANT SELECT ON TABLES TO readonly_agent;
```

The role should not own tables or have write privileges. Default privileges apply only to future tables created by the specified owner in the specified schema. Keep credentials out of source control, logs, screenshots, and support tickets. `GMAIL_APP_PASSWORD` should be a Gmail app password, not your normal account password.

## Install and run locally

From the project root, create a virtual environment and install the pinned dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Set the applicable values in `.env`, ensure PostgreSQL is running and reachable, then start the API:

```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API initializes its two tables during startup. The interactive FastAPI documentation is available at `http://127.0.0.1:8000/docs` while it is running. The Streamlit UI is a separate process and can be launched from the project root:

```bash
streamlit run chat_app.py
```

The UI needs `READONLY_DATABASE_URL` and `GROQ_API_KEY`. For database safety, use a PostgreSQL role with SELECT-only permissions rather than relying on the SQL checks in the app.

### Shopify webhook setup

Configure the Shopify app to send the appropriate order topic (for example, order creation) to:

```text
https://<your-public-host>/webhook/shopify-order
```

Shopify must be able to reach the URL over HTTPS. A local API bound to `127.0.0.1` is not publicly reachable; use a properly secured deployment or an HTTPS development tunnel for testing. The endpoint verifies the `X-Shopify-Hmac-Sha256` header against the raw request body using `SHOPIFY_WEBHOOK_SECRET`. Invalid signatures receive HTTP `401`; payloads that fail the Pydantic order schema receive HTTP `422`.

### Run the GraphQL backfill

With PostgreSQL running and Shopify credentials configured, execute this from the project root:

```bash
python backfill_graphql.py
```

The script exchanges the Shopify client credentials for an Admin API access token, queries orders from the previous seven days, follows GraphQL page cursors, and saves each order with source `graphql_backfill`. It is a manual command; this repository does not schedule recurring backfills.

### Analyst query behavior

The chat can answer questions about the tables described above. It generates SQL, applies basic string checks and adds `LIMIT 50` when no limit is present, executes the query on the configured database connection, then sends the question and returned rows to Groq for a summary. These string checks are not a substitute for a read-only database role.

## Local development and CI

GitHub Actions uses Python 3.12. After following the installation steps above, install Ruff and run the same lint check locally:

```bash
python -m pip install ruff
ruff check .
```

There is currently no pytest suite or pytest configuration in the repository. The GitHub Actions workflow runs for pull requests targeting `main`, installs the requirements and Ruff, then runs `ruff check .`. It also runs `docker build -t ci-build-test .`, but this repository currently has no `Dockerfile`, so that CI step will fail until the workflow is changed or a Dockerfile is added.

## Important security, privacy, and production notes

- **Database permissions:** The analyst's safety depends on `READONLY_DATABASE_URL` actually connecting as a PostgreSQL role with read-only grants. The SQL string checks are an additional basic guard, not a security boundary; enforce least privilege in PostgreSQL and consider statement timeouts and resource limits.
- **Authentication and exposure:** The webhook checks Shopify's HMAC signature, but the Streamlit analyst has no user authentication or authorization in this code. Do not expose the analyst UI publicly without an authenticated access layer, TLS, and network controls.
- **Customer data and AI providers:** Order/customer details are persisted in PostgreSQL. The email prompt sends order number, customer first name, total, and item names to Groq; the analyst sends the user's question and query result rows to Groq for summarization. Review provider terms, privacy obligations, data minimization, and retention before using real customer data.
- **Webhook processing reliability:** Order work uses FastAPI in-process background tasks, not a durable queue. A process restart can interrupt pending work; delivery retries/idempotency and operational monitoring should be considered for production.
- **Email delivery:** Email is sent synchronously from the background task through Gmail SMTP. There is no email queue, retry policy, delivery tracking, or configurable sender/provider abstraction.
- **Backfill scope:** The backfill covers only the previous seven days and fetches at most 50 line items for each order. Confirm Shopify API scopes, pagination behavior, and intended historical coverage before relying on it for reconciliation.
- **Runtime reliability:** PostgreSQL is an external dependency; this repository does not include a Dockerfile, Compose configuration, database migrations, or service orchestration. The API's `init_db` creates missing tables but does not manage schema changes over time.
- **Secrets:** Never commit `.env` or credentials. Use a secrets manager in deployment and rotate credentials that may have been exposed.

## Repository layout

```text
main.py                    FastAPI application and Shopify webhook endpoint
database.py                PostgreSQL table initialization and order persistence
schema.py                  Pydantic order, customer, and line-item models
backfill_graphql.py        Shopify Admin GraphQL order backfill
ai_agent.py                Groq-generated thank-you email content
email_service.py           Gmail SMTP delivery
sql_agent.py               Natural-language SQL generation and result summaries
chat_app.py                Streamlit analyst interface
requirements.txt           Pinned Python dependencies
.github/workflows/ci.yml   Pull-request lint and Docker-build workflow (build currently stale)
```
