"""
CircuitVault v0.5.0 - Projects Page Tests
File: tests/gui/test_projects_page.py

Tests:
    - Page initialization
    - Project table configuration
    - Component table configuration
    - Project loading
    - Project searching
    - Project selection
    - Button states
    - Project creation
    - Project editing
    - Project deletion
    - Component assignments
    - Component removal
    - Dialog cancellation
    - Validation error handling
    - Database error handling
    - Project refresh
    - Selection restoration

Uses a mocked ProjectRepository to isolate GUI behavior.
Modal dialogs and message boxes are simulated.

Based on the supplied ProjectsPage implementation.
Repository persistence requires separate integration tests.
Runtime verification pending.
"""

import sqlite3

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QMessageBox,
)

import app.pages.projects_page as module


# ============================================================
# SAMPLE PROJECTS
# ============================================================

@pytest.fixture
def sample_projects():
    """Return representative project records."""

    return [
        {
            "id": 1,
            "name": "TerraCore",
            "status": "Active",
            "description": "Raspberry Pi robotics project",
            "component_types": 2,
            "assigned_quantity": 3,
        },
        {
            "id": 2,
            "name": "AeroCore",
            "status": "Active",
            "description": "Embedded systems project",
            "component_types": 1,
            "assigned_quantity": 1,
        },
        {
            "id": 3,
            "name": "LED Controller",
            "status": "Completed",
            "description": "LED control circuit",
            "component_types": 0,
            "assigned_quantity": 0,
        },
    ]


# ============================================================
# SAMPLE COMPONENTS
# ============================================================

@pytest.fixture
def sample_components():
    """Return representative inventory components."""

    return [
        {
            "component_id": 1,
            "name": "Raspberry Pi 4B",
            "category": "Single Board Computers",
            "inventory_quantity": 5,
            "quantity_used": 1,
        },
        {
            "component_id": 2,
            "name": "ESP32",
            "category": "Microcontrollers",
            "inventory_quantity": 10,
            "quantity_used": 2,
        },
    ]


# ============================================================
# PROJECT REPOSITORY FIXTURE
# ============================================================

@pytest.fixture
def project_repository(
    sample_projects,
    sample_components,
):
    """Create a simulated project repository."""

    repository = Mock(
        spec=module.ProjectRepository
    )

    def search_projects(query):

        query = query.strip().casefold()

        return [
            project.copy()
            for project in sample_projects
            if query in project["name"].casefold()
            or query in project["description"].casefold()
            or query in project["status"].casefold()
        ]

    def get_project(project_id):

        return next(
            (
                project.copy()
                for project in sample_projects
                if project["id"] == project_id
            ),
            None,
        )

    def get_project_components(project_id):

        if project_id == 1:

            return [
                component.copy()
                for component in sample_components
            ]

        if project_id == 2:

            component = sample_components[1].copy()
            component["quantity_used"] = 1

            return [component]

        return []

    repository.search_projects.side_effect = (
        search_projects
    )

    repository.get_project.side_effect = (
        get_project
    )

    repository.get_project_components.side_effect = (
        get_project_components
    )

    repository.get_available_components.return_value = [
        {
            "id": 1,
            "name": "Raspberry Pi 4B",
            "category": "Single Board Computers",
            "quantity": 5,
        },
        {
            "id": 2,
            "name": "ESP32",
            "category": "Microcontrollers",
            "quantity": 10,
        },
    ]

    repository.add_project.return_value = 4
    repository.update_project.return_value = True
    repository.delete_project.return_value = True
    repository.assign_component.return_value = True
    repository.remove_component.return_value = True

    return repository


# ============================================================
# MESSAGE BOX FIXTURE
# ============================================================

@pytest.fixture(autouse=True)
def message_boxes(monkeypatch):
    """Prevent modal message boxes from blocking tests."""

    messages = SimpleNamespace(
        critical=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        warning=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        information=Mock(
            return_value=QMessageBox.StandardButton.Ok
        ),
        question=Mock(
            return_value=QMessageBox.StandardButton.Yes
        ),
    )

    for name in (
        "critical",
        "warning",
        "information",
        "question",
    ):

        monkeypatch.setattr(
            QMessageBox,
            name,
            getattr(messages, name),
        )

    return messages


# ============================================================
# PROJECTS PAGE FIXTURES
# ============================================================

@pytest.fixture
def page(qtbot, project_repository):
    """Create a populated projects page."""

    widget = module.ProjectsPage(
        repository=project_repository
    )

    qtbot.addWidget(widget)

    return widget


@pytest.fixture
def empty_page(qtbot, project_repository):
    """Create a projects page without project records."""

    project_repository.search_projects.side_effect = None

    project_repository.search_projects.return_value = []

    widget = module.ProjectsPage(
        repository=project_repository
    )

    qtbot.addWidget(widget)

    return widget


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def displayed_project_names(page):
    """Return the names displayed in the projects table."""

    return [
        page.projects_table.item(row, 1).text()
        for row in range(
            page.projects_table.rowCount()
        )
    ]


def displayed_component_names(page):
    """Return the names displayed in the components table."""

    return [
        page.components_table.item(row, 1).text()
        for row in range(
            page.components_table.rowCount()
        )
    ]


def mock_project_dialog(
    monkeypatch,
    data=None,
    accepted=True,
):
    """Simulate the project creation or editing dialog."""

    dialog = Mock()

    dialog.exec.return_value = (
        QDialog.DialogCode.Accepted
        if accepted
        else QDialog.DialogCode.Rejected
    )

    dialog.get_project_data.return_value = data

    factory = Mock(return_value=dialog)

    monkeypatch.setattr(
        module,
        "ProjectDialog",
        factory,
    )

    return factory, dialog


def mock_assignment_dialog(
    monkeypatch,
    data=None,
    accepted=True,
):
    """Simulate the component assignment dialog."""

    dialog = Mock()

    dialog.exec.return_value = (
        QDialog.DialogCode.Accepted
        if accepted
        else QDialog.DialogCode.Rejected
    )

    dialog.get_assignment_data.return_value = data

    factory = Mock(return_value=dialog)

    monkeypatch.setattr(
        module,
        "ProjectComponentDialog",
        factory,
    )

    return factory, dialog


# ============================================================
# PAGE INITIALIZATION
# ============================================================

def test_page_initialization(
    page,
    project_repository,
):
    """Verify that the page initializes successfully."""

    assert page is not None

    assert page.repository is project_repository

    assert page.projects_table is not None
    assert page.components_table is not None
    assert page.search_input is not None


def test_empty_page(empty_page):
    """Verify initialization without project records."""

    assert empty_page.projects_table.rowCount() == 0
    assert empty_page.components_table.rowCount() == 0

    assert (
        empty_page.count_label.text()
        == "Displayed Projects: 0"
    )


def test_initial_project_loading(page):
    """Verify projects are displayed during initialization."""

    assert page.projects_table.rowCount() == 3

    assert set(displayed_project_names(page)) == {
        "TerraCore",
        "AeroCore",
        "LED Controller",
    }

    assert (
        page.count_label.text()
        == "Displayed Projects: 3"
    )


def test_initial_component_table(page):
    """Verify no components are displayed without selection."""

    assert page.components_table.rowCount() == 0


# ============================================================
# PROJECT TABLE CONFIGURATION
# ============================================================

def test_project_table_columns(page):
    """Verify project table headers."""

    expected_headers = [
        "ID",
        "Name",
        "Status",
        "Description",
        "Component Types",
        "Assigned Quantity",
    ]

    table = page.projects_table

    assert table.columnCount() == 6

    actual_headers = [
        table.horizontalHeaderItem(column).text()
        for column in range(table.columnCount())
    ]

    assert actual_headers == expected_headers


# ============================================================
# COMPONENT TABLE CONFIGURATION
# ============================================================

def test_component_table_columns(page):
    """Verify component assignment table headers."""

    expected_headers = [
        "Component ID",
        "Name",
        "Category",
        "Inventory Quantity",
        "Assigned Quantity",
    ]

    table = page.components_table

    assert table.columnCount() == 5

    actual_headers = [
        table.horizontalHeaderItem(column).text()
        for column in range(table.columnCount())
    ]

    assert actual_headers == expected_headers


@pytest.mark.parametrize(
    "table_name",
    [
        "projects_table",
        "components_table",
    ],
)
def test_table_configuration(page, table_name):
    """Verify both tables use read-only single-row selection."""

    table = getattr(page, table_name)

    assert (
        table.editTriggers()
        == QAbstractItemView.EditTrigger.NoEditTriggers
    )

    assert (
        table.selectionBehavior()
        == QAbstractItemView.SelectionBehavior.SelectRows
    )

    assert (
        table.selectionMode()
        == QAbstractItemView.SelectionMode.SingleSelection
    )

    assert table.alternatingRowColors()


def test_project_id_storage(page):
    """Verify project IDs are stored as numeric values."""

    ids = {
        page.projects_table.item(row, 0).data(
            Qt.ItemDataRole.EditRole
        )
        for row in range(
            page.projects_table.rowCount()
        )
    }

    assert ids == {1, 2, 3}


# ============================================================
# PROJECT TABLE CONTENTS
# ============================================================

def test_project_row_contents(page):
    """Verify project details are displayed correctly."""

    table = page.projects_table

    assert table.item(0, 0).text() == "1"
    assert table.item(0, 1).text() == "TerraCore"
    assert table.item(0, 2).text() == "Active"

    assert (
        table.item(0, 3).text()
        == "Raspberry Pi robotics project"
    )

    assert table.item(0, 4).text() == "2"
    assert table.item(0, 5).text() == "3"


# ============================================================
# PROJECT SEARCHING
# ============================================================

@pytest.mark.parametrize(
    "query, expected",
    [
        ("TerraCore", ["TerraCore"]),
        ("terracore", ["TerraCore"]),
        ("AeroCore", ["AeroCore"]),
        ("LED", ["LED Controller"]),
        ("robotics", ["TerraCore"]),
        ("embedded", ["AeroCore"]),
        ("Completed", ["LED Controller"]),
        ("Active", ["TerraCore", "AeroCore"]),
        ("nonexistent-project", []),
    ],
)
def test_project_search(
    page,
    project_repository,
    query,
    expected,
):
    """Verify search input delegates to the repository."""

    page.search_input.setText(query)

    project_repository.search_projects.assert_called_with(
        query
    )

    assert displayed_project_names(page) == expected

    assert (
        page.count_label.text()
        == f"Displayed Projects: {len(expected)}"
    )


def test_clear_search(page):
    """Verify clearing search restores all projects."""

    page.search_input.setText("TerraCore")

    assert page.projects_table.rowCount() == 1

    page.search_input.clear()

    assert page.projects_table.rowCount() == 3


def test_search_clears_component_table(page):
    """Verify searching clears stale component assignments."""

    page.select_project(1)

    assert page.components_table.rowCount() == 2

    page.search_input.setText("nonexistent-project")

    assert page.projects_table.rowCount() == 0
    assert page.components_table.rowCount() == 0

    assert page.get_selected_project_id() is None


# ============================================================
# PROJECT SELECTION
# ============================================================

def test_no_initial_selection(page):
    """Verify no project or component is initially selected."""

    assert page.get_selected_project_id() is None
    assert page.get_selected_component_id() is None


@pytest.mark.parametrize(
    "project_id",
    [1, 2, 3],
)
def test_select_project(page, project_id):
    """Verify project selection by database ID."""

    page.select_project(project_id)

    assert page.get_selected_project_id() == project_id


def test_select_unknown_project(page):
    """Verify an unknown project does not create a selection."""

    page.select_project(999999)

    assert page.get_selected_project_id() is None


def test_select_project_loads_components(
    page,
    project_repository,
):
    """Verify project selection loads assigned components."""

    page.select_project(1)

    project_repository.get_project_components.assert_called_with(
        1
    )

    assert page.components_table.rowCount() == 2

    assert displayed_component_names(page) == [
        "Raspberry Pi 4B",
        "ESP32",
    ]


def test_project_without_components(page):
    """Verify a project without assignments has an empty table."""

    page.select_project(3)

    assert page.components_table.rowCount() == 0


def test_switch_project_selection(page):
    """Verify switching projects updates assigned components."""

    page.select_project(1)

    assert page.components_table.rowCount() == 2

    page.select_project(2)

    assert page.components_table.rowCount() == 1

    assert displayed_component_names(page) == [
        "ESP32"
    ]

    page.select_project(3)

    assert page.components_table.rowCount() == 0


# ============================================================
# COMPONENT SELECTION
# ============================================================

def test_component_selection(page):
    """Verify assigned component selection."""

    page.select_project(1)

    page.components_table.selectRow(0)

    assert page.get_selected_component_id() == 1


def test_component_row_contents(page):
    """Verify inventory and assignment quantities."""

    page.select_project(1)

    table = page.components_table

    assert table.item(0, 0).text() == "1"
    assert table.item(0, 1).text() == "Raspberry Pi 4B"

    assert (
        table.item(0, 2).text()
        == "Single Board Computers"
    )

    assert table.item(0, 3).text() == "5"
    assert table.item(0, 4).text() == "1"

    assert table.item(1, 3).text() == "10"
    assert table.item(1, 4).text() == "2"


# ============================================================
# BUTTON STATES
# ============================================================

def test_initial_button_states(page):
    """Verify selection-dependent controls are disabled."""

    assert page.add_button.isEnabled()
    assert page.refresh_button.isEnabled()

    assert not page.edit_button.isEnabled()
    assert not page.delete_button.isEnabled()
    assert not page.assign_button.isEnabled()
    assert not page.remove_button.isEnabled()


def test_buttons_with_project_selection(page):
    """Verify selecting a project enables its controls."""

    page.select_project(1)

    assert page.edit_button.isEnabled()
    assert page.delete_button.isEnabled()
    assert page.assign_button.isEnabled()

    assert not page.remove_button.isEnabled()


def test_buttons_with_component_selection(page):
    """Verify selecting a component enables removal."""

    page.select_project(1)

    page.components_table.selectRow(0)

    assert page.remove_button.isEnabled()


def test_buttons_after_empty_search(page):
    """Verify controls are disabled when no projects remain."""

    page.select_project(1)

    page.components_table.selectRow(0)

    page.search_input.setText("nonexistent-project")

    assert not page.edit_button.isEnabled()
    assert not page.delete_button.isEnabled()
    assert not page.assign_button.isEnabled()
    assert not page.remove_button.isEnabled()


# ============================================================
# PROJECT CREATION
# ============================================================

def test_add_project(
    page,
    project_repository,
    sample_projects,
    monkeypatch,
    message_boxes,
):
    """Verify project creation and table refresh."""

    data = {
        "name": "New Electronics Project",
        "description": "Test project",
        "status": "Active",
    }

    factory, dialog = mock_project_dialog(
        monkeypatch,
        data=data,
    )

    def add_project(project_data):

        sample_projects.append({
            "id": 4,
            **project_data,
            "component_types": 0,
            "assigned_quantity": 0,
        })

        return 4

    project_repository.add_project.side_effect = (
        add_project
    )

    page.add_button.click()

    factory.assert_called_once_with(
        parent=page
    )

    dialog.get_project_data.assert_called_once()

    project_repository.add_project.assert_called_once_with(
        data
    )

    assert page.projects_table.rowCount() == 4

    assert (
        "New Electronics Project"
        in displayed_project_names(page)
    )

    assert (
        page.count_label.text()
        == "Displayed Projects: 4"
    )

    message_boxes.critical.assert_not_called()


def test_add_project_cancelled(
    page,
    project_repository,
    monkeypatch,
):
    """Verify cancelling creation does not modify projects."""

    _, dialog = mock_project_dialog(
        monkeypatch,
        accepted=False,
    )

    page.add_button.click()

    project_repository.add_project.assert_not_called()

    dialog.get_project_data.assert_not_called()

    assert page.projects_table.rowCount() == 3


def test_add_project_validation_error(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
):
    """Verify invalid project data displays an error."""

    mock_project_dialog(
        monkeypatch,
        data={
            "name": "",
            "description": "",
            "status": "Active",
        },
    )

    project_repository.add_project.side_effect = (
        ValueError("Project name is required.")
    )

    page.add_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to add project"
        in message_boxes.critical.call_args.args[2]
    )

    assert page.projects_table.rowCount() == 3


# ============================================================
# PROJECT EDITING
# ============================================================

def test_edit_project(
    page,
    project_repository,
    sample_projects,
    monkeypatch,
    message_boxes,
):
    """Verify editing updates the selected project."""

    page.select_project(1)

    data = {
        "name": "TerraCore Updated",
        "description": "Updated project description",
        "status": "Completed",
    }

    factory, dialog = mock_project_dialog(
        monkeypatch,
        data=data,
    )

    def update_project(project_id, project_data):

        for project in sample_projects:

            if project["id"] == project_id:

                project.update(project_data)

                return True

        return False

    project_repository.update_project.side_effect = (
        update_project
    )

    page.edit_button.click()

    project_repository.get_project.assert_called_with(
        1
    )

    factory.assert_called_once()

    assert (
        factory.call_args.kwargs["project"]["id"]
        == 1
    )

    assert factory.call_args.kwargs["parent"] is page

    dialog.get_project_data.assert_called_once()

    project_repository.update_project.assert_called_once_with(
        1,
        data,
    )

    assert (
        "TerraCore Updated"
        in displayed_project_names(page)
    )

    message_boxes.critical.assert_not_called()


def test_edit_project_cancelled(
    page,
    project_repository,
    monkeypatch,
):
    """Verify cancelling editing preserves project information."""

    page.select_project(1)

    _, dialog = mock_project_dialog(
        monkeypatch,
        accepted=False,
    )

    page.edit_button.click()

    project_repository.update_project.assert_not_called()

    dialog.get_project_data.assert_not_called()

    assert "TerraCore" in displayed_project_names(page)


def test_edit_without_selection(
    page,
    project_repository,
    monkeypatch,
):
    """Verify editing without selection performs no action."""

    factory = Mock()

    monkeypatch.setattr(
        module,
        "ProjectDialog",
        factory,
    )

    page.edit_project()

    factory.assert_not_called()

    project_repository.update_project.assert_not_called()


def test_edit_missing_project(
    page,
    project_repository,
    monkeypatch,
):
    """Verify a deleted or missing project is handled."""

    page.select_project(1)

    project_repository.get_project.side_effect = None

    project_repository.get_project.return_value = None

    factory = Mock()

    monkeypatch.setattr(
        module,
        "ProjectDialog",
        factory,
    )

    page.edit_project()

    factory.assert_not_called()

    project_repository.update_project.assert_not_called()


def test_edit_project_validation_error(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
):
    """Verify editing validation errors are displayed."""

    page.select_project(1)

    mock_project_dialog(
        monkeypatch,
        data={
            "name": "",
            "status": "Active",
            "description": "",
        },
    )

    project_repository.update_project.side_effect = (
        ValueError("Invalid project name.")
    )

    page.edit_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to edit project"
        in message_boxes.critical.call_args.args[2]
    )


# ============================================================
# PROJECT DELETION
# ============================================================

def test_delete_project(
    page,
    project_repository,
    sample_projects,
    message_boxes,
):
    """Verify confirmed deletion removes a project."""

    page.select_project(1)

    def delete_project(project_id):

        sample_projects[:] = [
            project
            for project in sample_projects
            if project["id"] != project_id
        ]

        return True

    project_repository.delete_project.side_effect = (
        delete_project
    )

    page.delete_button.click()

    message_boxes.question.assert_called_once()

    project_repository.delete_project.assert_called_once_with(
        1
    )

    assert page.projects_table.rowCount() == 2

    assert "TerraCore" not in displayed_project_names(page)

    assert page.components_table.rowCount() == 0

    message_boxes.critical.assert_not_called()


def test_delete_project_cancelled(
    page,
    project_repository,
    message_boxes,
):
    """Verify declining deletion preserves the project."""

    page.select_project(1)

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.No
    )

    page.delete_button.click()

    project_repository.delete_project.assert_not_called()

    assert page.projects_table.rowCount() == 3


def test_delete_without_selection(
    page,
    project_repository,
    message_boxes,
):
    """Verify deletion requires a selected project."""

    page.delete_project()

    message_boxes.question.assert_not_called()

    project_repository.delete_project.assert_not_called()


def test_delete_project_database_error(
    page,
    project_repository,
    message_boxes,
):
    """Verify database deletion errors are handled."""

    page.select_project(1)

    project_repository.delete_project.side_effect = (
        sqlite3.OperationalError("Simulated database error")
    )

    page.delete_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to delete project"
        in message_boxes.critical.call_args.args[2]
    )


# ============================================================
# COMPONENT ASSIGNMENT
# ============================================================

def test_assign_component(
    page,
    project_repository,
    sample_components,
    sample_projects,
    monkeypatch,
    message_boxes,
):
    """Verify assigning a component refreshes project details."""

    page.select_project(1)

    data = {
        "component_id": 2,
        "quantity_used": 4,
    }

    factory, dialog = mock_assignment_dialog(
        monkeypatch,
        data=data,
    )

    def assign_component(
        project_id,
        component_id,
        quantity_used,
    ):

        assert project_id == 1

        for component in sample_components:

            if component["component_id"] == component_id:

                component["quantity_used"] = quantity_used

        sample_projects[0]["assigned_quantity"] = sum(
            component["quantity_used"]
            for component in sample_components
        )

        return True

    project_repository.assign_component.side_effect = (
        assign_component
    )

    page.assign_button.click()

    factory.assert_called_once_with(
        repository=project_repository,
        parent=page,
    )

    dialog.get_assignment_data.assert_called_once()

    project_repository.assign_component.assert_called_once_with(
        1,
        2,
        4,
    )

    assert page.get_selected_project_id() == 1

    assert page.components_table.rowCount() == 2

    assert (
        page.components_table.item(1, 4).text()
        == "4"
    )

    assert (
        page.projects_table.item(0, 5).text()
        == "5"
    )

    message_boxes.critical.assert_not_called()


def test_assignment_cancelled(
    page,
    project_repository,
    monkeypatch,
):
    """Verify cancelling an assignment makes no changes."""

    page.select_project(1)

    _, dialog = mock_assignment_dialog(
        monkeypatch,
        accepted=False,
    )

    page.assign_button.click()

    project_repository.assign_component.assert_not_called()

    dialog.get_assignment_data.assert_not_called()

    assert page.components_table.rowCount() == 2


def test_assignment_without_project(
    page,
    project_repository,
    monkeypatch,
):
    """Verify assignment requires a selected project."""

    factory = Mock()

    monkeypatch.setattr(
        module,
        "ProjectComponentDialog",
        factory,
    )

    page.assign_component()

    factory.assert_not_called()

    project_repository.assign_component.assert_not_called()


def test_assignment_without_inventory(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
):
    """Verify an empty inventory prevents assignments."""

    page.select_project(1)

    project_repository.get_available_components.return_value = []

    factory = Mock()

    monkeypatch.setattr(
        module,
        "ProjectComponentDialog",
        factory,
    )

    page.assign_button.click()

    message_boxes.information.assert_called_once()

    assert (
        message_boxes.information.call_args.args[1]
        == "No Inventory Components"
    )

    factory.assert_not_called()

    project_repository.assign_component.assert_not_called()


@pytest.mark.parametrize(
    "quantity",
    [0, -1, 100000],
)
def test_assignment_invalid_quantity(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
    quantity,
):
    """Verify repository quantity errors are displayed."""

    page.select_project(1)

    mock_assignment_dialog(
        monkeypatch,
        data={
            "component_id": 2,
            "quantity_used": quantity,
        },
    )

    project_repository.assign_component.side_effect = (
        ValueError("Invalid assignment quantity.")
    )

    page.assign_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to assign component"
        in message_boxes.critical.call_args.args[2]
    )


# ============================================================
# COMPONENT REMOVAL
# ============================================================

def test_remove_component(
    page,
    project_repository,
    sample_components,
    sample_projects,
    message_boxes,
):
    """Verify confirmed removal updates project assignments."""

    page.select_project(1)

    page.components_table.selectRow(0)

    def remove_component(
        project_id,
        component_id,
    ):

        assert project_id == 1

        sample_components[:] = [
            component
            for component in sample_components
            if component["component_id"] != component_id
        ]

        sample_projects[0]["component_types"] = len(
            sample_components
        )

        sample_projects[0]["assigned_quantity"] = sum(
            component["quantity_used"]
            for component in sample_components
        )

        return True

    project_repository.remove_component.side_effect = (
        remove_component
    )

    page.remove_button.click()

    message_boxes.question.assert_called_once()

    project_repository.remove_component.assert_called_once_with(
        1,
        1,
    )

    assert page.get_selected_project_id() == 1

    assert page.components_table.rowCount() == 1

    assert displayed_component_names(page) == [
        "ESP32"
    ]

    assert page.projects_table.item(0, 4).text() == "1"

    assert page.projects_table.item(0, 5).text() == "2"

    message_boxes.critical.assert_not_called()


def test_remove_component_cancelled(
    page,
    project_repository,
    message_boxes,
):
    """Verify declining removal preserves assignments."""

    page.select_project(1)

    page.components_table.selectRow(0)

    message_boxes.question.return_value = (
        QMessageBox.StandardButton.No
    )

    page.remove_button.click()

    project_repository.remove_component.assert_not_called()

    assert page.components_table.rowCount() == 2


def test_remove_without_component_selection(
    page,
    project_repository,
    message_boxes,
):
    """Verify removal requires a selected component."""

    page.select_project(1)

    page.remove_component()

    message_boxes.question.assert_not_called()

    project_repository.remove_component.assert_not_called()


def test_remove_without_project_selection(
    page,
    project_repository,
    message_boxes,
):
    """Verify removal requires a selected project."""

    page.remove_component()

    message_boxes.question.assert_not_called()

    project_repository.remove_component.assert_not_called()


def test_remove_component_database_error(
    page,
    project_repository,
    message_boxes,
):
    """Verify assignment removal errors are displayed."""

    page.select_project(1)

    page.components_table.selectRow(0)

    project_repository.remove_component.side_effect = (
        sqlite3.OperationalError("Simulated database error")
    )

    page.remove_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to remove assignment"
        in message_boxes.critical.call_args.args[2]
    )


# ============================================================
# PROJECT REFRESH
# ============================================================

def test_refresh_projects(
    page,
    project_repository,
):
    """Verify refreshing reloads project records."""

    project_repository.search_projects.reset_mock()

    page.refresh_button.click()

    project_repository.search_projects.assert_called_once_with(
        ""
    )

    assert page.projects_table.rowCount() == 3


def test_refresh_preserves_search(
    page,
    project_repository,
):
    """Verify refresh preserves the active search query."""

    page.search_input.setText("TerraCore")

    project_repository.search_projects.reset_mock()

    page.refresh_button.click()

    project_repository.search_projects.assert_called_once_with(
        "TerraCore"
    )

    assert page.search_input.text() == "TerraCore"

    assert page.projects_table.rowCount() == 1


def test_refresh_after_repository_change(
    page,
    sample_projects,
):
    """Verify new repository records appear after refresh."""

    sample_projects.append({
        "id": 4,
        "name": "Additional Project",
        "status": "Active",
        "description": "Additional test record",
        "component_types": 0,
        "assigned_quantity": 0,
    })

    page.refresh_button.click()

    assert page.projects_table.rowCount() == 4

    assert (
        "Additional Project"
        in displayed_project_names(page)
    )


def test_refresh_clears_stale_selection(page):
    """Verify refresh clears old project and component selections."""

    page.select_project(1)

    page.components_table.selectRow(0)

    page.refresh_projects()

    assert page.get_selected_project_id() is None
    assert page.get_selected_component_id() is None

    assert page.components_table.rowCount() == 0

    assert not page.edit_button.isEnabled()
    assert not page.delete_button.isEnabled()
    assert not page.assign_button.isEnabled()
    assert not page.remove_button.isEnabled()


def test_restore_project_selection(page):
    """Verify project selection can be restored after refresh."""

    page.select_project(1)

    page.refresh_projects()

    page.select_project(1)

    assert page.get_selected_project_id() == 1

    assert page.components_table.rowCount() == 2


# ============================================================
# DATABASE ERROR HANDLING
# ============================================================

def test_project_loading_database_error(
    page,
    project_repository,
    message_boxes,
):
    """Verify project loading errors are displayed."""

    project_repository.search_projects.side_effect = (
        sqlite3.OperationalError("Database unavailable")
    )

    page.refresh_projects()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to load projects"
        in message_boxes.critical.call_args.args[2]
    )


def test_component_loading_database_error(
    page,
    project_repository,
    message_boxes,
):
    """Verify component loading errors are displayed."""

    project_repository.get_project_components.side_effect = (
        sqlite3.OperationalError("Database unavailable")
    )

    page.select_project(1)

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to load assigned components"
        in message_boxes.critical.call_args.args[2]
    )


def test_add_project_database_error(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
):
    """Verify project insertion database errors are handled."""

    mock_project_dialog(
        monkeypatch,
        data={
            "name": "Test Project",
            "description": "",
            "status": "Active",
        },
    )

    project_repository.add_project.side_effect = (
        sqlite3.OperationalError("Database unavailable")
    )

    page.add_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to add project"
        in message_boxes.critical.call_args.args[2]
    )


def test_assignment_database_error(
    page,
    project_repository,
    monkeypatch,
    message_boxes,
):
    """Verify assignment database errors are handled."""

    page.select_project(1)

    mock_assignment_dialog(
        monkeypatch,
        data={
            "component_id": 2,
            "quantity_used": 1,
        },
    )

    project_repository.assign_component.side_effect = (
        sqlite3.OperationalError("Database unavailable")
    )

    page.assign_button.click()

    message_boxes.critical.assert_called_once()

    assert (
        "Unable to assign component"
        in message_boxes.critical.call_args.args[2]
    )


