import os
import pandas as pd
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from dash import Dash, dcc, html, Input, Output, no_update
import plotly.express as px

MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "iot_db")
COLL_NAME = os.getenv("COLLECTION_NAME", "temperature_ts")

# ---------- Data access helpers ----------
def get_collection():
    client = MongoClient(MONGO_URL)
    return client[DB_NAME][COLL_NAME]

def ensure_indexes(coll):
    try:
        coll.create_index("sensor_id")
        coll.create_index("timestamp")
    except PyMongoError:
        pass

def query_data(window: str):
    """
    window in {"15m","1h","24h","all"} -> returns pandas DataFrame
    """
    coll = get_collection()
    ensure_indexes(coll)

    # compute time filter
    now = datetime.now(timezone.utc)
    if window == "15m":
        start = now - timedelta(minutes=15)
    elif window == "1h":
        start = now - timedelta(hours=1)
    elif window == "24h":
        start = now - timedelta(hours=24)
    else:
        start = None

    query = {}
    if start:
        query["timestamp"] = {"$gte": start}

    cursor = coll.find(query, {"_id": 0, "timestamp": 1, "sensor_id": 1, "temperature": 1}).sort("timestamp", 1)
    df = pd.DataFrame(list(cursor))
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df

# ---------- Dash UI ----------
app = Dash(__name__)
app.title = "IoT Sensors • Real-time Dashboard"

app.layout = html.Div(
    style={"maxWidth": "1100px", "margin": "0 auto", "fontFamily": "system-ui, -apple-system, Segoe UI, Roboto, sans-serif"},
    children=[
        html.H2("IoT Temperature — Real-time Dashboard", style={"marginTop": "18px"}),
        html.Div(
            style={"display": "flex", "gap": "12px", "alignItems": "center", "flexWrap": "wrap"},
            children=[
                html.Div([
                    html.Label("Time range"),
                    dcc.Dropdown(
                        id="range-dropdown",
                        options=[
                            {"label": "Last 15 min", "value": "15m"},
                            {"label": "Last 1 hour", "value": "1h"},
                            {"label": "Last 24 hours", "value": "24h"},
                            {"label": "All data", "value": "all"},
                        ],
                        value="15m",
                        clearable=False,
                        style={"minWidth": "180px"}
                    ),
                ]),
                html.Div(id="meta", style={"opacity": 0.7}),
            ],
        ),
        dcc.Graph(id="live-chart", style={"height": "520px", "marginTop": "8px"}),
        dcc.Interval(id="refresh", interval=2000, n_intervals=0),  # 2s
    ]
)

# ---------- Callbacks ----------
@app.callback(
    Output("live-chart", "figure"),
    Output("meta", "children"),
    Input("refresh", "n_intervals"),
    Input("range-dropdown", "value"),
    prevent_initial_call=False,
)
def update_chart(_, window):
    df = query_data(window)
    if df.empty:
        fig = px.line(title="Waiting for data…")
        return fig, "No data yet."

    fig = px.line(
        df,
        x="timestamp",
        y="temperature",
        color="sensor_id",
        markers=False,
        title=f"Temperature over time ({window})",
        labels={"timestamp": "Time (UTC)", "temperature": "°C", "sensor_id": "Sensor"},
    )
    fig.update_layout(
        template="plotly_white",
        legend_title_text="",
        margin=dict(l=40, r=20, t=60, b=40),
        hovermode="x unified",
    )
    fig.update_traces(line=dict(width=2))
    meta = f"{len(df['sensor_id'].unique())} sensors • {len(df)} points"
    return fig, meta

if __name__ == "__main__":
    # Helpful for local dev
    app.run_server(host="0.0.0.0", port=8050, debug=False)
