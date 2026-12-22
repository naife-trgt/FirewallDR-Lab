import streamlit as st
import pandas as pd

from cryptography.exceptions import InvalidTag

from simulation.core.network_config import DEFAULT_RULES


SCENARIOS = {
    "DR-01": {
        "title": "WAN Arayüz Kaybı",
        "description": (
            "WAN bağlantısı devre dışı bırakılır. "
            "DMZ HTTP hizmetine WAN erişimi kesilir."
        ),
        "method": "WAN arayüzünün yeniden etkinleştirilmesi",
    },
    "DR-02": {
        "title": "Firewall Kural Kaybı",
        "description": (
            "WAN_ALLOW_DMZ_HTTP kuralı silinir. "
            "HTTP erişimi varsayılan DENY nedeniyle kesilir."
        ),
        "method": "Şifreli XML yedeğinden kural kurtarma",
    },
    "DR-03": {
        "title": "Firewall VM Kaybı",
        "description": (
            "Firewall çevrim dışı bırakılır ve "
            "aktif yapılandırma kaybedilir."
        ),
        "method": "Yeni firewall nesnesine yedek aktarımı",
    },
}


def render_recovery_page(context):

    recovery = context["recovery"]
    monitor = context["monitor"]
    engine = context["backup"]
    firewall = recovery.firewall

    active = recovery.active_incident

    st.subheader("Felaket Kurtarma Merkezi")

    st.caption(
        "Üç farklı felaket senaryosunu oluşturun, "
        "sistemi kurtarın ve sonuçları ölçün."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Firewall",
        "ONLINE" if firewall.online else "OFFLINE",
    )

    c2.metric(
        "HTTP Hizmeti",
        "UP" if recovery.check_service() else "DOWN",
    )

    c3.metric(
        "Aktif Kurallar",
        f"{len(firewall.rules)} / {len(DEFAULT_RULES)}",
    )

    c4.metric(
        "Aktif Felaket",
        active or "YOK",
    )

    st.divider()

    if "recovery_notice" in context:

        st.success(
            context.pop("recovery_notice")
        )

    st.subheader("Felaket Senaryosu Seçimi")

    columns = st.columns(3)

    for column, (code, scenario) in zip(
        columns,
        SCENARIOS.items(),
    ):

        with column:

            with st.container(border=True):

                st.markdown(f"### {code}")
                st.markdown(
                    f"**{scenario['title']}**"
                )
                st.write(scenario["description"])
                st.caption(scenario["method"])

    if active is None:

        selected = st.radio(
            "Uygulanacak senaryo",
            list(SCENARIOS),
            format_func=lambda code: (
                f"{code} - {SCENARIOS[code]['title']}"
            ),
        )

        valid_backups = [
            item
            for item in context["backups"]
            if item["rule_count"] == len(DEFAULT_RULES)
            and engine.verify_backup(
                item["backup_id"]
            )["valid"]
        ]

        requires_backup = selected != "DR-01"

        if requires_backup and not valid_backups:

            st.warning(
                "Bu senaryodan önce Yedek Yönetimi "
                "sayfasında geçerli bir başlangıç "
                "yedeği oluşturun."
            )

        if st.button(
            "Felaket Senaryosunu Başlat",
            type="primary",
            width="stretch",
            disabled=(
                requires_backup
                and not valid_backups
            ),
        ):

            try:

                result = recovery.simulate_disaster(
                    selected
                )

                monitor.record_incident(result)

                st.rerun()

            except Exception as error:

                st.error(
                    f"Senaryo başlatılamadı: "
                    f"{type(error).__name__}"
                )

    else:

        st.error(
            f"{active} AKTİF — "
            "HTTP hizmeti erişilemez durumda."
        )

        st.write(
            "**Kurtarma yöntemi:**",
            SCENARIOS[active]["method"],
        )

        st.divider()

        st.subheader("Kurtarma İşlemi")

        backup_id = None
        password = None

        if active == "DR-01":

            st.info(
                "Bu senaryoda XML yedeği kullanılmaz. "
                "WAN arayüzü yeniden etkinleştirilir."
            )

            submitted = st.button(
                "WAN Arayüzünü Kurtar",
                type="primary",
                width="stretch",
            )

        else:

            backup_ids = [
                item["backup_id"]
                for item in context["backups"]
                if item["rule_count"] == len(DEFAULT_RULES)
                and engine.verify_backup(
                    item["backup_id"]
                )["valid"]
            ]

            if not backup_ids:

                st.error(
                    "Geçerli başlangıç yedeği bulunamadı."
                )

                return

            with st.form(
                "recovery_form",
                clear_on_submit=True,
            ):

                backup_id = st.selectbox(
                    "Kurtarma için kullanılacak yedek",
                    backup_ids,
                )

                password = st.text_input(
                    "Yedek parolası",
                    type="password",
                )

                submitted = st.form_submit_button(
                    "Şifreli Yedekten Kurtar",
                    type="primary",
                    width="stretch",
                )

        if submitted:

            try:

                with st.spinner(
                    "Kurtarma işlemi gerçekleştiriliyor..."
                ):

                    result = recovery.recover(
                        backup_id,
                        password,
                    )

                    monitor.record_recovery(result)

                    context["last_recovery"] = result

                    context["recovery_notice"] = (
                        f"{active} kurtarma işlemi tamamlandı."
                    )

                st.rerun()

            except InvalidTag:

                monitor.log(
                    "WARNING",
                    "RECOVERY_REJECTED",
                    "Backup authentication failed",
                    {"scenario": active},
                )

                st.error(
                    "Yanlış parola veya değiştirilmiş "
                    "şifreli içerik. Felaket durumu devam ediyor."
                )

            except Exception as error:

                monitor.log(
                    "ERROR",
                    "RECOVERY_FAILED",
                    "Recovery operation failed",
                    {
                        "scenario": active,
                        "error_type": type(error).__name__,
                    },
                )

                st.error(
                    "Kurtarma gerçekleştirilemedi."
                )

    st.divider()

    st.subheader("Son Kurtarma Sonuçları")

    result = context["last_recovery"]

    if result is None:

        st.info(
            "Henüz tamamlanmış kurtarma işlemi bulunmuyor."
        )

    else:

        st.caption(
            f"Son tamamlanan senaryo: {result['scenario']}"
        )

        a, b, c = st.columns(3)

        a.metric(
            "Hizmet Kesintisi",
            f"{result['observed_outage_seconds']:.3f} sn",
        )

        b.metric(
            "Kurtarma İşlem Süresi",
            f"{result['recovery_duration_seconds'] * 1000:.3f} ms",
        )

        c.metric(
            "Kurtarılan Kurallar",
            result["restored_rule_count"],
        )

        if result["rule_integrity"]:

            st.success(
                "Sekiz güvenlik kuralı ve kural sırası "
                "başlangıç yapılandırmasıyla eşleşiyor."
            )

        else:

            st.warning(
                "Kural bütünlüğü doğrulanamadı."
            )

        st.write(
            "**Şifreli yedek kullanıldı mı?**",
            "Evet" if result["backup_used"] else "Hayır",
        )

    st.divider()

    st.subheader("Kurtarma Geçmişi")

    if monitor.recovery_results:

        rows = []

        for item in monitor.recovery_results:

            rows.append({
                "Senaryo": item["scenario"],
                "Kesinti (sn)": item[
                    "observed_outage_seconds"
                ],
                "Kurtarma (ms)": round(
                    item["recovery_duration_seconds"]
                    * 1000,
                    3,
                ),
                "Kural Sayısı": item[
                    "restored_rule_count"
                ],
                "Yedek Kullanımı": (
                    "Evet" if item["backup_used"]
                    else "Hayır"
                ),
                "Durum": item["status"],
            })

        st.dataframe(
            pd.DataFrame(rows),
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "Ölçümler simülasyon ortamına aittir. "
        "Gerçek VMware deney sonuçlarından bağımsızdır."
    )