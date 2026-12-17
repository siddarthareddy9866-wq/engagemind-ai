"""Plotly charts. Colours are a colour-blind-validated set and follow the entity."""
import pandas as pd
import plotly.express as px
import streamlit as st

PLATFORM_COLORS = {"Instagram": "#257de0", "LinkedIn": "#f47230"}
ACCENT = "#257de0"
CONFIG = {"displayModeBar": False}


def _show(fig, height: int = 310) -> None:
    fig.update_layout(height=height, margin=dict(l=44, r=16, t=44, b=30), paper_bgcolor="white",
                      plot_bgcolor="white", font=dict(family="Plus Jakarta Sans, Segoe UI", color="#3c405c", size=12),
                      legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom", title=None),
                      title=dict(x=0.02, font=dict(size=14, color="#171a2b")))
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor="#eceef6", zeroline=False)
    st.plotly_chart(fig, width="stretch", config=CONFIG, theme=None)


def trend(df: pd.DataFrame) -> None:
    data = df.dropna(subset=["rate"]).sort_values("posted_date")
    fig = px.line(data, x="posted_date", y="rate", color="platform", markers=True,
                  color_discrete_map=PLATFORM_COLORS, title="Engagement rate over time (%)",
                  hover_data=["topic", "content_format"])
    fig.update_traces(line_width=2, marker_size=8)
    fig.update_yaxes(title=None, rangemode="tozero")
    _show(fig)


def rate_bars(table: pd.DataFrame, column: str, title: str) -> None:
    colors = PLATFORM_COLORS if column == "platform" else None
    fig = px.bar(table, x=column, y="avg_rate", title=title, text="avg_rate", hover_data=["posts"],
                 color=column if colors else None, color_discrete_map=colors)
    if not colors:
        fig.update_traces(marker_color=ACCENT)
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(showlegend=False, bargap=0.45, barcornerradius=4)
    fig.update_yaxes(title=None, rangemode="tozero")
    _show(fig)


def totals_over_time(df: pd.DataFrame) -> None:
    weekly = (df.set_index("posted_date")[["likes", "comments", "shares"]]
              .resample("W").sum().reset_index().melt("posted_date", var_name="metric", value_name="total"))
    fig = px.line(weekly, x="posted_date", y="total", facet_col="metric", title="Weekly likes, comments and shares")
    fig.update_traces(line_color=ACCENT, line_width=2)
    fig.update_yaxes(matches=None, showticklabels=True, title=None)
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1].title()))
    fig.update_xaxes(title=None)
    _show(fig, 280)


def reach_impressions(df: pd.DataFrame) -> None:
    weekly = (df.set_index("posted_date")[["reach", "impressions"]].resample("W").sum()
              .reset_index().melt("posted_date", var_name="metric", value_name="total"))
    fig = px.line(weekly, x="posted_date", y="total", color="metric", title="Weekly reach and impressions",
                  color_discrete_map={"reach": "#257de0", "impressions": "#f47230"})
    fig.update_traces(line_width=2)
    fig.update_yaxes(title=None, rangemode="tozero")
    _show(fig)


def domain_heatmap(table: pd.DataFrame) -> None:
    """table: rows = industry, columns = format, values = mean rate."""
    fig = px.imshow(table, text_auto=".1f", aspect="auto", title="Mean engagement rate (%) by domain and format",
                    color_continuous_scale=[[0, "#eaf2fd"], [1, "#1c64b8"]])
    fig.update_traces(xgap=2, ygap=2)
    fig.update_layout(coloraxis_showscale=False)
    fig.update_yaxes(title=None)
    _show(fig)


def memory_growth(data: pd.DataFrame) -> None:
    fig = px.line(data, x="step", y="experiences", markers=True, line_shape="hv",
                  title="Experiences held in Hindsight, after each successful write")
    fig.update_traces(line_color=ACCENT, marker_size=8)
    fig.update_yaxes(title=None, rangemode="tozero")
    _show(fig, 260)
