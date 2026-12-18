from database.hardware_repository import HardwareRepository
from monitoring.monitoring_manager import MonitoringManager
from services.hardware_export_service import HardwareExportService


class HardwareService:
    def __init__(self, database):
        self.repository = HardwareRepository(database)
        self.manager = MonitoringManager(self.repository)
        self.exporter = HardwareExportService(database)
