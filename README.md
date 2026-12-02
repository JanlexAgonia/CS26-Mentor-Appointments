# Mentoring Platform: Appointment Booking and Mentor Management

## A. Program title and overview

The **Mentoring Platform** is a Python command-line program for managing a peer-mentoring service. It stores students, designates some of them as mentors with subjects and weekly availability, and lets a student book a one-on-one appointment with a mentor.

The intended users are **mentees** (students who want help in a subject), **mentors** (students who teach a subject), and **coordinators** (who register people and manage mentor status). The main purpose is to replace ad-hoc arrangements with a single record of who can teach what, when they are free, and which sessions are booked.

## B. Problem description

Without a shared system, mentees do not know which mentors teach a subject or when they are free, and mentors can be booked twice at the same time. Coordinators have no record of who has quit or graduated.

| | Details |
|---|---|
| **Inputs** | Student ID, name and email; mentor subjects; weekly availability windows (weekday, start, end); booking requests (mentee ID, mentor ID, subject, date, time) |
| **Processing** | Validates IDs, normalizes subject names, checks the mentor is active, teaches the subject and is free at the requested time, and rejects double-booking |
| **Outputs** | Listings of students, mentors and availability; confirmation messages with appointment IDs; one-line error messages |

## C. Program objectives

The main goal is to digitize the paperwork workflow, not replace it. Paper forms are still needed because they require the Dean's signature. The program keeps an organized digital record that supports the paper process.

1. Digitally record students with a unique 6-digit ID and non-blank name and email, so records are easy to find and are not duplicated.
2. Digitally record mentors, their subjects (`math` and `Math` both become `Math`), and their status (active, quit, or graduated) with an end date, so the information on the paper forms is consistent.
3. Let users list students, reducing manual searching through paper files. (Listing mentors and filtering them by status or subject is planned.)
4. Let students book an appointment only when the mentor is available at the requested day and time, so appointments can be requested without back-and-forth messaging. Availability windows are stored with no overlaps and are checked automatically during booking. A standalone "check availability" command is still being built.
5. Save all records in a SQLite file so they persist between runs and are created automatically if the file is missing.

## D. Program requirements and features

**Implemented**

- Add and list students; make a student a mentor; replace a mentor's subjects; mark a mentor as quit or graduated
- Add weekly availability windows (day names such as `mon`, times in 24-hour local time)
- Book and cancel one-on-one appointments
- Short error messages for validation and database errors

**Planned enhancements**

- Listing mentors and filtering them by status or subject
- A standalone command to check a mentor's availability
- Recording attendance (attended or absent) and a "next appointment" view
- Pre- and post-test scores and progress tracking
- A web interface alongside the CLI, using the same logic layer
- Cancelling a mentor's future appointments automatically when they quit

**Assumptions and limitations**

- Appointments are one-on-one only; group sessions are not supported.
- Availability windows repeat weekly. One-off dates and time off are not supported.
- Each appointment is booked for a single specific date. Recurring weekly appointments are not supported.
- Double-booking is checked on the exact start time only. Session duration is not modelled.
- Times are entered in local time (Asia/Manila) and stored as UTC.
- The CLI has no login. It trusts the student ID typed in.

## E. Program structure and modules

```text
Final/
├── mentoring.db            # SQLite database file (created on first run)
└── app/
    ├── cli.py              # Typer commands and output formatting
    └── db/
        ├── models.py       # SQLAlchemy table definitions
        ├── engine.py       # engine, SessionLocal, init_db()
        ├── helpers.py      # shared validation and lookup helpers, ServiceError
        ├── actions.py      # student, mentor and availability operations
        └── appointments.py # booking and cancelling
```

`cli.py` is the only module that talks to the user. It imports the logic modules and the error classes:

```python
from app.db import actions, appointments
from app.db.appointments import APP_TZ, AppointmentError
from app.db.helpers import ServiceError
```

The logic modules (`actions.py`, `appointments.py`) take plain arguments, return model objects, and never call `print()` or `input()`. They import `SessionLocal` from `engine.py` and the table classes from `models.py`. This separation means the rules live in one place and a second interface (such as the planned web version) can reuse them.

## F. Data structures

NOTE: Availability windows repeat weekly, but each appointment is booked for one specific date. Recurring weekly appointments are still under development.

**List.** `WEEKDAYS` is an ordered list. A day's position is the integer stored in the database (Monday is 0), and the same numbering matches Python's `datetime.weekday()`.

```python
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
index = WEEKDAYS.index("wed")   # 2
```

A list fits because the order is meaningful and the position doubles as the stored value.

**Tuple.** `_normalize_subjects` returns a tuple of cleaned subject names.

```python
def _normalize_subjects(subjects: list[str]) -> tuple[str, ...]:
    return tuple(sorted({s.strip().title() for s in subjects if s.strip()}))
```

A tuple fits because the result is a fixed, sorted snapshot that callers should not modify. The set inside it removes duplicates (`"math"` and `"Math "` collapse).

**Dictionary.** `set_mentor_subjects` builds a dictionary from subject name to database row, so it can compare the current subjects against the wanted ones.

```python
current = {row.specialization: row for row in profile.specialization}
for name, row in current.items():
    if name not in wanted:
        profile.specialization.remove(row)
```

A dictionary fits because the code needs to look up a row by its subject name, instead of scanning a list each time.

## G. Functions

| Function | Parameters | Returns | Purpose |
|---|---|---|---|
| `add_student` | `student_id, name, email` | `Student` | Validates and saves a new student; rejects a duplicate ID |
| `list_students` | `limit` (optional) | `list[Student]` | Lists students in ID order |
| `add_mentor` | `student_id, subjects` | `MentorProfile` | Makes an existing student a mentor |
| `set_mentor_subjects` | `student_id, subjects` | `MentorProfile` | Replaces a mentor's subjects |
| `retire` | `student_id, status` | `MentorProfile` | Marks a mentor as `quit` or `graduated` and records the end date |
| `add_availability` | `student_id, weekday, start, end` | `MentorAvailability` | Adds a weekly window; rejects overlaps on the same weekday |
| `book_appointment` | `mentee_student_id, mentor_student_id, subject, scheduled_at` | `Appointment` | Runs all booking checks and saves a scheduled appointment |
| `cancel_appointment` | `appointment_id, actor_id` | `Appointment` | Lets the mentor or student cancel a future scheduled appointment |
| `_clean_student_id` | `student_id` | `str` | Trims and checks for exactly 6 ASCII digits |

**Excerpt 1: input validation.** This function stops bad IDs before any database work happens.

```python
def _clean_student_id(student_id: str) -> str:
    cleaned = student_id.strip()
    valid = cleaned.isascii() and cleaned.isdigit()
    if not valid or len(cleaned) != STUDENT_ID_LENGTH:
        raise ServiceError(f"Student ID must be exactly {STUDENT_ID_LENGTH} digits.")
    return cleaned
```

It strips whitespace, requires ASCII digits only (so characters like Arabic-Indic digits are rejected), and checks the length. A failure raises `ServiceError`, which the CLI prints as one line.

**Excerpt 2: overlap check.** `add_availability` compares the new window with each existing window on the same day.

```python
for w in profile.availability:
    if w.weekday == weekday and start < w.end_time and w.start_time < end:
        raise ServiceError("That window overlaps an existing one.")
```

Two windows overlap when each one starts before the other ends. Windows that only touch (one ends at 12:00, the next starts at 12:00) are allowed.

## H. File handling

The program stores its data in a **SQLite database file**, `mentoring.db`, in the project root. SQLAlchemy opens and closes the file, and each operation runs inside `with SessionLocal() as session, session.begin():`. The `with` block commits when it ends normally and rolls back if an exception is raised, which plays the same role as `with open(...)` for a text file: the resource is released even when something fails.

- **Absent file:** SQLite creates an empty file when the program first connects. `init_db()` then calls `Base.metadata.create_all(engine)`, which builds any missing tables.
- **Existing file:** `create_all` only adds missing tables and leaves existing rows alone.
- **Malformed or locked file:** SQLite reports an error, and SQLAlchemy wraps it in a database error, which is a subclass of `SQLAlchemyError`. The CLI catches it and prints it as one line.
- **Persistence:** records persist between runs because they are in the file.

## I. Error handling

The program separates two kinds of error.

**Expected errors (the user can fix them)** are raised as `ServiceError` or `AppointmentError`: a bad ID, a blank name, an unknown student, a mentor who does not teach the subject, a double-booking. Database constraint failures are also converted. For example, a duplicate student ID raises `IntegrityError`, which `add_student` turns into a readable message:

```python
try:
    with SessionLocal() as session, session.begin():
        ...
except IntegrityError:
    raise ServiceError(f"Student ID {student_id} is already in use.") from None
```

Bad weekday and time text in the CLI raises `ValueError` inside the parsers, which is converted to `ServiceError`.

**Unexpected errors (bugs or environment problems)** are not hidden. The top-level handler in `cli.py` catches only the program's own errors and SQLAlchemy errors, and prints them as `ErrorType: message`:

```python
def main() -> None:
    init_db()
    try:
        app()
    except (ServiceError, AppointmentError) as e:
        typer.secho(f"{type(e).__name__}: {e}", fg=typer.colors.RED, err=True)
        raise SystemExit(1)
    except SQLAlchemyError as e:
        detail = getattr(e, "orig", None) or e
        typer.secho(f"{type(e).__name__}: {detail}", fg=typer.colors.RED, err=True)
        raise SystemExit(1)
```

Any other exception, such as a `TypeError` caused by a coding mistake, still shows a full traceback, so programming errors stay visible while the user sees clean messages for expected ones.

## J. Testing, debugging, and results

### Test table

| ID | Scenario | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|
| T1 | Normal: add a student | `students add "Ana Cruz" --student-id 202401 ana@example.com` | `Added Ana Cruz (student ID 202401).` | Added Ana Cruz (student ID 202401). | PASS |
| T2 | Normal: book an appointment inside a window | Mentor 202400 teaches Cybersecurity, available Mon 09:00-12:00; `mentorships book 202401 202400 Cybersecurity 2026-11-23 10:00` | `Booked appointment <id>: Cybersecurity on ...` | Booked appointment 1: Cybersecurity on Mon 23 Nov 2026, 10:00. | PASS |
| T3 | Boundary: start time equals the window end | Same mentor and window; book at `12:00` | `AppointmentError: The mentor is not available at that time.` (end time is exclusive) | AppointmentError: The mentor is not available at that time. | PASS |
| T4 | Boundary: start time equals the window start | Same mentor and window; book at `09:00` | Booking succeeds (start time is inclusive) | Booked appointment 2: Cybersecurity on Mon 23 Nov 2026, 09:00. | PASS |
| T5 | Invalid input: short student ID | `students add "Ben Lim" --student-id 12345 b@example.com` | `ServiceError: Student ID must be exactly 6 digits.` | ServiceError: Student ID must be exactly 6 digits. | PASS |
| T6 | Failure: double-booking | Repeat T2 with the same mentor and time | `AppointmentError: Either you or the mentor already has a session then.` | AppointmentError: Either you or the mentor already has a session then. | PASS |
| T7 | Failure: someone else cancels | `mentorships cancel <id> <ID of a third student>` | `AppointmentError: Only the mentor or the student can cancel this appointment.` | AppointmentError: Only the mentor or the student can cancel this appointment. | PASS |

### Debugging observations

**1. `NoReferencedTableError`**
- **Symptom:** the program failed at startup with `NoReferencedTableError` when the tables were created.
- **Cause:** a foreign key pointed at a table named `students`, but the real table was named `student`.
- **Change:** corrected the foreign key so it references `student`.
- **Verification:** ran the program again and `init_db()` created all tables without the error.

**2. `ArgumentError: __table_args__ value must be a tuple`**
- **Symptom:** defining a model raised `ArgumentError` saying `__table_args__` must be a tuple.
- **Cause:** a single constraint was written without a trailing comma, so Python read it as a plain object instead of a one-item tuple.
- **Change:** added the trailing comma after the constraint.
- **Verification:** ran the program again and the model loaded without the error.

**3. `OperationalError: no such table: student`**
- **Symptom:** the first run on a new machine failed with `no such table: student`.
- **Cause:** a check for whether the database file existed skipped `create_all`, but SQLite had already created an empty file, so the tables were never built.
- **Change:** removed the file-existence check so `init_db()` always calls `Base.metadata.create_all(engine)`.
- **Verification:** deleted `mentoring.db` and ran `students add` (T1), which created the file and tables and saved the student.

## K. Conclusion

The program lets a coordinator register students and mentors, record when each mentor is free, and lets students book and cancel one-on-one appointments, with the rules enforced in one logic layer that the CLI calls. Data persists between runs in a SQLite file.

**Limitations:** no attendance records or progress tracking yet, no login (the CLI trusts the typed ID), availability repeats weekly with no time off, and double-booking is checked on exact start times only.

**Possible improvements:** add mentor listing and filtering, record attendance and show each person's next appointment, and add the planned web interface on the same logic layer.

## L. References

- Python documentation: `datetime`, `zoneinfo`, `sqlite3`. https://docs.python.org/3/
- SQLAlchemy 2.0 documentation. https://docs.sqlalchemy.org/
- Typer documentation. https://typer.tiangolo.com/
- AI assistance: this report was drafted with help from Claude (Anthropic), based on the program's source code and design notes.
