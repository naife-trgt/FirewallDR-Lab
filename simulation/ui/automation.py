import streamlit as st

from simulation.ui.session_manager import refresh_archive


def render_schedule_status(context):
    schedule = context["schedule"]

    @st.fragment(run_every=1 if schedule.enabled else None)
    def tick():
        failures = schedule.failures
        result = schedule.tick(context["recovery"])
        if result is not None:
            context["monitor"].record_backup(result, automatic=True)
            refresh_archive(context)
            st.rerun()
        if schedule.failures != failures:
            context["monitor"].log("ERROR", "AUTO_BACKUP_FAILED", "Otomatik yedekleme başarısız.")
            st.rerun()
        if schedule.enabled:
            if context["recovery"].active_incident:
                st.warning("Otomatik yedekleme felaket bitene kadar duraklatıldı.")
            else:
                st.caption(f"Sonraki otomatik yedeklemeye {schedule.countdown()} sn")

    tick()


def render_schedule_controls(context):
    schedule = context["schedule"]
    st.subheader("Otomatik Yedekleme Simülasyonu")
    st.caption(
        "Zamanlayıcı tarayıcı oturumu bağlıyken çalışır. Gerçek laboratuvarın systemd "
        "otomasyonu ayrı çalışır. Otomasyon parolası oturum belleğinde tutulur ve "
        "durdurulduğunda zamanlayıcıdan temizlenir."
    )
    if schedule.enabled:
        if st.button("Otomatik yedeklemeyi durdur"):
            schedule.stop()
            st.rerun()
    else:
        with st.form("backup_schedule", clear_on_submit=True):
            seconds = st.selectbox("Yedekleme aralığı", (15, 30, 60, 120, 300),
                                   index=4, format_func=lambda value: f"{value} sn")
            password = st.text_input("Otomasyon parolası", type="password", max_chars=1024)
            if st.form_submit_button("Otomatik yedeklemeyi başlat"):
                try:
                    schedule.start(seconds, password)
                    st.rerun()
                except ValueError:
                    st.error("Parola 16–1024 karakter olmalıdır.")

    a, b = st.columns(2)
    a.metric("Başarılı otomatik yedekleme", schedule.successes)
    b.metric("Başarısız otomatik yedekleme", schedule.failures)
    last = schedule.last_backup_at
    next_at = schedule.next_at
    st.write("Son başarılı yedek (UTC)", last.isoformat(timespec="seconds") if last else "—")
    st.write("Sonraki planlanan yedek (UTC)", next_at.isoformat(timespec="seconds") if next_at else "—")
    if schedule.history:
        st.dataframe(list(schedule.history), width="stretch", hide_index=True)

