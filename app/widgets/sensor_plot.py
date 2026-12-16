"""Bounded Matplotlib plot for one measurement series and unit at a time."""
from datetime import datetime
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel


class SensorPlot(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.canvas = self.axes = None
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        except ImportError:
            layout.addWidget(QLabel('Install Matplotlib to display sensor graphs.'))
            return
        self.figure = Figure(figsize=(6,3),layout='constrained',facecolor='#172033')
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.axes = self.figure.add_subplot(111)
        layout.addWidget(self.canvas)
        self.setMinimumHeight(160)
        self.set_readings([])

    def set_readings(self,readings):
        if self.axes is None:
            return
        ax = self.axes
        ax.clear()
        ax.set_facecolor('#172033')
        ax.tick_params(colors='#cbd5e1', labelsize=8)
        for spine in ax.spines.values():
            spine.set_color('#475569')
        ax.grid(True,color='#475569',alpha=.35)
        if readings:
            latest = readings[0]
            key = (latest.device_id,latest.sensor_name,latest.metric,latest.unit)
            series = [r for r in readings if (r.device_id,r.sensor_name,r.metric,r.unit)==key][:500]
            series.sort(key=lambda r: (r.timestamp,r.id or 0))
            times = [datetime.fromisoformat(r.timestamp) for r in series]
            ax.plot(times,[r.value for r in series],color='#60a5fa',marker='.' if len(series)<50 else None)
            ax.set_title(f'{latest.sensor_name} — {latest.metric}',color='#e2e8f0',fontsize=11)
            ax.set_ylabel(latest.unit or latest.metric,color='#cbd5e1')
            ax.set_xlabel('Time (UTC)',color='#cbd5e1')
            from matplotlib.dates import AutoDateLocator,ConciseDateFormatter
            locator=AutoDateLocator(minticks=3,maxticks=6)
            ax.xaxis.set_major_locator(locator)
            ax.xaxis.set_major_formatter(ConciseDateFormatter(locator))
            ax.xaxis.get_offset_text().set_color('#cbd5e1')
        else:
            ax.text(.5,.5,'No readings for this selection',transform=ax.transAxes,
                    ha='center',va='center',color='#cbd5e1')
        self.canvas.draw_idle()
