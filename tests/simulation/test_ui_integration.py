from functools import partial
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from streamlit.testing.v1 import AppTest

from simulation.core.lab_results import RUNS, load_archive_totals, load_lab_runs
from simulation.ui import results_page, session_manager


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(session_manager, "TemporaryDirectory", partial(TemporaryDirectory, dir=tmp_path))
    monkeypatch.setenv("FIREWALLDR_STORAGE", "temporary")
    monkeypatch.setattr(results_page, "load_lab_runs", lambda: load_lab_runs(tmp_path))
    monkeypatch.setattr(results_page, "load_archive_totals",
                        lambda: load_archive_totals(tmp_path / "archive.json"))
    script = Path(__file__).resolve().parents[2] / "simulation" / "app.py"
    return AppTest.from_file(script, default_timeout=20).run()


def navigate(app, page):
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception


def button(app, label):
    return next(widget for widget in app.button if widget.label == label)


def test_seven_pages_and_persistent_traffic(app):
    assert not app.exception
    for page in ("Ağ Mimarisi", "Trafik Testleri", "Yedek Yönetimi", "Felaket Kurtarma",
                 "Deney Sonuçları", "Sistem Logları", "Kontrol Paneli"):
        navigate(app, page)
    navigate(app, "Deney Sonuçları")
    real, simulation = app.tabs
    assert any("pfSense yedekleme 5 dakika, Windows arşivleme 2 dakika" in element.value
               and "Nominal zamanlama" in element.value for element in real.markdown)
    assert any("Garanti edilen RPO belirlenmemiştir" in element.value for element in real.caption)
    assert any("Nominal simülasyon yedekleme aralığı" in element.value for element in simulation.markdown)
    assert any("Garanti edilen RPO belirlenmemiştir" in element.value for element in simulation.caption)
    navigate(app, "Trafik Testleri")
    button(app, "Trafik İsteğini Test Et").click().run()
    assert app.success and "ALLOW" in app.success[0].value
    navigate(app, "Sistem Logları")
    assert len(app.multiselect) == 3 and len(app.date_input) == 1
    navigate(app, "Trafik Testleri")
    assert app.success and "ALLOW" in app.success[0].value


def test_manual_backup_and_dr02_retry(app, password):
    navigate(app, "Yedek Yönetimi")
    next(w for w in app.text_input if w.label == "Yedekleme parolası").set_value(password)
    next(w for w in app.text_input if w.label == "Parolayı doğrula").set_value(password)
    button(app, "Şifreli Yedek Oluştur").click().run()
    assert not app.exception and app.session_state.simulation_context["backups"]
    button(app, "SHA256 ve Arşiv Bütünlüğünü Doğrula").click().run()
    app.run()
    assert any("bütünlüğü doğrulandı" in element.value for element in app.success)
    navigate(app, "Felaket Kurtarma")
    next(w for w in app.radio if w.label == "Uygulanacak senaryo").set_value("DR-02").run()
    button(app, "Felaket Senaryosunu Başlat").click().run()
    next(w for w in app.text_input if w.label == "Yedek parolası").set_value("wrong-" + password)
    button(app, "Şifreli Yedekten Kurtar").click().run()
    context = app.session_state.simulation_context
    assert context["recovery"].active_incident == "DR-02"
    assert any("Yanlış parola" in element.value for element in app.error)
    next(w for w in app.text_input if w.label == "Yedek parolası").set_value(password)
    button(app, "Şifreli Yedekten Kurtar").click().run()
    assert not app.exception
    assert context["recovery"].active_incident is None
    assert context["last_recovery"]["rule_integrity"]
    assert password not in str(context["monitor"].export_results())


def test_lab_loader_missing_data(tmp_path):
    assert load_lab_runs(tmp_path) == ([], ["DR-01", "DR-02", "DR-03"])
    assert load_archive_totals(tmp_path / "missing") is None


def test_lab_loader_cross_checks_csv(tmp_path):
    run = RUNS["DR-01"][0]
    summary = tmp_path / f"{run}_summary.json"
    csv = tmp_path / f"{run}_measurements.csv"
    summary.write_text(json.dumps({
        "experiment": "DR-01", "status": "RECOVERY_CONFIRMED",
        "total_probes": 2, "successful_probes": 1, "failed_probes": 1,
        "observed_outage_seconds": 1.5, "detection_to_confirmed_recovery_seconds": 2.5,
    }), encoding="utf-8")
    csv.write_text("service_status\nDOWN\nUP\n", encoding="utf-8")
    rows, missing = load_lab_runs(tmp_path)
    assert rows[0]["Kesinti (sn)"] == 1.5 and missing == ["DR-02", "DR-03"]
    csv.write_text("service_status\nUP\nUP\n", encoding="utf-8")
    assert load_lab_runs(tmp_path)[0] == []
    archive = tmp_path / "archive.json"
    archive.write_text(json.dumps({"total_backups": 1, "passed": 0,
                                   "results": [{"checks": {"a": True, "b": False}}]}))
    assert load_archive_totals(archive) == (0, 1, 1, 2)


def test_automatic_schedule_runs_outside_backup_page(app, password):
    navigate(app, "Yedek Yönetimi")
    next(w for w in app.text_input if w.label == "Otomasyon parolası").set_value(password)
    button(app, "Otomatik yedeklemeyi başlat").click().run()
    context = app.session_state.simulation_context
    schedule = context["schedule"]
    assert schedule.enabled
    schedule.next_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    navigate(app, "Kontrol Paneli")
    assert schedule.successes == 1
    assert len(context["backups"]) == 1
    navigate(app, "Yedek Yönetimi")
    button(app, "Otomatik yedeklemeyi durdur").click().run()
    assert not app.exception and not schedule.enabled and schedule._password is None

