from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QSplitter,
    QFileDialog,
    QAbstractItemView,
)
from app.widgets.hardware_card import HardwareCard
from app.widgets.hardware_plot import HardwarePlot
from app.dialogs.monitoring_settings_dialog import MonitoringSettingsDialog
from services.hardware_service import HardwareService
from monitoring.monitoring_worker import MonitoringWorker
from models.monitoring_session import MonitoringSession
from models.hardware_metric import UNITS


class MonitoringPage(QWidget):
    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.service = HardwareService(database)
        self.repo = self.service.repository
        self.config = MonitoringSession()
        self.worker = None
        self.rows = []
        self.failure = ""
        layout = QVBoxLayout(self)
        title = QLabel("Hardware monitoring")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.source = QLabel()
        actions.addWidget(self.source, 1)
        for key, label, method in [
            ("settings", "Settings", self.configure),
            ("start", "Start", self.begin),
            ("stop", "Stop", self.cancel),
            ("export", "Export CSV", self.export_csv),
        ]:
            button = QPushButton(label)
            button.clicked.connect(method)
            actions.addWidget(button)
            setattr(self, key + "_button", button)
        self.status = QLabel("Ready")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        filters = QHBoxLayout()
        layout.addLayout(filters)
        self.sessions = QComboBox()
        self.sessions.setMinimumWidth(140)
        self.sessions.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        filters.addWidget(QLabel("Session"))
        filters.addWidget(self.sessions, 2)
        self.metric_combo = QComboBox()
        for k in UNITS:
            self.metric_combo.addItem(k.replace("_", " ").title(), k)
        filters.addWidget(QLabel("Graph"))
        filters.addWidget(self.metric_combo, 1)
        cards = QHBoxLayout()
        layout.addLayout(cards)
        self.cards = {}
        for k, title in [
            ("cpu_percent", "CPU"),
            ("memory_percent", "Memory"),
            ("disk_percent", "Disk"),
            ("temperature", "Hottest sensor"),
        ]:
            self.cards[k] = HardwareCard(title)
            cards.addWidget(self.cards[k])
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.info)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.plot = HardwarePlot()
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Metric", "Latest value", "Threshold"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        splitter.addWidget(self.plot)
        splitter.addWidget(self.table)
        layout.addWidget(splitter, 1)
        self.sessions.currentIndexChanged.connect(self.load)
        self.metric_combo.currentIndexChanged.connect(self.draw)
        self.controls()
        self.refresh_page()

    def controls(self):
        active = self.worker is not None
        self.stop_button.setEnabled(active)
        for b in [self.start_button, self.settings_button, self.sessions]:
            b.setEnabled(not active)
        self.export_button.setEnabled(
            not active and self.sessions.currentData() is not None
        )
        self.source.setText(f"{self.config.target}  ·  {self.config.interval} s")

    def configure(self):
        dialog = MonitoringSettingsDialog(self.config, self.repo, self)
        if dialog.exec():
            self.config = dialog.config
            self.controls()
            self.status.setText("Settings saved. Start to collect a new session.")

    def refresh_page(self, *args):
        self.reload_sessions(self.sessions.currentData())

    def reload_sessions(self, selected=None):
        data = self.repo.sessions()
        self.sessions.blockSignals(True)
        self.sessions.clear()
        for r in data:
            self.sessions.addItem(
                f"#{r['id']}  {r['target']}  {r['started'][:19]} UTC  {r['status']}",
                r["id"],
            )
            self.sessions.setItemData(
                self.sessions.count() - 1, r["error"] or "", Qt.ItemDataRole.ToolTipRole
            )
        if selected is not None:
            self.sessions.setCurrentIndex(max(0, self.sessions.findData(selected)))
        self.sessions.blockSignals(False)
        self.load()

    def load(self, *args):
        sid = self.sessions.currentData()
        self.rows = self.repo.history(sid) if sid is not None else []
        latest = {r["name"]: r for r in self.rows if r["id"] == self.rows[-1]["id"]}
        for k, card in self.cards.items():
            card.update_value(latest.get(k))
        self.info.setText(
            self.rows[-1]["system_info"] + "  ·  " + self.rows[-1]["captured"]
            if self.rows
            else "No samples in this selection"
        )
        self.table.setRowCount(len(UNITS))
        for i, k in enumerate(UNITS):
            r = latest.get(k)
            for j, value in enumerate(
                [
                    k.replace("_", " ").title(),
                    f"{r['value']:.2f} {r['unit']}" if r else "Unavailable",
                    ("Warning" if r["warning"] else "—") if r else "—",
                ]
            ):
                self.table.setItem(i, j, QTableWidgetItem(value))
        self.draw()
        self.controls()

    def draw(self, *args):
        self.plot.display(self.rows, self.metric_combo.currentData())

    def begin(self):
        if self.worker:
            return
        self.failure = ""
        self.worker = MonitoringWorker(self.service.manager, self.config, self)
        self.worker.saved.connect(self.saved)
        self.worker.failed.connect(self.failed)
        self.worker.finished.connect(self.finished)
        self.status.setText("Connecting and collecting the first sample…")
        self.controls()
        self.worker.start()

    @Slot(int, object, object)
    def saved(self, sid, sample, warnings):
        if sid != self.sessions.currentData():
            self.reload_sessions(sid)
        else:
            self.load()
        self.status.setText(
            "Warning · " + ", ".join(sorted(warnings))
            if warnings
            else "Monitoring · sample saved"
        )

    @Slot(str)
    def failed(self, message):
        self.failure = message

    def cancel(self):
        if self.worker:
            self.worker.cancel()
            self.status.setText("Waiting for collection to stop…")

    @Slot()
    def finished(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        self.reload_sessions()
        self.status.setText(
            "Monitoring failed · " + self.failure if self.failure else "Stopped"
        )

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export session to a new file", "hardware.csv", "CSV (*.csv)"
        )
        if path:
            try:
                count = self.service.exporter.export(self.sessions.currentData(), path)
                self.status.setText(f"Exported {count} measurements.")
            except FileExistsError:
                self.status.setText(
                    "Choose a new filename. Existing files are preserved."
                )
            except Exception as exc:
                self.status.setText(str(exc))

    def shutdown(self):
        if self.worker:
            self.cancel()
            self.status.setText("Stopping monitoring. Close again after it stops.")
            return False
        return True
