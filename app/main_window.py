"""
CircuitVault - Main Application Window
Version: 0.2.0

Responsibilities:
    - Initialize application repositories and services
    - Manage the main application window
    - Construct sidebar navigation
    - Initialize application pages
    - Manage page navigation
    - Synchronize inventory and dashboard information
    - Display application status
    - Handle application-level errors
"""

import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QButtonGroup,
    QStackedWidget,
    QStatusBar,
    QMessageBox,
    QSizePolicy,
)

from database.database import DatabaseManager
from database.component_repository import ComponentRepository

from services.inventory_service import InventoryService
from services.csv_service import CSVService

from app.pages.dashboard_page import DashboardPage
from app.pages.components_page import ComponentsPage
from app.pages.devices_page import DevicesPage
from app.pages.sensors_page import SensorsPage
from app.pages.projects_page import ProjectsPage


LOGGER = logging.getLogger(__name__)

APPLICATION_NAME = "CircuitVault"
APPLICATION_VERSION = "0.2.0"


# ============================================================
# MAIN WINDOW
# ============================================================

class MainWindow(QMainWindow):
    """Main application window for CircuitVault."""

    PAGE_TITLES = {
        "dashboard": "Dashboard",
        "components": "Components",
        "devices": "Devices",
        "sensors": "Sensors",
        "projects": "Projects",
    }

    def __init__(
        self,
        database: DatabaseManager | None = None,
        parent=None
    ):

        super().__init__(parent)

        self.database = (
            database
            if database is not None
            else DatabaseManager()
        )

        self.database.initialize_database()

        self.pages = {}
        self.navigation_buttons = {}
        self.current_page = None

        self.setObjectName("MainWindow")

        self.setWindowTitle(
            f"{APPLICATION_NAME} - Electronics Component Manager"
        )

        self.setMinimumSize(1100, 700)
        self.resize(1440, 900)

        self.initialize_services()
        self.setup_ui()
        self.initialize_pages()
        self.create_menu_bar()
        self.create_status_bar()
        self.connect_signals()

        self.navigate_to_page("dashboard")

        LOGGER.info(
            "%s v%s initialized successfully.",
            APPLICATION_NAME,
            APPLICATION_VERSION
        )

    # --------------------------------------------------------
    # Initialize Services
    # --------------------------------------------------------

    def initialize_services(self) -> None:
        """Initialize application repositories and services."""

        self.component_repository = ComponentRepository(
            self.database
        )

        self.inventory_service = InventoryService(
            self.component_repository
        )

        self.csv_service = CSVService(
            self.inventory_service
        )

        LOGGER.info(
            "Application services initialized."
        )

    # --------------------------------------------------------
    # Main User Interface
    # --------------------------------------------------------

    def setup_ui(self) -> None:
        """Construct the main application interface."""

        self.central_widget = QWidget()

        self.central_widget.setObjectName(
            "CentralWidget"
        )

        self.setCentralWidget(
            self.central_widget
        )

        main_layout = QHBoxLayout(
            self.central_widget
        )

        main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        main_layout.setSpacing(0)

        self.sidebar = self.create_sidebar()

        main_layout.addWidget(
            self.sidebar
        )

        self.page_container = QStackedWidget()

        self.page_container.setObjectName(
            "PageContainer"
        )

        self.page_container.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        main_layout.addWidget(
            self.page_container,
            1
        )

    # --------------------------------------------------------
    # Sidebar Navigation
    # --------------------------------------------------------

    def create_sidebar(self) -> QFrame:
        """Create the application sidebar."""

        sidebar = QFrame()

        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)

        layout.setContentsMargins(
            12, 20, 12, 15
        )

        layout.setSpacing(8)

        # Application branding.

        application_title = QLabel(
            APPLICATION_NAME
        )

        application_title.setObjectName(
            "ApplicationTitle"
        )

        layout.addWidget(
            application_title
        )

        application_subtitle = QLabel(
            "Electronics Component Manager"
        )

        application_subtitle.setObjectName(
            "ApplicationSubtitle"
        )

        application_subtitle.setWordWrap(True)

        layout.addWidget(
            application_subtitle
        )

        layout.addSpacing(15)

        separator = QFrame()

        separator.setFrameShape(
            QFrame.Shape.HLine
        )

        layout.addWidget(separator)
        layout.addSpacing(10)

        # Navigation button group.

        self.navigation_group = QButtonGroup(self)

        self.navigation_group.setExclusive(True)

        for page_id, title in self.PAGE_TITLES.items():

            button = self.create_navigation_button(
                page_id,
                title
            )

            self.navigation_group.addButton(button)

            self.navigation_buttons[page_id] = button

            layout.addWidget(button)

        layout.addStretch()

        # Sidebar footer.

        footer_separator = QFrame()

        footer_separator.setFrameShape(
            QFrame.Shape.HLine
        )

        layout.addWidget(
            footer_separator
        )

        self.database_status_label = QLabel(
            "Database initialized"
        )

        self.database_status_label.setObjectName(
            "DatabaseStatusLabel"
        )

        self.database_status_label.setProperty(
            "status",
            "Online"
        )

        self.database_status_label.setWordWrap(True)

        layout.addWidget(
            self.database_status_label
        )

        self.version_label = QLabel(
            f"Version {APPLICATION_VERSION}"
        )

        self.version_label.setObjectName(
            "VersionLabel"
        )

        layout.addWidget(
            self.version_label
        )

        return sidebar

    # --------------------------------------------------------
    # Navigation Button
    # --------------------------------------------------------

    def create_navigation_button(
        self,
        page_id: str,
        title: str
    ) -> QPushButton:
        """Create an individual navigation button."""

        button = QPushButton(title)

        button.setObjectName(
            "NavigationButton"
        )

        button.setCheckable(True)
        button.setMinimumHeight(42)

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setProperty(
            "pageId",
            page_id
        )

        button.clicked.connect(
            lambda checked=False, key=page_id:
            self.navigate_to_page(key)
        )

        return button

    # --------------------------------------------------------
    # Initialize Application Pages
    # --------------------------------------------------------

    def initialize_pages(self) -> None:
        """Initialize and register all application pages."""

        # Dashboard - v0.2.0.

        self.dashboard_page = DashboardPage(
            database=self.database,
            inventory_service=self.inventory_service
        )

        # Advanced inventory management - v0.2.0.

        self.components_page = ComponentsPage(
            inventory_service=self.inventory_service,
            csv_service=self.csv_service
        )

        # Legacy pages - v0.1.0.
        #
        # These pages are initialized without passing
        # DatabaseManager as a positional argument.
        #
        # Their existing constructors manage their own
        # initialization.

        self.devices_page = DevicesPage()

        self.sensors_page = SensorsPage()

        self.projects_page = ProjectsPage()

        # Register all pages.

        self.register_page(
            "dashboard",
            self.dashboard_page
        )

        self.register_page(
            "components",
            self.components_page
        )

        self.register_page(
            "devices",
            self.devices_page
        )

        self.register_page(
            "sensors",
            self.sensors_page
        )

        self.register_page(
            "projects",
            self.projects_page
        )

        LOGGER.info(
            "All application pages initialized."
        )

    # --------------------------------------------------------
    # Register Page
    # --------------------------------------------------------

    def register_page(
        self,
        page_id: str,
        page: QWidget
    ) -> None:
        """Register a page in the stacked widget."""

        if page_id in self.pages:

            raise ValueError(
                f"Page already registered: {page_id}"
            )

        if not isinstance(page, QWidget):

            raise TypeError(
                "Application pages must inherit QWidget."
            )

        self.pages[page_id] = page

        self.page_container.addWidget(page)

    # --------------------------------------------------------
    # Signal Connections
    # --------------------------------------------------------

    def connect_signals(self) -> None:
        """Connect application-level signals."""

        self.components_page.inventory_changed.connect(
            self.on_inventory_changed
        )

        self.dashboard_page.navigation_requested.connect(
            self.navigate_to_page
        )

        # Optional signals from legacy pages.

        self.connect_optional_signal(
            self.devices_page,
            "devices_changed",
            self.on_devices_changed
        )

        self.connect_optional_signal(
            self.sensors_page,
            "sensor_readings_changed",
            self.on_sensor_readings_changed
        )

        self.connect_optional_signal(
            self.projects_page,
            "projects_changed",
            self.on_projects_changed
        )

    @staticmethod
    def connect_optional_signal(
        widget,
        signal_name: str,
        handler
    ) -> None:
        """Connect a signal if the page provides it."""

        signal = getattr(
            widget,
            signal_name,
            None
        )

        if signal is not None and hasattr(signal, "connect"):

            signal.connect(handler)

    # --------------------------------------------------------
    # Page Navigation
    # --------------------------------------------------------

    def navigate_to_page(
        self,
        page_id: str
    ) -> None:
        """Navigate to a registered application page."""

        if page_id not in self.pages:

            LOGGER.warning(
                "Unknown application page: %s",
                page_id
            )

            return

        self.current_page = page_id

        self.page_container.setCurrentWidget(
            self.pages[page_id]
        )

        button = self.navigation_buttons.get(
            page_id
        )

        if button is not None:

            button.setChecked(True)

        page_title = self.PAGE_TITLES.get(
            page_id,
            page_id.title()
        )

        self.statusBar().showMessage(
            f"Viewing {page_title}",
            3000
        )

        self.refresh_current_page()

        LOGGER.debug(
            "Navigated to page: %s",
            page_id
        )

    # --------------------------------------------------------
    # Retrieve Application Page
    # --------------------------------------------------------

    def get_page(
        self,
        page_id: str
    ) -> QWidget | None:
        """Return a registered application page."""

        return self.pages.get(page_id)

    def get_current_page(self) -> QWidget | None:
        """Return the currently displayed page."""

        return self.pages.get(
            self.current_page
        )

    # --------------------------------------------------------
    # Refresh Current Page
    # --------------------------------------------------------

    def refresh_current_page(
        self,
        *_args
    ) -> None:
        """Refresh the currently displayed page."""

        if self.current_page is None:
            return

        self.refresh_page(
            self.current_page
        )

    # --------------------------------------------------------
    # Refresh Specific Page
    # --------------------------------------------------------

    def refresh_page(
        self,
        page_id: str
    ) -> None:
        """Refresh a registered application page."""

        page = self.pages.get(page_id)

        if page is None:
            return

        refresh_methods = {
            "dashboard": (
                "refresh_dashboard",
                "refresh",
            ),

            "components": (
                "refresh_page",
                "refresh_components",
                "refresh",
            ),

            "devices": (
                "refresh_devices",
                "load_devices",
                "refresh_page",
                "refresh",
            ),

            "sensors": (
                "refresh_readings",
                "refresh_sensor_readings",
                "load_readings",
                "refresh_page",
                "refresh",
            ),

            "projects": (
                "refresh_projects",
                "load_projects",
                "refresh_page",
                "refresh",
            ),
        }

        try:

            for method_name in refresh_methods.get(
                page_id,
                ("refresh",)
            ):

                method = getattr(
                    page,
                    method_name,
                    None
                )

                if callable(method):

                    method()

                    return

            LOGGER.debug(
                "No refresh method found for page: %s",
                page_id
            )

        except Exception as error:

            LOGGER.exception(
                "Unable to refresh page: %s",
                page_id
            )

            self.statusBar().showMessage(
                f"Unable to refresh {page_id}.",
                5000
            )

            QMessageBox.warning(
                self,
                "Page Refresh Error",
                str(error)
            )

    # --------------------------------------------------------
    # Refresh All Pages
    # --------------------------------------------------------

    def refresh_all_pages(
        self,
        *_args
    ) -> None:
        """Refresh all registered application pages."""

        for page_id in self.pages:

            self.refresh_page(page_id)

        self.statusBar().showMessage(
            "Page refresh requested.",
            3000
        )

    # --------------------------------------------------------
    # Inventory Change Handler
    # --------------------------------------------------------

    def on_inventory_changed(
        self,
        *_args
    ) -> None:
        """Handle component inventory modifications."""

        self.refresh_page("dashboard")
        self.refresh_page("projects")

        self.statusBar().showMessage(
            "Inventory updated.",
            4000
        )

        LOGGER.info(
            "Inventory change notification received."
        )

    # --------------------------------------------------------
    # Device Change Handler
    # --------------------------------------------------------

    def on_devices_changed(
        self,
        *_args
    ) -> None:
        """Handle registered device modifications."""

        self.refresh_page("dashboard")
        self.refresh_page("sensors")

        self.statusBar().showMessage(
            "Device information updated.",
            4000
        )

    # --------------------------------------------------------
    # Sensor Change Handler
    # --------------------------------------------------------

    def on_sensor_readings_changed(
        self,
        *_args
    ) -> None:
        """Handle sensor reading modifications."""

        self.refresh_page("dashboard")

        self.statusBar().showMessage(
            "Sensor readings updated.",
            4000
        )

    # --------------------------------------------------------
    # Project Change Handler
    # --------------------------------------------------------

    def on_projects_changed(
        self,
        *_args
    ) -> None:
        """Handle project modifications."""

        self.refresh_page("dashboard")
        self.refresh_page("components")

        self.statusBar().showMessage(
            "Project information updated.",
            4000
        )

    # --------------------------------------------------------
    # Application Menu Bar
    # --------------------------------------------------------

    def create_menu_bar(self) -> None:
        """Create the application menu bar."""

        menu_bar = self.menuBar()

        # File menu.

        file_menu = menu_bar.addMenu("&File")

        import_action = QAction(
            "Import Component Inventory...",
            self
        )

        import_action.setShortcut(
            QKeySequence("Ctrl+I")
        )

        import_action.triggered.connect(
            self.import_inventory
        )

        file_menu.addAction(import_action)

        export_action = QAction(
            "Export Component Inventory...",
            self
        )

        export_action.setShortcut(
            QKeySequence("Ctrl+E")
        )

        export_action.triggered.connect(
            self.export_inventory
        )

        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction(
            "Exit",
            self
        )

        exit_action.setShortcut(
            QKeySequence("Ctrl+Q")
        )

        exit_action.triggered.connect(
            self.close
        )

        file_menu.addAction(exit_action)

        # View menu.

        view_menu = menu_bar.addMenu("&View")

        refresh_action = QAction(
            "Refresh Current Page",
            self
        )

        refresh_action.setShortcut(
            QKeySequence("F5")
        )

        refresh_action.triggered.connect(
            self.refresh_current_page
        )

        view_menu.addAction(refresh_action)

        refresh_all_action = QAction(
            "Refresh All Pages",
            self
        )

        refresh_all_action.setShortcut(
            QKeySequence("Ctrl+F5")
        )

        refresh_all_action.triggered.connect(
            self.refresh_all_pages
        )

        view_menu.addAction(
            refresh_all_action
        )

        view_menu.addSeparator()

        for index, (page_id, title) in enumerate(
            self.PAGE_TITLES.items(),
            start=1
        ):

            action = QAction(
                title,
                self
            )

            action.setShortcut(
                QKeySequence(f"Ctrl+{index}")
            )

            action.triggered.connect(
                lambda checked=False, key=page_id:
                self.navigate_to_page(key)
            )

            view_menu.addAction(action)

        # Tools menu.

        tools_menu = menu_bar.addMenu("&Tools")

        database_information_action = QAction(
            "Database Information",
            self
        )

        database_information_action.triggered.connect(
            self.show_database_information
        )

        tools_menu.addAction(
            database_information_action
        )

        integrity_action = QAction(
            "Check Database Integrity",
            self
        )

        integrity_action.triggered.connect(
            self.check_database_integrity
        )

        tools_menu.addAction(
            integrity_action
        )

        # Help menu.

        help_menu = menu_bar.addMenu("&Help")

        about_action = QAction(
            "About CircuitVault",
            self
        )

        about_action.triggered.connect(
            self.show_about_dialog
        )

        help_menu.addAction(
            about_action
        )

    # --------------------------------------------------------
    # Status Bar
    # --------------------------------------------------------

    def create_status_bar(self) -> None:
        """Initialize the application status bar."""

        status_bar = QStatusBar(self)

        self.setStatusBar(status_bar)

        self.schema_version_label = QLabel(
            "Schema: "
            f"{self.database.get_schema_version()}"
        )

        status_bar.addPermanentWidget(
            self.schema_version_label
        )

        application_version_label = QLabel(
            f"CircuitVault v{APPLICATION_VERSION}"
        )

        status_bar.addPermanentWidget(
            application_version_label
        )

        status_bar.showMessage(
            "CircuitVault initialized.",
            5000
        )

    # --------------------------------------------------------
    # Import Inventory
    # --------------------------------------------------------

    def import_inventory(
        self,
        *_args
    ) -> None:
        """Open the component inventory import interface."""

        self.navigate_to_page("components")

        self.components_page.import_csv()

    # --------------------------------------------------------
    # Export Inventory
    # --------------------------------------------------------

    def export_inventory(
        self,
        *_args
    ) -> None:
        """Export the complete component inventory."""

        self.navigate_to_page("components")

        self.components_page.export_all_components()

    # --------------------------------------------------------
    # Database Information
    # --------------------------------------------------------

    def show_database_information(self) -> None:
        """Display current SQLite database information."""

        try:

            information = (
                self.database.get_database_information()
            )

            lines = []

            for key, value in information.items():

                label = key.replace(
                    "_",
                    " "
                ).title()

                if isinstance(value, (list, tuple)):

                    value = ", ".join(
                        str(item)
                        for item in value
                    )

                lines.append(
                    f"{label}: {value}"
                )

            dialog = QMessageBox(self)

            dialog.setWindowTitle(
                "Database Information"
            )

            dialog.setIcon(
                QMessageBox.Icon.Information
            )

            dialog.setTextFormat(
                Qt.TextFormat.PlainText
            )

            dialog.setText(
                "\n".join(lines)
            )

            dialog.exec()

        except Exception as error:

            self.show_application_error(
                "Database Information Error",
                error
            )

    # --------------------------------------------------------
    # Database Integrity Check
    # --------------------------------------------------------

    def check_database_integrity(self) -> None:
        """Run database and foreign key integrity checks."""

        try:

            integrity_result = (
                self.database.check_database_integrity()
            )

            foreign_key_result = (
                self.database.check_foreign_key_integrity()
            )

            dialog = QMessageBox(self)

            dialog.setWindowTitle(
                "Database Integrity Results"
            )

            dialog.setTextFormat(
                Qt.TextFormat.PlainText
            )

            dialog.setText(
                "Database integrity result:\n"
                f"{integrity_result}\n\n"
                "Foreign key integrity result:\n"
                f"{foreign_key_result}"
            )

            dialog.exec()

        except Exception as error:

            self.show_application_error(
                "Database Integrity Error",
                error
            )

    # --------------------------------------------------------
    # About Dialog
    # --------------------------------------------------------

    def show_about_dialog(self) -> None:
        """Display application information."""

        QMessageBox.about(
            self,
            "About CircuitVault",
            (
                "<h2>CircuitVault</h2>"

                f"<p>Version {APPLICATION_VERSION}</p>"

                "<p>Electronics Component Manager</p>"

                "<p>A desktop application for managing "
                "electronic components, registered devices, "
                "sensor readings, and engineering projects.</p>"

                "<p><b>Version 0.2.0 Features</b></p>"

                "<ul>"
                "<li>Advanced inventory management</li>"
                "<li>Stock transaction history</li>"
                "<li>Inventory valuation</li>"
                "<li>Low-stock notifications</li>"
                "<li>Supplier management</li>"
                "<li>CSV import and export</li>"
                "<li>Inventory analytics dashboard</li>"
                "</ul>"

                "<p>Built with Python, PySide6, and SQLite.</p>"
            )
        )

    # --------------------------------------------------------
    # Application Error Handling
    # --------------------------------------------------------

    def show_application_error(
        self,
        title: str,
        error: Exception
    ) -> None:
        """Display and log application-level errors."""

        LOGGER.error(
            "%s: %s",
            title,
            error,
            exc_info=(
                type(error),
                error,
                error.__traceback__
            )
        )

        dialog = QMessageBox(self)

        dialog.setWindowTitle(title)

        dialog.setIcon(
            QMessageBox.Icon.Warning
        )

        dialog.setTextFormat(
            Qt.TextFormat.PlainText
        )

        dialog.setText(str(error))

        dialog.exec()

        self.statusBar().showMessage(
            title,
            5000
        )

    # --------------------------------------------------------
    # Window Close Event
    # --------------------------------------------------------

    def closeEvent(self, event) -> None:
        """Handle application shutdown."""

        LOGGER.info(
            "Closing %s v%s.",
            APPLICATION_NAME,
            APPLICATION_VERSION
        )

        super().closeEvent(event)


# ============================================================
# END OF MAIN WINDOW
# ============================================================