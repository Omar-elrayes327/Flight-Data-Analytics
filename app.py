import os
import pandas as pd
import numpy as np
import altair as alt
import streamlit as st

st.set_page_config(
    page_title="U.S. Flight Delays & Cancellations (2019–2023)",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle professional styling
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stMetric"] {
        background-color: rgba(28, 131, 225, 0.06);
        border: 1px solid rgba(28, 131, 225, 0.18);
        border-radius: 10px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DATA_PATH = os.path.join(os.path.dirname(__file__), "flights_clean_sampled_45pct.csv")

CANCELLATION_LABELS = {
    "A": "Carrier (A)",
    "B": "Weather (B)",
    "C": "National Air System (C)",
    "D": "Security (D)",
}

DAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

MONTH_NAMES = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
    5: "May", 6: "Jun", 7: "Jul", 8: "Aug",
    9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}


@st.cache_data(show_spinner="Loading flight dataset...")
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["IS_DELAYED"] = df["ARR_DELAY"] > 15
    df["ROUTE"] = df["ORIGIN"].astype(str) + " → " + df["DEST"].astype(str)
    return df


def bar_chart_sorted(df: pd.DataFrame, x_col: str, y_col: str, x_title: str, y_title: str, color: str = "#1f77b4", height: int = 340):
    return (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, color=color)
        .encode(
            x=alt.X(x_col, title=x_title),
            y=alt.Y(y_col, sort="-x", title=y_title),
            tooltip=[
                alt.Tooltip(y_col, title=y_title),
                alt.Tooltip(x_col, title=x_title, format=",.2f"),
            ],
        )
        .properties(height=height)
    )


def main():
    st.title("✈️ U.S. Flight Delays, Cancellations & Performance (2019–2023)")
    st.caption(
        "Executive analytics dashboard examining operational, temporal, and carrier-level drivers of flight disruptions."
    )

    if not os.path.exists(DATA_PATH):
        st.error(f"Dataset not found at `{DATA_PATH}`.")
        st.stop()

    df = load_data(DATA_PATH)

    # Sidebar Filters
    st.sidebar.header("🔎 Global Filters")
    years = sorted(df["YEAR"].dropna().unique().tolist())
    selected_years = st.sidebar.multiselect("Year", years, default=years)

    airlines = sorted(df["AIRLINE"].dropna().unique().tolist())
    selected_airlines = st.sidebar.multiselect("Airline", airlines, default=airlines)

    dist_cats = sorted(df["FLIGHT_DISTANCE_CATEGORY"].dropna().unique().tolist())
    selected_dist = st.sidebar.multiselect("Distance Category", dist_cats, default=dist_cats)

    filtered = df[
        df["YEAR"].isin(selected_years)
        & df["AIRLINE"].isin(selected_airlines)
        & df["FLIGHT_DISTANCE_CATEGORY"].isin(selected_dist)
    ]

    if filtered.empty:
        st.warning("No flights match the selected filters. Adjust the sidebar filters.")
        st.stop()

    st.sidebar.divider()
    st.sidebar.metric("Filtered Sample Size", f"{len(filtered):,} flights")

    # Top KPIs
    total_flights = len(filtered)
    avg_arr_delay = filtered["ARR_DELAY"].mean()
    pct_delayed = filtered["IS_DELAYED"].mean() * 100
    cancel_rate = filtered["CANCELLED"].mean() * 100
    divert_rate = filtered["DIVERTED"].mean() * 100

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Flights", f"{total_flights:,}")
    c2.metric("Avg Arrival Delay", f"{avg_arr_delay:.2f} min")
    c3.metric("Delayed (>15 min)", f"{pct_delayed:.2f}%")
    c4.metric("Cancellation Rate", f"{cancel_rate:.2f}%")
    c5.metric("Diversion Rate", f"{divert_rate:.2f}%")

    st.divider()

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "1. Airlines (Q1)",
        "2. Temporal & Post-2020 (Q2, Q8)",
        "3. Airports, Routes & Taxi-Out (Q3, Q7)",
        "4. Delay Causes & Cancellations (Q4, Q5)",
        "5. Distance & Recovery (Q6, Q9)",
    ])

    # ---------------------------------------------------------
    # TAB 1: Q1 - Airlines
    # ---------------------------------------------------------
    with tab1:
        st.subheader("Q1: Airline Arrival Delays, Cancellation Rates & Variability")
        airline_stats = (
            filtered.groupby("AIRLINE", as_index=False)
            .agg(
                flights=("ARR_DELAY", "size"),
                avg_arr_delay=("ARR_DELAY", "mean"),
                std_arr_delay=("ARR_DELAY", "std"),
                cancel_rate=("CANCELLED", lambda s: s.mean() * 100),
            )
            .sort_values("avg_arr_delay", ascending=False)
        )

        worst_airline = airline_stats.iloc[0]
        highest_cancel = airline_stats.sort_values("cancel_rate", ascending=False).iloc[0]
        st.info(
            f"**Key Insight:** **{worst_airline['AIRLINE']}** has the highest average arrival delay "
            f"(**{worst_airline['avg_arr_delay']:.2f} min**, σ = {worst_airline['std_arr_delay']:.2f} min), "
            f"while **{highest_cancel['AIRLINE']}** has the highest cancellation rate (**{highest_cancel['cancel_rate']:.2f}%**)."
        )

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Average Arrival Delay (min) by Airline**")
            st.altair_chart(
                bar_chart_sorted(airline_stats, "avg_arr_delay:Q", "AIRLINE:N", "Avg Arrival Delay (min)", "Airline", "#1f77b4"),
                use_container_width=True,
            )
        with col_b:
            st.markdown("**Cancellation Rate (%) by Airline**")
            st.altair_chart(
                bar_chart_sorted(airline_stats, "cancel_rate:Q", "AIRLINE:N", "Cancellation Rate (%)", "Airline", "#d62728"),
                use_container_width=True,
            )

        st.markdown("**Arrival Delay Variability (Std Dev in min) by Airline**")
        st.altair_chart(
            bar_chart_sorted(airline_stats, "std_arr_delay:Q", "AIRLINE:N", "Std Dev (min)", "Airline", "#ff7f0e", height=320),
            use_container_width=True,
        )

        with st.expander("View Airline Summary Table & Export"):
            st.dataframe(
                airline_stats.style.format({
                    "flights": "{:,}",
                    "avg_arr_delay": "{:.2f}",
                    "std_arr_delay": "{:.2f}",
                    "cancel_rate": "{:.2f}%",
                }),
                use_container_width=True,
            )
            st.download_button(
                "Download Airline Stats (CSV)",
                airline_stats.to_csv(index=False).encode("utf-8"),
                "airline_performance.csv",
                "text/csv",
            )

    # ---------------------------------------------------------
    # TAB 2: Q2 & Q8 - Temporal Patterns & Pre/Post 2020
    # ---------------------------------------------------------
    with tab2:
        st.subheader("Q2: Flight Delays Across Months, Days of Week & Departure Hours")
        col_m, col_d = st.columns(2)

        with col_m:
            monthly = (
                filtered.groupby("MONTH", as_index=False)["ARR_DELAY"]
                .mean()
                .sort_values("MONTH")
            )
            monthly["MONTH_NAME"] = monthly["MONTH"].map(MONTH_NAMES)
            st.markdown("**Average Arrival Delay by Month**")
            chart_m = (
                alt.Chart(monthly)
                .mark_line(point=True, color="#1f77b4", strokeWidth=2.5)
                .encode(
                    x=alt.X("MONTH_NAME:N", sort=list(MONTH_NAMES.values()), title="Month"),
                    y=alt.Y("ARR_DELAY:Q", title="Avg Arrival Delay (min)"),
                    tooltip=["MONTH_NAME:N", alt.Tooltip("ARR_DELAY:Q", format=".2f")],
                )
                .properties(height=300)
            )
            st.altair_chart(chart_m, use_container_width=True)

        with col_d:
            daily = filtered.groupby("DAY_NAME", as_index=False)["ARR_DELAY"].mean()
            st.markdown("**Average Arrival Delay by Day of Week**")
            chart_d = (
                alt.Chart(daily)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#2ca02c")
                .encode(
                    x=alt.X("DAY_NAME:N", sort=DAY_ORDER, title="Day of Week"),
                    y=alt.Y("ARR_DELAY:Q", title="Avg Arrival Delay (min)"),
                    tooltip=["DAY_NAME:N", alt.Tooltip("ARR_DELAY:Q", format=".2f")],
                )
                .properties(height=300)
            )
            st.altair_chart(chart_d, use_container_width=True)

        hourly = (
            filtered.groupby("DEP_HOUR", as_index=False)["ARR_DELAY"]
            .mean()
            .sort_values("DEP_HOUR")
        )
        st.markdown("**Average Arrival Delay by Scheduled Departure Hour**")
        chart_h = (
            alt.Chart(hourly)
            .mark_area(line={"color": "#ff7f0e", "strokeWidth": 2.5}, color="rgba(255, 127, 14, 0.18)")
            .encode(
                x=alt.X("DEP_HOUR:O", title="Scheduled Departure Hour (0–23)"),
                y=alt.Y("ARR_DELAY:Q", title="Avg Arrival Delay (min)"),
                tooltip=["DEP_HOUR:O", alt.Tooltip("ARR_DELAY:Q", format=".2f")],
            )
            .properties(height=280)
        )
        st.altair_chart(chart_h, use_container_width=True)

        st.divider()
        st.subheader("Q8: Delayed Flight Proportion — 2019 vs. Post-2020 (Same Calendar Months)")
        if 2019 in filtered["YEAR"].values and any(y > 2020 for y in filtered["YEAR"].values):
            months_2019 = set(filtered.loc[filtered["YEAR"] == 2019, "MONTH"].unique())
            months_post = set(filtered.loc[filtered["YEAR"] > 2020, "MONTH"].unique())
            common_months = sorted(months_2019 & months_post)

            if common_months:
                comp = filtered[
                    filtered["MONTH"].isin(common_months)
                    & ((filtered["YEAR"] == 2019) | (filtered["YEAR"] > 2020))
                ].copy()
                comp["PERIOD"] = np.where(comp["YEAR"] == 2019, "2019", "Post-2020 (2021–2023)")
                period_summary = (
                    comp.groupby("PERIOD", as_index=False)
                    .agg(
                        flights=("IS_DELAYED", "size"),
                        delayed_pct=("IS_DELAYED", lambda s: s.mean() * 100),
                    )
                )
                st.caption(f"Comparing overlapping calendar months: {', '.join(MONTH_NAMES[m] for m in common_months)}")
                chart_p = (
                    alt.Chart(period_summary)
                    .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, width=60)
                    .encode(
                        x=alt.X("PERIOD:N", title="Period"),
                        y=alt.Y("delayed_pct:Q", title="Delayed Flights (%)"),
                        color=alt.Color("PERIOD:N", legend=None),
                        tooltip=["PERIOD:N", alt.Tooltip("flights:Q", format=","), alt.Tooltip("delayed_pct:Q", format=".2f")],
                    )
                    .properties(height=280)
                )
                st.altair_chart(chart_p, use_container_width=True)
            else:
                st.info("No overlapping calendar months between 2019 and Post-2020 in the current filter.")
        else:
            st.info("Select both 2019 and at least one year after 2020 in the sidebar to view Q8.")

    # ---------------------------------------------------------
    # TAB 3: Q3 & Q7 - Airports, Routes & Taxi-Out
    # ---------------------------------------------------------
    with tab3:
        st.subheader("Q3: Origin Airports & Routes with Highest Avg Arrival Delay (≥ 100 flights)")
        top_n = st.slider("Number of Top Airports / Routes to Display", min_value=5, max_value=25, value=15, step=5)
        min_flights = 100

        origin_stats = (
            filtered.groupby("ORIGIN", as_index=False)
            .agg(flights=("ARR_DELAY", "size"), avg_arr_delay=("ARR_DELAY", "mean"))
        )
        origin_stats = origin_stats[origin_stats["flights"] >= min_flights].sort_values(
            "avg_arr_delay", ascending=False
        )

        route_stats = (
            filtered.groupby("ROUTE", as_index=False)
            .agg(flights=("ARR_DELAY", "size"), avg_arr_delay=("ARR_DELAY", "mean"))
        )
        route_stats = route_stats[route_stats["flights"] >= min_flights].sort_values(
            "avg_arr_delay", ascending=False
        )

        col_o, col_r = st.columns(2)
        with col_o:
            st.markdown(f"**Top {top_n} Origin Airports by Avg Arrival Delay**")
            st.altair_chart(
                bar_chart_sorted(origin_stats.head(top_n), "avg_arr_delay:Q", "ORIGIN:N", "Avg Arrival Delay (min)", "Origin", "#1f77b4"),
                use_container_width=True,
            )
        with col_r:
            st.markdown(f"**Top {top_n} Routes by Avg Arrival Delay**")
            st.altair_chart(
                bar_chart_sorted(route_stats.head(top_n), "avg_arr_delay:Q", "ROUTE:N", "Avg Arrival Delay (min)", "Route", "#9467bd"),
                use_container_width=True,
            )

        st.divider()
        st.subheader("Q7: Taxi-Out Duration vs. Arrival Delay & Longest Avg Taxi-Out Airports")
        col_t1, col_t2 = st.columns(2)

        with col_t1:
            taxi_bins = filtered[["TAXI_OUT", "ARR_DELAY"]].dropna().copy()
            taxi_bins["TAXI_OUT_BIN"] = pd.cut(
                taxi_bins["TAXI_OUT"],
                bins=[0, 10, 15, 20, 25, 30, 45, 60, 300],
                labels=["0-10", "10-15", "15-20", "20-25", "25-30", "30-45", "45-60", "60+"],
            )
            taxi_curve = taxi_bins.groupby("TAXI_OUT_BIN", observed=True, as_index=False)["ARR_DELAY"].mean()
            st.markdown("**Avg Arrival Delay by Taxi-Out Duration (min)**")
            chart_taxi = (
                alt.Chart(taxi_curve)
                .mark_line(point=True, color="#d62728", strokeWidth=2.5)
                .encode(
                    x=alt.X("TAXI_OUT_BIN:N", sort=["0-10", "10-15", "15-20", "20-25", "25-30", "30-45", "45-60", "60+"], title="Taxi-Out Bin (min)"),
                    y=alt.Y("ARR_DELAY:Q", title="Avg Arrival Delay (min)"),
                    tooltip=["TAXI_OUT_BIN:N", alt.Tooltip("ARR_DELAY:Q", format=".2f")],
                )
                .properties(height=320)
            )
            st.altair_chart(chart_taxi, use_container_width=True)

        with col_t2:
            taxi_airports = (
                filtered.groupby("ORIGIN", as_index=False)
                .agg(flights=("TAXI_OUT", "size"), avg_taxi_out=("TAXI_OUT", "mean"))
            )
            taxi_airports = taxi_airports[taxi_airports["flights"] >= min_flights].sort_values(
                "avg_taxi_out", ascending=False
            )
            st.markdown(f"**Top {top_n} Origin Airports by Avg Taxi-Out Time (≥ 100 flights)**")
            st.altair_chart(
                bar_chart_sorted(taxi_airports.head(top_n), "avg_taxi_out:Q", "ORIGIN:N", "Avg Taxi-Out (min)", "Origin", "#ff7f0e", height=320),
                use_container_width=True,
            )

    # ---------------------------------------------------------
    # TAB 4: Q4 & Q5 - Delay Causes & Cancellations
    # ---------------------------------------------------------
    with tab4:
        st.subheader("Q4: Contribution of Each Delay Cause Among Delayed Flights")
        delayed_only = filtered[filtered["IS_DELAYED"]]
        cause_cols = [
            "DELAY_DUE_CARRIER",
            "DELAY_DUE_WEATHER",
            "DELAY_DUE_NAS",
            "DELAY_DUE_SECURITY",
            "DELAY_DUE_LATE_AIRCRAFT",
        ]
        cause_totals = delayed_only[cause_cols].sum()
        cause_df = pd.DataFrame({
            "Cause": [c.replace("DELAY_DUE_", "").replace("_", " ").title() for c in cause_cols],
            "Total Delay Minutes": cause_totals.values,
        })
        total_cause_min = cause_df["Total Delay Minutes"].sum()
        cause_df["Share (%)"] = (
            (cause_df["Total Delay Minutes"] / total_cause_min * 100)
            if total_cause_min > 0
            else 0.0
        )
        cause_df = cause_df.sort_values("Total Delay Minutes", ascending=False)

        col_c1, col_c2 = st.columns(2)
        with col_c1:
            st.altair_chart(
                bar_chart_sorted(cause_df, "Share (%):Q", "Cause:N", "Share of Total Delay Minutes (%)", "Delay Cause", "#1f77b4", height=280),
                use_container_width=True,
            )
        with col_c2:
            st.dataframe(
                cause_df.style.format({"Total Delay Minutes": "{:,.0f}", "Share (%)": "{:.2f}%"}),
                use_container_width=True,
            )

        st.divider()
        st.subheader("Q5: Cancellation Reasons & Yearly Cancellation / Diversion Trends")
        col_q5a, col_q5b = st.columns(2)

        with col_q5a:
            cancelled_only = filtered[filtered["CANCELLED"] == 1].copy()
            if not cancelled_only.empty:
                cancelled_only["REASON"] = (
                    cancelled_only["CANCELLATION_CODE"].map(CANCELLATION_LABELS).fillna("Unknown")
                )
                reason_counts = cancelled_only["REASON"].value_counts().rename_axis("Reason").reset_index(name="Count")
                st.markdown("**Most Frequent Cancellation Reasons**")
                st.altair_chart(
                    bar_chart_sorted(reason_counts, "Count:Q", "Reason:N", "Cancelled Flights", "Reason", "#d62728", height=280),
                    use_container_width=True,
                )
            else:
                st.info("No cancelled flights in the current filter.")

        with col_q5b:
            yearly_rates = (
                filtered.groupby("YEAR", as_index=False)
                .agg(
                    Cancellation=("CANCELLED", lambda s: s.mean() * 100),
                    Diversion=("DIVERTED", lambda s: s.mean() * 100),
                )
                .sort_values("YEAR")
            )
            melted = yearly_rates.melt(id_vars="YEAR", var_name="Metric", value_name="Rate (%)")
            st.markdown("**Yearly Cancellation & Diversion Rates (%)**")
            chart_yr = (
                alt.Chart(melted)
                .mark_line(point=True, strokeWidth=2.5)
                .encode(
                    x=alt.X("YEAR:O", title="Year"),
                    y=alt.Y("Rate (%):Q", title="Rate (%)"),
                    color=alt.Color("Metric:N", title="Metric"),
                    tooltip=["YEAR:O", "Metric:N", alt.Tooltip("Rate (%):Q", format=".2f")],
                )
                .properties(height=280)
            )
            st.altair_chart(chart_yr, use_container_width=True)

    # ---------------------------------------------------------
    # TAB 5: Q6 & Q9 - Distance & Delay Recovery
    # ---------------------------------------------------------
    with tab5:
        st.subheader("Q6: Flight Distance vs. Arrival Delay & Departure Delay Recovery")
        dist_stats = (
            filtered.groupby("FLIGHT_DISTANCE_CATEGORY", as_index=False)
            .agg(
                flights=("ARR_DELAY", "size"),
                avg_arr_delay=("ARR_DELAY", "mean"),
                avg_dep_delay=("DEP_DELAY", "mean"),
            )
        )
        dist_stats["avg_recovery_min"] = dist_stats["avg_dep_delay"] - dist_stats["avg_arr_delay"]

        col_d1, col_d2 = st.columns(2)
        with col_d1:
            st.markdown("**Avg Arrival Delay by Distance Category**")
            st.altair_chart(
                bar_chart_sorted(dist_stats, "avg_arr_delay:Q", "FLIGHT_DISTANCE_CATEGORY:N", "Avg Arrival Delay (min)", "Distance Category", "#1f77b4", height=280),
                use_container_width=True,
            )
        with col_d2:
            st.markdown("**Avg Departure Delay Recovery (DEP_DELAY − ARR_DELAY, min)**")
            st.altair_chart(
                bar_chart_sorted(dist_stats, "avg_recovery_min:Q", "FLIGHT_DISTANCE_CATEGORY:N", "Avg Recovery (min)", "Distance Category", "#2ca02c", height=280),
                use_container_width=True,
            )

        st.dataframe(
            dist_stats.style.format({
                "flights": "{:,}",
                "avg_arr_delay": "{:.2f}",
                "avg_dep_delay": "{:.2f}",
                "avg_recovery_min": "{:.2f}",
            }),
            use_container_width=True,
        )

        st.divider()
        st.subheader("Q9: Late-Departing Flights That Still Arrive On Time (ARR_DELAY ≤ 15 min)")
        late_dep_15 = filtered[filtered["DEP_DELAY"] > 15]
        late_dep_0 = filtered[filtered["DEP_DELAY"] > 0]

        rec_15 = (late_dep_15["ARR_DELAY"] <= 15).mean() * 100 if len(late_dep_15) > 0 else 0.0
        rec_0 = (late_dep_0["ARR_DELAY"] <= 15).mean() * 100 if len(late_dep_0) > 0 else 0.0

        r1, r2 = st.columns(2)
        r1.metric(
            "Departed > 15 min late, arrived ≤ 15 min late",
            f"{rec_15:.2f}%",
            help=f"Based on {len(late_dep_15):,} flights departing > 15 min late.",
        )
        r2.metric(
            "Departed > 0 min late, arrived ≤ 15 min late",
            f"{rec_0:.2f}%",
            help=f"Based on {len(late_dep_0):,} flights departing > 0 min late.",
        )


if __name__ == "__main__":
    main()
