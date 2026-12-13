from app.dialogs.component_dialog import ComponentDialog

def test_add_dialog(qtbot):
    dialog = ComponentDialog()
    qtbot.addWidget(dialog)
    dialog.name_input.setText("Resistor")
    dialog.category_input.setCurrentText("Passive")
    dialog.quantity_input.setValue(12)
    dialog.accept()
    assert dialog.get_component().quantity == 12

def test_edit_dialog(qtbot, component):
    dialog = ComponentDialog(component=component)
    qtbot.addWidget(dialog)
    assert dialog.name_input.text() == component.name
    assert dialog.quantity_input.value() == 10
