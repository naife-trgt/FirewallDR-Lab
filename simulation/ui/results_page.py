import json

import pandas as pd
import plotly.express as px
import streamlit as st

from simulation.core.lab_results import load_archive_totals, load_lab_runs


def _export_csv(frame, label, filename):
    st.download_button(label, frame.to_csv(index=False).encode("utf-8-sig"),
                       file_name=filename, mime="text/csv")


def render_results_page(context):
    monitor = context["monitor"]
    st.subheader("Deney Sonuçları ve Performans Analizi")
    real, simulation = st.tabs(["Gerçek VMware Deneyleri", "Canlı Simülasyon Sonuçları"])

    with real:
        rows, missing = load_lab_runs()
        totals = load_archive_totals()
        a, b, c = st.columns(3)
        a.metric("Doğrulanan senaryo", f"{len(rows)}/3")
        b.metric("Arşivlenen şifreli yedek", f"{totals[0]}/{totals[1]}" if totals else "—")
        c.metric("Arşiv doğrulama kontrolü", f"{totals[2]}/{totals[3]}" if totals else "—")
        if not totals:
            st.warning("Orijinal arşiv doğrulama raporu eksik veya okunamıyor.")
        if missing:
            st.warning("Geçerli özgün JSON/CSV ölçümü bulunamadı · " + ", ".join(missing))
        if rows:
            frame = pd.DataFrame(rows)
            st.dataframe(frame, width="stretch", hide_index=True)
            fig = px.bar(frame, x="Senaryo", y=["Kesinti (sn)", "Doğrulama (sn)"],
                         barmode="group", title="VMware hizmet kesintisi ve kurtarma doğrulaması",
                         color_discrete_sequence=["#2563EB", "#0D9488"], template="plotly_white")
            fig.update_layout(yaxis_title="Süre (saniye)", legend_title="Ölçüm")
            st.plotly_chart(fig, width="stretch")
            _export_csv(frame, "VMware Ölçümlerini İndir (CSV)", "real_lab_results.csv")

        st.caption("DR-02 ilk denemede zaman aşımına uğradı. Tablo başarılı tekrar koşusunu gösterir. "
                   "VMware süreleri manuel müdahaleyi içerir.")
        st.caption("Teslim notunda bildirilen diğer VMware sonuçları · 36/36 yazılım kontrolü, "
                   "9/9 kurtarma sonrası işlevsel kontrol ve sekiz özel firewall kuralı.")
        st.markdown("#### VMware nominal yedekleme ve arşivleme zamanlaması")
        st.write("Nominal zamanlama · pfSense yedekleme 5 dakika, Windows arşivleme 2 dakika.")
        st.caption("Garanti edilen RPO belirlenmemiştir. Bu koşuların kaynak dosyalarında "
                   "gerçek veri kaybı, kullanılan yedeğin yaşı ve algoritma işlem süresi ölçümleri yoktur.")

    with simulation:
        stats = monitor.get_statistics()
        a, b, c = st.columns(3)
        a.metric("Başlatılan felaket", stats["total_incidents"])
        b.metric("Doğrulanan kurtarma", stats["successful_recoveries"])
        rate = stats["recovery_success_rate"]
        c.metric("Tamamlanma oranı", f"%{rate}" if rate is not None else "—")
        st.markdown("#### RTO ve RPO ölçümleri")
        schedule = context["schedule"]
        if schedule.enabled:
            st.write(f"Nominal simülasyon yedekleme aralığı · {schedule.interval.total_seconds():.0f} sn")
        else:
            st.write("Nominal simülasyon yedekleme aralığı · otomatik yedekleme kapalı")
        st.caption("Simülasyon aralığı oturum zamanlayıcısının ayarıdır. "
                   "Garanti edilen RPO belirlenmemiştir.")
        if monitor.recovery_results:
            frame = pd.DataFrame([{
                "Senaryo": item["scenario"],
                "Kesinti (sn)": item["observed_outage_seconds"],
                "Doğrulamaya kadar (sn)": item["verification_elapsed_seconds"],
                "Algoritma (ms)": item["recovery_duration_seconds"] * 1000,
                "Olay anında yedek yaşı (sn)": item["backup_age_seconds"],
                "Kaybedilen başlangıç kuralı": item["configuration_loss_rules"],
                "Kurtarılan kural": item["restored_rule_count"],
            } for item in monitor.recovery_results])
            st.dataframe(frame, width="stretch", hide_index=True)
            _export_csv(frame, "Simülasyon Sonuçlarını İndir (CSV)", "simulation_results.csv")
        else:
            st.info("Bu oturumda doğrulanmış kurtarma henüz yok.")
        st.caption("Kaybedilen kural sayısı, olay öncesi başlangıç politikası ile kurtarılan "
                   "politika arasındaki ölçülen farktır. Simülasyon, yapılandırma değişikliği geçmişi tutmaz. "
                   "DR-01'de yedek yaşı uygulanmaz.")
        st.download_button(
            "Oturum Raporunu İndir (JSON)",
            data=json.dumps(monitor.export_results(), ensure_ascii=False, indent=2).encode("utf-8"),
            file_name="simulation_session_report.json", mime="application/json",
        )

