"""Streamlit dashboard entry point.

Reads the deterministic replay JSONL and renders the four AXIOM-W
sections (Overview / Tyres / Aero / Range) using matplotlib so we don't
add Plotly as a dependency. Refreshes via Streamlit's auto-rerun every
2 seconds when ``?live=1`` is set.

This is the "engineering view" the IP-committee demo walks; the React
app under ``frontend/`` is the driver-facing UI.
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from axiom_w import __version__
from axiom_w.telemetry.schema import (
    AeroSnapshot,
    Corner,
    RangeSnapshot,
    TyreSnapshot,
)
from axiom_w.telemetry.supabase_writer import parse_replay_record, read_replay


REPLAY_PATH = Path(
    os.environ.get("AXIOM_W_REPLAY_PATH", "results/replay/wltc_90s.jsonl")
)


@st.cache_data(show_spinner=False)
def load_records(path: Path, mtime_ns: int) -> dict:
    """Load + bucket the replay JSONL by kind. mtime_ns is in the cache key
    so we re-read whenever the file changes."""
    del mtime_ns  # cache-bust signal only
    by_kind: dict[str, list] = {"tyre": [], "aero": [], "range": [], "heartbeat": []}
    if not path.exists():
        return by_kind
    for raw in read_replay(path):
        kind = raw["kind"]
        if kind in by_kind:
            by_kind[kind].append(parse_replay_record(raw))
    return by_kind


def to_dataframe(records: list, *, drop_cols: list[str] | None = None) -> pd.DataFrame:
    """Convert a list of pydantic models to a DataFrame."""
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame([r.model_dump(mode="json") for r in records])
    if drop_cols:
        df = df.drop(columns=[c for c in drop_cols if c in df.columns])
    return df


# ---------------------------------------------------------------------------
# Section renderers
# ---------------------------------------------------------------------------
def _kpi_card(col, label: str, value: str, sub: str | None = None) -> None:
    col.markdown(
        f"""
        <div style='padding:14px 16px;border:1px solid #334155;
                    background:#0f172a;border-radius:14px;'>
          <div style='font-size:11px;letter-spacing:0.1em;
                      text-transform:uppercase;color:#64748b;'>{label}</div>
          <div style='font-family:JetBrains Mono,monospace;font-size:28px;
                      color:#e2e8f0;margin-top:4px;'>{value}</div>
          {f"<div style='font-size:12px;color:#64748b;margin-top:4px;'>{sub}</div>" if sub else ""}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_overview(records: dict) -> None:
    st.subheader("Overview")
    tyres: list[TyreSnapshot] = records["tyre"]
    aeros: list[AeroSnapshot] = records["aero"]
    ranges: list[RangeSnapshot] = records["range"]

    last_aero = aeros[-1] if aeros else None
    last_range = ranges[-1] if ranges else None
    cum_wear_total = sum(t.wear_cum for t in tyres[-4:]) if tyres else 0.0

    c1, c2, c3 = st.columns(3)
    _kpi_card(
        c1,
        "Cum 4-corner wear",
        f"{cum_wear_total:6.2f} mg",
        sub="last 4 tyre messages",
    )
    if last_aero:
        cd_red = (last_aero.cd_baseline - last_aero.cd_predicted) * 1000
        _kpi_card(
            c2,
            "Cd reduction (counts)",
            f"{cd_red:+.2f}",
            sub=f"shutter {np.degrees(last_aero.shutter_angle):.0f}°",
        )
    else:
        _kpi_card(c2, "Cd reduction (counts)", "—")
    if last_range:
        _kpi_card(
            c3,
            "Range remaining (km)",
            f"{last_range.range_remaining_km:5.1f}",
            sub=f"band {last_range.range_band_low_km:.0f}–{last_range.range_band_high_km:.0f}",
        )
    else:
        _kpi_card(c3, "Range remaining (km)", "—")

    st.divider()
    if tyres:
        df = to_dataframe(tyres)
        df["t_s"] = df["cycle_t_s"]
        # Fz time series
        pivot = df.pivot_table(index="t_s", columns="corner", values="Fz", aggfunc="mean")
        st.markdown("##### Per-corner normal load (Fz, N)")
        st.line_chart(pivot)


def render_tyres(records: dict) -> None:
    st.subheader("Tyres")
    tyres: list[TyreSnapshot] = records["tyre"]
    if not tyres:
        st.info("No tyre messages yet — run `make replay` first.")
        return

    df = to_dataframe(tyres)
    df["t_s"] = df["cycle_t_s"]

    # 4-corner wear-cum at the latest tick.
    latest_per_corner: dict[str, TyreSnapshot] = {}
    for t in reversed(tyres):
        if t.corner.value not in latest_per_corner:
            latest_per_corner[t.corner.value] = t
        if len(latest_per_corner) == 4:
            break

    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1, 1)
    ax.set_aspect("equal")
    ax.axis("off")
    cmap = plt.cm.get_cmap("RdYlGn_r")
    max_wear = max((t.wear_cum for t in latest_per_corner.values()), default=1.0) or 1.0
    for cnr in (Corner.FL, Corner.FR, Corner.RL, Corner.RR):
        if cnr.value not in latest_per_corner:
            continue
        t = latest_per_corner[cnr.value]
        x = -0.5 if cnr.value.endswith("L") else 0.5
        y = 0.5 if cnr.value.startswith("F") else -0.5
        c = cmap(min(0.95, t.wear_cum / max_wear))
        ax.add_patch(plt.Rectangle((x - 0.25, y - 0.35), 0.5, 0.7, color=c, ec="#334155"))
        ax.text(x, y + 0.05, cnr.value, ha="center", va="center",
                fontsize=14, fontweight="bold", color="#0f172a")
        ax.text(x, y - 0.18, f"{t.wear_cum:5.2f} mg", ha="center", va="center",
                family="monospace", fontsize=11, color="#0f172a")
    fig.patch.set_facecolor("#0b1020")
    ax.set_facecolor("#0b1020")
    st.pyplot(fig, clear_figure=True)

    st.markdown("##### Cumulative wear over time per corner")
    pivot = df.pivot_table(index="t_s", columns="corner", values="wear_cum", aggfunc="last")
    st.line_chart(pivot)

    st.markdown("##### TWP PM10 rate (mg/s) per corner")
    pivot10 = df.pivot_table(index="t_s", columns="corner", values="twp_pm10_rate", aggfunc="last")
    st.line_chart(pivot10)

    with st.expander("Last per-corner snapshot"):
        rows = [t.model_dump(mode="json") for t in latest_per_corner.values()]
        st.dataframe(pd.DataFrame(rows))


def render_aero(records: dict) -> None:
    st.subheader("Aero")
    aeros: list[AeroSnapshot] = records["aero"]
    if not aeros:
        st.info("No aero messages yet.")
        return
    df = to_dataframe(aeros, drop_cols=["timestamp", "mpc_status"])
    df["t_s"] = df["cycle_t_s"]
    df["shutter_deg"] = np.degrees(df["shutter_angle"])

    last = aeros[-1]
    c1, c2, c3 = st.columns(3)
    _kpi_card(c1, "Shutter angle", f"{np.degrees(last.shutter_angle):4.1f}°")
    _kpi_card(c2, "Cd predicted", f"{last.cd_predicted:.4f}")
    _kpi_card(c3, "MPC solve P95", f"{df['mpc_solve_ms'].quantile(0.95):4.1f} ms")

    st.markdown("##### Shutter angle (°) over cycle time")
    st.line_chart(df.set_index("t_s")[["shutter_deg"]])
    st.markdown("##### Cd predicted vs baseline")
    st.line_chart(df.set_index("t_s")[["cd_predicted", "cd_baseline"]])
    st.markdown("##### MPC solve-time distribution (ms)")
    fig, ax = plt.subplots(figsize=(5.5, 3))
    ax.hist(df["mpc_solve_ms"], bins=30, color="#10b981", edgecolor="#0b1020")
    ax.axvline(50, color="#f43f5e", linestyle="--", label="50 ms target")
    ax.axvline(df["mpc_solve_ms"].quantile(0.95), color="#fde047", linestyle="--",
               label="P95 actual")
    ax.set_xlabel("solve time (ms)")
    ax.set_ylabel("ticks")
    ax.legend(frameon=False)
    fig.patch.set_facecolor("#0b1020")
    ax.set_facecolor("#0b1020")
    for s in ax.spines.values():
        s.set_color("#334155")
    ax.tick_params(colors="#cbd5e1")
    ax.xaxis.label.set_color("#cbd5e1")
    ax.yaxis.label.set_color("#cbd5e1")
    st.pyplot(fig, clear_figure=True)


def render_range(records: dict) -> None:
    st.subheader("Range")
    rs: list[RangeSnapshot] = records["range"]
    if not rs:
        st.info("No range messages yet.")
        return
    df = to_dataframe(rs)
    df["t_s"] = df["cycle_t_s"]

    last = rs[-1]
    c1, c2, c3 = st.columns(3)
    _kpi_card(c1, "Range remaining", f"{last.range_remaining_km:5.1f} km")
    _kpi_card(c2, "Mean Crr",
              f"{(last.crr_FL + last.crr_FR + last.crr_RL + last.crr_RR) / 4:.4f}")
    _kpi_card(c3, "Mass correction",
              f"{last.mass_correction_kg:+5.2f} kg")

    st.markdown("##### Range projection with EKF band")
    rng_df = df.set_index("t_s")[
        ["range_remaining_km", "range_band_low_km", "range_band_high_km"]
    ]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.fill_between(rng_df.index, rng_df["range_band_low_km"],
                    rng_df["range_band_high_km"], color="#10b981", alpha=0.20)
    ax.plot(rng_df.index, rng_df["range_remaining_km"], color="#10b981", lw=2)
    ax.set_xlabel("cycle time (s)")
    ax.set_ylabel("km remaining")
    fig.patch.set_facecolor("#0b1020")
    ax.set_facecolor("#0b1020")
    for s in ax.spines.values():
        s.set_color("#334155")
    ax.tick_params(colors="#cbd5e1")
    ax.xaxis.label.set_color("#cbd5e1")
    ax.yaxis.label.set_color("#cbd5e1")
    st.pyplot(fig, clear_figure=True)

    st.markdown("##### Per-tyre Crr")
    crr_df = df.set_index("t_s")[["crr_FL", "crr_FR", "crr_RL", "crr_RR"]]
    st.line_chart(crr_df)


# ---------------------------------------------------------------------------
# Main app
# ---------------------------------------------------------------------------
def main() -> None:
    st.set_page_config(
        page_title="AXIOM-W (engineering view)",
        page_icon="🛞",
        layout="wide",
    )
    st.markdown(
        """
        <style>
        .stApp { background: #0b1020; color: #e2e8f0; }
        .block-container { padding-top: 1.5rem; }
        .stMarkdown { color: #cbd5e1; }
        .stDataFrame, .stTable { background: #0f172a; }
        h1, h2, h3, h4 { color: #f1f5f9 !important; }
        section[data-testid="stSidebar"] { background: #0f172a; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.sidebar.markdown(
        f"### AXIOM-W\n"
        f"<div style='font-size:11px;color:#64748b;'>EV Wheel Intelligence · "
        f"engineering view · {__version__}</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown(f"**Replay path**\n\n`{REPLAY_PATH}`")

    if not REPLAY_PATH.exists():
        st.error(
            f"No replay JSONL at {REPLAY_PATH}.\n\n"
            f"Generate one with: `python -m axiom_w.cli.make_replay --cycle wltc "
            f"--vehicle 2020_tesla_model_3 --out {REPLAY_PATH}`"
        )
        return

    mtime = REPLAY_PATH.stat().st_mtime_ns
    st.sidebar.markdown(
        f"**Last modified**\n\n`{REPLAY_PATH.stat().st_mtime}`"
    )
    records = load_records(REPLAY_PATH, mtime)

    counts = {k: len(v) for k, v in records.items()}
    st.sidebar.markdown("**Loaded counts**")
    st.sidebar.json(counts)

    section = st.sidebar.radio(
        "Section", options=["Overview", "Tyres", "Aero", "Range"], index=0
    )

    if section == "Overview":
        render_overview(records)
    elif section == "Tyres":
        render_tyres(records)
    elif section == "Aero":
        render_aero(records)
    else:
        render_range(records)

    st.sidebar.divider()
    st.sidebar.markdown(
        "<div style='font-size:11px;color:#64748b;'>"
        "Patent-pending · Wheels India Limited"
        "</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
