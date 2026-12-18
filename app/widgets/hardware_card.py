from PySide6.QtWidgets import QGroupBox, QVBoxLayout, QLabel


class HardwareCard(QGroupBox):
    def __init__(self, title):
        super().__init__(title)
        self.value = QLabel("—")
        self.value.setStyleSheet("font-size: 18px; font-weight: 600")
        QVBoxLayout(self).addWidget(self.value)

    def update_value(self, row):
        self.value.setText(f"{row['value']:.1f} {row['unit']}" if row else "—")
        self.value.setStyleSheet(
            "font-size:18px;font-weight:600;"
            + ("color:#e49522;" if row and row["warning"] else "")
        )
