# 🤖 AVIT iTech AI Chatbot — Hackathon 2026

> A production-ready conversational AI system that queries databases using **natural language** and generates dynamic **visualizations** — powered by GPT-4o, LangChain, FastAPI, and React.

---

## ✨ Features

| Feature | Description |
|---|---|
| 💬 Natural Language SQL | Ask questions in plain English; the agent writes and runs the SQL |
| 📊 Chart Generation | Bar, line, pie, scatter plots rendered as embedded images |
| 🗂 Flowcharts & ER Diagrams | Mermaid.js diagrams — ER, process flow, sequence |
| 🔍 SQL Transparency | Every generated SQL query is shown in the chat |
| 🧠 Conversation Memory | Agent remembers context within a session |
| 🛡 Security | SELECT-only query validation; no hardcoded secrets |
| 🐳 One-Command Deploy | `docker-compose up` starts everything |

---

## 🚀 Quick Start

### Prerequisites
- **Docker Desktop** installed and running
- An **OpenAI API key** ([get one here](https://platform.openai.com/api-keys))

### 1 — Configure your API key

Edit the `.env` file in the project root:

```env
OPENAI_API_KEY=sk-...your-key-here...
OPENAI_MODEL=gpt-4o
```

### 2 — Launch everything

```bash
docker-compose up --build
```

### 3 — Open the app

| Service | URL |
|---|---|
| **Frontend (Chat UI)** | http://localhost:3000 |
| **Backend API** | http://localhost:8000 |
| **API Docs (Swagger)** | http://localhost:8000/docs |

> 🎉 The database is created and seeded automatically on first startup.

---

## 🛠 Running Without Docker (Development)

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Copy and fill environment file
copy .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend

# Install dependencies
npm install --legacy-peer-deps

# Start dev server
npm start
```

The React app will open at **http://localhost:3000** and proxy API calls to the backend.

---

## 💬 Sample Queries

Try these in the chat interface:

```
Show me the top 5 products by revenue
```
```
Create a bar chart of total sales by product category
```
```
Draw the ER diagram for this database
```
```
Create a flowchart of the order process
```
```
How many customers are in each state? Show as a pie chart
```
```
What is the average order value per month in 2024? Line chart please
```
```
Which products are running low on inventory?
```
```
Explain the relationship between the customers and orders tables
```

---

## 🗄 Database Schema

The app ships with a pre-seeded **e-commerce SQLite database**:

```
customers    — 15 customers across the US
products     — 20 products across 4 categories (Electronics, Clothing, Home & Garden, Books)
orders       — 60 orders with various statuses
order_items  — Line items linking orders to products
inventory    — Current stock levels per product
```

### Entity Relationships

```
CUSTOMERS ──< ORDERS ──< ORDER_ITEMS >── PRODUCTS ──── INVENTORY
```

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Frontend (React)                  │
│  ChatInterface  →  VisualizationRenderer  →  App    │
└────────────────────────┬────────────────────────────┘
                         │ HTTP (axios)
┌────────────────────────▼────────────────────────────┐
│                 Backend (FastAPI)                    │
│  POST /api/chat  →  LangChain AgentExecutor         │
│                         │                           │
│    ┌────────────────────┼──────────────────┐        │
│    ▼                    ▼                  ▼        │
│  get_schema    execute_query    generate_chart      │
│  explain_data               generate_flowchart      │
│                         │                           │
│                    SQLite DB                        │
└─────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
Chatbot/
├── .env                         ← Your API key goes here
├── docker-compose.yml           ← One-command deployment
│
├── backend/
│   ├── app/
│   │   ├── main.py              ← FastAPI app, CORS, lifespan
│   │   ├── api/routes.py        ← REST endpoints
│   │   ├── agents/
│   │   │   └── database_agent.py ← LangChain AgentExecutor
│   │   ├── tools/
│   │   │   ├── database_tools.py   ← get_schema, execute_query, explain_data
│   │   │   └── visualization_tools.py ← generate_chart, generate_flowchart
│   │   └── database/
│   │       └── init_db.py       ← Schema + sample data
│   ├── requirements.txt
│   └── Dockerfile
│
└── frontend/
    ├── src/
    │   ├── App.js               ← Root, session management, schema panel
    │   ├── components/
    │   │   ├── ChatInterface.js    ← Chat UI
    │   │   └── VisualizationRenderer.js ← Charts & diagrams
    │   ├── styles/App.css       ← Dark theme, animations
    │   └── index.js
    ├── public/index.html
    ├── package.json
    └── Dockerfile
```

---

## 🔌 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/chat` | Send a message and get AI response |
| `POST` | `/api/session/init` | Create a new chat session |
| `POST` | `/api/session/clear` | Clear session history |
| `GET`  | `/api/schema` | Retrieve database schema JSON |
| `GET`  | `/api/health` | Health check |

### POST `/api/chat` — Request Body

```json
{
  "session_id": "uuid-string",
  "message": "Show me top 5 products by revenue"
}
```

### POST `/api/chat` — Response

```json
{
  "session_id": "uuid-string",
  "message": "Here are the top 5 products by revenue...",
  "charts": ["base64png..."],
  "mermaid_diagrams": ["erDiagram\n..."],
  "sql_queries": ["SELECT ..."],
  "timestamp": "2026-06-26T12:00:00"
}
```

---

## 🤖 Agent Tools

| Tool | What It Does |
|---|---|
| `get_schema` | Inspects DB tables, columns, types, foreign keys |
| `execute_query` | Runs SELECT SQL (validated, max 1000 rows) |
| `generate_chart` | Creates Plotly charts → base64 PNG |
| `generate_flowchart` | Creates Mermaid.js diagrams (ER, flowchart, sequence) |
| `explain_data` | Statistical summaries + natural-language insights |

---

## 🔒 Security

- All SQL is validated: **SELECT only** — no INSERT/UPDATE/DELETE/DROP
- API key stored in `.env` — never hardcoded
- CORS restricted to configured origins
- Query results capped at 1000 rows
- User inputs are passed to the agent, not directly to the DB

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| `OPENAI_API_KEY` error | Set your key in `.env` and restart |
| Backend won't start | Run `pip install -r requirements.txt` again |
| Charts not rendering | Install kaleido: `pip install kaleido` |
| Frontend build fails | Run `npm install --legacy-peer-deps` |
| DB not seeding | Delete `ecommerce.db` and restart backend |
| CORS errors | Add your frontend URL to `ALLOWED_ORIGINS` in `.env` |

---

## 📜 License

MIT — Built for the **AVIT iTech AI Innovation Hackathon 2026** 🏆
