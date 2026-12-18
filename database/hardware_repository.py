from models.hardware_snapshot import now
from models.monitoring_threshold import MonitoringThreshold


class HardwareRepository:
    def __init__(self, database):
        self.db = database

    def start(self, config):
        with self.db.get_connection() as c:
            return c.execute(
                "INSERT INTO monitoring_sessions(target,interval_s,started,status) VALUES(?,?,?,'Running')",
                (config.target, config.interval, now()),
            ).lastrowid

    def finish(self, sid, error=None):
        with self.db.get_connection() as c:
            c.execute(
                "UPDATE monitoring_sessions SET ended=?,status=?,error=? WHERE id=? AND status='Running'",
                (now(), "Failed" if error is not None else "Stopped", error, sid),
            )

    def thresholds(self, target):
        with self.db.get_connection() as c:
            return {
                r[0]: r[1]
                for r in c.execute(
                    "SELECT name,upper_limit FROM monitoring_thresholds WHERE target=?",
                    (target,),
                )
            }

    def configure(self, target, limits):
        rows = [
            (target, k, MonitoringThreshold(k, v).upper_limit)
            for k, v in limits.items()
        ]
        with self.db.get_connection() as c:
            c.execute("DELETE FROM monitoring_thresholds WHERE target=?", (target,))
            c.executemany("INSERT INTO monitoring_thresholds VALUES(?,?,?)", rows)

    def save(self, sid, sample):
        with self.db.get_connection() as c:
            c.execute("BEGIN IMMEDIATE")
            session = c.execute(
                "SELECT target FROM monitoring_sessions WHERE id=? AND status='Running'",
                (sid,),
            ).fetchone()
            if not session:
                raise ValueError("Session is closed")
            limits = dict(
                c.execute(
                    "SELECT name,upper_limit FROM monitoring_thresholds WHERE target=?",
                    (session[0],),
                )
            )
            warnings = {
                m.name
                for m in sample.metrics
                if m.name in limits and m.value >= limits[m.name]
            }
            key = c.execute(
                "INSERT INTO hardware_snapshots(session_id,captured,system_info) VALUES(?,?,?)",
                (sid, sample.captured, sample.system_info),
            ).lastrowid
            c.executemany(
                "INSERT INTO hardware_metrics VALUES(?,?,?,?,?)",
                [
                    (key, m.name, m.value, m.unit, int(m.name in warnings))
                    for m in sample.metrics
                ],
            )
            return warnings

    def sessions(self):
        with self.db.get_connection() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM monitoring_sessions ORDER BY id DESC LIMIT 100"
                )
            ]

    def history(self, sid, limit=180):
        if type(limit) != int or not 1 <= limit <= 1000:
            raise ValueError("Invalid history limit")
        with self.db.get_connection() as c:
            return [
                dict(r)
                for r in c.execute(
                    """SELECT s.id,s.captured,s.system_info,m.name,m.value,m.unit,m.warning
              FROM (SELECT * FROM hardware_snapshots WHERE session_id=? ORDER BY id DESC LIMIT ?) s
              JOIN hardware_metrics m ON m.snapshot_id=s.id ORDER BY s.id,m.name""",
                    (sid, limit),
                )
            ]
