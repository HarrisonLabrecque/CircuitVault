"""
CircuitVault - Application Entry Point
Version: 0.3.0
File: main.py

Responsibilities:
    - Initialize the QApplication
    - Configure application metadata
    - Configure application logging
    - Resolve development and packaged resource paths
    - Initialize the database manager
    - Load the application stylesheet and icon
    - Launch the main application window
    - Handle startup errors and unhandled exceptions
    - Support PyInstaller executable distribution

Integration notes:
    - MainWindow handles database initialization and migrations.
    - Network discovery is initiated by the user, not at startup.
    - Windows executable data is stored in LOCALAPPDATA.
    - Runtime integration and executable testing remain pending.
"""

import os
import sys
import logging
import traceback

from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Optional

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
    APPLICATION_DESCRIPTION,
)


LOGGER = logging.getLogger(__name__)

ORGANIZATION_NAME = "CircuitVault"

DATABASE_FILENAME = "circuitvault.db"
LOG_FILENAME = "circuitvault.log"

STYLESHEET_PATH = "styles/main.qss"
APPLICATION_ICON_PATH = "assets/icons/circuitvault.ico"

LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 3


# ============================================================
# APPLICATION ENVIRONMENT
# ============================================================

def is_frozen() -> bool:
    """Determine whether CircuitVault is running as an executable."""

    return bool(
        getattr(sys, "frozen", False)
    )


def get_base_directory() -> Path:
    """Return the application resource directory."""

    if is_frozen():

        bundled_directory = getattr(
            sys,
            "_MEIPASS",
            None,
        )

        if bundled_directory:

            return Path(bundled_directory)

        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parent


def get_resource_path(relative_path: str) -> Path:
    """Resolve a resource in development or packaged mode."""

    return get_base_directory() / relative_path


# ============================================================
# APPLICATION DATA DIRECTORY
# ============================================================

def get_application_data_directory() -> Path:
    """Return the persistent application data directory."""

    if not is_frozen():

        directory = get_base_directory() / "data"

    elif sys.platform == "win32":

        local_app_data = os.environ.get(
            "LOCALAPPDATA"
        )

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

        xdg_data_home = os.environ.get(
            "XDG_DATA_HOME"
        )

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
        exist_ok=True,
    )

    return directory


def get_database_path() -> Path:
    """Return the persistent SQLite database path."""

    return (
        get_application_data_directory()
        / DATABASE_FILENAME
    )


def get_log_directory() -> Path:
    """Return the application logging directory."""

    directory = (
        get_application_data_directory()
        / "logs"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    return directory


# ============================================================
# APPLICATION LOGGING
# ============================================================

def configure_logging() -> None:
    """Configure rotating file and development console logging."""

    root_logger = logging.getLogger()

    root_logger.setLevel(logging.DEBUG)

    for handler in root_logger.handlers[:]:

        root_logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | "
            "%(levelname)-8s | "
            "%(name)s | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:

        log_path = (
            get_log_directory()
            / LOG_FILENAME
        )

        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )

        file_handler.setLevel(logging.INFO)

        file_handler.setFormatter(formatter)

        root_logger.addHandler(file_handler)

    except (OSError, ValueError) as error:

        if sys.stderr is not None:

            print(
                f"Unable to configure file logging: {error}",
                file=sys.stderr,
            )

    if not is_frozen() and sys.stderr is not None:

        console_handler = logging.StreamHandler(
            sys.stderr
        )

        console_handler.setLevel(logging.DEBUG)

        console_handler.setFormatter(formatter)

        root_logger.addHandler(console_handler)

    if not root_logger.handlers:

        root_logger.addHandler(
            logging.NullHandler()
        )

    logging.getLogger("zeroconf").setLevel(
        logging.WARNING
    )

    LOGGER.info("=" * 60)

    LOGGER.info(
        "Starting %s v%s",
        APPLICATION_NAME,
        APPLICATION_VERSION,
    )

    LOGGER.info(
        "Python version: %s",
        sys.version.split()[0],
    )

    LOGGER.info(
        "Platform: %s",
        sys.platform,
    )

    LOGGER.info(
        "Execution mode: %s",
        "Packaged" if is_frozen() else "Development",
    )

    LOGGER.info(
        "Resource directory: %s",
        get_base_directory(),
    )


# ============================================================
# APPLICATION INITIALIZATION
# ============================================================

def create_application(
    arguments: Optional[list[str]] = None,
) -> QApplication:
    """Create and configure the Qt application."""

    application = QApplication(
        arguments if arguments is not None else sys.argv
    )

    application.setApplicationName(
        APPLICATION_NAME
    )

    application.setApplicationDisplayName(
        APPLICATION_NAME
    )

    application.setApplicationVersion(
        APPLICATION_VERSION
    )

    application.setOrganizationName(
        ORGANIZATION_NAME
    )

    application.setStyle("Fusion")

    application.setQuitOnLastWindowClosed(True)

    LOGGER.info(
        "Qt application initialized."
    )

    return application


# ============================================================
# APPLICATION STYLESHEET
# ============================================================

def load_stylesheet(
    application: QApplication,
) -> bool:
    """Load the application QSS stylesheet."""

    stylesheet_path = get_resource_path(
        STYLESHEET_PATH
    )

    if not stylesheet_path.is_file():

        LOGGER.warning(
            "Stylesheet not found: %s",
            stylesheet_path,
        )

        return False

    try:

        stylesheet = stylesheet_path.read_text(
            encoding="utf-8"
        )

        application.setStyleSheet(
            stylesheet
        )

        LOGGER.info(
            "Application stylesheet loaded."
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

def load_application_icon(
    application: QApplication,
) -> bool:
    """Load the optional CircuitVault application icon."""

    icon_path = get_resource_path(
        APPLICATION_ICON_PATH
    )

    if not icon_path.is_file():

        LOGGER.debug(
            "Application icon not found: %s",
            icon_path,
        )

        return False

    icon = QIcon(str(icon_path))

    if icon.isNull():

        LOGGER.warning(
            "Unable to load application icon."
        )

        return False

    application.setWindowIcon(icon)

    LOGGER.info(
        "Application icon loaded."
    )

    return True


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def create_database_manager() -> DatabaseManager:
    """Create the shared database manager."""

    database_path = get_database_path()

    LOGGER.info(
        "Database path: %s",
        database_path,
    )

    database = DatabaseManager(
        database_path=database_path,
    )

    # MainWindow initializes the database and applies
    # schema migrations. Avoid initializing it twice.

    return database


# ============================================================
# MAIN WINDOW INITIALIZATION
# ============================================================

def create_main_window(
    database: DatabaseManager,
) -> MainWindow:
    """Create the CircuitVault main window."""

    window = MainWindow(
        database=database,
    )

    application = QApplication.instance()

    if application is not None:

        icon = application.windowIcon()

        if not icon.isNull():

            window.setWindowIcon(icon)

    LOGGER.info(
        "Main window initialized."
    )

    LOGGER.info(
        "Database schema version: %s",
        database.get_schema_version(),
    )

    return window


# ============================================================
# APPLICATION ERROR DIALOG
# ============================================================

def show_error_dialog(
    title: str,
    message: str,
    details: str = "",
) -> None:
    """Display an application error."""

    application = QApplication.instance()

    if application is None:

        if sys.stderr is not None:

            print(
                f"{title}: {message}",
                file=sys.stderr,
            )

            if details:

                print(
                    details,
                    file=sys.stderr,
                )

        return

    dialog = QMessageBox()

    dialog.setIcon(
        QMessageBox.Icon.Critical
    )

    dialog.setWindowTitle(title)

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
# UNHANDLED EXCEPTION HANDLER
# ============================================================

def handle_unhandled_exception(
    exception_type,
    exception_value,
    exception_traceback,
) -> None:
    """Log unexpected application exceptions."""

    if issubclass(
        exception_type,
        KeyboardInterrupt,
    ):

        sys.__excepthook__(
            exception_type,
            exception_value,
            exception_traceback,
        )

        return

    LOGGER.critical(
        "Unhandled application exception.",
        exc_info=(
            exception_type,
            exception_value,
            exception_traceback,
        ),
    )

    details = "".join(
        traceback.format_exception(
            exception_type,
            exception_value,
            exception_traceback,
        )
    )

    application = QApplication.instance()

    # Avoid creating GUI dialogs from background threads.

    if application is not None:

        from PySide6.QtCore import QThread

        if QThread.currentThread() != application.thread():

            return

    try:

        show_error_dialog(
            "CircuitVault Error",
            (
                "An unexpected application error occurred.\n\n"
                f"{exception_value}\n\n"
                "Additional information may be available "
                "in the application log."
            ),
            details=details,
        )

    except Exception:

        LOGGER.exception(
            "Unable to display exception dialog."
        )


# ============================================================
# APPLICATION SHUTDOWN
# ============================================================

def on_application_shutdown() -> None:
    """Record application shutdown."""

    # MainWindow is responsible for cancelling discovery
    # and preventing closure while workers remain active.

    LOGGER.info(
        "%s v%s is shutting down.",
        APPLICATION_NAME,
        APPLICATION_VERSION,
    )


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

def main() -> int:
    """Launch CircuitVault."""

    application = None
    window = None

    original_exception_hook = sys.excepthook

    try:

        configure_logging()

        sys.excepthook = (
            handle_unhandled_exception
        )

        application = create_application()

        application.aboutToQuit.connect(
            on_application_shutdown
        )

        # Load application resources.

        stylesheet_loaded = load_stylesheet(
            application
        )

        load_application_icon(
            application
        )

        # Create the persistent database manager.

        database = create_database_manager()

        # Initialize the main window, repositories,
        # inventory services and discovery services.

        window = create_main_window(
            database
        )

        window.show()

        if not stylesheet_loaded:

            window.statusBar().showMessage(
                "Stylesheet unavailable. "
                "Using the default Qt appearance.",
                6000,
            )

        LOGGER.info(
            "%s v%s started successfully.",
            APPLICATION_NAME,
            APPLICATION_VERSION,
        )

        LOGGER.info(
            "Device discovery is idle."
        )

        # Enter the Qt event loop.

        exit_code = application.exec()

        LOGGER.info(
            "Application exited with code %s.",
            exit_code,
        )

        return exit_code

    except KeyboardInterrupt:

        LOGGER.info(
            "Application interrupted."
        )

        if window is not None:

            window.close()

        return 130

    except Exception as error:

        LOGGER.exception(
            "CircuitVault failed to start or encountered "
            "a fatal application error."
        )

        details = traceback.format_exc()

        show_error_dialog(
            "CircuitVault Startup Error",
            (
                f"Unable to run {APPLICATION_NAME} "
                f"v{APPLICATION_VERSION}.\n\n"
                f"{error}\n\n"
                "Check the application log for additional "
                "diagnostic information."
            ),
            details=details,
        )

        return 1

    finally:

        sys.excepthook = original_exception_hook

        LOGGER.info(
            "Application execution finished."
        )

        logging.shutdown()


# ============================================================
# PROGRAM EXECUTION
# ============================================================

if __name__ == "__main__":

    sys.exit(main())