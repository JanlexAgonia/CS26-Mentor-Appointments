from datetime import UTC, datetime, timedelta

from PyQt6.QtCore import QDate, QTime
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)
from sqlalchemy.exc import SQLAlchemyError

from app.db import appointments, mentor_actions, student_actions
from app.db.appointments import APP_TZ, AppointmentError
from app.db.helpers import ServiceError, clean_student_id
from app.db.models import MentorProfile

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]  


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def show_rows(table, rows):

    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            text = "" if value is None else str(value)
            table.setItem(r, c, QTableWidgetItem(text))
    table.resizeColumnsToContents()


def selected_text(table, column=0):

    row = table.currentRow()
    if row < 0:
        return None
    return table.item(row, column).text()


def subjects_of(m: MentorProfile) -> str:
    return ", ".join(sp.specialization for sp in m.specialization) or "-"


def split_subjects(text: str) -> list[str]:
    return [s for s in text.split(",") if s.strip()]


def info(parent, text):
    QMessageBox.information(parent, "Done", text)


def run(parent, action):

    try:
        return True, action()
    except (ServiceError, AppointmentError) as e:
        QMessageBox.warning(parent, type(e).__name__, str(e))
    except SQLAlchemyError as e:
        detail = getattr(e, "orig", None) or e
        QMessageBox.critical(parent, type(e).__name__, str(detail))
    return False, None



class StudentsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.table = make_table(["Student ID", "Name", "Email", "Role"])

        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("6 digits")
        self.id_edit.setMaxLength(6)
        self.name_edit = QLineEdit()
        self.email_edit = QLineEdit()
        add_btn = QPushButton("Add student")
        add_btn.clicked.connect(self.add_student)

        form = QFormLayout()
        form.addRow("Student ID:", self.id_edit)
        form.addRow("Name:", self.name_edit)
        form.addRow("Email:", self.email_edit)
        form.addRow(add_btn)
        box = QGroupBox("New student")
        box.setLayout(form)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)

        layout = QVBoxLayout(self)
        layout.addWidget(box)
        layout.addWidget(self.table)
        layout.addWidget(refresh_btn)
        self.refresh()

    def refresh(self):
        ok, students = run(self, student_actions.list_students)
        if not ok:
            return
        show_rows(
            self.table,
            [
                (
                    s.student_id,
                    s.name,
                    s.umindanao_email,
                    "mentor" if s.mentor_profile is not None else "student",
                )
                for s in students
            ],
        )

    def add_student(self):
        ok, s = run(
            self,
            lambda: student_actions.add_student(
                self.id_edit.text(), self.name_edit.text(), self.email_edit.text()
            ),
        )
        if ok:
            info(self, f"Added {s.name} (student ID {s.student_id}).")
            for edit in (self.id_edit, self.name_edit, self.email_edit):
                edit.clear()
            self.refresh()



class MentorsTab(QWidget):
    def __init__(self, on_change=None):
        super().__init__()
        self.on_change = on_change  

       
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "active", "quit", "graduated"])
        self.subject_filter = QLineEdit()
        self.subject_filter.setPlaceholderText("Subject")
        filter_btn = QPushButton("Filter")
        filter_btn.clicked.connect(self.refresh)
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Status:"))
        filter_row.addWidget(self.status_filter)
        filter_row.addWidget(QLabel("Subject:"))
        filter_row.addWidget(self.subject_filter)
        filter_row.addWidget(filter_btn)

        self.table = make_table(["Student ID", "Name", "Status", "End date", "Subjects"])
        self.table.itemSelectionChanged.connect(self.load_availability)

        # mentor management
        self.new_id = QLineEdit()
        self.new_id.setPlaceholderText("Student ID")
        self.new_id.setMaxLength(6)
        self.subjects_edit = QLineEdit()
        self.subjects_edit.setPlaceholderText("Subjects, comma separated (e.g. Math, Physics)")
        add_btn = QPushButton("Make mentor")
        add_btn.clicked.connect(self.add_mentor)
        set_btn = QPushButton("Replace subjects of selected")
        set_btn.clicked.connect(self.set_subjects)
        quit_btn = QPushButton("Mark selected as quit")
        quit_btn.clicked.connect(lambda: self.retire("quit"))
        grad_btn = QPushButton("Mark selected as graduated")
        grad_btn.clicked.connect(lambda: self.retire("graduated"))

        manage_form = QFormLayout()
        manage_form.addRow("Student ID:", self.new_id)
        manage_form.addRow("Subjects:", self.subjects_edit)
        buttons = QHBoxLayout()
        for b in (add_btn, set_btn, quit_btn, grad_btn):
            buttons.addWidget(b)
        manage_form.addRow(buttons)
        manage_box = QGroupBox("Manage mentors")
        manage_box.setLayout(manage_form)

        # availability of the selected mentor
        self.avail_table = make_table(["Window ID", "Day", "Start", "End"])
        self.day_combo = QComboBox()
        self.day_combo.addItems(WEEKDAYS)
        self.start_edit = QTimeEdit(QTime(9, 0))
        self.end_edit = QTimeEdit(QTime(12, 0))
        for t in (self.start_edit, self.end_edit):
            t.setDisplayFormat("HH:mm")
        add_win_btn = QPushButton("Add window")
        add_win_btn.clicked.connect(self.add_window)
        rem_win_btn = QPushButton("Remove selected window")
        rem_win_btn.clicked.connect(self.remove_window)

        win_row = QHBoxLayout()
        for w in (
            QLabel("Day:"), self.day_combo,
            QLabel("From:"), self.start_edit,
            QLabel("To:"), self.end_edit,
            add_win_btn, rem_win_btn,
        ):
            win_row.addWidget(w)
        avail_layout = QVBoxLayout()
        avail_layout.addWidget(QLabel("Select a mentor above to see their weekly availability (Asia/Manila time)."))
        avail_layout.addWidget(self.avail_table)
        avail_layout.addLayout(win_row)
        avail_box = QGroupBox("Weekly availability")
        avail_box.setLayout(avail_layout)

        layout = QVBoxLayout(self)
        layout.addLayout(filter_row)
        layout.addWidget(self.table, 2)
        layout.addWidget(manage_box)
        layout.addWidget(avail_box, 2)
        self.refresh()

    # data
    def refresh(self):
        status = self.status_filter.currentText()
        status = None if status == "All" else status
        subject = self.subject_filter.text().strip() or None
        ok, mentors = run(self, lambda: mentor_actions.list_mentors(status, subject))
        if not ok:
            return
        show_rows(
            self.table,
            [
                (m.student.student_id, m.student.name, m.status, m.end_date, subjects_of(m))
                for m in mentors
            ],
        )
        self.avail_table.setRowCount(0)

    def current_mentor_id(self):
        sid = selected_text(self.table)
        if sid is None:
            QMessageBox.information(self, "Select a mentor", "Select a mentor in the table first.")
        return sid

    def changed(self):
        self.refresh()
        if self.on_change:
            self.on_change()

    # mentor actions
    def add_mentor(self):
        ok, m = run(
            self,
            lambda: mentor_actions.add_mentor(
                clean_student_id(self.new_id.text()), split_subjects(self.subjects_edit.text())
            ),
        )
        if ok:
            info(self, f"{m.student.name} is now a mentor. Subjects: {subjects_of(m)}")
            self.new_id.clear()
            self.subjects_edit.clear()
            self.changed()

    def set_subjects(self):
        sid = self.current_mentor_id()
        if sid is None:
            return
        ok, m = run(
            self,
            lambda: mentor_actions.set_mentor_subjects(sid, split_subjects(self.subjects_edit.text())),
        )
        if ok:
            info(self, f"{m.student.name} now teaches: {subjects_of(m)}")
            self.changed()

    def retire(self, status):
        sid = self.current_mentor_id()
        if sid is None:
            return
        answer = QMessageBox.question(self, "Confirm", f"Mark mentor {sid} as {status}?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        ok, m = run(self, lambda: mentor_actions.retire(sid, status))
        if ok:
            info(self, f"{m.student.name} marked as {m.status}.")
            self.changed()

    # -- availability
    def load_availability(self):
        sid = selected_text(self.table)
        if sid is None:
            return
        ok, windows = run(self, lambda: mentor_actions.list_availability(sid))
        if ok:
            show_rows(
                self.avail_table,
                [
                    (w.id, WEEKDAYS[w.weekday], f"{w.start_time:%H:%M}", f"{w.end_time:%H:%M}")
                    for w in windows
                ],
            )

    def add_window(self):
        sid = self.current_mentor_id()
        if sid is None:
            return
        ok, _ = run(
            self,
            lambda: mentor_actions.add_availability(
                sid,
                self.day_combo.currentIndex(),
                self.start_edit.time().toPyTime(),
                self.end_edit.time().toPyTime(),
            ),
        )
        if ok:
            self.load_availability()

    def remove_window(self):
        sid = self.current_mentor_id()
        window_id = selected_text(self.avail_table)
        if sid is None:
            return
        if window_id is None:
            QMessageBox.information(self, "Select a window", "Select a window to remove.")
            return
        ok, _ = run(self, lambda: mentor_actions.remove_availability(sid, int(window_id)))
        if ok:
            self.load_availability()


# ---------------------------------------------------------------- Appointments
class AppointmentsTab(QWidget):
    def __init__(self):
        super().__init__()

        # --- booking form
        self.mentee_edit = QLineEdit()
        self.mentee_edit.setMaxLength(6)
        self.mentor_edit = QLineEdit()
        self.mentor_edit.setMaxLength(6)
        self.subject_edit = QLineEdit()
        self.date_edit = QDateEdit(QDate.currentDate().addDays(1))
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.time_edit = QTimeEdit(QTime(10, 0))
        self.time_edit.setDisplayFormat("HH:mm")
        book_btn = QPushButton("Book appointment")
        book_btn.clicked.connect(self.book)

        form = QFormLayout()
        form.addRow("Mentee student ID:", self.mentee_edit)
        form.addRow("Mentor student ID:", self.mentor_edit)
        form.addRow("Subject:", self.subject_edit)
        form.addRow("Date (Asia/Manila):", self.date_edit)
        form.addRow("Time (24-hour):", self.time_edit)
        form.addRow(book_btn)
        book_box = QGroupBox("Book a one-on-one appointment")
        book_box.setLayout(form)

        # --- upcoming list + cancel
        self.lookup_edit = QLineEdit()
        self.lookup_edit.setPlaceholderText("Your student ID")
        self.lookup_edit.setMaxLength(6)
        show_btn = QPushButton("Show upcoming")
        show_btn.clicked.connect(self.refresh)
        cancel_btn = QPushButton("Cancel selected")
        cancel_btn.clicked.connect(self.cancel)
        lookup_row = QHBoxLayout()
        lookup_row.addWidget(QLabel("Student ID:"))
        lookup_row.addWidget(self.lookup_edit)
        lookup_row.addWidget(show_btn)
        lookup_row.addWidget(cancel_btn)

        self.table = make_table(["Appt ID", "Your role", "With", "Subject", "When (Asia/Manila)"])

        layout = QVBoxLayout(self)
        layout.addWidget(book_box)
        layout.addLayout(lookup_row)
        layout.addWidget(self.table)

    def book(self):
        subject = self.subject_edit.text()
        when = datetime.combine(
            self.date_edit.date().toPyDate(), self.time_edit.time().toPyTime(), tzinfo=APP_TZ
        )
        ok, appt = run(
            self,
            lambda: appointments.book_appointment(
                self.mentee_edit.text(), self.mentor_edit.text(), subject, when
            ),
        )
        if ok:
            info(self, f"Booked appointment {appt.id}: {appt.subject} on {when:%a %d %b %Y, %H:%M}.")
            if not self.lookup_edit.text().strip():
                self.lookup_edit.setText(self.mentee_edit.text().strip())
            self.refresh()

    def refresh(self):
        def load():
            sid = clean_student_id(self.lookup_edit.text())
            student = next((s for s in student_actions.list_students() if s.student_id == sid), None)
            if student is None:
                raise ServiceError(f"No student with ID {sid}.")
            now_utc = datetime.now(UTC).replace(tzinfo=None)  # DB stores naive UTC
            return appointments.list_appointments(student, now_utc)

        ok, rows = run(self, load)
        if not ok:
            return
        shown = []
        for appt, role in rows:
            other = appt.mentor.student.name if role == "mentee" else appt.student.name
            local = appt.scheduled_at.replace(tzinfo=UTC).astimezone(APP_TZ)
            shown.append((appt.id, role, other, appt.subject, f"{local:%a %d %b %Y, %H:%M}"))
        show_rows(self.table, shown)

    def cancel(self):
        appt_id = selected_text(self.table)
        if appt_id is None:
            QMessageBox.information(self, "Select an appointment", "Select an appointment to cancel.")
            return
        answer = QMessageBox.question(self, "Confirm", f"Cancel appointment {appt_id}?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        ok, appt = run(
            self,
            lambda: appointments.cancel_appointment(int(appt_id), self.lookup_edit.text()),
        )
        if ok:
            info(self, f"Appointment {appt.id} cancelled.")
            self.refresh()


# ---------------------------------------------------------------- Main window
class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mentoring Platform")
        self.resize(1100, 800)

        self.students_tab = StudentsTab()
        self.mentors_tab = MentorsTab(on_change=self.students_tab.refresh)
        self.appointments_tab = AppointmentsTab()

        self.tabs = QTabWidget()
        self.tabs.addTab(self.students_tab, "Students")
        self.tabs.addTab(self.mentors_tab, "Mentors")
        self.tabs.addTab(self.appointments_tab, "Appointments")
        self.tabs.currentChanged.connect(self.on_tab_changed)

        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)

    def on_tab_changed(self, index):
        """Reload the lists so a tab never shows stale data."""
        if index == 0:
            self.students_tab.refresh()
        elif index == 1:
            self.mentors_tab.refresh()