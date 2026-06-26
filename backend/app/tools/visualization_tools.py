"""
Visualization tools for the LangChain agent.
Implements: generate_chart, generate_flowchart
"""

import json
import base64
import io
from typing import Any
from langchain.tools import tool


# ── Plotly chart generator ────────────────────────────────────────────────────

# ── Plotly chart generator ────────────────────────────────────────────────────

def _plotly_to_base64(fig) -> str:
    """Convert a Plotly figure to a base64-encoded PNG string."""
    try:
        import plotly.io as pio
        img_bytes = pio.to_image(fig, format="png", width=900, height=500, scale=2)
        return base64.b64encode(img_bytes).decode("utf-8")
    except Exception as e:
        raise RuntimeError(f"Failed to render chart image via Plotly: {e}")


def _matplotlib_fallback(chart_type: str, df, x_col: str, y_col: str, title: str) -> str:
    """Fallback chart generator using Matplotlib when Plotly/Kaleido fails."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        
        # Set dark theme styles to match our UI
        plt.style.use('dark_background')
        fig, ax = plt.subplots(figsize=(9, 5), dpi=100)
        fig.patch.set_facecolor('#1a1a2e')
        ax.set_facecolor('#16213e')
        
        # Custom vibrant colors
        colors = ['#7c3aed', '#a855f7', '#2563eb', '#3b82f6', '#10b981', '#f59e0b', '#ef4444']
        
        x_data = df[x_col].tolist() if x_col in df.columns else []
        y_data = df[y_col].tolist() if y_col in df.columns else []
        
        # Convert numeric y values to float, handling None/NaN
        y_data_numeric = []
        for val in y_data:
            try:
                y_data_numeric.append(float(val) if val is not None else 0.0)
            except (ValueError, TypeError):
                y_data_numeric.append(0.0)
                
        # Make x labels string formatted
        x_data_str = [str(val) for val in x_data]
        
        if chart_type == "bar":
            bars = ax.bar(x_data_str, y_data_numeric, color=colors[:min(len(x_data_str), len(colors))])
            # Add value labels on top of bars
            for bar in bars:
                height = bar.get_height()
                ax.annotate(f'{height:.2f}' if isinstance(height, float) else f'{height}',
                            xy=(bar.get_x() + bar.get_width() / 2, height),
                            xytext=(0, 3),  # 3 points vertical offset
                            textcoords="offset points",
                            ha='center', va='bottom', fontsize=8, color='#e0e0e0')
        elif chart_type == "line":
            ax.plot(x_data_str, y_data_numeric, marker='o', linewidth=2.5, color='#a855f7', markerfacecolor='#e0e0e0')
            ax.grid(True, linestyle='--', alpha=0.3, color='#4a4a6e')
        elif chart_type == "pie":
            ax.pie(y_data_numeric, labels=x_data_str, autopct='%1.1f%%', 
                   colors=colors[:min(len(y_data_numeric), len(colors))],
                   wedgeprops=dict(width=0.4, edgecolor='#1a1a2e'))
        elif chart_type == "scatter":
            ax.scatter(x_data_str, y_data_numeric, s=100, color='#7c3aed', alpha=0.8, edgecolors='#e0e0e0')
            ax.grid(True, linestyle='--', alpha=0.3, color='#4a4a6e')
            
        ax.set_title(title, fontsize=14, pad=15, color='#a855f7', weight='bold')
        if chart_type != "pie":
            ax.set_xlabel(x_col, color='#e0e0e0', labelpad=10)
            ax.set_ylabel(y_col, color='#e0e0e0', labelpad=10)
            ax.tick_params(colors='#e0e0e0')
            plt.xticks(rotation=15, ha='right')
            
        plt.tight_layout()
        
        # Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png', facecolor=fig.get_facecolor(), edgecolor='none', bbox_inches='tight')
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode('utf-8')
    except Exception as e:
        raise RuntimeError(f"Matplotlib fallback failed: {str(e)}")


@tool
def generate_chart(chart_spec_json: str) -> str:
    """
    Generate a data visualization chart and return it as a base64-encoded PNG.

    Input: a JSON string with these keys:
      - chart_type (str): 'bar' | 'line' | 'pie' | 'scatter'
      - data (dict):  {"columns": [...], "rows": [[...], ...]}  — from execute_query
      - x_column (str): column name for the x-axis (or labels for pie)
      - y_column (str): column name for the y-axis (or values for pie)
      - title (str, optional): chart title
      - color_column (str, optional): column used for color grouping

    Output: JSON string with keys:
      - "image_base64": base64 PNG string
      - "chart_type": the type of chart generated
      - "title": chart title
    """
    try:
        import plotly.graph_objects as go
        import plotly.express as px
    except ImportError:
        return json.dumps({"error": "plotly is not installed. Run: pip install plotly"})

    try:
        spec = json.loads(chart_spec_json)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid JSON spec: {e}"})

    chart_type  = spec.get("chart_type", "bar").lower()
    raw_data    = spec.get("data", {})
    x_col       = spec.get("x_column", "")
    y_col       = spec.get("y_column", "")
    title       = spec.get("title", f"{chart_type.capitalize()} Chart")
    color_col   = spec.get("color_column")

    # Convert rows/columns to a simple dict-of-lists for Plotly Express
    columns = raw_data.get("columns", [])
    rows    = raw_data.get("rows", [])

    if not columns or not rows:
        return json.dumps({"error": "Data is empty. Ensure execute_query returned rows."})

    import pandas as pd
    df = pd.DataFrame(rows, columns=columns)

    # Coerce y_col to numeric if possible
    if y_col in df.columns:
        df[y_col] = pd.to_numeric(df[y_col], errors="coerce")

    try:
        layout_kwargs = dict(
            title=title,
            paper_bgcolor="#1a1a2e",
            plot_bgcolor="#16213e",
            font=dict(color="#e0e0e0", family="Inter, sans-serif"),
            title_font=dict(size=20, color="#a855f7"),
        )

        if chart_type == "bar":
            fig = px.bar(df, x=x_col, y=y_col, color=color_col, title=title,
                         color_discrete_sequence=px.colors.qualitative.Vivid)
        elif chart_type == "line":
            fig = px.line(df, x=x_col, y=y_col, color=color_col, title=title,
                          markers=True,
                          color_discrete_sequence=px.colors.qualitative.Vivid)
        elif chart_type == "pie":
            fig = px.pie(df, names=x_col, values=y_col, title=title,
                         color_discrete_sequence=px.colors.qualitative.Vivid,
                         hole=0.35)
        elif chart_type == "scatter":
            fig = px.scatter(df, x=x_col, y=y_col, color=color_col, title=title,
                             size_max=15,
                             color_discrete_sequence=px.colors.qualitative.Vivid)
        else:
            return json.dumps({"error": f"Unknown chart_type '{chart_type}'. Use: bar, line, pie, scatter."})

        fig.update_layout(**layout_kwargs)
        
        try:
            image_b64 = _plotly_to_base64(fig)
        except Exception as plotly_err:
            # Fallback to matplotlib if plotly rendering fails (e.g. kaleido missing)
            image_b64 = _matplotlib_fallback(chart_type, df, x_col, y_col, title)

        return json.dumps({
            "image_base64": image_b64,
            "chart_type": chart_type,
            "title": title,
        })

    except Exception as e:
        return json.dumps({"error": f"Chart generation failed: {str(e)}"})

    except Exception as e:
        return json.dumps({"error": f"Chart generation failed: {str(e)}"})


# ── Mermaid flowchart generator ───────────────────────────────────────────────

@tool
def generate_flowchart(flowchart_spec_json: str) -> str:
    """
    Generate a flowchart or ER diagram using Mermaid.js syntax.

    Input: a JSON string with these keys:
      - diagram_type (str): 'er' | 'flowchart' | 'sequence' | 'classDiagram'
      - description (str): natural-language description of what to diagram,
                           OR a raw Mermaid DSL string if it starts with a Mermaid keyword
      - title (str, optional): diagram title

    Output: JSON string with keys:
      - "mermaid_code": the Mermaid DSL string (for client-side rendering)
      - "diagram_type": diagram type
      - "title": title
    """
    try:
        spec = json.loads(flowchart_spec_json)
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid JSON spec: {e}"})

    diagram_type = spec.get("diagram_type", "flowchart").lower()
    description  = spec.get("description", "")
    title        = spec.get("title", "Diagram")

    # If the description already looks like Mermaid DSL, return it directly
    mermaid_keywords = ["erDiagram", "flowchart", "graph ", "sequenceDiagram",
                        "classDiagram", "stateDiagram", "gantt", "pie "]
    if any(description.strip().startswith(kw) for kw in mermaid_keywords):
        return json.dumps({
            "mermaid_code": description.strip(),
            "diagram_type": diagram_type,
            "title": title,
        })

    # Auto-generate standard diagrams
    if diagram_type == "er":
        mermaid_code = _generate_er_diagram()
    elif diagram_type == "flowchart":
        mermaid_code = _generate_order_flowchart()
    elif diagram_type == "sequence":
        mermaid_code = _generate_sequence_diagram()
    else:
        # Generic flowchart
        mermaid_code = _generate_order_flowchart()

    return json.dumps({
        "mermaid_code": mermaid_code,
        "diagram_type": diagram_type,
        "title": title,
    })


def _generate_er_diagram() -> str:
    return """\
erDiagram
    CUSTOMERS {
        int customer_id PK
        string first_name
        string last_name
        string email
        string city
        string state
        string country
        datetime created_at
    }
    PRODUCTS {
        int product_id PK
        string product_name
        string category
        float price
        float cost
        int stock_quantity
        datetime created_at
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        datetime order_date
        float total_amount
        string status
        string shipping_address
    }
    ORDER_ITEMS {
        int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        float price
    }
    INVENTORY {
        int inventory_id PK
        int product_id FK
        int quantity
        datetime last_updated
    }

    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "included in"
    PRODUCTS ||--|| INVENTORY : "tracked in"
"""


def _generate_order_flowchart() -> str:
    return """\
flowchart TD
    A([🛒 Customer Browses Products]) --> B[Add to Cart]
    B --> C{Cart Review}
    C -->|Continue Shopping| A
    C -->|Proceed| D[Enter Shipping Details]
    D --> E[Select Payment Method]
    E --> F{Payment Validation}
    F -->|Failed| G([❌ Payment Error])
    F -->|Success| H[Order Created\nStatus: Pending]
    H --> I[Inventory Reserved]
    I --> J[Warehouse Picks & Packs]
    J --> K[Shipped\nStatus: Shipped]
    K --> L{Delivery}
    L -->|Delivered| M([✅ Order Complete\nStatus: Delivered])
    L -->|Failed| N[Retry Delivery]
    N --> L

    style A fill:#7c3aed,color:#fff
    style M fill:#059669,color:#fff
    style G fill:#dc2626,color:#fff
    style H fill:#2563eb,color:#fff
"""


def _generate_sequence_diagram() -> str:
    return """\
sequenceDiagram
    actor Customer
    participant Frontend
    participant API as FastAPI Backend
    participant Agent as LangChain Agent
    participant DB as SQLite Database

    Customer->>Frontend: Types natural language query
    Frontend->>API: POST /api/chat {message}
    API->>Agent: invoke(message, session_memory)
    Agent->>DB: get_schema()
    DB-->>Agent: Table definitions
    Agent->>Agent: Generate SQL query
    Agent->>DB: execute_query(SQL)
    DB-->>Agent: Result rows
    Agent->>Agent: generate_chart / explain_data
    Agent-->>API: Final response + visualization
    API-->>Frontend: {message, chart_base64, mermaid_code}
    Frontend-->>Customer: Renders chat bubble + embedded chart
"""
