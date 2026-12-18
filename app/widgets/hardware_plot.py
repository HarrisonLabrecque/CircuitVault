from datetime import datetime
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from models.hardware_metric import UNITS


class HardwarePlot(FigureCanvasQTAgg):
    def __init__(self):
        fig = Figure(figsize=(6, 2.6), layout="constrained", facecolor="#152033")
        super().__init__(fig)
        self.ax = fig.add_subplot()
        self.setMinimumHeight(160)

    def display(self, rows, key):
        ax = self.ax
        ax.clear()
        ax.set_facecolor("#152033")
        ax.tick_params(colors="#ccd8ea", labelsize=8)
        for spine in ax.spines.values():
            spine.set_color("#495b74")
        ax.grid(alpha=0.16)
        points = [r for r in rows if r["name"] == key]
        if points:
            x = [datetime.fromisoformat(r["captured"]) for r in points]
            y = [r["value"] for r in points]
            ax.plot(x, y, color="#63d8ca", marker=".", linewidth=1.5)
            for a, b, r in zip(x, y, points):
                if r["warning"]:
                    ax.scatter(a, b, color="#ffbb55", zorder=3)
            locator = AutoDateLocator(minticks=3, maxticks=7)
            ax.xaxis.set_major_locator(locator)
            ax.xaxis.set_major_formatter(ConciseDateFormatter(locator))
            ax.xaxis.get_offset_text().set_color("#ccd8ea")
            ax.set_ylabel(UNITS[key], color="#ccd8ea")
            ax.set_xlabel("Time (UTC)", color="#ccd8ea")
        else:
            ax.text(
                0.5,
                0.5,
                "No measurements for this selection",
                ha="center",
                color="#ccd8ea",
                transform=ax.transAxes,
            )
        self.draw_idle()
