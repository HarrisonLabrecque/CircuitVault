"""
CircuitVault - Main Window
Version: 0.5.0
File: app/main_window.py

Responsibilities:
    - Initialize application services and repositories
    - Manage sidebar navigation
    - Integrate inventory and device discovery
    - Coordinate communication between application pages
    - Manage application menus and status bar
    - Provide database maintenance utilities
    - Handle safe application shutdown

Integration notes:
    - Uses database schema version 5.
    - Shares database and service instances where supported.
    - SensorsPage receives the shared SensorService; ProjectsPage retains its constructor.
    - DiscoveryService is assumed to accept the scanner and repositories
      through keyword arguments.
    - Runtime integration testing remains pending.
    - DevicesPage constructor is checked before instantiation to expose
      stale imports or incompatible test doubles without hiding errors.
"""

import logging
import inspect

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QSize, Slot
from PySide6.QtGui import QAction, QKeySequence, QCloseEvent

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QStackedWidget,
    QButtonGroup,
    QFrame,
    QMessageBox,
    QFileDialog,
    QDialog,
    QPlainTextEdit,
    QSizePolicy,
)

from database.database import DatabaseManager
from database.component_repository import ComponentRepository
from database.device_repository import DeviceRepository
from database.discovery_repository import DiscoveryRepository

from services.inventory_service import InventoryService
from services.csv_service import CSVService
from services.discovery_service import DiscoveryService
from services.sensor_service import SensorService

from network.interface_manager import InterfaceManager
from network.mdns_discovery import MDNSDiscovery
from network.serial_discovery import SerialDiscovery
from network.device_classifier import DeviceClassifier
from network.scanner import NetworkScanner

from app.pages.dashboard_page import DashboardPage
from app.pages.components_page import ComponentsPage
from app.pages.devices_page import DevicesPage
from app.pages.sensors_page import SensorsPage
from app.pages.monitoring_page import MonitoringPage
from app.pages.projects_page import ProjectsPage


LOGGER = logging.getLogger(__name__)

APPLICATION_NAME = "CircuitVault"
APPLICATION_VERSION = "0.5.0"
APPLICATION_DESCRIPTION = (
    "Electronics Inventory and Hardware Management"
)


# ============================================================
# NAVIGATION BUTTON
# ============================================================

class NavigationButton(QPushButton):
    """Sidebar navigation button."""

    def __init__(
        self,
        text: str,
        parent: Optional[QWidget] = None,
    ):

        super().__init__(text, parent)

        self.setObjectName("NavigationButton")
        self.setCheckable(True)
        self.setMinimumHeight(44)

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )


# ============================================================
# MAIN WINDOW
# ============================================================

class MainWindow(QMainWindow):
    """Main CircuitVault application window."""

    PAGE_DEFINITIONS = (
        ("dashboard", "Dashboard"),
        ("components", "Components"),
        ("devices", "Devices"),
        ("sensors", "Sensors"),
        ("projects", "Projects"),
        ("monitoring", "Monitoring"),
    )

    REFRESH_METHODS = (
        "refresh_page",
        "refresh_dashboard",
        "refresh_devices",
        "refresh_components",
        "refresh_sensors",
        "refresh_projects",
        "refresh",
        "load_data",
    )

    def __init__(
        self,
        database: Optional[DatabaseManager] = None,
        parent: Optional[QWidget] = None,
    ):

        super().__init__(parent)

        self.database = (
            database
            if database is not None
            else DatabaseManager()
        )

        self.database.initialize_database()

        self.pages: dict[str, QWidget] = {}
        self.page_indexes: dict[str, int] = {}
        self.navigation_buttons = {}
        self.navigation_actions = {}

        self.current_page_name = ""
        self._shutdown_in_progress = False

        self.initialize_services()
        self.configure_window()
        self.setup_ui()
        self.initialize_pages()
        self.create_menu_bar()
        self.create_status_bar()
        self.connect_signals()

        self.navigate_to_page("dashboard")

        LOGGER.info(
            "%s v%s initialized successfully.",
            APPLICATION_NAME,
            APPLICATION_VERSION,
        )

    # ========================================================
    # APPLICATION SERVICES
    # ========================================================

    def initialize_services(self) -> None:

        # Inventory repositories and services

        self.component_repository = ComponentRepository(
            self.database
        )

        self.inventory_service = InventoryService(
            self.component_repository
        )

        self.csv_service = CSVService(
            self.inventory_service
        )

        # Device discovery repositories

        self.device_repository = DeviceRepository(
            self.database
        )

        self.discovery_repository = DiscoveryRepository(
            self.database
        )

        # Discovery engines

        self.interface_manager = InterfaceManager()

        self.mdns_discovery = MDNSDiscovery(
            interface_manager=self.interface_manager,
        )

        self.serial_discovery = SerialDiscovery()

        self.device_classifier = DeviceClassifier()

        self.network_scanner = NetworkScanner(
            interface_manager=self.interface_manager,
            mdns_discovery=self.mdns_discovery,
            serial_discovery=self.serial_discovery,
            device_classifier=self.device_classifier,
        )

        # Shared discovery service

        self.discovery_service = DiscoveryService(
            database=self.database,
            scanner=self.network_scanner,
            device_repository=self.device_repository,
            discovery_repository=self.discovery_repository,
        )

        self.sensor_service = SensorService(self.database)

        LOGGER.info(
            "Application services initialized."
        )

    # ========================================================
    # WINDOW CONFIGURATION
    # ========================================================

    def configure_window(self) -> None:

        self.setObjectName("MainWindow")

        self.setWindowTitle(
            f"{APPLICATION_NAME} — "
            f"{APPLICATION_DESCRIPTION}"
        )

        self.setMinimumSize(1100, 700)
        self.resize(1440, 900)

        self.setIconSize(QSize(24, 24))

    # ========================================================
    # USER INTERFACE
    # ========================================================

    def setup_ui(self) -> None:

        self.central_widget = QWidget()

        self.central_widget.setObjectName(
            "CentralWidget"
        )

        self.setCentralWidget(
            self.central_widget
        )

        self.main_layout = QHBoxLayout(
            self.central_widget
        )

        self.main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        self.main_layout.setSpacing(0)

        self.sidebar = self.create_sidebar()

        self.page_stack = QStackedWidget()

        self.page_stack.setObjectName(
            "PageStack"
        )

        self.main_layout.addWidget(
            self.sidebar
        )

        self.main_layout.addWidget(
            self.page_stack,
            1,
        )

    # ========================================================
    # SIDEBAR
    # ========================================================

    def create_sidebar(self) -> QWidget:

        sidebar = QWidget()

        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(
            16, 24, 16, 18
        )

        layout.setSpacing(8)

        # Application branding

        title = QLabel(APPLICATION_NAME)

        title.setObjectName(
            "ApplicationTitle"
        )

        subtitle = QLabel(
            "Electronics Manager"
        )

        subtitle.setObjectName(
            "ApplicationSubtitle"
        )

        subtitle.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(subtitle)

        layout.addSpacing(24)

        separator = QFrame()

        separator.setObjectName(
            "SidebarSeparator"
        )

        separator.setFrameShape(
            QFrame.Shape.HLine
        )

        layout.addWidget(separator)
        layout.addSpacing(12)

        # Navigation

        navigation_label = QLabel("WORKSPACE")

        navigation_label.setObjectName(
            "NavigationSectionTitle"
        )

        layout.addWidget(navigation_label)

        self.navigation_group = QButtonGroup(self)

        self.navigation_group.setExclusive(True)

        for page_name, display_name in self.PAGE_DEFINITIONS:

            button = NavigationButton(
                display_name
            )

            self.navigation_group.addButton(
                button
            )

            self.navigation_buttons[page_name] = button

            button.clicked.connect(
                lambda checked=False, page=page_name:
                self.navigate_to_page(page)
            )

            layout.addWidget(button)

        layout.addStretch()

        # Discovery shortcut

        discovery_separator = QFrame()

        discovery_separator.setFrameShape(
            QFrame.Shape.HLine
        )

        discovery_separator.setObjectName(
            "SidebarSeparator"
        )

        layout.addWidget(
            discovery_separator
        )

        self.sidebar_discovery_button = QPushButton(
            "Discover Devices"
        )

        self.sidebar_discovery_button.setObjectName(
            "PrimaryButton"
        )

        self.sidebar_discovery_button.setMinimumHeight(
            40
        )

        self.sidebar_discovery_button.clicked.connect(
            self.open_device_discovery
        )

        layout.addWidget(
            self.sidebar_discovery_button
        )

        layout.addSpacing(12)

        # Version information

        self.version_label = QLabel(
            f"Version {APPLICATION_VERSION}"
        )

        self.version_label.setObjectName(
            "VersionLabel"
        )

        development_label = QLabel(
            "Development Build"
        )

        development_label.setObjectName(
            "ApplicationSubtitle"
        )

        layout.addWidget(self.version_label)
        layout.addWidget(development_label)

        return sidebar

    # ========================================================
    # PAGE INITIALIZATION
    # ========================================================

    def initialize_pages(self) -> None:

        self.dashboard_page = DashboardPage(
            database=self.database,
            inventory_service=self.inventory_service,
            discovery_service=self.discovery_service,
        )

        self.components_page = ComponentsPage(
            inventory_service=self.inventory_service,
            csv_service=self.csv_service,
        )

        device_dependencies = {
            "database": self.database,
            "device_repository": self.device_repository,
            "discovery_service": self.discovery_service,
        }

        # Do not silently discard dependencies or fall back to a real
        # database when an outdated page or test double is imported.
        parameters = inspect.signature(DevicesPage.__init__).parameters
        missing = set(device_dependencies) - set(parameters)
        if missing:
            raise TypeError(
                f"Incompatible DevicesPage from {DevicesPage.__module__}: "
                f"{inspect.signature(DevicesPage.__init__)}. "
                f"Missing explicit parameters: {', '.join(sorted(missing))}. "
                "Check the imported class and pytest monkeypatch fixtures."
            )

        self.devices_page = DevicesPage(**device_dependencies)

        self.sensors_page = SensorsPage(
            database=self.database,
            sensor_service=self.sensor_service,
        )

        self.projects_page = ProjectsPage()

        self.register_page(
            "dashboard",
            self.dashboard_page,
        )

        self.register_page(
            "components",
            self.components_page,
        )

        self.register_page(
            "devices",
            self.devices_page,
        )

        self.register_page(
            "sensors",
            self.sensors_page,
        )

        self.register_page(
            "projects",
            self.projects_page,
        )

        self.monitoring_page = MonitoringPage(self.database)
        self.register_page("monitoring", self.monitoring_page)

    def register_page(
        self,
        page_name: str,
        page: QWidget,
    ) -> None:

        page_name = page_name.strip().lower()

        if not page_name:

            raise ValueError(
                "Page name cannot be empty."
            )

        if page_name in self.pages:

            raise ValueError(
                f"Page '{page_name}' is already registered."
            )

        if not isinstance(page, QWidget):

            raise TypeError(
                "Page must be a QWidget."
            )

        index = self.page_stack.addWidget(page)

        self.pages[page_name] = page

        self.page_indexes[page_name] = index

        LOGGER.debug(
            "Registered page: %s",
            page_name,
        )

    # ========================================================
    # SIGNAL CONNECTIONS
    # ========================================================

    def connect_signals(self) -> None:

        self.dashboard_page.navigation_requested.connect(
            self.navigate_to_page
        )

        self.components_page.inventory_changed.connect(
            self.on_inventory_changed
        )

        self.devices_page.devices_changed.connect(
            self.on_devices_changed
        )

        self.devices_page.discovery_completed.connect(
            self.on_discovery_completed
        )

        self.connect_optional_signal(
            self.sensors_page,
            "sensor_readings_changed",
            self.on_sensor_readings_changed,
        )

        self.connect_optional_signal(
            self.projects_page,
            "projects_changed",
            self.on_projects_changed,
        )

    @staticmethod
    def connect_optional_signal(
        widget: QWidget,
        signal_name: str,
        callback,
    ) -> bool:

        signal = getattr(
            widget,
            signal_name,
            None,
        )

        if signal is None:

            return False

        if not hasattr(signal, "connect"):

            return False

        signal.connect(callback)

        return True

    # ========================================================
    # MENU BAR
    # ========================================================

    def create_menu_bar(self) -> None:

        menu_bar = self.menuBar()

        menu_bar.setObjectName(
            "ApplicationMenuBar"
        )

        self.create_file_menu(menu_bar)
        self.create_view_menu(menu_bar)
        self.create_discovery_menu(menu_bar)
        self.create_tools_menu(menu_bar)
        self.create_help_menu(menu_bar)

    # ========================================================
    # FILE MENU
    # ========================================================

    def create_file_menu(self, menu_bar) -> None:

        menu = menu_bar.addMenu("&File")

        self.import_action = QAction(
            "Import Components...",
            self,
        )

        self.import_action.setShortcut(
            QKeySequence("Ctrl+I")
        )

        self.import_action.triggered.connect(
            self.import_components
        )

        self.export_action = QAction(
            "Export Components...",
            self,
        )

        self.export_action.setShortcut(
            QKeySequence("Ctrl+E")
        )

        self.export_action.triggered.connect(
            self.export_components
        )

        self.backup_action = QAction(
            "Backup Database...",
            self,
        )

        self.backup_action.triggered.connect(
            self.backup_database
        )

        self.exit_action = QAction(
            "Exit",
            self,
        )

        self.exit_action.setShortcut(
            QKeySequence("Ctrl+Q")
        )

        self.exit_action.triggered.connect(
            self.close
        )

        menu.addAction(self.import_action)
        menu.addAction(self.export_action)

        menu.addSeparator()

        menu.addAction(self.backup_action)

        menu.addSeparator()

        menu.addAction(self.exit_action)

    # ========================================================
    # VIEW MENU
    # ========================================================

    def create_view_menu(self, menu_bar) -> None:

        menu = menu_bar.addMenu("&View")

        for index, definition in enumerate(
            self.PAGE_DEFINITIONS,
            start=1,
        ):

            page_name, display_name = definition

            action = QAction(
                display_name,
                self,
            )

            action.setShortcut(
                QKeySequence(f"Ctrl+{index}")
            )

            action.triggered.connect(
                lambda checked=False, page=page_name:
                self.navigate_to_page(page)
            )

            self.navigation_actions[page_name] = action

            menu.addAction(action)

        menu.addSeparator()

        self.refresh_action = QAction(
            "Refresh Current Page",
            self,
        )

        self.refresh_action.setShortcut(
            QKeySequence("F5")
        )

        self.refresh_action.triggered.connect(
            self.refresh_current_page
        )

        self.refresh_all_action = QAction(
            "Refresh All Pages",
            self,
        )

        self.refresh_all_action.setShortcut(
            QKeySequence("Ctrl+F5")
        )

        self.refresh_all_action.triggered.connect(
            self.refresh_all_pages
        )

        menu.addAction(self.refresh_action)
        menu.addAction(self.refresh_all_action)

    # ========================================================
    # DISCOVERY MENU
    # ========================================================

    def create_discovery_menu(
        self,
        menu_bar,
    ) -> None:

        menu = menu_bar.addMenu("&Discovery")

        self.discovery_action = QAction(
            "Discover Devices...",
            self,
        )

        self.discovery_action.setShortcut(
            QKeySequence("Ctrl+D")
        )

        self.discovery_action.triggered.connect(
            self.open_device_discovery
        )

        self.discovery_history_action = QAction(
            "Discovery History...",
            self,
        )

        self.discovery_history_action.triggered.connect(
            self.open_discovery_history
        )

        self.network_interfaces_action = QAction(
            "Network Interfaces...",
            self,
        )

        self.network_interfaces_action.triggered.connect(
            self.show_network_interfaces
        )

        self.discovery_statistics_action = QAction(
            "Discovery Statistics...",
            self,
        )

        self.discovery_statistics_action.triggered.connect(
            self.show_discovery_statistics
        )

        menu.addAction(self.discovery_action)
        menu.addAction(self.discovery_history_action)

        menu.addSeparator()

        menu.addAction(
            self.network_interfaces_action
        )

        menu.addAction(
            self.discovery_statistics_action
        )

    # ========================================================
    # TOOLS MENU
    # ========================================================

    def create_tools_menu(self, menu_bar) -> None:

        menu = menu_bar.addMenu("&Tools")

        database_information_action = QAction(
            "Database Information...",
            self,
        )

        database_information_action.triggered.connect(
            self.show_database_information
        )

        integrity_action = QAction(
            "Check Database Integrity",
            self,
        )

        integrity_action.triggered.connect(
            self.check_database_integrity
        )

        migration_action = QAction(
            "Database Migration Status...",
            self,
        )

        migration_action.triggered.connect(
            self.show_migration_status
        )

        menu.addAction(
            database_information_action
        )

        menu.addAction(integrity_action)

        menu.addAction(migration_action)

    # ========================================================
    # HELP MENU
    # ========================================================

    def create_help_menu(self, menu_bar) -> None:

        menu = menu_bar.addMenu("&Help")

        about_action = QAction(
            "About CircuitVault",
            self,
        )

        about_action.triggered.connect(
            self.show_about_dialog
        )

        about_qt_action = QAction(
            "About Qt",
            self,
        )

        about_qt_action.triggered.connect(
            QApplication.instance().aboutQt
        )

        menu.addAction(about_action)
        menu.addAction(about_qt_action)

    # ========================================================
    # STATUS BAR
    # ========================================================

    def create_status_bar(self) -> None:

        status_bar = self.statusBar()

        status_bar.setObjectName(
            "ApplicationStatusBar"
        )

        self.page_status_label = QLabel(
            "Dashboard"
        )

        self.discovery_status_label = QLabel(
            "Discovery: Idle"
        )

        self.database_status_label = QLabel(
            f"Schema: {self.database.get_schema_version()}"
        )

        self.version_status_label = QLabel(
            f"v{APPLICATION_VERSION}"
        )

        status_bar.addWidget(
            self.page_status_label
        )

        status_bar.addPermanentWidget(
            self.discovery_status_label
        )

        status_bar.addPermanentWidget(
            self.database_status_label
        )

        status_bar.addPermanentWidget(
            self.version_status_label
        )

        status_bar.showMessage(
            "CircuitVault is ready.",
            5000,
        )

    def update_status_bar(self) -> None:

        self.database_status_label.setText(
            f"Schema: {self.database.get_schema_version()}"
        )

        running = self.discovery_service.is_running

        self.discovery_status_label.setText(
            "Discovery: Running"
            if running
            else "Discovery: Idle"
        )

        self.sidebar_discovery_button.setEnabled(
            not running
        )

        self.discovery_action.setEnabled(
            not running
        )

        self.backup_action.setEnabled(
            not running
        )

    # ========================================================
    # PAGE NAVIGATION
    # ========================================================

    @Slot(str)
    def navigate_to_page(
        self,
        page_name: str,
    ) -> None:

        page_name = page_name.strip().lower()

        if page_name not in self.pages:

            LOGGER.warning(
                "Unknown page requested: %s",
                page_name,
            )

            return

        self.page_stack.setCurrentIndex(
            self.page_indexes[page_name]
        )

        self.current_page_name = page_name

        button = self.navigation_buttons.get(
            page_name
        )

        if button is not None:

            button.setChecked(True)

        display_name = dict(
            self.PAGE_DEFINITIONS
        ).get(
            page_name,
            page_name.title(),
        )

        self.page_status_label.setText(
            display_name
        )

        self.refresh_page(page_name)

        self.update_status_bar()

        LOGGER.debug(
            "Navigated to page: %s",
            page_name,
        )

    def get_page(
        self,
        page_name: str,
    ) -> Optional[QWidget]:

        return self.pages.get(
            page_name.strip().lower()
        )

    def get_current_page(
        self,
    ) -> Optional[QWidget]:

        return self.page_stack.currentWidget()

    def get_current_page_name(self) -> str:

        return self.current_page_name

    # ========================================================
    # PAGE REFRESH
    # ========================================================

    def refresh_page(
        self,
        page_name: str,
    ) -> bool:

        page = self.get_page(page_name)

        if page is None:

            return False

        for method_name in self.REFRESH_METHODS:

            method = getattr(
                page,
                method_name,
                None,
            )

            if not callable(method):

                continue

            try:

                method()

                return True

            except Exception as error:

                LOGGER.exception(
                    "Unable to refresh page '%s'.",
                    page_name,
                )

                self.statusBar().showMessage(
                    f"Unable to refresh "
                    f"{page_name}: {error}",
                    5000,
                )

                return False

        return False

    @Slot()
    def refresh_current_page(self) -> None:

        if not self.current_page_name:

            return

        refreshed = self.refresh_page(
            self.current_page_name
        )

        self.update_status_bar()

        if refreshed:

            self.statusBar().showMessage(
                "Current page refreshed.",
                3000,
            )

    @Slot()
    def refresh_all_pages(self) -> None:

        refreshed_count = 0

        for page_name in self.pages:

            if self.refresh_page(page_name):

                refreshed_count += 1

        self.update_status_bar()

        self.statusBar().showMessage(
            f"Refreshed {refreshed_count} "
            f"of {len(self.pages)} pages.",
            4000,
        )

    # ========================================================
    # INVENTORY CHANGE HANDLER
    # ========================================================

    @Slot()
    def on_inventory_changed(self) -> None:

        self.refresh_page("dashboard")
        self.refresh_page("projects")

        self.statusBar().showMessage(
            "Inventory updated.",
            3000,
        )

    # ========================================================
    # DEVICE CHANGE HANDLER
    # ========================================================

    @Slot()
    def on_devices_changed(self) -> None:

        self.refresh_page("dashboard")
        self.refresh_page("sensors")

        self.update_status_bar()

        self.statusBar().showMessage(
            "Device inventory updated.",
            3000,
        )

    # ========================================================
    # DISCOVERY COMPLETION HANDLER
    # ========================================================

    @Slot(object)
    def on_discovery_completed(self, result) -> None:

        self.refresh_page("dashboard")

        self.update_status_bar()

        total_devices = getattr(
            result,
            "total_devices",
            0,
        )

        session_id = getattr(
            result,
            "session_id",
            None,
        )

        self.statusBar().showMessage(
            f"Discovery session {session_id or '—'} "
            f"completed with {total_devices} observations.",
            6000,
        )

        LOGGER.info(
            "Discovery session %s completed: "
            "%s observations.",
            session_id,
            total_devices,
        )

    # ========================================================
    # SENSOR CHANGE HANDLER
    # ========================================================

    def on_sensor_readings_changed(
        self,
        *_args,
    ) -> None:

        self.refresh_page("dashboard")

        self.statusBar().showMessage(
            "Sensor readings updated.",
            3000,
        )

    # ========================================================
    # PROJECT CHANGE HANDLER
    # ========================================================

    def on_projects_changed(
        self,
        *_args,
    ) -> None:

        self.refresh_page("dashboard")
        self.refresh_page("components")

        self.statusBar().showMessage(
            "Project information updated.",
            3000,
        )

    # ========================================================
    # CSV IMPORT
    # ========================================================

    @Slot()
    def import_components(self) -> None:

        self.navigate_to_page("components")

        try:

            self.components_page.import_csv()

        except Exception as error:

            LOGGER.exception(
                "Component import failed."
            )

            self.show_error(
                "Import Error",
                str(error),
            )

    # ========================================================
    # CSV EXPORT
    # ========================================================

    @Slot()
    def export_components(self) -> None:

        self.navigate_to_page("components")

        try:

            self.components_page.export_all_components()

        except Exception as error:

            LOGGER.exception(
                "Component export failed."
            )

            self.show_error(
                "Export Error",
                str(error),
            )

    # ========================================================
    # DEVICE DISCOVERY
    # ========================================================

    @Slot()
    def open_device_discovery(self) -> None:

        if self.discovery_service.is_running:

            QMessageBox.information(
                self,
                "Discovery In Progress",
                "A discovery operation is already running.",
            )

            return

        self.navigate_to_page("devices")

        try:

            self.sidebar_discovery_button.setEnabled(
                False
            )

            self.discovery_action.setEnabled(
                False
            )

            self.backup_action.setEnabled(
                False
            )

            self.devices_page.open_discovery_dialog()

        except Exception as error:

            LOGGER.exception(
                "Unable to open device discovery."
            )

            self.show_error(
                "Discovery Error",
                str(error),
            )

        finally:

            self.refresh_page("dashboard")

            self.update_status_bar()

    # ========================================================
    # DISCOVERY HISTORY
    # ========================================================

    @Slot()
    def open_discovery_history(self) -> None:

        self.navigate_to_page("devices")

        try:

            self.devices_page.open_discovery_history()

        except Exception as error:

            LOGGER.exception(
                "Unable to open discovery history."
            )

            self.show_error(
                "Discovery History Error",
                str(error),
            )

    # ========================================================
    # NETWORK INTERFACE INFORMATION
    # ========================================================

    @Slot()
    def show_network_interfaces(self) -> None:

        try:

            interfaces = (
                self.discovery_service
                .get_available_interfaces()
            )

            lines = [
                "LOCAL NETWORK INTERFACES",
                "=" * 50,
                "",
                f"Eligible interfaces: {len(interfaces)}",
                "",
            ]

            for interface in interfaces:

                lines.extend([
                    f"Name: {interface.get('name', 'Unknown')}",
                    f"Type: {interface.get('interface_type', 'Unknown')}",
                    f"Status: {interface.get('status', 'Unknown')}",
                    "IPv4 addresses: "
                    + (
                        ", ".join(
                            interface.get(
                                "ipv4_addresses",
                                [],
                            )
                        )
                        or "Not available"
                    ),
                    "IPv4 networks: "
                    + (
                        ", ".join(
                            interface.get(
                                "ipv4_networks",
                                [],
                            )
                        )
                        or "Not available"
                    ),
                    f"Speed: {interface.get('speed', 0)} Mbps",
                    f"MTU: {interface.get('mtu', 0)}",
                    "-" * 50,
                    "",
                ])

            if not interfaces:

                lines.append(
                    "No eligible network interfaces found."
                )

            lines.extend([
                "",
                "Discovery is restricted to authorized "
                "local network interfaces.",
                "",
                "This information is retrieved from the "
                "local operating system.",
            ])

            self.show_information_dialog(
                "Network Interfaces",
                "\n".join(lines),
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to retrieve network interfaces."
            )

            self.show_error(
                "Network Interface Error",
                str(error),
            )

    # ========================================================
    # DISCOVERY STATISTICS
    # ========================================================

    @Slot()
    def show_discovery_statistics(self) -> None:

        try:

            statistics = (
                self.database.get_discovery_statistics()
            )

            device_statistics = (
                self.database.get_device_statistics()
            )

            lines = [
                "DISCOVERY STATISTICS",
                "=" * 50,
                "",
            ]

            for key, value in statistics.items():

                label = key.replace(
                    "_",
                    " ",
                ).title()

                lines.append(
                    f"{label}: "
                    f"{value if value is not None else 'Not recorded'}"
                )

            lines.extend([
                "",
                "REGISTERED DEVICE STATISTICS",
                "=" * 50,
                "",
            ])

            for key, value in device_statistics.items():

                label = key.replace(
                    "_",
                    " ",
                ).title()

                lines.append(
                    f"{label}: {value}"
                )

            lines.extend([
                "",
                "Observations do not necessarily represent "
                "unique physical devices.",
                "",
                "Recorded device status does not represent "
                "continuous connectivity monitoring.",
            ])

            self.show_information_dialog(
                "Discovery Statistics",
                "\n".join(lines),
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to retrieve discovery statistics."
            )

            self.show_error(
                "Statistics Error",
                str(error),
            )

    # ========================================================
    # DATABASE BACKUP
    # ========================================================

    @Slot()
    def backup_database(self) -> None:

        if self.discovery_service.is_running:

            QMessageBox.warning(
                self,
                "Discovery In Progress",
                "Wait for discovery to finish before "
                "creating a database backup.",
            )

            return

        default_filename = str(
            Path.home()
            / "circuitvault_backup.db"
        )

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Backup CircuitVault Database",
            default_filename,
            "SQLite Database (*.db);;"
            "All Files (*)",
        )

        if not filename:

            return

        destination = Path(filename)

        if not destination.suffix:

            destination = destination.with_suffix(
                ".db"
            )

        overwrite = False

        if destination.exists():

            answer = QMessageBox.question(
                self,
                "Replace Existing Backup",
                f"The file '{destination.name}' "
                "already exists.\n\n"
                "Replace it with the new backup?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:

                return

            overwrite = True

        try:

            backup_path = self.database.backup_database(
                destination,
                overwrite=overwrite,
            )

            QMessageBox.information(
                self,
                "Backup Complete",
                "Database backup created successfully.\n\n"
                f"{backup_path}",
            )

            self.statusBar().showMessage(
                "Database backup completed.",
                5000,
            )

        except Exception as error:

            LOGGER.exception(
                "Database backup failed."
            )

            self.show_error(
                "Backup Error",
                str(error),
            )

    # ========================================================
    # DATABASE INFORMATION
    # ========================================================

    @Slot()
    def show_database_information(self) -> None:

        try:

            information = (
                self.database.get_database_information()
            )

            lines = [
                "DATABASE INFORMATION",
                "=" * 50,
                "",
            ]

            for key, value in information.items():

                label = key.replace(
                    "_",
                    " ",
                ).title()

                if isinstance(value, (list, tuple)):

                    lines.append(f"{label}:")

                    for item in value:

                        lines.append(
                            f"    - {item}"
                        )

                else:

                    lines.append(
                        f"{label}: {value}"
                    )

            self.show_information_dialog(
                "Database Information",
                "\n".join(lines),
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to retrieve database information."
            )

            self.show_error(
                "Database Error",
                str(error),
            )

    # ========================================================
    # DATABASE INTEGRITY
    # ========================================================

    @Slot()
    def check_database_integrity(self) -> None:

        try:

            integrity_valid = (
                self.database.check_database_integrity()
            )

            foreign_key_errors = (
                self.database.check_foreign_key_integrity()
            )

            if integrity_valid and not foreign_key_errors:

                QMessageBox.information(
                    self,
                    "Database Integrity",
                    "Database integrity check passed.\n\n"
                    "No foreign key violations were found.",
                )

                self.statusBar().showMessage(
                    "Database integrity check passed.",
                    5000,
                )

                return

            lines = [
                "Database integrity issues detected.",
                "",
                f"Integrity check: "
                f"{'Passed' if integrity_valid else 'Failed'}",
                f"Foreign key violations: "
                f"{len(foreign_key_errors)}",
                "",
            ]

            for violation in foreign_key_errors:

                lines.append(str(violation))

            self.show_information_dialog(
                "Database Integrity Report",
                "\n".join(lines),
            )

        except Exception as error:

            LOGGER.exception(
                "Database integrity check failed."
            )

            self.show_error(
                "Integrity Check Error",
                str(error),
            )

    # ========================================================
    # MIGRATION STATUS
    # ========================================================

    @Slot()
    def show_migration_status(self) -> None:

        try:

            status = (
                self.database.get_migration_status()
            )

            pending = status.get(
                "pending_migrations",
                [],
            )

            lines = [
                "DATABASE MIGRATION STATUS",
                "=" * 50,
                "",
                f"Current schema: "
                f"{status.get('current_version', 'Unknown')}",
                f"Target schema: "
                f"{status.get('target_version', 'Unknown')}",
                f"Up to date: "
                f"{'Yes' if status.get('up_to_date') else 'No'}",
                "",
                "Pending migrations: "
                + (
                    ", ".join(map(str, pending))
                    if pending
                    else "None"
                ),
            ]

            self.show_information_dialog(
                "Database Migration Status",
                "\n".join(lines),
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to retrieve migration status."
            )

            self.show_error(
                "Migration Error",
                str(error),
            )

    # ========================================================
    # INFORMATION DIALOG
    # ========================================================

    def show_information_dialog(
        self,
        title: str,
        content: str,
    ) -> None:

        dialog = QDialog(self)

        dialog.setWindowTitle(title)

        dialog.setMinimumSize(600, 450)
        dialog.resize(750, 600)

        layout = QVBoxLayout(dialog)

        layout.setContentsMargins(
            20, 20, 20, 20
        )

        heading = QLabel(title)

        heading.setObjectName(
            "PageTitle"
        )

        layout.addWidget(heading)

        text = QPlainTextEdit()

        text.setReadOnly(True)
        text.setPlainText(content)

        layout.addWidget(text, 1)

        buttons = QHBoxLayout()

        copy_button = QPushButton(
            "Copy Information"
        )

        copy_button.setObjectName(
            "SecondaryButton"
        )

        copy_button.clicked.connect(
            lambda: QApplication.clipboard().setText(
                text.toPlainText()
            )
        )

        close_button = QPushButton("Close")

        close_button.setObjectName(
            "PrimaryButton"
        )

        close_button.clicked.connect(
            dialog.accept
        )

        buttons.addWidget(copy_button)
        buttons.addStretch()
        buttons.addWidget(close_button)

        layout.addLayout(buttons)

        dialog.exec()

    # ========================================================
    # ABOUT DIALOG
    # ========================================================

    @Slot()
    def show_about_dialog(self) -> None:

        message = (
            f"{APPLICATION_NAME}\n"
            f"Version {APPLICATION_VERSION}\n\n"
            "Electronics Inventory and Hardware Management\n\n"
            "Development Build\n\n"
            "Features:\n"
            "• Electronics component inventory\n"
            "• Stock transactions and inventory valuation\n"
            "• CSV import and export\n"
            "• Registered hardware management\n"
            "• Local mDNS device discovery\n"
            "• USB serial device discovery\n"
            "• Hardware classification\n"
            "• Discovery session history\n"
            "• Sensor reading management\n"
            "• Project management\n"
            "• SQLite database persistence\n\n"
            f"Database schema: "
            f"{self.database.get_schema_version()}\n\n"
            "Built with Python, PySide6 and SQLite."
        )

        self.show_information_dialog(
            "About CircuitVault",
            message,
        )

    # ========================================================
    # ERROR HANDLING
    # ========================================================

    def show_error(
        self,
        title: str,
        message: str,
    ) -> None:

        dialog = QMessageBox(self)

        dialog.setIcon(
            QMessageBox.Icon.Critical
        )

        dialog.setWindowTitle(title)

        dialog.setTextFormat(
            Qt.TextFormat.PlainText
        )

        dialog.setText(message)

        dialog.setStandardButtons(
            QMessageBox.StandardButton.Ok
        )

        dialog.exec()

    # ========================================================
    # APPLICATION STATE
    # ========================================================

    def is_discovery_running(self) -> bool:

        return self.discovery_service.is_running

    def get_database(self) -> DatabaseManager:

        return self.database

    def get_inventory_service(
        self,
    ) -> InventoryService:

        return self.inventory_service

    def get_discovery_service(
        self,
    ) -> DiscoveryService:

        return self.discovery_service

    def get_sensor_service(self) -> SensorService:
        return self.sensor_service

    def get_application_information(self) -> dict:

        return {
            "name": APPLICATION_NAME,
            "version": APPLICATION_VERSION,
            "description": APPLICATION_DESCRIPTION,
            "schema_version":
                self.database.get_schema_version(),
            "registered_pages":
                list(self.pages.keys()),
            "current_page":
                self.current_page_name,
            "discovery_running":
                self.is_discovery_running(),
        }

    # ========================================================
    # SAFE APPLICATION SHUTDOWN
    # ========================================================

    def shutdown(self) -> bool:

        if self._shutdown_in_progress:

            return False

        self._shutdown_in_progress = True

        try:

            # DevicesPage manages its discovery dialog and
            # background worker. Do not destroy the main
            # window while discovery remains active.

            if not self.devices_page.shutdown():

                self.statusBar().showMessage(
                    "Waiting for discovery to finish. "
                    "Close the application again afterward.",
                    6000,
                )

                return False

            if self.discovery_service.is_running:

                return False

            for page_name, page in self.pages.items():

                if page_name == "devices":

                    continue

                shutdown_method = getattr(
                    page,
                    "shutdown",
                    None,
                )

                if callable(shutdown_method):

                    result = shutdown_method()

                    if result is False:

                        return False

            LOGGER.info(
                "Application shutdown completed."
            )

            return True

        except Exception as error:

            LOGGER.exception(
                "Application shutdown failed."
            )

            self.show_error(
                "Shutdown Error",
                str(error),
            )

            return False

        finally:

            self._shutdown_in_progress = False

    # ========================================================
    # CLOSE EVENT
    # ========================================================

    def closeEvent(
        self,
        event: QCloseEvent,
    ) -> None:

        if self.discovery_service.is_running:

            answer = QMessageBox.question(
                self,
                "Discovery In Progress",
                "A device discovery operation is running.\n\n"
                "Request cancellation before closing "
                "CircuitVault?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer != QMessageBox.StandardButton.Yes:

                event.ignore()

                return

            # Request cooperative cancellation and keep
            # the window alive until the worker finishes.

            self.devices_page.shutdown()

            event.ignore()

            self.statusBar().showMessage(
                "Discovery cancellation requested. "
                "Close CircuitVault after discovery finishes.",
                6000,
            )

            return

        if not self.shutdown():

            event.ignore()

            return

        LOGGER.info(
            "Closing %s v%s.",
            APPLICATION_NAME,
            APPLICATION_VERSION,
        )

        super().closeEvent(event)