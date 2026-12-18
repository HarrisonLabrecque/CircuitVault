"""CircuitVault v0.5.0 dashboard reconstructed against available database APIs.
Original dashboard source was unavailable. Existing summary sections and navigation
are included, but verify visual/legacy widget compatibility with your branch.
"""
from datetime import datetime
from PySide6.QtCore import Signal,Qt
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,
    QScrollArea,QGroupBox,QTableWidget,QTableWidgetItem,QAbstractItemView,QHeaderView)
from database.database import DatabaseManager


class StatisticCard(QWidget):
    def __init__(self,title,parent=None):
        super().__init__(parent); self.setObjectName('DashboardCard')
        layout=QVBoxLayout(self)
        self.title_label=QLabel(title); self.title_label.setObjectName('CardTitle'); self.title_label.setWordWrap(True)
        self.value_label=QLabel('0'); self.value_label.setObjectName('CardValue')
        layout.addWidget(self.title_label); layout.addWidget(self.value_label)

    def set_value(self,value):
        self.value_label.setText(str(value if value is not None else '—'))


class DashboardPage(QWidget):
    navigation_requested=Signal(str)

    def __init__(self,database=None,inventory_service=None,parent=None,*,discovery_service=None):
        super().__init__(parent); self.setObjectName('DashboardPage')
        self.database=database or DatabaseManager()
        if database is None: self.database.initialize_database()
        self.inventory_service=inventory_service; self.discovery_service=discovery_service
        self._inventory_data={}; self._network_data={}; self._sensor_data={}; self._system_data={}
        layout=QVBoxLayout(self)
        heading=QHBoxLayout(); title=QLabel('Dashboard'); title.setObjectName('PageTitle'); heading.addWidget(title,1)
        refresh=QPushButton('Refresh'); refresh.clicked.connect(self.refresh_dashboard); heading.addWidget(refresh); layout.addLayout(heading)
        self.last_updated_label=QLabel(''); layout.addWidget(self.last_updated_label)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); layout.addWidget(scroll,1)
        content=QWidget(); scroll.setWidget(content); body=QVBoxLayout(content)
        nav=QHBoxLayout(); body.addLayout(nav)
        for name,page in [('Inventory','components'),('Devices','devices'),('Sensors','sensors'),('Projects','projects'),('Monitoring','monitoring')]:
            button=QPushButton(name); button.clicked.connect(lambda checked=False,p=page:self.navigation_requested.emit(p)); nav.addWidget(button)
        self.inventory_cards=self._section(body,'Inventory',{'total_components':'Component types','total_quantity':'Units in stock',
            'low_stock_components':'Low stock','out_of_stock':'Out of stock','total_categories':'Categories','inventory_value':'Inventory value'})
        self.device_cards=self._section(body,'Registered devices',{'total_devices':'Devices','online_devices':'Online','offline_devices':'Offline',
            'unknown_devices':'Unknown','network_devices':'Network','usb_devices':'USB','manual_devices':'Manual','discovered_devices':'Discovered'})
        self.discovery_cards=self._section(body,'Discovery',{'total_sessions':'Discovery sessions','completed_sessions':'Completed',
            'failed_sessions':'Failed','total_devices_found':'Observations','registered_discovery_records':'Registered observations','last_discovery_time':'Last discovery'})
        self.sensor_cards=self._section(body,'Sensors and acquisition',{'total_sensors':'Configured sensors','enabled_sensors':'Enabled',
            'total_readings':'Stored readings','running_sessions':'Running sessions','total_readings_saved':'Acquired readings','total_readings_rejected':'Rejected frames'})
        self.hardware_cards=self._section(body,'Hardware monitoring',{'sessions':'Sessions','snapshots':'Snapshots','latest':'Latest sample (UTC)'})
        self.system_cards=self._section(body,'System',{'schema_version':'Database schema','total_projects':'Projects'})
        self.recent_readings_table=self._table(body,'Recent sensor readings',['Device','Sensor','Metric','Value','Unit','Source'])
        self.recent_discovery_table=self._table(body,'Recent device observations',['Name','Type','Connection','Address','Observed'])
        self.low_stock_table=self._table(body,'Stock requiring attention',['Component','Quantity','Minimum','Supplier'])
        self.recent_transactions_table=self._table(body,'Recent stock transactions',['Component ID','Type','Change','Timestamp'])
        self.category_table=self._table(body,'Inventory by category',['Category','Components','Quantity','Value'])
        self.device_type_table=self._table(body,'Devices by type',['Type','Devices','Online','Offline','Unknown'])
        body.addStretch(); self.refresh_dashboard()

    @staticmethod
    def _section(layout,title,definitions):
        group=QGroupBox(title); grid=QGridLayout(group); cards={}
        for i,(key,label) in enumerate(definitions.items()):
            card=StatisticCard(label); cards[key]=card; grid.addWidget(card,i//3,i%3)
        for i in range(3): grid.setColumnStretch(i,1)
        layout.addWidget(group); return cards

    @staticmethod
    def _table(layout,title,headers):
        group=QGroupBox(title); inner=QVBoxLayout(group); table=QTableWidget(0,len(headers))
        table.setHorizontalHeaderLabels(headers); table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.verticalHeader().hide(); table.setAlternatingRowColors(True); table.setMinimumHeight(150)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table.horizontalHeader().setStretchLastSection(True); inner.addWidget(table); layout.addWidget(group); return table

    @staticmethod
    def _fill(table,rows):
        table.setRowCount(len(rows))
        for row,values in enumerate(rows):
            for col,value in enumerate(values):
                item=QTableWidgetItem('' if value is None else str(value)); item.setToolTip(item.text()); table.setItem(row,col,item)

    @staticmethod
    def _update(cards,data):
        for key,card in cards.items(): card.set_value(data.get(key))

    def refresh_dashboard(self,*_):
        try:
            self._inventory_data=(self.inventory_service.get_dashboard_data() if self.inventory_service else {'summary':self.database.get_inventory_statistics()})
            self._network_data=(self.discovery_service.get_dashboard_data() if self.discovery_service else self.database.get_network_dashboard_data())
            self._sensor_data={'sensor_statistics':self.database.get_sensor_statistics(),
                'acquisition_statistics':self.database.get_acquisition_statistics(), 'recent_readings':self.database.get_recent_sensor_readings(10)}
            self._system_data={**self.database.get_dashboard_statistics(),'schema_version':self.database.get_schema_version()}
            self._update(self.inventory_cards,self._inventory_data.get('summary',{}))
            self._update(self.device_cards,self._network_data.get('device_statistics',{}))
            self._update(self.discovery_cards,self._network_data.get('discovery_statistics',{}))
            self._update(self.sensor_cards,{**self._sensor_data['sensor_statistics'],**self._sensor_data['acquisition_statistics']})
            self._update(self.hardware_cards,self.database.get_hardware_statistics())
            self._update(self.system_cards,self._system_data)
            self._fill(self.recent_readings_table,[[r.get(k) for k in ('device_name','sensor_name','metric','value','unit','source')] for r in self._sensor_data['recent_readings']])
            records=self._network_data.get('recent_records',[])
            # Service implementations may return models; use the DB's stable dict API for tables.
            records=self.database.get_recent_discovery_records(10)
            self._fill(self.recent_discovery_table,[[r['device_name'],r['device_type'],r['connection_type'],r.get('ip_address') or r.get('serial_port'),r['discovered_at']] for r in records])
            self._fill(self.low_stock_table,[[r.get(k) for k in ('name','quantity','minimum_quantity','supplier')] for r in self.database.get_low_stock_components()[:20]])
            with self.database.get_connection() as conn:
                transactions=conn.execute('SELECT component_id,transaction_type,quantity_change,timestamp FROM stock_transactions ORDER BY id DESC LIMIT 10').fetchall()
                categories=conn.execute('SELECT category,COUNT(*),SUM(quantity),ROUND(SUM(quantity*unit_cost),2) FROM components GROUP BY category COLLATE NOCASE ORDER BY category').fetchall()
            self._fill(self.recent_transactions_table,transactions); self._fill(self.category_table,categories)
            self._fill(self.device_type_table,[[r[k] for k in ('device_type','device_count','online_count','offline_count','unknown_count')] for r in self.database.get_device_type_statistics()])
            self.last_updated_label.setText('Last updated: '+datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        except Exception as error:
            self.last_updated_label.setText(f'Last refresh failed: {error}')

    refresh=refresh_page=refresh_dashboard
    def get_inventory_data(self): return self._inventory_data
    def get_network_data(self): return self._network_data
    def get_sensor_data(self): return self._sensor_data
    def get_system_data(self): return self._system_data
    def set_discovery_service(self,service): self.discovery_service=service; self.refresh_dashboard()
