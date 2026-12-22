import sys
from pathlib import Path
from dataclasses import asdict

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from simulation.ui.traffic_page import render_traffic_page
from simulation.ui.backup_page import render_backup_page
from simulation.ui.recovery_page import render_recovery_page
from simulation.ui.results_page import render_results_page
from simulation.ui.automation import render_schedule_status
from datetime import datetime

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from simulation.ui.session_manager import (
    initialize_session,
    get_firewall,
)

from simulation.core.network_config import ZONES


st.set_page_config(
    page_title="FirewallDR Lab",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


context = initialize_session()

firewall = get_firewall()
recovery = context["recovery"]
monitor = context["monitor"]

statistics = monitor.get_statistics()


st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        max-width: 1500px;
    }

    [data-testid="stSidebar"] {
        background-color: #14263D;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF !important;
    }

    [data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #DCE4EF;
        border-radius: 12px;
        padding: 18px;
    }

    [data-testid="stMetricValue"] {
        color: #14263D;
    }

    div.stButton > button {
        border-radius: 8px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


with st.sidebar:

    st.title("🛡️ FirewallDR")
    st.caption("Firewall Yedekleme ve Felaket Kurtarma")

    st.divider()

    page = st.radio(
        "Navigasyon",
        [
            "Kontrol Paneli",
            "Ağ Mimarisi",
            "Trafik Testleri",
            "Yedek Yönetimi",
            "Felaket Kurtarma",
            "Deney Sonuçları",
            "Sistem Logları",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    render_schedule_status(context)


def draw_topology():

    fig = go.Figure()

    nodes = {
        "WAN": (0, 2),
        "FIREWALL": (0, 1),
        "LAN": (-1, 0),
        "DMZ": (1, 0),
    }

    for zone in ("WAN", "LAN", "DMZ"):

        x1, y1 = nodes[zone]
        x2, y2 = nodes["FIREWALL"]

        active = (
            firewall.online
            and firewall.interfaces[zone]
        )

        fig.add_annotation(
            x=(x1 + x2) / 2, y=(y1 + y2) / 2, text=ZONES[zone].gateway,
            bgcolor="#FFFFFF", font={"color": "#14263D"}, showarrow=False,
            xshift=35 if zone == "WAN" else 0, yshift=0 if zone == "WAN" else 15,
        )
        fig.add_trace(
            go.Scatter(
                x=[x1, x2],
                y=[y1, y2],
                mode="lines",
                line={
                    "color": (
                        "#16A34A"
                        if active
                        else "#DC2626"
                    ),
                    "width": 4,
                    "dash": (
                        "solid" if active else "dash"
                    ),
                },
                hoverinfo="skip",
                showlegend=False,
            )
        )

    for name, (x, y) in nodes.items():

        if name == "FIREWALL":

            label = (
                "FIREWALL<br>"
                f"{len(firewall.rules)} kural"
            )

            active = firewall.online

        else:

            label = (
                f"{name}<br>"
                f"{ZONES[name].host_ip}<br>{ZONES[name].subnet}"
            )

            active = (
                firewall.online
                and firewall.interfaces[name]
            )

        fig.add_trace(
            go.Scatter(
                x=[x],
                y=[y],
                mode="markers+text",
                text=[label],
                textposition="middle center",
                textfont={
                    "size": 12,
                    "color": "#FFFFFF",
                },
                marker={
                    "size": 105,
                    "symbol": "square",
                    "color": (
                        "#2563EB"
                        if active
                        else "#DC2626"
                    ),
                    "line": {
                        "width": 2,
                        "color": "#FFFFFF",
                    },
                },
                hoverinfo="skip",
                showlegend=False,
            )
        )

    fig.update_layout(
        height=420,
        margin={
            "l": 20,
            "r": 20,
            "t": 20,
            "b": 20,
        },
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        xaxis={
            "visible": False,
            "range": [-1.8, 1.8],
            "fixedrange": True,
        },
        yaxis={
            "visible": False,
            "range": [-0.5, 2.5],
            "fixedrange": True,
        },
    )

    st.plotly_chart(
        fig,
        width="stretch",
        config={"displayModeBar": False},
    )


st.title("FirewallDR Lab")

st.caption(
    "Firewall Yedekleme ve Felaket Kurtarma Simülasyonu"
)

st.info(
    "Bu uygulama izole laboratuvarın yazılımsal "
    "simülasyonudur. Gerçek ağ trafiği üretmez."
)


if page == "Kontrol Paneli":

    st.subheader("Sistem Genel Durumu")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Firewall",
        "ONLINE" if firewall.online else "OFFLINE",
    )

    c2.metric(
        "Aktif Kurallar",
        len(firewall.rules),
    )

    c3.metric(
        "Şifreli Yedekler",
        len(context["backups"]),
    )

    c4.metric(
        "HTTP Hizmeti",
        "UP" if recovery.check_service() else "DOWN",
    )

    left, right = st.columns([3, 2])

    with left:

        st.subheader("Ağ Topolojisi")
        draw_topology()

    with right:

        st.subheader("Oturum İstatistikleri")

        st.metric(
            "Trafik İstekleri",
            statistics["traffic_requests"],
        )

        st.metric(
            "Başarılı Kurtarmalar",
            statistics["successful_recoveries"],
        )

        rate = statistics["recovery_success_rate"]

        st.metric(
            "Kurtarma Başarısı",
            f"%{rate}" if rate is not None else "—",
        )

    st.subheader("Aktif Firewall Kuralları")

    st.dataframe(
        pd.DataFrame(
            [asdict(rule) for rule in firewall.rules]
        ),
        width="stretch",
        hide_index=True,
    )


elif page == "Ağ Mimarisi":

    st.subheader("WAN / LAN / DMZ Mimarisi")
    draw_topology()
    http = "🟢 ALLOW" if recovery.check_service() else "🔴 DENY"
    st.markdown(f"**WAN → Firewall → DMZ HTTP** · {http}")
    st.caption("Firewall, WAN → LAN geçişini ve LAN → DMZ yönetim trafiğini denetler.")

    rows = []

    for name, zone in ZONES.items():

        rows.append({
            "Bölge": name,
            "Alt Ağ": zone.subnet,
            "Gateway": zone.gateway,
            "Cihaz IP": zone.host_ip,
            "VMware Ağı": zone.vmnet,
            "Arayüz": (
                "UP"
                if firewall.online
                and firewall.interfaces[name]
                else "DOWN"
            ),
        })

    st.dataframe(
        pd.DataFrame(rows),
        width="stretch",
        hide_index=True,
    )
elif page == "Trafik Testleri":
    render_traffic_page(context)

elif page == "Yedek Yönetimi":

    render_backup_page(context)

elif page == "Felaket Kurtarma":

    render_recovery_page(context)

elif page == "Deney Sonuçları":

    render_results_page(context)

elif page == "Sistem Logları":

    st.subheader("Sistem Olay Kayıtları")

    events = list(monitor.events)
    a, b, c, d = st.columns(4)
    kinds = a.multiselect("Olay türü", sorted({event["event"] for event in events}))
    levels = b.multiselect("Önem derecesi", sorted(monitor.LEVELS))
    scenarios = c.multiselect("Senaryo", ["DR-01", "DR-02", "DR-03"])
    dates = d.date_input("Tarih aralığı (UTC)", value=())
    if len(dates) == 1:
        st.caption("Tarih aralığını uygulamak için bitiş tarihini seçin.")
    rows = []
    for event in reversed(events):
        scenario = event["details"].get("scenario")
        when = datetime.fromisoformat(event["timestamp"]).date()
        if (kinds and event["event"] not in kinds or levels and event["level"] not in levels
                or scenarios and scenario not in scenarios
                or len(dates) == 2 and not dates[0] <= when <= dates[1]):
            continue
        rows.append({"Zaman (UTC)": event["timestamp"], "Seviye": event["level"],
                     "Olay": event["event"], "Senaryo": scenario, "Mesaj": event["message"]})
    st.caption(f"{len(rows)} eşleşme · Son {monitor.MAX_EVENTS} olay saklanır.")
    st.dataframe(rows, width="stretch", hide_index=True)
