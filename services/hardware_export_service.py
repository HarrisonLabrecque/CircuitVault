import csv
from pathlib import Path


class HardwareExportService:
    def __init__(self, db):
        self.db = db

    def export(self, sid, path):
        count = 0
        with self.db.get_connection() as c, Path(path).open(
            "x", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "session_id",
                    "target",
                    "captured_utc",
                    "metric",
                    "value",
                    "unit",
                    "warning",
                ]
            )
            for row in c.execute(
                """SELECT a.id,a.target,s.captured,m.name,m.value,m.unit,m.warning
                FROM monitoring_sessions a JOIN hardware_snapshots s ON a.id=s.session_id
                JOIN hardware_metrics m ON m.snapshot_id=s.id WHERE a.id=? ORDER BY s.id,m.name""",
                (sid,),
            ):
                writer.writerow(row)
                count += 1
        return count
