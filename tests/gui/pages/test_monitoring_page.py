from database.database import DatabaseManager
from app.pages.monitoring_page import MonitoringPage
from app.pages.dashboard_page import DashboardPage
from app.dialogs.monitoring_settings_dialog import MonitoringSettingsDialog


def test_monitoring(qtbot, tmp_path):
    db = DatabaseManager(tmp_path / "qt.db")
    db.initialize_database()
    page = MonitoringPage(db)
    qtbot.addWidget(page)
    page.show()
    settings = MonitoringSettingsDialog(page.config, page.repo, page)
    settings.fields["cpu_percent"].setText("0")
    settings.save()
    assert page.repo.thresholds("local")["cpu_percent"] == 0
    page.begin()
    try:
        qtbot.waitUntil(lambda: bool(page.rows), timeout=10000)
        assert page.plot.ax.lines
        assert page.shutdown() is False
    finally:
        page.cancel()
        qtbot.waitUntil(lambda: page.worker is None, timeout=15000)
    page.refresh_page()
    assert page.rows and page.shutdown()
    assert page.repo.sessions()[0]["status"] == "Stopped"
    assert page.export_button.isEnabled()
    board = DashboardPage(database=db)
    qtbot.addWidget(board)
    assert (
        "failed" not in board.last_updated_label.text().lower()
    ), board.last_updated_label.text()
