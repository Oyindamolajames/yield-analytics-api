import streamlit as st
import requests
import plotly.express as px
import pandas as pd

API_URL = "http://api:8000"
st.set_page_config(page_title="Yield Analytics", page_icon="📊", layout="wide")


# ── Auth helpers ──────────────────────────────────────────
def auth_headers():
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def fetch(endpoint):
    try:
        r = requests.get(f"{API_URL}{endpoint}", headers=auth_headers())
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to the API.")
        return None
    except requests.exceptions.HTTPError as e:
        st.warning(f"API: {e.response.json().get('detail', str(e))}")
        return None


def post_json(endpoint, payload):
    try:
        r = requests.post(
            f"{API_URL}{endpoint}", json=payload, headers=auth_headers()
        )
        r.raise_for_status()
        return r.json()
    except requests.exceptions.HTTPError as e:
        st.error(f"Error: {e.response.json().get('detail', str(e))}")
        return None


# ── Login wall ────────────────────────────────────────────
if "token" not in st.session_state:
    st.title("📊 Yield Analytics")
    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
        if submitted:
            try:
                r = requests.post(
                    f"{API_URL}/auth/login",
                    data={"username": username, "password": password},
                )
                r.raise_for_status()
                st.session_state["token"] = r.json()["access_token"]
                st.session_state["username"] = username
                st.rerun()
            except requests.exceptions.HTTPError:
                st.error("Invalid username or password")

    with tab2:
        with st.form("register_form"):
            new_username = st.text_input("Username")
            new_email = st.text_input("Email")
            new_password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Register")
        if submitted:
            result = post_json(
                "/auth/register",
                {
                    "username": new_username,
                    "email": new_email,
                    "password": new_password,
                },
            )
            if result:
                st.success("Registered! Now log in.")

    st.stop()


# ── Main app ──────────────────────────────────────────────
st.title("📊 Yield Analytics Dashboard")

me = fetch("/auth/me")
tier = me.get("tier", "free") if me else "free"
st.sidebar.markdown(f"👤 **{st.session_state.get('username')}** ({tier})")

if st.sidebar.button("Logout"):
    del st.session_state["token"]
    del st.session_state["username"]
    st.rerun()

status = fetch("/")
dataset_loaded = status.get("status") == "dataset_loaded" if status else False

if dataset_loaded:
    st.sidebar.success(f"✅ Dataset ({status['rows']} rows)")
else:
    st.sidebar.warning("⚠️ No dataset loaded")

page = st.sidebar.radio(
    "Navigate",
    [
        "Upload Data",
        "Overview",
        "Crop Analytics",
        "Regional Analytics",
        "Yield Trends",
        "Predict Yield",
        "Model Info",
    ],
)


# ── PAGE: Upload Data ─────────────────────────────────────
if page == "Upload Data":
    st.subheader("Upload Yield Dataset")
    st.markdown(
        "Upload a CSV with columns: `crop_name, region, season, area_hectares, "
        "yield_tonnes, rainfall_mm, temperature_celsius, fertilizer_kg_per_ha, year`"
    )

    uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
    if uploaded and st.button("Upload to API"):
        try:
            r = requests.post(
                f"{API_URL}/upload",
                files={"file": (uploaded.name, uploaded.getvalue(), "text/csv")},
                headers=auth_headers(),
            )
            r.raise_for_status()
            st.success(r.json()["message"])
            st.json(r.json())
            st.rerun()
        except requests.exceptions.HTTPError as e:
            st.error(f"Upload failed: {e.response.json().get('detail', str(e))}")

    st.divider()
    st.subheader("Train Prediction Model")
    st.markdown(
        "Upload a separate training CSV — ideally a larger historical dataset. "
        "This trains the ML model independently of your analytics dataset."
    )

    train_file = st.file_uploader("Choose training CSV", type=["csv"], key="train")
    if train_file and st.button("Train Model"):
        with st.spinner("Training model — this may take a moment..."):
            try:
                r = requests.post(
                    f"{API_URL}/model/train",
                    files={
                        "file": (train_file.name, train_file.getvalue(), "text/csv")
                    },
                    headers=auth_headers(),
                )
                r.raise_for_status()
                result = r.json()
                st.success(result["message"])
                stats = result["training_stats"]
                col1, col2, col3 = st.columns(3)
                col1.metric("R² Score", stats["r2_score"])
                col2.metric("MAE (tonnes)", stats["mean_absolute_error_tonnes"])
                col3.metric("Rows Used", stats["rows_used"])
            except requests.exceptions.HTTPError as e:
                st.error(
                    f"Training failed: {e.response.json().get('detail', str(e))}"
                )


# ── PAGE: Overview ────────────────────────────────────────
elif page == "Overview":
    if not dataset_loaded:
        st.info("Upload a dataset first.")
    else:
        st.subheader("Dataset Overview")
        stats = fetch("/stats")

        if stats:
            col1, col2, col3 = st.columns(3)
            col4, col5, col6 = st.columns(3)
            col1.metric("Total Records", stats["total_records"])
            col2.metric("Unique Crops", stats["total_crops"])
            col3.metric("Unique Regions", stats["total_regions"])
            col4.metric("Total Area (ha)", f"{stats['total_area_hectares']:,}")
            col5.metric("Total Yield (t)", f"{stats['total_yield_tonnes']:,}")
            col6.metric("Avg Yield/ha", stats["average_yield_per_hectare"])

        raw = fetch("/data")
        if raw:
            st.subheader("Raw Data")
            st.dataframe(pd.DataFrame(raw), use_container_width=True)


# ── PAGE: Crop Analytics ──────────────────────────────────
elif page == "Crop Analytics":
    if not dataset_loaded:
        st.info("Upload a dataset first.")
    else:
        st.subheader("Analytics by Crop")
        data = fetch("/analytics/by-crop")

        if data:
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True)

            fig1 = px.bar(
                df,
                x="crop_name",
                y="total_yield_tonnes",
                title="Total Yield by Crop",
                color="crop_name",
                labels={
                    "total_yield_tonnes": "Total Yield (tonnes)",
                    "crop_name": "Crop",
                },
            )
            st.plotly_chart(fig1, use_container_width=True)

            fig2 = px.bar(
                df,
                x="crop_name",
                y="average_yield_tonnes",
                title="Average Yield by Crop",
                color="crop_name",
                labels={
                    "average_yield_tonnes": "Avg Yield (tonnes)",
                    "crop_name": "Crop",
                },
            )
            st.plotly_chart(fig2, use_container_width=True)

            raw = fetch("/data")
            if raw:
                raw_df = pd.DataFrame(raw)
                fig3 = px.scatter(
                    raw_df,
                    x="rainfall_mm",
                    y="yield_tonnes",
                    color="crop_name",
                    title="Rainfall vs Yield by Crop",
                    labels={
                        "rainfall_mm": "Rainfall (mm)",
                        "yield_tonnes": "Yield (tonnes)",
                    },
                    trendline="ols",
                )
                st.plotly_chart(fig3, use_container_width=True)

                fig4 = px.scatter(
                    raw_df,
                    x="fertilizer_kg_per_ha",
                    y="yield_tonnes",
                    color="crop_name",
                    title="Fertilizer vs Yield",
                    labels={
                        "fertilizer_kg_per_ha": "Fertilizer (kg/ha)",
                        "yield_tonnes": "Yield (tonnes)",
                    },
                    trendline="ols",
                )
                st.plotly_chart(fig4, use_container_width=True)


# ── PAGE: Regional Analytics ──────────────────────────────
elif page == "Regional Analytics":
    if not dataset_loaded:
        st.info("Upload a dataset first.")
    else:
        st.subheader("Analytics by Region")
        data = fetch("/analytics/by-region")

        if data:
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True)

            fig = px.pie(
                df,
                names="region",
                values="total_yield_tonnes",
                title="Yield Distribution by Region",
            )
            st.plotly_chart(fig, use_container_width=True)

            fig2 = px.bar(
                df,
                x="region",
                y="average_yield_tonnes",
                title="Average Yield by Region",
                color="region",
            )
            st.plotly_chart(fig2, use_container_width=True)

        st.divider()
        st.subheader("By Season")
        season_data = fetch("/analytics/by-season")

        if season_data:
            df_s = pd.DataFrame(season_data)
            st.dataframe(df_s, use_container_width=True)

            fig3 = px.bar(
                df_s,
                x="season",
                y="total_yield_tonnes",
                title="Total Yield by Season",
                color="season",
            )
            st.plotly_chart(fig3, use_container_width=True)


# ── PAGE: Yield Trends ────────────────────────────────────
elif page == "Yield Trends":
    if not dataset_loaded:
        st.info("Upload a dataset first.")
    else:
        st.subheader("Yield Trends Over Time")

        crop_data = fetch("/analytics/by-crop")
        crop_names = (
            ["All Crops"] + [c["crop_name"] for c in crop_data]
            if crop_data
            else ["All Crops"]
        )
        selected = st.selectbox("Filter by crop", crop_names)

        endpoint = "/analytics/trend"
        if selected != "All Crops":
            endpoint += f"?crop_name={selected}"

        trend = fetch(endpoint)
        if trend:
            df = pd.DataFrame(trend)
            fig = px.line(
                df,
                x="year",
                y="average_yield_tonnes",
                title=f"Average Yield Over Time — {selected}",
                markers=True,
                labels={
                    "year": "Year",
                    "average_yield_tonnes": "Avg Yield (tonnes)",
                },
            )
            st.plotly_chart(fig, use_container_width=True)

            fig2 = px.bar(
                df,
                x="year",
                y="total_yield_tonnes",
                title=f"Total Yield Per Year — {selected}",
                labels={
                    "year": "Year",
                    "total_yield_tonnes": "Total Yield (tonnes)",
                },
            )
            st.plotly_chart(fig2, use_container_width=True)
            st.dataframe(df, use_container_width=True)
        else:
            st.info("No trend data. Make sure your CSV has a 'year' column.")


# ── PAGE: Predict Yield ───────────────────────────────────
elif page == "Predict Yield":
    st.subheader("Yield Prediction")

    if tier != "pro":
        st.warning("⚠️ Yield prediction requires a Pro subscription.")
        st.info("Ask admin to run: POST /admin/upgrade/{your-username}")
    else:
        st.markdown("Train the model on the **Upload Data** page first.")

        with st.form("predict_form"):
            col1, col2 = st.columns(2)

            with col1:
                crop = st.selectbox(
                    "Crop",
                    ["Maize", "Cassava", "Cowpea", "Tomato", "Sorghum",
                     "Yam", "Groundnut", "Rice"],
                )
                region = st.selectbox("Region", ["North", "South", "East", "West"])
                season = st.selectbox("Season", ["wet", "dry"])
                area = st.number_input(
                    "Area (hectares)", min_value=0.1, max_value=100.0, value=2.0
                )

            with col2:
                rainfall = st.number_input(
                    "Rainfall (mm)", min_value=50.0, max_value=2000.0, value=700.0
                )
                temperature = st.number_input(
                    "Temperature (°C)", min_value=15.0, max_value=45.0, value=28.0
                )
                fertilizer = st.number_input(
                    "Fertilizer (kg/ha)", min_value=0.0, max_value=300.0, value=80.0
                )

            submitted = st.form_submit_button("Predict Yield")

        if submitted:
            result = post_json(
                "/model/predict",
                {
                    "crop_name": crop,
                    "region": region,
                    "season": season,
                    "area_hectares": area,
                    "rainfall_mm": rainfall,
                    "temperature_celsius": temperature,
                    "fertilizer_kg_per_ha": fertilizer,
                },
            )
            if result:
                st.divider()
                col1, col2, col3 = st.columns(3)
                col1.metric(
                    "Predicted Yield",
                    f"{result['predicted_yield_tonnes']} t",
                )
                col2.metric(
                    "Yield per Hectare",
                    f"{result['predicted_yield_per_hectare']} t/ha",
                )
                col3.metric("Confidence", result["confidence"].upper())


# ── PAGE: Model Info ──────────────────────────────────────
elif page == "Model Info":
    st.subheader("ML Model Status")

    info = fetch("/model/info")
    if info:
        if info.get("status") == "untrained":
            st.warning("No model trained yet. Go to Upload Data to train.")
        else:
            stats = info.get("training_stats", {})

            col1, col2 = st.columns(2)
            col1.metric("Status", info["status"].upper())
            col2.metric("Model Path", info.get("model_path", "—"))

            st.divider()
            col3, col4, col5 = st.columns(3)
            col3.metric("R² Score", stats.get("r2_score", "—"))
            col4.metric("MAE (tonnes)", stats.get("mean_absolute_error_tonnes", "—"))
            col5.metric("Rows Used", stats.get("rows_used", "—"))

            col6, col7 = st.columns(2)
            col6.metric("Trained By", stats.get("trained_by", "—"))
            col7.metric("Trained At", str(stats.get("trained_at", "—"))[:19])

            st.divider()
            st.markdown("**Features the model was trained on:**")
            features = stats.get("features", [])
            if features:
                st.code(", ".join(features))