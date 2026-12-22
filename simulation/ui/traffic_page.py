import streamlit as st
import pandas as pd

from simulation.core.network_config import ZONES


def render_traffic_page(context):

    firewall = context["recovery"].firewall
    monitor = context["monitor"]

    st.subheader("Trafik ve Güvenlik Politikası Testleri")

    st.caption(
        "Firewall kurallarını etkileşimli olarak test edin."
    )

    sources = {
        f"{name} - {zone.host_ip}": zone.host_ip
        for name, zone in ZONES.items()
    }

    destinations = {
        **sources,
        **{
            f"Firewall {name} - {zone.gateway}": zone.gateway
            for name, zone in ZONES.items()
        },
    }

    col1, col2 = st.columns(2)

    with col1:

        source_label = st.selectbox(
            "Kaynak cihaz",
            list(sources),
        )

        protocol = st.selectbox(
            "Protokol",
            ["TCP", "UDP", "ICMP"],
        )

    with col2:

        destination_label = st.selectbox(
            "Hedef cihaz",
            list(destinations),
            index=2,
        )

        if protocol == "ICMP":

            port = None

            st.info("ICMP protokolü port kullanmaz.")

        else:

            port = st.number_input(
                "Hedef port",
                min_value=1,
                max_value=65535,
                value=80,
                step=1,
            )

    if st.button(
        "Trafik İsteğini Test Et",
        type="primary",
        width="stretch",
    ):

        source = sources[source_label]
        destination = destinations[destination_label]

        decision = firewall.evaluate(
            source,
            destination,
            protocol,
            port,
        )

        monitor.record_traffic(
            source,
            destination,
            protocol,
            port,
            decision,
        )

        context["traffic_decision"] = decision

    if (decision := context.get("traffic_decision")) is not None:
        st.caption("Son çalıştırılan istek")
        if decision.action == "ALLOW":

            st.success("ALLOW — Trafiğe izin verildi")

        else:

            st.error("DENY — Trafik engellendi")

        st.write("**Eşleşen kural:**", decision.rule)
        st.write("**Karar gerekçesi:**", decision.reason)

    st.divider()

    st.subheader("Hazır Güvenlik Testleri")

    scenarios = [
        (
            "WAN → DMZ HTTP",
            "10.10.10.10", "192.168.20.10",
            "TCP", 80, "ALLOW",
        ),
        (
            "WAN → DMZ SSH",
            "10.10.10.10", "192.168.20.10",
            "TCP", 22, "DENY",
        ),
        (
            "WAN → LAN ICMP",
            "10.10.10.10", "192.168.10.100",
            "ICMP", None, "DENY",
        ),
        (
            "WAN → Firewall HTTPS",
            "10.10.10.10", "10.10.10.1",
            "TCP", 443, "DENY",
        ),
        (
            "DMZ → LAN ICMP",
            "192.168.20.10", "192.168.10.100",
            "ICMP", None, "DENY",
        ),
        (
            "LAN → DMZ HTTP",
            "192.168.10.100", "192.168.20.10",
            "TCP", 80, "ALLOW",
        ),
        (
            "LAN → DMZ SSH",
            "192.168.10.100", "192.168.20.10",
            "TCP", 22, "ALLOW",
        ),
        (
            "LAN → Firewall HTTPS",
            "192.168.10.100", "192.168.10.1",
            "TCP", 443, "ALLOW",
        ),
    ]

    st.caption(
        "Beklenen kararlar sağlıklı başlangıç "
        "yapılandırmasına göre tanımlanmıştır."
    )

    if st.button(
        "Tüm Güvenlik Testlerini Çalıştır",
        width="stretch",
    ):

        results = []

        for name, source, target, proto, p, expected in scenarios:

            decision = firewall.evaluate(
                source,
                target,
                proto,
                p,
            )

            monitor.record_traffic(
                source,
                target,
                proto,
                p,
                decision,
            )

            results.append({
                "Senaryo": name,
                "Beklenen": expected,
                "Gerçekleşen": decision.action,
                "Kural": decision.rule,
                "Sonuç": (
                    "PASSED"
                    if decision.action == expected
                    else "FAILED"
                ),
            })

        context["traffic_suite"] = results

    if results := context.get("traffic_suite"):
        st.caption("Son çalıştırılan güvenlik testi")
        passed = sum(
            row["Sonuç"] == "PASSED"
            for row in results
        )

        c1, c2, c3 = st.columns(3)

        c1.metric("Toplam Test", len(results))
        c2.metric("Başarılı", passed)
        c3.metric("Başarı Oranı", f"%{passed / len(results) * 100:.0f}")

        def color_result(value):

            if value in {"ALLOW", "PASSED"}:
                return (
                    "background-color: #DCFCE7;"
                    "color: #166534;"
                    "font-weight: bold;"
                )

            if value in {"DENY", "FAILED"}:
                return (
                    "background-color: #FEE2E2;"
                    "color: #991B1B;"
                    "font-weight: bold;"
                )

            return ""

        df = pd.DataFrame(results)

        st.dataframe(
            df.style.map(
                color_result,
                subset=[
                    "Beklenen",
                    "Gerçekleşen",
                    "Sonuç",
                ],
            ),
            width="stretch",
            hide_index=True,
        )

        if passed == len(results):

            st.success(
                "Tüm güvenlik politikaları doğrulandı."
            )

        else:

            st.warning(
                "Aktif yapılandırma başlangıç "
                "güvenlik politikalarından farklı."
            )

    st.divider()

    st.subheader("Trafik İstatistikleri")

    stats = monitor.get_statistics()

    a, b, c = st.columns(3)

    a.metric(
        "Toplam İstek",
        stats["traffic_requests"],
    )

    b.metric(
        "İzin Verilen",
        stats["allowed_requests"],
    )

    c.metric(
        "Engellenen",
        stats["denied_requests"],
    )