from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QComboBox,
    QLineEdit,
    QSpinBox,
    QCheckBox,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
)
from models.monitoring_session import MonitoringSession
from models.monitoring_threshold import MonitoringThreshold


class MonitoringSettingsDialog(QDialog):
    def __init__(self, config, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle("Monitoring settings")
        self.resize(460, 380)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.mode = QComboBox()
        self.mode.addItems(["This computer", "Remote SSH agent"])
        self.mode.setCurrentIndex(int(bool(config.host)))
        self.host = QLineEdit(config.host)
        self.host.setPlaceholderText("Configured SSH host alias")
        self.interval = QSpinBox()
        self.interval.setRange(1, 3600)
        self.interval.setValue(config.interval)
        self.interval.setSuffix(" s")
        form.addRow("Source", self.mode)
        form.addRow("SSH host", self.host)
        form.addRow("Delay after each sample", self.interval)
        text = QLabel(
            "Optional upper limits. Leave blank to disable a warning. Settings apply to the selected source."
        )
        text.setWordWrap(True)
        layout.addWidget(text)
        limits = QFormLayout()
        layout.addLayout(limits)
        self.fields = {}
        for key, label in [
            ("cpu_percent", "CPU (%)"),
            ("memory_percent", "Memory (%)"),
            ("disk_percent", "Disk (%)"),
            ("temperature", "Hottest sensor (°C)"),
            ("gpu_temperature", "GPU (°C)"),
        ]:
            self.fields[key] = QLineEdit()
            limits.addRow(label, self.fields[key])
        self.permission = QCheckBox("I am authorized to monitor this SSH host.")
        layout.addWidget(self.permission)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        layout.addWidget(buttons)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        self.mode.currentIndexChanged.connect(self.reload)
        self.host.textChanged.connect(self.reload)
        self.reload()

    def reload(self, *args):
        remote = bool(self.mode.currentIndex())
        self.host.setEnabled(remote)
        self.permission.setVisible(remote)
        self.permission.setChecked(False)
        target = "ssh:" + self.host.text().strip().lower() if remote else "local"
        data = self.repo.thresholds(target)
        for k, field in self.fields.items():
            field.setText(str(data.get(k, "")))

    def save(self):
        try:
            remote = bool(self.mode.currentIndex())
            host = self.host.text().strip() if remote else ""
            if remote and (not host or not self.permission.isChecked()):
                raise ValueError(
                    "Supply the authorized host and check the permission box."
                )
            self.config = MonitoringSession(host, self.interval.value())
            limits = {
                k: MonitoringThreshold(k, float(f.text())).upper_limit
                for k, f in self.fields.items()
                if f.text().strip()
            }
            self.repo.configure(self.config.target, limits)
        except Exception as exc:
            QMessageBox.warning(self, "Check monitoring settings", str(exc))
            return
        self.accept()
