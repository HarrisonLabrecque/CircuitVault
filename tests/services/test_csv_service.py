import csv
from services.csv_service import DuplicatePolicy

def test_export(csv_service, component_id, tmp_path):
    path = tmp_path / "export.csv"
    assert csv_service.export_components(path) == 1
    with path.open(encoding="utf-8-sig",newline="") as f:
        row = next(csv.DictReader(f))
    assert row["name"] == "ESP32"
    assert row["quantity"] == "10"

def test_preview_and_import(csv_service, inventory, tmp_path):
    path = tmp_path / "import.csv"
    path.write_text("name,category,quantity\nResistor,Passive,12\nBad,Passive,-1\n",encoding="utf8")
    preview = csv_service.preview_import(path)
    assert preview.valid_rows == 1
    assert preview.invalid_rows == 1
    assert inventory.get_component_count() == 0
    result = csv_service.import_components(path)
    assert result.imported == 1
    assert result.failed == 1

def test_merge(csv_service, inventory, component_id, tmp_path):
    path = tmp_path / "merge.csv"
    path.write_text("name,category,manufacturer,part_number,quantity\nESP32,Boards,Espressif,ESP32,4\n",encoding="utf8")
    result = csv_service.import_components(path, DuplicatePolicy.MERGE)
    assert result.merged == 1
    assert inventory.get_component(component_id).quantity == 14
