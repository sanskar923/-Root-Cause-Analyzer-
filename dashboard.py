"""Streamlit analytics dashboard for AI Incident Root Cause Analyzer."""

from datetime import UTC, datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from app.services.incident_store import IncidentStore

st.set_page_config(
    page_title="SRE Incident Analytics",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state="expanded",
)

store = IncidentStore()
analytics = store.get_analytics()
incidents = store.list_all(limit=200)

st.title("AI Incident Root Cause Analyzer - Enterprise Dashboard")
st.caption("Real-time incident intelligence, financial impact tracking, and AI diagnosis metrics")

if not incidents:
    st.info(
        "No incidents recorded yet. Start the API server and run:\n\n"
        "`python simulate_advanced_alert.py`"
    )
    st.stop()

df_incidents = pd.DataFrame(incidents)

with st.sidebar:
    st.header("Filters")
    services = (
        sorted(df_incidents["service_name"].dropna().unique().tolist())
        if not df_incidents.empty and "service_name" in df_incidents
        else []
    )
    selected_service = st.selectbox("Service", ["All"] + services)
    st.divider()
    st.markdown(
        f"**Last refreshed:** {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}"
    )
    if st.button("Refresh Data"):
        st.rerun()

if selected_service != "All":
    df_visible = df_incidents[df_incidents["service_name"] == selected_service].copy()
else:
    df_visible = df_incidents.copy()

total_incidents = len(df_visible)
total_loss = float(df_visible.get("estimated_loss_usd", pd.Series(dtype=float)).sum())
revenue_saved = float(
    (
        df_visible.get("estimated_loss_usd", pd.Series(dtype=float))
        * (df_visible.get("ai_accuracy_score", pd.Series(dtype=float)) / 100.0)
    ).sum()
)
avg_accuracy = float(df_visible.get("ai_accuracy_score", pd.Series(dtype=float)).mean() or 0)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Incidents", total_incidents)
col2.metric("Total Est. Financial Loss", f"${total_loss:,.0f}")
col3.metric("Revenue Protected", f"${revenue_saved:,.0f}")
col4.metric("Avg AI Diagnosis Accuracy", f"{avg_accuracy:.1f}%")

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("Financial Cost Impact by Service")
    if not df_visible.empty:
        df_service_loss = (
            df_visible.groupby("service_name", as_index=False)
            .agg(total_loss_usd=("estimated_loss_usd", "sum"))
            .sort_values("total_loss_usd", ascending=False)
        )
        fig_bar = px.bar(
            df_service_loss,
            x="service_name",
            y="total_loss_usd",
            color="service_name",
            title="Estimated Loss (USD) per Service",
            labels={"service_name": "Service", "total_loss_usd": "Loss (USD)"},
            color_discrete_sequence=px.colors.qualitative.Safe,
        )
        fig_bar.update_layout(showlegend=False)
        st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.write("No service breakdown available for the selected filter.")

with right:
    st.subheader("Incident Volume by Service")
    if not df_visible.empty:
        df_service_count = (
            df_visible.groupby("service_name", as_index=False)
            .agg(incident_count=("incident_id", "count"))
            .sort_values("incident_count", ascending=False)
        )
        fig_pie = px.pie(
            df_service_count,
            names="service_name",
            values="incident_count",
            title="Incidents by Service",
            hole=0.4,
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        st.plotly_chart(fig_pie, use_container_width=True)

st.subheader("Downtime vs Financial Loss Trend")
if not df_visible.empty:
    df_visible["created_at"] = pd.to_datetime(df_visible["created_at"], errors="coerce")
    df_visible = df_visible.sort_values("created_at")
    fig_scatter = px.scatter(
        df_visible,
        x="downtime_minutes",
        y="estimated_loss_usd",
        color="service_name",
        size="ai_accuracy_score",
        hover_data=["incident_id", "severity", "culprit_commit"],
        title="Downtime Duration vs Estimated Financial Loss",
        labels={
            "downtime_minutes": "Downtime (minutes)",
            "estimated_loss_usd": "Estimated Loss (USD)",
        },
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    st.plotly_chart(fig_scatter, use_container_width=True)

st.subheader("AI Accuracy Score Over Time")
if not df_visible.empty and "created_at" in df_visible.columns:
    fig_line = px.line(
        df_visible,
        x="created_at",
        y="ai_accuracy_score",
        color="service_name",
        markers=True,
        title="AI Diagnosis Accuracy by Incident",
        labels={"ai_accuracy_score": "Accuracy (%)", "created_at": "Date"},
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    st.plotly_chart(fig_line, use_container_width=True)

st.divider()
st.subheader("Incident History")

display_cols = [
    "incident_id",
    "title",
    "service_name",
    "severity",
    "downtime_minutes",
    "estimated_loss_usd",
    "ai_accuracy_score",
    "culprit_commit",
    "created_at",
]
available_cols = [col for col in display_cols if col in df_visible.columns]
st.dataframe(
    df_visible[available_cols].rename(
        columns={
            "incident_id": "Incident ID",
            "title": "Title",
            "service_name": "Service",
            "severity": "Severity",
            "downtime_minutes": "Downtime (min)",
            "estimated_loss_usd": "Est. Loss ($)",
            "ai_accuracy_score": "AI Accuracy (%)",
            "culprit_commit": "Culprit Commit",
            "created_at": "Recorded At",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

with st.expander("View Latest Full AI Report"):
    latest = df_visible.iloc[0].to_dict() if not df_visible.empty else incidents[0]
    st.markdown(f"**{latest.get('incident_id', 'unknown')}** - {latest.get('title', '')}")
    st.markdown(latest.get("report_markdown", "No report stored."))

with st.sidebar:
    if selected_service != "All":
        st.metric("Filtered Incidents", total_incidents)
        st.metric("Filtered Loss", f"${total_loss:,.0f}")
    st.caption(
        "API analytics totals: "
        f"{analytics.get('total_incidents', 0)} incidents, "
        f"${analytics.get('total_revenue_saved_usd', 0):,.0f} protected."
    )
