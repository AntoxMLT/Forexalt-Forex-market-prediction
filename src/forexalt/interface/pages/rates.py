from datetime import timedelta

import pandas as pd
import streamlit as st

from forexalt.analysis.trend_plot import (
    plot_exchange_rate,
    plot_macro_group,
    plot_stationary_spread,
)
from forexalt.interface.assets.export_utlis import register_figure


def render_rates(df: pd.DataFrame) -> None:
    """
    Render the 'Rates' page.

    Shows:
    - EUR/USD time series with moving average.
    - US unemployment rate.
    - US–EU 10Y yield spread with a stationarity view.
    """
    st.markdown(
        '<div class="fx-hero"><h1>📊 Exchange Rate (EUR/USD)</h1>'
        "<p>Explore the price of 1 EUR in US dollars with moving averages and markers.</p>",
        unsafe_allow_html=True,
    )

    if df.empty:
        st.warning("No data available.")
        return

    min_d = df["date"].min().to_pydatetime()
    max_d = df["date"].max().to_pydatetime()
    default_range = st.session_state.get("rates_period", (min_d, max_d))

    col_start, col_end = st.columns(2)

    with col_start:
        d1 = st.date_input(
            "Start date",
            value=default_range[0].date(),
            min_value=min_d.date(),
            max_value=max_d.date(),
            key="rates_start_date",
        )

    with col_end:
        d2 = st.date_input(
            "End date",
            value=default_range[1].date(),
            min_value=min_d.date(),
            max_value=max_d.date(),
            key="rates_end_date",
        )
    d1 = pd.to_datetime(d1)
    d2 = pd.to_datetime(d2)


    if (d1, d2) != default_range:
        st.session_state["rates_period"] = (d1, d2)

    mask = (df["date"] >= d1) & (df["date"] <= d2)
    subset = df.loc[mask, ["date", "EURUSD"]].dropna()

    if subset.empty:
        st.warning("No EURUSD data available for the selected period.")
        return

    fig = plot_exchange_rate(subset, "EURUSD", ma_window=30)
    ymin = float(subset["EURUSD"].min())
    ymax = float(subset["EURUSD"].max())
    span = max(ymax - ymin, 1e-6)

    fig.update_layout(height=650, margin=dict(l=40, r=20, t=90, b=60))
    fig.update_yaxes(
        range=[ymin - 0.02 * span, ymax + 0.10 * span],
        automargin=True,
    )

    for tr in getattr(fig, "data", []):
        if getattr(tr, "type", "") == "scatter":
            tr.update(cliponaxis=False)

    st.plotly_chart(fig, use_container_width=True)

    register_figure(
        fig_id="rates_eurusd",
        title="EUR/USD avec moyenne mobile 30 jours",
        fig=fig,
    )

    col1, col2 = st.columns(2)
    H = 380

    with col1:
        df_u = df.loc[mask, ["date", "US_u"]].dropna()
        if df_u.empty:
            st.info("No unemployment data for the selected period.")
        else:
            fig_u = plot_macro_group(df_u, ["US_u"], "US Unemployment Rate")
            fig_u.update_layout(
                height=H,
                margin=dict(l=40, r=20, t=60, b=50),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                ),
            )
            st.plotly_chart(fig_u, use_container_width=True)
            register_figure(
                fig_id="rates_us_unemployment",
                title="Taux de chômage US",
                fig=fig_u,
            )

    with col2:
        df_sp = df.loc[mask, ["date", "US_TY10", "EU_TY10"]].dropna()
        if df_sp.empty:
            st.info("No 10Y yield data for the selected period.")
        else:
            fig_sp = plot_stationary_spread(
                df_sp,
                us_col="US_TY10",
                eu_col="EU_TY10",
                ma_window=200,
            )
            fig_sp.update_layout(
                height=H,
                margin=dict(l=40, r=20, t=60, b=50),
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.02,
                    xanchor="right",
                    x=1,
                ),
            )
            st.plotly_chart(fig_sp, use_container_width=True)
            register_figure(
                fig_id="rates_yield_spread",
                title="Spread 10Y US–EU avec MA 200",
                fig=fig_sp,
            )
