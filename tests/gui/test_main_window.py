import pytest
from PySide6.QtWidgets import QWidget

@pytest.mark.parametrize("key", ["dashboard","components","devices","sensors","projects"])
def test_navigation(qtbot, database, monkeypatch, key):
    import app.main_window as module
    # Stub legacy pages: their database contracts have not been verified.
    for name in ("DevicesPage","SensorsPage","ProjectsPage"):
        monkeypatch.setattr(module,name,QWidget)
    window = module.MainWindow(database=database)
    qtbot.addWidget(window)
    window.navigate_to_page(key)
    assert window.current_page == key
    assert window.page_container.currentWidget() is window.get_page(key)
    assert window.navigation_buttons[key].isChecked()
