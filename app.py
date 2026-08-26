import streamlit as st
import pandas as pd
import plotly.express as px

# ---------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------
st.set_page_config(
    page_title="Retail Sales Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stMetric {
        background-color: #ffffff;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #e6e9ef;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📊 Retail Sales Intelligence App")

# ---------------------------------------------------------
# Data Integration
# ---------------------------------------------------------
st.sidebar.header("1. Upload Datasets")
sales_file = st.sidebar.file_uploader(
    "Upload retail_weekly_sales.xlsx / .csv", type=["xlsx", "xls", "csv"]
)
master_file = st.sidebar.file_uploader(
    "Upload store_master.xlsx / .csv", type=["xlsx", "xls", "csv"]
)


def read_uploaded_file(uploaded_file: st.runtime.uploaded_file_manager.UploadedFile) -> pd.DataFrame:
    """Read CSV or Excel uploaded through Streamlit."""
    name = uploaded_file.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    return pd.read_excel(uploaded_file)


def clean_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [
        str(c).strip().lower().replace(" ", "_").replace("-", "_")
        for c in df.columns
    ]
    return df


ALIASES = {
    "week_start_date": ["week_start_date", "week_date", "week", "date"],
    "store_id": ["store_id", "store_code", "store_number", "store_no"],
    "store_name": ["store_name", "store_title"],
    "region": ["region", "territory", "zone"],
    "city": ["city", "location", "town"],
    "store_format": ["store_format", "format", "store_type"],
    "product_category": ["product_category", "category", "department", "dept"],
    "gross_sales": ["gross_sales", "gross_revenue", "gross_amount"],
    "net_sales": ["net_sales", "sales", "sales_amount", "revenue", "total_sales"],
    "discount_amount": ["discount_amount", "discount", "discounts"],
    "returns_amount": ["returns_amount", "return_amount", "returns", "refunds"],
    "sales_target": ["sales_target", "target", "target_sales", "budget", "quota"],
    "transactions": ["transactions", "transaction_count", "orders", "txns"],
    "units_sold": ["units_sold", "units", "quantity", "qty"],
    "inventory_on_hand": ["inventory_on_hand", "inventory", "stock_on_hand", "on_hand"],
}


def apply_aliases(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    rename_map = {}
    for standard, choices in ALIASES.items():
        if standard in df.columns:
            continue
        for choice in choices:
            if choice in df.columns:
                rename_map[choice] = standard
                break
    return df.rename(columns=rename_map)


@st.cache_data
def load_and_process_data(s_file, m_file):
    sales = apply_aliases(clean_headers(read_uploaded_file(s_file)))
    master = apply_aliases(clean_headers(read_uploaded_file(m_file)))

    if "store_id" not in sales.columns:
        raise ValueError("retail_weekly_sales is missing required column 'store_id'.")
    if "store_id" not in master.columns:
        raise ValueError("store_master is missing required column 'store_id'.")

    # Master data should be the source of truth for store attributes.
    store_attributes = ["store_name", "region", "city", "store_format"]
    sales_clean = sales.drop(
        columns=[c for c in store_attributes if c in sales.columns],
        errors="ignore",
    )

    master_cols = ["store_id"] + [c for c in store_attributes if c in master.columns]
    master_clean = master[master_cols].drop_duplicates(subset=["store_id"])

    df = pd.merge(sales_clean, master_clean, on="store_id", how="left")

    if "week_start_date" in df.columns:
        df["week_start_date"] = pd.to_datetime(df["week_start_date"], errors="coerce")
        df = df.dropna(subset=["week_start_date"])
        df["week_start_date"] = df["week_start_date"].dt.date

    numeric_cols = [
        "gross_sales",
        "net_sales",
        "discount_amount",
        "returns_amount",
        "sales_target",
        "transactions",
        "units_sold",
        "inventory_on_hand",
    ]

    for col in numeric_cols:
        if col in df.columns:
            if df[col].dtype == object:
                df[col] = df[col].astype(str).str.replace(r"[$,% ]", "", regex=True)
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    # Small safe fallbacks for optional financial columns.
    if "discount_amount" not in df.columns:
        df["discount_amount"] = 0.0
    if "returns_amount" not in df.columns:
        df["returns_amount"] = 0.0

    return df


if not sales_file or not master_file:
    st.info(
        "👋 Please upload both **retail_weekly_sales** and **store_master** files "
        "from the sidebar to load the dashboard."
    )
    st.stop()

try:
    df = load_and_process_data(sales_file, master_file)
except Exception as exc:
    st.error(f"Error processing uploaded files: {exc}")
    st.stop()

if df.empty:
    st.warning("The merged dataset is empty after processing.")
    st.stop()

required_for_dashboard = [
    "week_start_date",
    "region",
    "store_name",
    "city",
    "store_format",
    "product_category",
    "net_sales",
    "sales_target",
    "transactions",
    "gross_sales",
    "units_sold",
    "inventory_on_hand",
]
missing = [c for c in required_for_dashboard if c not in df.columns]
if missing:
    st.error("Missing required columns after merge: " + ", ".join(missing))
    st.stop()

# ---------------------------------------------------------
# Global Filters
# ---------------------------------------------------------
st.sidebar.header("2. Global Filters")


def filter_values(column: str):
    return sorted(df[column].dropna().unique().tolist())


f_week = st.sidebar.multiselect(
    "Week Start Date", filter_values("week_start_date"), default=filter_values("week_start_date")
)
f_region = st.sidebar.multiselect(
    "Region", filter_values("region"), default=filter_values("region")
)
f_store = st.sidebar.multiselect(
    "Store Name", filter_values("store_name"), default=filter_values("store_name")
)
f_city = st.sidebar.multiselect(
    "City", filter_values("city"), default=filter_values("city")
)
f_format = st.sidebar.multiselect(
    "Store Format", filter_values("store_format"), default=filter_values("store_format")
)
f_category = st.sidebar.multiselect(
    "Product Category",
    filter_values("product_category"),
    default=filter_values("product_category"),
)

mask = (
    df["week_start_date"].isin(f_week)
    & df["region"].isin(f_region)
    & df["store_name"].isin(f_store)
    & df["city"].isin(f_city)
    & df["store_format"].isin(f_format)
    & df["product_category"].isin(f_category)
)
filtered_df = df.loc[mask].copy()

if filtered_df.empty:
    st.warning("No data matches the current filter selection.")
    st.stop()

# ---------------------------------------------------------
# KPI Cards
# ---------------------------------------------------------
total_net_sales = filtered_df["net_sales"].sum()
total_target = filtered_df["sales_target"].sum()
total_transactions = filtered_df["transactions"].sum()
total_returns = filtered_df["returns_amount"].sum()
total_discount = filtered_df["discount_amount"].sum()
total_gross = filtered_df["gross_sales"].sum()

target_achievement = (total_net_sales / total_target * 100) if total_target > 0 else 0.0
atv = (total_net_sales / total_transactions) if total_transactions > 0 else 0.0
return_rate = (total_returns / total_net_sales * 100) if total_net_sales > 0 else 0.0
discount_rate = (total_discount / total_gross * 100) if total_gross > 0 else 0.0

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Net Sales", f"${total_net_sales:,.0f}")
k2.metric("Target Achievement", f"{target_achievement:.1f}%", delta=f"{target_achievement - 100:.1f}%")
k3.metric("Avg Trans. Value", f"${atv:.2f}")
k4.metric("Return Rate", f"{return_rate:.1f}%", delta_color="inverse")
k5.metric("Discount Rate", f"{discount_rate:.1f}%")

st.markdown("---")

# ---------------------------------------------------------
# Charts
# ---------------------------------------------------------
c1, c2 = st.columns(2)

with c1:
    st.subheader("Weekly Sales Trend")
    trend = filtered_df.groupby("week_start_date", as_index=False)["net_sales"].sum()
    fig = px.line(trend, x="week_start_date", y="net_sales", markers=True, template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)

with c2:
    st.subheader("Sales by Region")
    region_sales = filtered_df.groupby("region", as_index=False)["net_sales"].sum()
    fig = px.pie(region_sales, values="net_sales", names="region", hole=0.4)
    st.plotly_chart(fig, use_container_width=True)

c3, c4 = st.columns(2)

with c3:
    st.subheader("Category Performance")
    category_sales = (
        filtered_df.groupby("product_category", as_index=False)["net_sales"]
        .sum()
        .sort_values("net_sales")
    )
    fig = px.bar(category_sales, x="net_sales", y="product_category", orientation="h")
    st.plotly_chart(fig, use_container_width=True)

with c4:
    st.subheader("Top 10 Stores by Sales")
    top_stores = (
        filtered_df.groupby("store_name", as_index=False)["net_sales"]
        .sum()
        .nlargest(10, "net_sales")
        .sort_values("net_sales")
    )
    fig = px.bar(top_stores, x="net_sales", y="store_name", orientation="h")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Stockout Risk Analysis")
fig_stock = px.scatter(
    filtered_df,
    x="units_sold",
    y="inventory_on_hand",
    size="net_sales",
    color="product_category",
    hover_name="store_name",
    labels={
        "units_sold": "Sales Velocity (Units Sold)",
        "inventory_on_hand": "Inventory On Hand",
    },
    title="Inventory Levels vs. Sales Velocity",
)
st.plotly_chart(fig_stock, use_container_width=True)

# ---------------------------------------------------------
# Automated Business Insights
# ---------------------------------------------------------
st.markdown("---")
st.subheader("💡 Automated Business Insights")

ins1, ins2 = st.columns(2)

with ins1:
    region_totals = filtered_df.groupby("region")["net_sales"].sum()
    if not region_totals.empty:
        st.info(f"🏆 **Top Region:** {region_totals.idxmax()} (${region_totals.max():,.0f})")
        st.warning(f"📉 **Weakest Region:** {region_totals.idxmin()} (${region_totals.min():,.0f})")

    store_targets = filtered_df.groupby("store_name")[["net_sales", "sales_target"]].sum()
    missed = store_targets[store_targets["net_sales"] < store_targets["sales_target"]]
    if not missed.empty:
        examples = ", ".join(missed.index.astype(str).tolist()[:5])
        st.error(
            f"🚩 **Stores below revenue target:** {len(missed)} store(s). "
            f"Examples: {examples}"
        )
    else:
        st.success("✅ All selected stores are meeting or exceeding their revenue targets.")

with ins2:
    return_by_category = filtered_df.groupby("product_category").agg(
        returns_amount=("returns_amount", "sum"),
        net_sales=("net_sales", "sum"),
    )
    return_by_category["return_rate"] = (
        return_by_category["returns_amount"]
        .div(return_by_category["net_sales"].replace(0, pd.NA))
        .mul(100)
        .fillna(0)
    )
    top_return_categories = return_by_category.sort_values("return_rate", ascending=False).head(3)

    st.markdown("**Top 3 Categories with Highest Return Rates:**")
    for category, row in top_return_categories.iterrows():
        st.write(f"- {category}: {row['return_rate']:.2f}%")

# ---------------------------------------------------------
# Data Explorer & Export
# ---------------------------------------------------------
st.markdown("---")
st.subheader("📋 Filtered Records Explorer")
st.dataframe(filtered_df.head(100), use_container_width=True)

csv_data = filtered_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "📥 Download Filtered Data (CSV)",
    data=csv_data,
    file_name="retail_intelligence_report.csv",
    mime="text/csv",
)