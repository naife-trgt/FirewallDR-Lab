import json

import pandas as pd
import streamlit as st
from cryptography.exceptions import InvalidTag

from simulation.ui.automation import render_schedule_controls
from simulation.ui.session_manager import refresh_archive, render_archive_controls


def render_backup_page(context):
    recovery = context["recovery"]
    monitor = context["monitor"]
    st.subheader("Şifreli Yedek Yönetimi")
    render_archive_controls(context)
    engine = context["backup"]
    render_schedule_controls(context)

    st.divider()
    st.subheader("Yeni Yedek Oluştur")
    blocked = recovery.active_incident is not None
    if blocked:
        st.warning("Aktif felaket sırasında yeni yedek oluşturulamaz.")
    if context.pop("backup_notice", False):
        st.success("Şifreli yedek başarıyla oluşturuldu.")
    with st.form("create_backup_form", clear_on_submit=True):
        password = st.text_input("Yedekleme parolası", type="password", max_chars=1024)
        confirmation = st.text_input("Parolayı doğrula", type="password", max_chars=1024)
        st.caption("16–1024 karakter kullanın. Kurtarma için aynı parola gerekir.")
        submitted = st.form_submit_button("Şifreli Yedek Oluştur", type="primary", disabled=blocked)
    if submitted:
        if password != confirmation or len(password) < 16:
            st.error("Parolalar eşleşmeli ve en az 16 karakter olmalıdır.")
        else:
            try:
                result = recovery.create_backup(password)
            except (OSError, RuntimeError, ValueError, UnicodeError):
                monitor.log("ERROR", "BACKUP_FAILED", "Yedekleme başarısız.")
                st.error("Yedekleme başarısız. Firewall durumunu ve arşiv kapasitesini kontrol edin.")
            else:
                monitor.record_backup(result)
                refresh_archive(context)
                context["backup_notice"] = True
                st.rerun()

    st.divider()
    st.subheader("Yedek Arşivi")
    if st.button("Arşivi yeniden tara"):
        refresh_archive(context)
    if context["invalid_backups"]:
        st.warning("Bütünlüğü doğrulanamayan kayıtlar")
        st.dataframe({"Yedek ID": context["invalid_backups"]}, hide_index=True)
    if not context["backups"]:
        st.info("Bu arşivde geçerli yedek bulunamadı.")
        return

    st.dataframe(pd.DataFrame([{
        "Yedek ID": item["backup_id"], "Tarih (UTC)": item["created_at"],
        "Boyut (B)": item["size_bytes"], "Kural Sayısı": item["rule_count"],
    } for item in context["backups"]]), width="stretch", hide_index=True)
    items = {item["backup_id"]: item for item in context["backups"]}
    selected = st.selectbox("İncelenecek yedek", list(items))
    item = items[selected]
    st.caption(f"{item['encryption']} · {item['key_derivation']} · {item['kdf_iterations']} iterasyon")
    st.write("SHA256")
    st.code(item["sha256"], language=None)

    if st.button("SHA256 ve Arşiv Bütünlüğünü Doğrula"):
        verification = engine.verify_backup(selected)
        context["backup_verification"] = (selected, verification)
        monitor.log(
            "SUCCESS" if verification["valid"] else "ERROR", "BACKUP_VERIFIED",
            "Arşiv bütünlüğü kontrol edildi.", {"backup_id": selected, "valid": verification["valid"]},
        )
    last = context.get("backup_verification")
    if last and last[0] == selected:
        verification = last[1]
        st.dataframe([{"Kontrol": name, "Sonuç": "PASSED" if passed else "FAILED"}
                      for name, passed in verification["checks"].items()], hide_index=True)
        if verification["valid"]:
            st.success("Yedek bütünlüğü doğrulandı.")
        else:
            st.error("Yedek bütünlüğü doğrulanamadı.")

    with st.form("decrypt_test_form", clear_on_submit=True):
        password = st.text_input("Yedek parolası", type="password", max_chars=1024)
        submitted = st.form_submit_button("Şifre Çözmeyi Test Et")
    if submitted:
        try:
            size = len(engine.read_backup(selected, password))
        except InvalidTag:
            monitor.log("WARNING", "DECRYPTION_REJECTED", "Yedek kimlik doğrulaması başarısız.",
                        {"backup_id": selected})
            context["backup_decryption"] = (selected, None, "Yanlış parola veya değiştirilmiş içerik.")
        except (OSError, ValueError, RecursionError):
            context["backup_decryption"] = (selected, None, "Yedek okunamadı veya parola geçersiz.")
        else:
            monitor.log("SUCCESS", "DECRYPTION_VERIFIED", "Yedek şifresi doğrulandı.",
                        {"backup_id": selected})
            context["backup_decryption"] = (selected, size, None)

    last = context.get("backup_decryption")
    if last and last[0] == selected:
        _, size, error = last
        if error:
            st.error(error)
        else:
            st.success(f"Şifre çözme ve AES-GCM doğrulaması başarılı. XML boyutu {size} bayt.")

    try:
        metadata, encrypted = engine.read_verified(selected)
    except (OSError, ValueError, RecursionError):
        st.warning("Bütünlüğü doğrulanamayan yedek indirilemez.")
    else:
        col1, col2 = st.columns(2)
        col1.download_button("Şifreli Yedeği İndir", data=encrypted,
                             file_name=f"{selected}.enc", mime="application/octet-stream")
        col2.download_button("Metadata İndir", data=json.dumps(metadata, indent=2),
                             file_name=f"{selected}.json", mime="application/json")

