import streamlit as st
import requests
from datetime import date

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="GPS Tracking Dashboard",
    page_icon="🚗",
    layout="wide"
)

st.title("🚗 GPS Tracking System")
st.subheader("Vehicle Monitoring Dashboard")

period = st.date_input(
    "Select date",
    value=date(2026, 12, 11)
)

if st.button("Afficher les statistiques"):
    try:
        response = requests.get(
            f"{API_URL}/api/stats",
            params={"period": str(period)},
            timeout=10
        )
        response.raise_for_status()
        stats = response.json()

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Vehicles", stats["total_vehicles"])
        col2.metric("Total Positions", stats["total_positions"])
        col3.metric("Active Vehicles", stats["active_vehicles"])
        col4.metric("Prolonged Stops", stats["total_stops"])

        st.success("Données récupérées avec succès !")

    except requests.RequestException as error:
        st.error(f"Impossible de contacter FastAPI : {error}")

st.divider()

st.subheader("🚦 Prolonged Stops")

threshold = st.number_input(
    "Minimum stop duration (minutes)",
    min_value=1,
    value=15
)

if st.button("Afficher les arrêts"):
    try:
        response = requests.get(
            f"{API_URL}/api/stops",
            params={
                "period": str(period),
                "threshold_minutes": threshold
            },
            timeout=10
        )
        response.raise_for_status()

        stops = response.json()

        st.metric("Total Stops", stops["total_stops"])

        if stops["stops"]:
            st.dataframe(stops["stops"], use_container_width=True)
        else:
            st.info("Aucun arrêt détecté.")

    except requests.RequestException as error:
        st.error(f"Erreur : {error}")
