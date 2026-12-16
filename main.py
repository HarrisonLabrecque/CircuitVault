"""CircuitVault v0.4.0 entry point. Database path is managed by DatabaseManager.
Reconstructed entry point; preserves the known source/frozen data conventions.
"""
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QIcon
from database.database import DatabaseManager
from app.main_window import MainWindow,APPLICATION_NAME,APPLICATION_VERSION

LOGGER=logging.getLogger(__name__)


def resource_path(relative_path):
    return Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))/relative_path


def configure_logging(database):
    root=logging.getLogger(); root.setLevel(logging.INFO)
    fmt=logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s')
    if not root.handlers:
        console=logging.StreamHandler(); console.setFormatter(fmt); root.addHandler(console)
    try:
        directory=database.database_path.parent/'logs'; directory.mkdir(parents=True,exist_ok=True)
        handler=RotatingFileHandler(directory/'circuitvault.log',maxBytes=5*1024*1024,backupCount=3,encoding='utf-8')
        handler.setFormatter(fmt); root.addHandler(handler)
    except OSError:
        LOGGER.exception('Could not initialize file logging.')


def main():
    app=QApplication(sys.argv)
    app.setApplicationName(APPLICATION_NAME); app.setApplicationVersion(APPLICATION_VERSION)
    app.setOrganizationName('CircuitVault'); app.setStyle('Fusion')
    try:
        database=DatabaseManager(); configure_logging(database)
        stylesheet=resource_path('styles/main.qss')
        if stylesheet.is_file(): app.setStyleSheet(stylesheet.read_text(encoding='utf-8'))
        for candidate in ('assets/icons/circuitvault.ico','assets/circuitvault.ico','assets/icon.ico'):
            icon=resource_path(candidate)
            if icon.is_file(): app.setWindowIcon(QIcon(str(icon))); break
        window=MainWindow(database=database)
    except Exception as error:
        LOGGER.exception('Application startup failed.')
        QMessageBox.critical(None,'CircuitVault startup error',str(error)); return 1
    def handle_exception(kind,value,traceback):
        LOGGER.error('Unhandled exception',exc_info=(kind,value,traceback))
        sys.__excepthook__(kind,value,traceback)
    sys.excepthook=handle_exception
    window.show()
    return app.exec()


if __name__=='__main__':
    raise SystemExit(main())
