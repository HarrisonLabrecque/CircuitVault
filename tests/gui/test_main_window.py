"""
CircuitVault v0.4.0 - Main Window Tests.

Uses the real DashboardPage, ComponentsPage, DevicesPage,
and SensorsPage. ProjectsPage remains a placeholder.

Runtime verification pending.
"""

import pytest

from PySide6.QtWidgets import QWidget

import app.main_window as module


@pytest.fixture
def window(qtbot, database, monkeypatch):
    """Create the main window using a temporary database."""

    monkeypatch.setattr(module, "ProjectsPage", QWidget)

    main_window = module.MainWindow(database=database)

    qtbot.addWidget(main_window)

    return main_window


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
def test_navigation(window, key):
    """Verify page navigation and sidebar selection."""

    window.navigate_to_page(key)

    assert window.get_current_page_name() == key
    assert window.get_current_page() is window.pages[key]
    assert window.navigation_buttons[key].isChecked()


def test_initial_page(window):
    """Verify the dashboard is the default page."""

    assert window.get_current_page_name() == "dashboard"
    assert window.get_current_page() is window.pages["dashboard"]


def test_registered_pages(window):
    """Verify all required application pages exist."""

    expected_pages = {
        "dashboard",
        "components",
        "devices",
        "sensors",
        "projects",
    }

    assert set(window.pages.keys()) == expected_pages


def test_sensor_page_initialization(window):
    """Verify that the real SensorsPage is initialized."""

    assert isinstance(
        window.pages["sensors"],
        module.SensorsPage,
    )


def test_sensor_service_initialization(window):
    """Verify the sensor service is available."""

    assert window.sensor_service is not None


def test_database_schema(window):
    """Verify the database uses schema version 4."""

    assert window.database.get_schema_version() == 4


def test_navigation_sequence(window):
    """Verify consecutive page transitions."""

    for key in (
        "components",
        "devices",
        "sensors",
        "projects",
        "dashboard",
    ):
        window.navigate_to_page(key)

        assert window.get_current_page_name() == key
        assert window.get_current_page() is window.pages[key]
        assert window.navigation_buttons[key].isChecked()