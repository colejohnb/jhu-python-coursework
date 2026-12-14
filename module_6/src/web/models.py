"""Map the existing PostgreSQL applicants schema without opening connections."""

from datetime import date

from sqlalchemy import Date, Float, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# Declarative models describe schema; SQLAlchemy supplies their persistence methods.
class Base(DeclarativeBase):  # pylint: disable=too-few-public-methods
    """Base class for SQLAlchemy declarative ORM models."""


# This class maps columns rather than defining a public service interface.
class Applicant(Base):  # pylint: disable=too-few-public-methods
    """SQLAlchemy ORM model for the existing applicants table."""

    __tablename__ = "applicants"

    p_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program: Mapped[str | None] = mapped_column(String)
    comments: Mapped[str | None] = mapped_column(String)
    date_added: Mapped[date | None] = mapped_column(Date)
    url: Mapped[str | None] = mapped_column(String, unique=True)
    status: Mapped[str | None] = mapped_column(String)
    term: Mapped[str | None] = mapped_column(String)
    us_or_international: Mapped[str | None] = mapped_column(String)
    gpa: Mapped[float | None] = mapped_column(Float)
    gre: Mapped[float | None] = mapped_column(Float)
    gre_v: Mapped[float | None] = mapped_column(Float)
    gre_aw: Mapped[float | None] = mapped_column(Float)
    degree: Mapped[str | None] = mapped_column(String)
    llm_generated_program: Mapped[str | None] = mapped_column(String)
    llm_generated_university: Mapped[str | None] = mapped_column(String)
