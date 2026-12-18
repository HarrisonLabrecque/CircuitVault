"""
CircuitVault v0.5.0 - Main Window Tests.
File: tests/gui/test_main_window.py

Tests:
    - Main window initialization
    - Default dashboard page
    - Registered application pages
    - Sidebar navigation
    - Sensor page initialization
    - Sensor service initialization
    - Hardware monitoring page initialization
    - Database schema version 5
    - Consecutive page transitions

Uses the real DashboardPage, ComponentsPage, DevicesPage,
SensorsPage, and MonitoringPage.

ProjectsPage remains a placeholder.

Assumes the hardware monitoring page is registered as "monitoring".
Runtime verification pending.
"""

import pytest

from PySide6.QtWidgets import QWidget

import app.main_window as module

from database.migrations import CURRENT_SCHEMA_VERSION


# ============================================================
# MAIN WINDOW FIXTURE
# ============================================================

@pytest.fixture
def window(qtbot, database, monkeypatch):
    """Create the main window using a temporary database."""

    monkeypatch.setattr(module, "ProjectsPage", QWidget)

    main_window = module.MainWindow(database=database)

    qtbot.addWidget(main_window)

    return main_window


# ============================================================
# MAIN WINDOW INITIALIZATION
# ============================================================

def test_main_window_initialization(window):
    """Verify that the main window initializes successfully."""

    assert window is not None
    assert window.database is not None
    assert window.pages
    assert window.navigation_buttons


# ============================================================
# PAGE NAVIGATION
# ============================================================

@pytest.mark.parametrize(
    "key",
    [
        "dashboard",
        "components",
        "devices",
        "sensors",
        "projects",
        "monitoring",
    ],
)
def test_navigation(window, key):
    """Verify page navigation and sidebar selection."""

    window.navigate_to_page(key)

    assert window.get_current_page_name() == key
    assert window.get_current_page() is window.pages[key]
    assert window.navigation_buttons[key].isChecked()


# ============================================================
# DEFAULT PAGE
# ============================================================

def test_initial_page(window):
    """Verify the dashboard is the default page."""

    assert window.get_current_page_name() == "dashboard"

    assert (
        window.get_current_page()
        is window.pages["dashboard"]
    )

    assert window.navigation_buttons["dashboard"].isChecked()


# ============================================================
# REGISTERED APPLICATION PAGES
# ============================================================

def test_registered_pages(window):
    """Verify all v0.5.0 application pages exist."""

    expected_pages = {
        "dashboard",
        "components",
        "devices",
        "sensors",
        "projects",
        "monitoring",
    }

    assert set(window.pages.keys()) == expected_pages


def test_registered_navigation_buttons(window):
    """Verify every registered page has a navigation button."""

    assert set(window.pages.keys()) <= set(
        window.navigation_buttons.keys()
    )


def test_registered_page_widgets(window):
    """Verify all registered pages are valid Qt widgets."""

    for page in window.pages.values():

        assert isinstance(page, QWidget)


# ============================================================
# SENSOR PAGE INITIALIZATION
# ============================================================

def test_sensor_page_initialization(window):
    """Verify that the real SensorsPage is initialized."""

    assert isinstance(
        window.pages["sensors"],
        module.SensorsPage,
    )


def test_sensor_service_initialization(window):
    """Verify the sensor service is available."""

    assert window.sensor_service is not None


# ============================================================
# HARDWARE MONITORING PAGE
# ============================================================

def test_monitoring_page_initialization(window):
    """Verify that the hardware monitoring page is initialized."""

    assert "monitoring" in window.pages

    assert isinstance(
        window.pages["monitoring"],
        QWidget,
    )


def test_monitoring_navigation(window):
    """Verify navigation to the hardware monitoring page."""

    window.navigate_to_page("monitoring")

    assert (
        window.get_current_page_name()
        == "monitoring"
    )

    assert (
        window.get_current_page()
        is window.pages["monitoring"]
    )

    assert window.navigation_buttons["monitoring"].isChecked()


def test_monitoring_page_persistence(window):
    """Verify navigation does not recreate the monitoring page."""

    original_page = window.pages["monitoring"]

    window.navigate_to_page("monitoring")
    window.navigate_to_page("dashboard")
    window.navigate_to_page("monitoring")

    assert window.pages["monitoring"] is original_page
    assert window.get_current_page() is original_page


# ============================================================
# DATABASE SCHEMA VERSION 5
# ============================================================

def test_database_schema(window):
    """Verify the database uses schema version 5."""

    assert CURRENT_SCHEMA_VERSION == 5

    assert (
        window.database.get_schema_version()
        == CURRENT_SCHEMA_VERSION
    )


def test_database_integrity(window):
    """Verify main window initialization preserves database integrity."""

    assert window.database.check_database_integrity() is True

    assert window.database.check_foreign_key_integrity() == []


# ============================================================
# NAVIGATION SEQUENCE
# ============================================================

def test_navigation_sequence(window):
    """Verify consecutive page transitions."""

    for key in (
        "components",
        "devices",
        "sensors",
        "monitoring",
        "projects",
        "dashboard",
    ):

        window.navigate_to_page(key)

        assert window.get_current_page_name() == key

        assert (
            window.get_current_page()
            is window.pages[key]
        )

        assert window.navigation_buttons[key].isChecked()


def test_repeated_navigation(window):
    """Verify repeated navigation to the same page is safe."""

    for _ in range(3):

        window.navigate_to_page("monitoring")

        assert (
            window.get_current_page_name()
            == "monitoring"
        )

        assert (
            window.get_current_page()
            is window.pages["monitoring"]
        )


def test_return_to_dashboard(window):
    """Verify returning from monitoring to the dashboard."""

    window.navigate_to_page("monitoring")
    window.navigate_to_page("dashboard")

    assert window.get_current_page_name() == "dashboard"

    assert (
        window.get_current_page()
        is window.pages["dashboard"]
    )

    assert window.navigation_buttons["dashboard"].isChecked()


