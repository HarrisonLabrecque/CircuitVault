"""
CircuitVault - Application Entry Point
Version: 0.2.0

Responsibilities:
    - Initialize the Qt application
    - Configure application metadata
    - Configure application logging
    - Resolve application resource paths
    - Load the application stylesheet
    - Initialize the database manager
    - Launch the main application window
    - Handle startup errors
    - Support PyInstaller executable builds
    - Manage application shutdown
"""

import os
import sys
import logging
import traceback

from pathlib import Path
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import Qt

from PySide6.QtGui import QIcon

from PySide6.QtWidgets import (
    QApplication,
    QMessageBox,
)

from database.database import DatabaseManager

from app.main_window import (
    MainWindow,
    APPLICATION_NAME,
    APPLICATION_VERSION,
)


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

ORGANIZATION_NAME = "CircuitVault"

APPLICATION_DESCRIPTION = (
    "Electronics Component and Inventory Manager"
)

STYLESHEET_PATH = "styles/main.qss"

APPLICATION_ICON_PATH = "assets/icons/circuitvault.ico"

LOG_FILENAME = "circuitvault.log"

MAX_LOG_SIZE = 5 * 1024 * 1024

LOG_BACKUP_COUNT = 3

LOGGER = logging.getLogger(__name__)


# ============================================================
# APPLICATION PATHS
# ============================================================

def is_frozen() -> bool:
    """Determine whether the application is packaged."""

    return bool(getattr(sys, "frozen", False))


def get_base_directory() -> Path:
    """Return the application resource directory."""

    if is_frozen():

        bundle_directory = getattr(
            sys,
            "_MEIPASS",
            None
        )

        if bundle_directory:

            return Path(bundle_directory)

        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parent


def get_resource_path(relative_path: str) -> Path:
    """Resolve a bundled or source resource path."""

    return get_base_directory() / relative_path


def get_application_data_directory() -> Path:
    """Return the persistent application data directory."""

    if not is_frozen():

        directory = get_base_directory() / "data"

    elif sys.platform == "win32":

        local_app_data = os.environ.get("LOCALAPPDATA")

        directory = (
            Path(local_app_data) / APPLICATION_NAME
            if local_app_data
            else Path.home() / APPLICATION_NAME
        )

    elif sys.platform == "darwin":

        directory = (
            Path.home()
            / "Library"
            / "Application Support"
            / APPLICATION_NAME
        )

    else:

        xdg_data_home = os.environ.get("XDG_DATA_HOME")

        directory = (
            Path(xdg_data_home) / APPLICATION_NAME
            if xdg_data_home
            else Path.home()
            / ".local"
            / "share"
            / APPLICATION_NAME
        )

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory


def get_log_directory() -> Path:
    """Return the persistent application log directory."""

    directory = (
        get_application_data_directory() / "logs"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory


# ============================================================
# LOGGING CONFIGURATION
# ============================================================

def configure_logging() -> None:
    """Configure rotating file and console logging."""

    root_logger = logging.getLogger()

    root_logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | "
            "%(levelname)-8s | "
            "%(name)s | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Prevent duplicate logging handlers.

    for handler in root_logger.handlers[:]:

        root_logger.removeHandler(handler)

        handler.close()

    # Persistent file logging.

    try:

        log_path = (
            get_log_directory() / LOG_FILENAME
        )

        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=MAX_LOG_SIZE,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8"
        )

        file_handler.setLevel(logging.INFO)

        file_handler.setFormatter(formatter)

        root_logger.addHandler(file_handler)

    except OSError as error:

        if sys.stderr is not None:

            print(
                f"Unable to initialize file logging: {error}",
                file=sys.stderr
            )

    # Console logging is available during development.

    if not is_frozen() and sys.stderr is not None:

        console_handler = logging.StreamHandler(
            sys.stderr
        )

        console_handler.setLevel(logging.INFO)

        console_handler.setFormatter(formatter)

        root_logger.addHandler(console_handler)

    if not root_logger.handlers:

        root_logger.addHandler(
            logging.NullHandler()
        )

    LOGGER.info("=" * 60)

    LOGGER.info(
        "Starting %s v%s",
        APPLICATION_NAME,
        APPLICATION_VERSION
    )

    LOGGER.info(
        "Python version: %s",
        sys.version.split()[0]
    )

    LOGGER.info(
        "Platform: %s",
        sys.platform
    )

    LOGGER.info(
        "Packaged application: %s",
        is_frozen()
    )


# ============================================================
# APPLICATION INITIALIZATION
# ============================================================

def create_application() -> QApplication:
    """Create and configure the Qt application."""

    app = QApplication(sys.argv)

    app.setApplicationName(
        APPLICATION_NAME
    )

    app.setApplicationDisplayName(
        APPLICATION_NAME
    )

    app.setApplicationVersion(
        APPLICATION_VERSION
    )

    app.setOrganizationName(
        ORGANIZATION_NAME
    )

    app.setQuitOnLastWindowClosed(True)

    # Use a consistent cross-platform Qt widget style.

    app.setStyle("Fusion")

    LOGGER.info(
        "Qt application initialized."
    )

    return app


# ============================================================
# STYLESHEET LOADING
# ============================================================

def load_stylesheet(app: QApplication) -> bool:
    """Load the application's QSS stylesheet."""

    stylesheet_path = get_resource_path(
        STYLESHEET_PATH
    )

    if not stylesheet_path.is_file():

        LOGGER.warning(
            "Stylesheet not found: %s",
            stylesheet_path
        )

        return False

    try:

        stylesheet = stylesheet_path.read_text(
            encoding="utf-8"
        )

        app.setStyleSheet(stylesheet)

        LOGGER.info(
            "Stylesheet loaded: %s",
            stylesheet_path
        )

        return True

    except (OSError, UnicodeError):

        LOGGER.exception(
            "Unable to load application stylesheet."
        )

        return False


# ============================================================
# APPLICATION ICON
# ============================================================

def load_application_icon(app: QApplication) -> bool:
    """Load the application icon when available."""

    icon_path = get_resource_path(
        APPLICATION_ICON_PATH
    )

    if not icon_path.is_file():

        LOGGER.debug(
            "Application icon not found: %s",
            icon_path
        )

        return False

    icon = QIcon(str(icon_path))

    if icon.isNull():

        LOGGER.warning(
            "Unable to load application icon."
        )

        return False

    app.setWindowIcon(icon)

    LOGGER.info(
        "Application icon loaded."
    )

    return True


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def create_database_manager() -> DatabaseManager:
    """Construct the application's database manager."""

    database_path = (
        get_application_data_directory()
        / "circuitvault.db"
    )

    database = DatabaseManager(
        database_path=database_path
    )

    LOGGER.info(
        "Database path: %s",
        database_path
    )

    return database


# ============================================================
# MAIN WINDOW INITIALIZATION
# ============================================================

def create_main_window(
    database: DatabaseManager
) -> MainWindow:
    """Create the main CircuitVault window."""

    window = MainWindow(
        database=database
    )

    LOGGER.info(
        "Main application window initialized."
    )

    return window


# ============================================================
# ERROR DIALOG
# ============================================================

def show_error_dialog(
    title: str,
    message: str,
    details: str = ""
) -> None:
    """Display an application error dialog."""

    if QApplication.instance() is None:

        return

    dialog = QMessageBox()

    dialog.setWindowTitle(title)

    dialog.setIcon(
        QMessageBox.Icon.Critical
    )

    dialog.setTextFormat(
        Qt.TextFormat.PlainText
    )

    dialog.setText(message)

    if details:

        dialog.setDetailedText(details)

    dialog.setStandardButtons(
        QMessageBox.StandardButton.Ok
    )

    dialog.exec()


# ============================================================
# GLOBAL EXCEPTION HANDLER
# ============================================================

def handle_unhandled_exception(
    exception_type,
    exception_value,
    exception_traceback
) -> None:
    """Log unexpected Python exceptions."""

    if issubclass(
        exception_type,
        KeyboardInterrupt
    ):

        sys.__excepthook__(
            exception_type,
            exception_value,
            exception_traceback
        )

        return

    LOGGER.critical(
        "Unhandled application exception.",
        exc_info=(
            exception_type,
            exception_value,
            exception_traceback
        )
    )

    # Preserve normal traceback output during development.

    if not is_frozen() and sys.stderr is not None:

        sys.__excepthook__(
            exception_type,
            exception_value,
            exception_traceback
        )


# ============================================================
# APPLICATION SHUTDOWN
# ============================================================

def on_application_shutdown() -> None:
    """Log the application shutdown event."""

    LOGGER.info(
        "Shutting down %s v%s.",
        APPLICATION_NAME,
        APPLICATION_VERSION
    )


# ============================================================
# MAIN APPLICATION
# ============================================================

def main() -> int:
    """Initialize and execute CircuitVault."""

    app = None

    try:

        # Configure application logging.

        configure_logging()

        # Register the global exception handler.

        sys.excepthook = handle_unhandled_exception

        # Initialize Qt.

        app = create_application()

        # Load application resources.

        stylesheet_loaded = load_stylesheet(app)

        load_application_icon(app)

        # Construct the database manager.
        #
        # MainWindow initializes the database and applies
        # schema migrations, so initialization is not
        # repeated here.

        database = create_database_manager()

        # Initialize the main application window.

        window = create_main_window(database)

        # Connect shutdown events.

        app.aboutToQuit.connect(
            on_application_shutdown
        )

        # Display the main application window.

        window.show()

        if not stylesheet_loaded:

            window.statusBar().showMessage(
                "Stylesheet unavailable. "
                "Using the default Qt appearance.",
                10000
            )

        LOGGER.info(
            "%s v%s started successfully.",
            APPLICATION_NAME,
            APPLICATION_VERSION
        )

        # Execute the Qt event loop.

        exit_code = app.exec()

        LOGGER.info(
            "Application exited with code %s.",
            exit_code
        )

        return exit_code

    except KeyboardInterrupt:

        LOGGER.info(
            "Application interrupted."
        )

        return 130

    except Exception as error:

        LOGGER.exception(
            "Application startup failed."
        )

        error_details = traceback.format_exc()

        if app is not None:

            show_error_dialog(
                title="CircuitVault Startup Error",
                message=(
                    "CircuitVault could not start.\n\n"
                    f"{error}\n\n"
                    "Check the application log for "
                    "additional information."
                ),
                details=error_details
            )

        elif sys.stderr is not None:

            print(
                error_details,
                file=sys.stderr
            )

        return 1

    finally:

        logging.shutdown()


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    sys.exit(main())