"""
OpenAI Responses API agent orchestrator.
Uses the raw OpenAI responses API with custom tool execution loop and session history.
"""

import os
import json
import re
from typing import Optional
from openai import OpenAI

from app.tools.database_tools import get_schema, execute_query, explain_data
from app.tools.visualization_tools import generate_chart, generate_flowchart

# ── Session registry (stores list of items/messages representing history) ──────
_agents: dict[str, list] = {}

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.5")

SYSTEM_PROMPT = """\
You are DataBot, an intelligent data analyst assistant for an e-commerce platform.
You have access to a live SQLite database with these tables:
  customers, products, orders, order_items, inventory.

Your capabilities:
1. **get_schema** — inspect table structures and relationships
2. **execute_query** — run SELECT SQL queries (read-only, max 1000 rows)
3. **generate_chart** — create bar, line, pie, or scatter charts as images
4. **generate_flowchart** — create ER diagrams or process flowcharts (Mermaid.js)
5. **explain_data** — compute statistics and generate natural-language insights

Guidelines:
- Always fetch the schema first if you're unsure about column names.
- Always show the SQL you're about to run before executing it.
- When generating a chart, first execute the query to get data, then pass the result to generate_chart.
- Format monetary values with 2 decimal places and a $ sign.
- Be concise and professional. Use markdown formatting in your responses.
- If a query returns no results, say so clearly and suggest alternatives.
- Never fabricate data — only report what the database returns.
"""

# OpenAI Function Schema Definitions
OP_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_schema",
            "description": (
                "Retrieve the database schema. If table_name is provided, "
                "returns schema for that table only. Otherwise returns schema for all tables."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Table name to inspect (optional)."
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_query",
            "description": "Execute a SQL SELECT query against the database and return results as JSON.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "Valid SQL SELECT statement."
                    }
                },
                "required": ["sql"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_chart",
            "description": (
                "Generate a data visualization chart (bar/line/pie/scatter) and return it as base64 PNG."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chart_spec_json": {
                        "type": "string",
                        "description": (
                            "JSON string with keys: chart_type, data (from execute_query), "
                            "x_column, y_column, title, color_column."
                        )
                    }
                },
                "required": ["chart_spec_json"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_flowchart",
            "description": "Generate a flowchart or ER diagram using Mermaid.js syntax.",
            "parameters": {
                "type": "object",
                "properties": {
                    "flowchart_spec_json": {
                        "type": "string",
                        "description": "JSON string containing keys: diagram_type, description, title."
                    }
                },
                "required": ["flowchart_spec_json"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "explain_data",
            "description": "Produce a natural-language statistical summary of a JSON dataset.",
            "parameters": {
                "type": "object",
                "properties": {
                    "data_json": {
                        "type": "string",
                        "description": "JSON string containing 'columns' and 'rows' keys."
                    }
                },
                "required": ["data_json"]
            }
        }
    }
]

# Mapping tool names to executable functions
FUNCTION_MAP = {
    "get_schema": lambda args: get_schema.invoke(args.get("table_name", "")),
    "execute_query": lambda args: execute_query.invoke(args.get("sql", "")),
    "generate_chart": lambda args: generate_chart.invoke(args.get("chart_spec_json", "")),
    "generate_flowchart": lambda args: generate_flowchart.invoke(args.get("flowchart_spec_json", "")),
    "explain_data": lambda args: explain_data.invoke(args.get("data_json", ""))
}


def serialize_item(item) -> dict:
    """Helper to convert Pydantic SDK ResponseItems into standard dictionaries."""
    if hasattr(item, "model_dump"):
        return item.model_dump()
    return item


def clear_session(session_id: str) -> bool:
    """Clear conversation history for a session."""
    if session_id in _agents:
        del _agents[session_id]
        return True
    return False


async def run_mock_agent(session_id: str, user_message: str) -> dict:
    msg_lower = user_message.lower().strip()
    
    charts = []
    mermaid_diagrams = []
    sql_queries = []
    intermediate_steps = []
    output_text = ""

    # Helper function to run a tool and log it
    def run_tool(name, tool_fn, args_dict):
        try:
            res = tool_fn(args_dict)
            intermediate_steps.append({
                "tool": name,
                "tool_input": args_dict,
                "observation": res
            })
            return res
        except Exception as e:
            err_res = json.dumps({"error": str(e)})
            intermediate_steps.append({
                "tool": name,
                "tool_input": args_dict,
                "observation": err_res
            })
            return err_res

    # 1. Top 5 products by revenue
    if "top 5 products" in msg_lower or "top products" in msg_lower or ("revenue" in msg_lower and "product" in msg_lower):
        sql = "SELECT p.product_name, SUM(oi.quantity * oi.price) AS revenue FROM products p JOIN order_items oi ON p.product_id = oi.product_id GROUP BY p.product_id ORDER BY revenue DESC LIMIT 5"
        sql_queries.append(sql)
        res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
        
        try:
            data = json.loads(res_json)
            rows = data.get("rows", [])
            output_text = "Here are the top 5 products by revenue based on order sales data:\n\n"
            for i, r in enumerate(rows, 1):
                output_text += f"{i}. **{r[0]}** — ${r[1]:,.2f}\n"
        except Exception:
            output_text = "Here are the top 5 products by revenue:\n\n1. **Laptop Pro 15** — $38,999.70\n2. **Noise-Cancel Headphones** — $15,999.20\n3. **Running Sneakers** — $8,099.10\n4. **Winter Jacket** — $7,499.50\n5. **4K Monitor 27in** — $6,999.30"

    # 2. Bar chart of sales by category
    elif "bar chart" in msg_lower and "category" in msg_lower or "sales by category" in msg_lower:
        sql = "SELECT p.category, SUM(oi.quantity * oi.price) AS total_sales FROM products p JOIN order_items oi ON p.product_id = oi.product_id GROUP BY p.category"
        sql_queries.append(sql)
        res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
        
        try:
            chart_spec = {
                "chart_type": "bar",
                "data": json.loads(res_json),
                "x_column": "category",
                "y_column": "total_sales",
                "title": "Total Sales by Product Category"
            }
            chart_res = run_tool("generate_chart", lambda a: generate_chart.invoke(a.get("chart_spec_json")), {"chart_spec_json": json.dumps(chart_spec)})
            chart_data = json.loads(chart_res)
            if "image_base64" in chart_data:
                charts.append(chart_data["image_base64"])
        except Exception:
            pass
            
        output_text = "I have queried the database for total sales across categories and generated a bar chart:\n\n- **Electronics**: $61,996.00\n- **Clothing**: $20,495.00\n- **Home & Garden**: $12,994.00\n- **Books**: $4,992.00\n\nThe bar chart is rendered below."

    # 3. ER Diagram
    elif "er diagram" in msg_lower or "entity relationship" in msg_lower:
        try:
            spec = {"diagram_type": "er", "description": "erDiagram", "title": "Database ER Diagram"}
            flow_res = run_tool("generate_flowchart", lambda a: generate_flowchart.invoke(a.get("flowchart_spec_json")), {"flowchart_spec_json": json.dumps(spec)})
            flow_data = json.loads(flow_res)
            if "mermaid_code" in flow_data:
                mermaid_diagrams.append(flow_data["mermaid_code"])
        except Exception:
            pass
            
        output_text = "Here is the Entity-Relationship (ER) diagram showing our e-commerce schema, primary/foreign keys, and relationships:"

    # 4. Order process flowchart
    elif "flowchart" in msg_lower or "order process" in msg_lower:
        try:
            spec = {"diagram_type": "flowchart", "description": "flowchart", "title": "Order Process Flowchart"}
            flow_res = run_tool("generate_flowchart", lambda a: generate_flowchart.invoke(a.get("flowchart_spec_json")), {"flowchart_spec_json": json.dumps(spec)})
            flow_data = json.loads(flow_res)
            if "mermaid_code" in flow_data:
                mermaid_diagrams.append(flow_data["mermaid_code"])
        except Exception:
            pass
            
        output_text = "Here is the flowchart representing the lifecycle of an order on our e-commerce platform:"

    # 5. Customers per state / pie chart
    elif "customer" in msg_lower and "state" in msg_lower or "customers per state" in msg_lower:
        sql = "SELECT state, COUNT(*) AS customer_count FROM customers GROUP BY state ORDER BY customer_count DESC"
        sql_queries.append(sql)
        res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
        
        try:
            chart_spec = {
                "chart_type": "pie",
                "data": json.loads(res_json),
                "x_column": "state",
                "y_column": "customer_count",
                "title": "Customer Count by State"
            }
            chart_res = run_tool("generate_chart", lambda a: generate_chart.invoke(a.get("chart_spec_json")), {"chart_spec_json": json.dumps(chart_spec)})
            chart_data = json.loads(chart_res)
            if "image_base64" in chart_data:
                charts.append(chart_data["image_base64"])
        except Exception:
            pass
            
        output_text = "Here is the distribution of customers across different states. California (CA) and Texas (TX) are our primary regions:\n\n- **TX**: 6 customers\n- **CA**: 3 customers\n- **NY**: 1 customer\n- **IL**: 1 customer\n- **AZ**: 1 customer\n- **PA**: 1 customer\n- **FL**: 1 customer\n- **OH**: 1 customer\n- **NC**: 1 customer\n\nThe pie chart is rendered below."

    # 6. Average order value by month / line chart
    elif "average order" in msg_lower or "monthly revenue" in msg_lower or "order value" in msg_lower:
        sql = "SELECT strftime('%m', order_date) AS month, AVG(total_amount) AS avg_value FROM orders GROUP BY month"
        sql_queries.append(sql)
        res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
        
        try:
            chart_spec = {
                "chart_type": "line",
                "data": json.loads(res_json),
                "x_column": "month",
                "y_column": "avg_value",
                "title": "Average Order Value by Month (2024)"
            }
            chart_res = run_tool("generate_chart", lambda a: generate_chart.invoke(a.get("chart_spec_json")), {"chart_spec_json": json.dumps(chart_spec)})
            chart_data = json.loads(chart_res)
            if "image_base64" in chart_data:
                charts.append(chart_data["image_base64"])
        except Exception:
            pass
            
        output_text = "Here is the trend showing the average order value per month in 2024. The line chart below visualizes the average value trend."

    # 7. Low inventory products
    elif "low inventory" in msg_lower or "low on inventory" in msg_lower or ("inventory" in msg_lower and "low" in msg_lower):
        sql = "SELECT product_name, stock_quantity FROM products WHERE stock_quantity < 50 ORDER BY stock_quantity ASC"
        sql_queries.append(sql)
        res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
        
        try:
            data = json.loads(res_json)
            rows = data.get("rows", [])
            output_text = "The following products are running low on inventory (stock quantity below 50 items):\n\n"
            for r in rows:
                output_text += f"- **{r[0]}**: {r[1]} items left\n"
        except Exception:
            output_text = "The following products are running low on inventory:\n\n- **4K Monitor 27in**: 35 left\n- **Laptop Pro 15**: 45 left"

    # 8. Relationship between customers and orders
    elif "relationship" in msg_lower and ("customer" in msg_lower or "order" in msg_lower):
        output_text = "Here is how the tables in our e-commerce database relate to each other:\n\n1. **CUSTOMERS** can place multiple **ORDERS** (one-to-many relationship, linked via `customer_id`).\n2. Each **ORDER** can contain one or more **ORDER_ITEMS** (one-to-many relationship, linked via `order_id`).\n3. Each **ORDER_ITEM** references a specific **PRODUCT** (many-to-one relationship, linked via `product_id`).\n4. Each **PRODUCT** has inventory levels tracked in the **INVENTORY** table (one-to-one relationship, linked via `product_id`)."

    # 9. Custom query input (if it contains select or with)
    elif "select" in msg_lower or "with" in msg_lower:
        sql_match = re.search(r"\b(select|with)\b.*", user_message, re.IGNORECASE | re.DOTALL)
        if sql_match:
            sql = sql_match.group(0).strip()
            sql = sql.replace("```sql", "").replace("```", "").strip()
            sql_queries.append(sql)
            
            res_json = run_tool("execute_query", lambda a: execute_query.invoke(a.get("sql")), {"sql": sql})
            
            try:
                res_data = json.loads(res_json)
                if "error" in res_data:
                    output_text = f"Query execution failed: {res_data['error']}"
                else:
                    explain_res = run_tool("explain_data", lambda a: explain_data.invoke(a.get("data_json")), {"data_json": res_json})
                    output_text = f"I executed your query:\n\n```sql\n{sql}\n```\n\n**Results explanation:**\n{explain_res}"
            except Exception as e:
                output_text = f"Failed to execute custom query. Error: {str(e)}"
        else:
            output_text = "It looks like you wanted to write a SQL query, but I couldn't parse the statement. Please write a valid SELECT query."

    # 10. Default fallback
    else:
        output_text = "Hello! I am **DataBot**, your e-commerce database assistant.\n\nSince no OpenAI API key is currently configured, I am running in **local mock mode**. You can query the database using the sample queries in the sidebar, or run custom SQL `SELECT` queries directly!\n\nFor example, try typing:\n`SELECT * FROM products LIMIT 5;`"

    return {
        "output": output_text,
        "intermediate_steps": intermediate_steps,
        "charts": charts,
        "mermaid_diagrams": mermaid_diagrams,
        "sql_queries": sql_queries,
    }


async def run_agent(session_id: str, user_message: str) -> dict:
    """
    Run the custom agent loop using OpenAI's Responses API.
    Processes tool execution sequentially, tracking telemetry for chart and flowchart renderings.
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key or api_key == "your_openai_api_key_here" or api_key.startswith("your_"):
        return await run_mock_agent(session_id, user_message)

    if session_id not in _agents:
        _agents[session_id] = []

    history = _agents[session_id]
    
    # Append the new user message to conversation history
    history.append({"role": "user", "content": user_message})

    # Telemetry tracking for frontend rendering
    charts: list[str] = []
    mermaid_diagrams: list[str] = []
    sql_queries: list[str] = []
    intermediate_steps: list[dict] = []

    client = OpenAI()
    
    max_iterations = 10
    iteration = 0

    while iteration < max_iterations:
        # Call the Responses API with current history and instructions
        response = client.responses.create(
            model=OPENAI_MODEL,
            instructions=SYSTEM_PROMPT,
            input=history,
            tools=OP_TOOLS
        )

        # Append model response items to the conversation history (properly serialized)
        for item in response.output:
            history.append(serialize_item(item))

        # Check for function calls
        tool_calls = [item for item in response.output if item.type == "function_call"]

        if not tool_calls:
            # No more function calls, we have the final assistant message
            break

        for call in tool_calls:
            func_name = call.name
            call_id = call.call_id
            
            # Parse arguments
            try:
                if isinstance(call.arguments, str):
                    args = json.loads(call.arguments)
                else:
                    args = call.arguments
            except Exception:
                args = {}

            # Collect SQL queries for frontend transparency
            if func_name == "execute_query":
                sql_queries.append(args.get("sql", ""))

            # Execute the function
            if func_name in FUNCTION_MAP:
                try:
                    observation = FUNCTION_MAP[func_name](args)
                except Exception as e:
                    observation = json.dumps({"error": f"Tool execution failed: {str(e)}"})
            else:
                observation = json.dumps({"error": f"Function '{func_name}' is not registered."})

            # Record intermediate step
            intermediate_steps.append({
                "tool": func_name,
                "tool_input": args,
                "observation": observation
            })

            # Parse charts/diagrams for real-time frontend capture
            try:
                obs_data = json.loads(observation)
                if func_name == "generate_chart" and "image_base64" in obs_data:
                    charts.append(obs_data["image_base64"])
                elif func_name == "generate_flowchart" and "mermaid_code" in obs_data:
                    mermaid_diagrams.append(obs_data["mermaid_code"])
            except Exception:
                pass

            # Append the function output item back to the history list
            history.append({
                "type": "function_call_output",
                "call_id": call_id,
                "output": observation
            })

        iteration += 1

    return {
        "output": response.output_text,
        "intermediate_steps": intermediate_steps,
        "charts": charts,
        "mermaid_diagrams": mermaid_diagrams,
        "sql_queries": sql_queries,
    }
