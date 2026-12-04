from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Coffee Store Explorer", page_icon="☕", layout="centered")

@st.cache_data
def load_data():
    root = Path(__file__).parent / "data"
    return tuple(pd.read_csv(root / f"{name}.csv") for name in ("hourly", "pairs", "products", "forecast", "mae"))

hourly, pairs, products, forecast, mae = load_data()
st.title("☕ Coffee Store Explorer")
st.caption("Maven Roasters · January–June 2023")
stores = sorted(hourly.store_location.unique())
store = st.selectbox("Choose a store", ["All stores", *stores])
selected = hourly if store == "All stores" else hourly[hourly.store_location.eq(store)]
matches = pairs if store == "All stores" else pairs[pairs.store_location.eq(store)]

sales_tab, products_tab, forecast_tab, pairs_tab = st.tabs(
    ["Hourly sales", "Top products", "Sales forecast", "Food & drink pairs"]
)
with sales_tab:
    st.subheader("Average hourly unit sales")
    chart = selected.pivot(index="hour", columns="store_location", values="average_units")
    chart.index = [f"{h:02d}:00" for h in chart.index]
    chart.index.name = "Hour starting at"
    chart.columns.name = None
    st.line_chart(chart)
    st.caption("Averages use days with recorded sales for that store and hour. Missing hours are not counted as zero.")
    peaks = selected.loc[selected.groupby("store_location")["average_units"].idxmax()].copy()
    peaks["Peak hour"] = peaks["hour"].map(lambda h: f"{h:02d}:00–{h:02d}:59")
    peaks["Average units"] = peaks["average_units"].round(1)
    st.dataframe(peaks.rename(columns={"store_location": "Store"})[
        ["Store", "Peak hour", "Average units"]
    ], hide_index=True)

with products_tab:
    st.subheader("Top 5 product types by units sold")
    periods = {"Morning": "6:00–11:59 a.m.", "Midday": "12:00–3:59 p.m.",
               "Late day": "4:00–8:59 p.m."}
    period = st.selectbox("Choose a time period", list(periods),
                          format_func=lambda choice: f"{choice} · {periods[choice]}")
    product_rows = products[products.time_period.eq(period)]
    if store != "All stores":
        product_rows = product_rows[product_rows.store_location.eq(store)]
    ranked_products = (
        product_rows.groupby("product_type", as_index=False)["units_sold"].sum()
        .sort_values(["units_sold", "product_type"], ascending=[False, True]).head(5)
    )
    if ranked_products.empty:
        st.info("No product sales for this selection.")
    else:
        product_chart = alt.Chart(ranked_products).mark_bar(color="#9B5F36").encode(
            x=alt.X("units_sold:Q", title="Units sold", axis=alt.Axis(format=",.0f")),
            y=alt.Y("product_type:N", title=None, sort=ranked_products.product_type.tolist(),
                    axis=alt.Axis(labelLimit=230)),
            tooltip=[alt.Tooltip("product_type:N", title="Product type"),
                     alt.Tooltip("units_sold:Q", title="Units sold", format=",d")],
        )
        st.altair_chart(product_chart)
        st.dataframe(ranked_products.rename(columns={"product_type": "Product type",
                                                     "units_sold": "Units sold"}), hide_index=True)
    st.caption("Totals are for the selected period and store. The periods are different lengths, so compare rankings within each period.")

with forecast_tab:
    st.subheader("Daily unit sales forecast · July 1–7, 2023")
    store_columns = list(stores) if store == "All stores" else [store]
    daily = forecast.set_index("Date")[store_columns]
    st.metric("Predicted units for the week", f"{daily.to_numpy().sum():,.0f}")
    st.line_chart(daily, color=(["#92552D", "#385D79", "#8D4970"] if store == "All stores" else "#92552D"))
    if store == "All stores":
        daily = daily.assign(**{"All stores": daily.sum(axis=1)})
    st.dataframe(daily.round().astype(int).reset_index(), hide_index=True)
    st.caption("Linear regression predictions only. Actual July sales were unavailable. "
               "The forecast uses the prior week’s recorded store-hours and does not adjust for holidays.")
    st.subheader("June forecast accuracy")
    st.caption("Mean absolute error (MAE) in units per hour. Lower is better. Both methods were evaluated on the same June store-hours.")
    comparison = mae if store == "All stores" else mae[mae.Store.eq(store)]
    st.dataframe(comparison.round(2), hide_index=True)

with pairs_tab:
    st.subheader("Top 5 estimated pairs")
    ranked = (matches.groupby(["Food", "Drink"], as_index=False)["Matches"].sum()
              .sort_values(["Matches", "Food", "Drink"], ascending=[False, True, True])
              .head(5))
    if ranked.empty:
        st.info("No matching pairs for this store.")
    else:
        ranked["Pair"] = ranked["Food"] + " + " + ranked["Drink"]
        st.dataframe(ranked[["Pair", "Matches"]], hide_index=True)
    st.caption("Matches use the same store, date and second across all hours. Without a shared receipt ID, they are not confirmed joint purchases.")
    st.markdown("**Next step:** Check for an existing offer before testing a bundle during quieter hours.")
