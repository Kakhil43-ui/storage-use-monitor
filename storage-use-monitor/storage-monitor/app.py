"""
Storage Use Monitor (Streamlit)
Shows drive usage, breaks down a folder (types, large, old and duplicate files)
and forecasts when a drive will fill up. Read-only: it never deletes or changes scanned files.
Run: streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import generate_data as gen
import monitor as m

DATA = gen.BASE
DEMO = DATA / "demo_folder"
MINE = DATA / "my_history.csv"

st.set_page_config(page_title="Storage Use Monitor", page_icon="💽", layout="wide")

# First run: create sample data if it is missing
DATA.mkdir(exist_ok=True)
if not (DATA / "sample_history.csv").exists():
    gen.make_history()
if not DEMO.exists():
    gen.make_folder()

st.title("Storage use monitor")

with st.sidebar:
    folder = st.text_input("Folder to scan", str(DEMO))
    stale = st.slider("Count a file as old after (days)", 30, 730, 180)
    alert = st.slider("Warn when the drive is this full (%)", 50, 99, 85)
if not Path(folder).is_dir():
    st.error("That folder does not exist. Enter a full folder path in the sidebar.")
    st.stop()

# The signature element: one capacity bar for the drive that holds the folder
u = m.disk_stats(folder)
pct = u.used / u.total * 100
color = "#c2362b" if pct >= alert else "#0f766e"
st.markdown(
    f"""<div style="height:44px;border:2px solid {color};border-radius:4px">
    <div style="height:100%;width:{pct:.1f}%;background:{color}"></div></div>
    <p style="font-size:1.25rem"><b>{pct:.1f}% full.</b> {m.human(u.used)} used of
    {m.human(u.total)}, {m.human(u.free)} free.</p>""", unsafe_allow_html=True)
if pct >= alert:
    st.warning("This drive is above your warning level.")

files_tab, trend_tab = st.tabs(["Folder contents", "Trend and forecast"])

with files_tab:
    df = m.scan(folder)
    if df.empty:
        st.info("No readable files here. Choose another folder.")
    else:
        dup = m.duplicates(df)
        extra = dup.bytes.sum() - dup.drop_duplicates("hash").bytes.sum()
        a, b, c = st.columns(3)
        a.metric("Files", f"{len(df):,}")
        b.metric("Folder size", m.human(df.bytes.sum()))
        c.metric("Space held by extra copies", m.human(extra))
        if len(df) == 50_000:
            st.caption("Stopped at 50,000 files. Scan a smaller folder for complete totals.")

        types = df.groupby("type", as_index=False).bytes.sum().nlargest(10, "bytes")
        types["MB"] = types.bytes / 1024**2
        st.plotly_chart(px.bar(types, x="MB", y="type", orientation="h",
                               title="Space by file type", color_discrete_sequence=["#0f766e"]))

        def table(title, data):
            st.subheader(title)
            if data.empty:
                st.caption("None found.")
                return
            out = data.assign(size=data.bytes.map(m.human))[["path", "size", "age_days"]]
            st.dataframe(out, hide_index=True)

        table("Largest files", df.nlargest(10, "bytes"))
        table("Old files", df[df.age_days >= stale].nlargest(50, "bytes"))
        table("Duplicate files", dup)
        st.download_button("Download scan as CSV", df.to_csv(index=False), "scan.csv")

with trend_tab:
    source = st.radio("History", ["Sample data", "My recorded readings", "Upload CSV"], horizontal=True)
    if st.button("Record today's reading"):
        m.record_snapshot(MINE, folder)
        st.success("Reading saved to My recorded readings.")
    if source == "Upload CSV":
        src = st.file_uploader("CSV with columns date, used_gb, total_gb", type="csv")
    else:
        src = DATA / "sample_history.csv" if source == "Sample data" else MINE
    if src is None or (isinstance(src, Path) and not src.exists()):
        st.info("No readings yet. Record one, upload a file, or pick Sample data.")
        st.stop()
    try:
        hist = pd.read_csv(src, parse_dates=["date"])[["date", "used_gb", "total_gb"]]
        hist = hist.dropna().sort_values("date").drop_duplicates("date", keep="last")
        hist["date"] = pd.to_datetime(hist.date)
    except (ValueError, KeyError):
        st.error("Could not read that file. It needs the columns date, used_gb and total_gb.")
        st.stop()
    if len(hist) < 7:
        st.info(f"{len(hist)} day(s) recorded. A forecast needs at least 7.")
        st.stop()

    window = st.slider("Days used for the trend", 7, 180, 60)
    slope, days_left = m.forecast(hist, window)
    odd = m.anomalies(hist)
    a, b, c = st.columns(3)
    a.metric("Growth per day", f"{slope:.2f} GB")
    b.metric("Days until full", "Not growing" if days_left is None else f"{days_left:,.0f}")
    c.metric("Unusual jumps", len(odd))

    last = hist.iloc[-1]
    fig = go.Figure(go.Scatter(x=hist.date, y=hist.used_gb, name="Used", line_color="#0f766e"))
    fig.add_scatter(x=odd.date, y=odd.used_gb, mode="markers", name="Unusual jump",
                    marker=dict(color="#c2362b", size=11))
    if slope > 0:
        ahead = pd.date_range(last.date, periods=91)
        fig.add_scatter(x=ahead, name="Forecast (90 days)", line=dict(dash="dash", color="#b7791f"),
                        y=[min(last.used_gb + slope * i, last.total_gb) for i in range(91)])
    fig.add_hline(y=last.total_gb, line_dash="dot", annotation_text="Capacity")
    fig.update_layout(yaxis_title="GB")
    st.plotly_chart(fig)
