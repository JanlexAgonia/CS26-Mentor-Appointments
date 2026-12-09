from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, aliased, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Student(Base):
    __tablename__ = "student"  
    __table_args__ = (  
        CheckConstraint(
            "length(student_id) = 6 AND student_id NOT GLOB '*[^0-9]*'",
            name="student_id_format",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[str] = mapped_column(String(6), unique=True)
    name: Mapped[str]
    umindanao_email: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    mentor_profile: Mapped["MentorProfile | None"] = relationship(
        back_populates="student"
    )


class MentorProfile(Base):
    __tablename__ = "mentor_profile"  
    id: Mapped[int] = mapped_column(primary_key=True)
    student_pk: Mapped[int] = mapped_column(ForeignKey("student.id"), unique=True)
    status: Mapped[str] = mapped_column(default="active")
    end_date: Mapped[date | None] = mapped_column(default=None)
    student: Mapped[Student] = relationship(back_populates="mentor_profile")
    specialization: Mapped[list["MentorSpecialization"]] = relationship(
        cascade="all, delete-orphan"
    )
    availability: Mapped[list["MentorAvailability"]] = relationship(
        cascade="all, delete-orphan"
    )


class MentorSpecialization(Base):
    __tablename__ = "mentor_subject" 
    id: Mapped[int] = mapped_column(primary_key=True)
    mentor_profile_id: Mapped[int] = mapped_column(ForeignKey("mentor_profile.id"))
    specialization: Mapped[str]


class MentorAvailability(Base):
    __tablename__ = "mentor_availability"  
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="availability_weekday"),
        CheckConstraint("end_time > start_time", name="availability_time_order"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    mentor_profile_id: Mapped[int] = mapped_column(ForeignKey("mentor_profile.id"))
    weekday: Mapped[int]  
    start_time: Mapped[time]
    end_time: Mapped[time]


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('scheduled', 'attended', 'absent', 'cancelled')",
            name="status_valid",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    mentor_id: Mapped[int] = mapped_column(ForeignKey(MentorProfile.id))
    student_id: Mapped[int] = mapped_column(ForeignKey("student.id"))
    subject: Mapped[str] = mapped_column(String)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime)  
    status: Mapped[str] = mapped_column(String, default="scheduled")

    mentor: Mapped["MentorProfile"] = relationship()
    student: Mapped["Student"] = relationship()



mentor_student = aliased(Student)