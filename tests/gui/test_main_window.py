"""CircuitVault v0.3.0 - Main Window Tests.

Uses the real DevicesPage and retains placeholders for
SensorsPage and ProjectsPage.

Runtime verification pending.
"""

import pytest

from PySide6.QtWidgets import QWidget

import app.main_window as module


@pytest.mark.parametrize(
    "key",
    [
        "dashboard",
        "components",
        "devices",
        "sensors",
        "projects",
    ],
)
def test_navigation(qtbot, database, monkeypatch, key):

    # Only replace pages that have not yet been upgraded.
    monkeypatch.setattr(module, "SensorsPage", QWidget)
    monkeypatch.setattr(module, "ProjectsPage", QWidget)

    window = module.MainWindow(database=database)

    qtbot.addWidget(window)

    window.navigate_to_page(key)

    assert window.get_current_page_name() == key
    assert window.get_current_page() is window.pages[key]
    assert window.navigation_buttons[key].isChecked()