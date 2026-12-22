import hashlib
import os
import re
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory

import streamlit as st

from simulation.core.backup_engine import BackupEngine
from simulation.core.firewall_engine import FirewallEngine
from simulation.core.monitoring import MonitoringEngine
from simulation.core.recovery_engine import RecoveryEngine
from simulation.core.scheduler import BackupSchedule


RUNTIME = Path(__file__).resolve().parents[1] / "runtime"


def refresh_archive(context):
    context["backups"], context["invalid_backups"] = context["backup"].discover()


def open_local_archive(context, code, *, create=False):
    code = code.strip().lower()
    if re.fullmatch(r"[0-9a-f]{64}", code):
        namespace = hashlib.sha256(code.encode("ascii")).hexdigest()
    elif not create and re.fullmatch(r"[0-9a-f]{32}", code):
        # Legacy local session archive. An existing private directory is required.
        namespace = code
    else:
        raise ValueError("Invalid archive access code")
    if context["recovery"].active_incident or context["schedule"].enabled:
        raise RuntimeError("Stop automation and finish recovery before changing archives")
    path = RUNTIME / "backups" / namespace
    if not create and not path.is_dir():
        raise ValueError("Unknown archive")
    engine = BackupEngine(path)
    valid, invalid = engine.discover()
    context["backup"] = context["recovery"].backup_engine = engine
    context["backups"], context["invalid_backups"] = valid, invalid
    context["local_archive_open"] = True
    context.pop("backup_verification", None)
    context.pop("backup_decryption", None)


def render_archive_controls(context):
    if os.environ.get("FIREWALLDR_STORAGE") != "local":
        st.caption("Arşiv bu tarayıcı oturumuna ait geçici depoda tutuluyor.")
        return
    with st.expander("Yerel kalıcı arşiv", expanded=not context.get("local_archive_open")):
        st.caption(
            "Bu özellik tek kullanıcılı yerel çalıştırma içindir. Erişim kodunu özel saklayın. "
            "Yeni oturumda aynı kodla arşivi açabilirsiniz. XML yedek parolası ayrıdır."
        )
        if st.button("Yeni yerel arşiv oluştur"):
            code = token_hex(32)
            try:
                open_local_archive(context, code, create=True)
                context["new_archive_code"] = code
            except (OSError, ValueError, RuntimeError):
                st.error("Yerel arşiv oluşturulamadı.")
        if "new_archive_code" in context:
            st.code(context["new_archive_code"], language=None)
            if st.button("Kodu gizle"):
                context.pop("new_archive_code")
                st.rerun()
        with st.form("open_local_archive", clear_on_submit=True):
            code = st.text_input("Arşiv erişim kodu", type="password", max_chars=64)
            if st.form_submit_button("Arşivi aç"):
                try:
                    open_local_archive(context, code)
                    context.pop("new_archive_code", None)
                    st.rerun()
                except (OSError, ValueError, RuntimeError):
                    st.error("Arşiv açılamadı. Kodu ve etkin işlemleri kontrol edin.")
        st.caption("Kalıcı arşiv açıldı." if context.get("local_archive_open")
                   else "Şu anda oturuma özel geçici depo kullanılıyor.")


def initialize_session():
    if "simulation_context" in st.session_state:
        return st.session_state.simulation_context

    temporary = TemporaryDirectory(prefix="firewalldr-session-")
    monitor = MonitoringEngine(persist=False)
    backup = BackupEngine(Path(temporary.name) / "backups")
    context = {
        "temporary": temporary,
        "backup": backup,
        "recovery": RecoveryEngine(FirewallEngine(), backup),
        "monitor": monitor,
        "schedule": BackupSchedule(),
        "backups": [],
        "invalid_backups": [],
        "last_recovery": None,
    }
    refresh_archive(context)
    monitor.log("INFO", "SYSTEM_STARTED", "Simülasyon oturumu başlatıldı.")
    st.session_state.simulation_context = context
    return context


def get_firewall():
    return initialize_session()["recovery"].firewall

