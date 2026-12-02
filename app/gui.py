import sys
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QApplication,
)

def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.horizontalHeader().setStretchLastSection(True)
    return table

def show_rows(table, rows):
    """Put a list of tuples into a table."""
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            text = "" if value is None else str(value)
            table.setItem(r, c, QTableWidgetItem(text))
    table.resizeColumnsToContents()

def selected_id(table):
    """The id in column 0 of the selected row (None if nothing is selected)."""
    row = table.currentRow()
    if row < 0:
        return None
    return int(table.item(row, 0).text())

def input(text):
    name_input = QLineEdit()
    name_input.setPlaceholderText(text)
    name_input.setEnabled(False)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mentors Exam")
        self.resize(1600, 800)

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs)

        self.tab1 = QWidget()
        self.tab2 = QWidget()

        self.tabs.addTab(self.mentors_tab(), "Mentors")
        self.tabs.addTab(self.tab2, "Mentees")

    def mentors_tab(self):
        tab = QWidget()

        self.mentors_table = make_table(["Name", "Email", "Specialization"])

        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel("Name"))
        input("Name")
        layout.addWidget(QLabel("Email"))
        layout.addWidget(QLabel("Specialization"))
        layout.addWidget(QPushButton("Check Mentor Schedule"))
        tab.setLayout(layout)

        layout.addWidget(self.mentors_table)

        return tab


