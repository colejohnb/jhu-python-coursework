"""Define the SQLAlchemy ORM mapping for the Module 3 applicants database.

The Applicant class maps to the same PostgreSQL applicants table created
by load_data.py. This module also configures the SQLAlchemy engine and
session factory used by the ORM queries and Flask application.
"""

import os
from datetime import date

from sqlalchemy import Date, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


DB_NAME = os.getenv("DB_NAME", "module3")
DB_USER = os.getenv("DB_USER", os.getenv("USER"))
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

DATABASE_URL = (
    f"postgresql+psycopg://{DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy declarative ORM models."""

    pass


class Applicant(Base):
    """SQLAlchemy ORM model for the existing applicants table."""

    __tablename__ = "applicants"

    p_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    program: Mapped[str | None] = mapped_column(String)
    comments: Mapped[str | None] = mapped_column(String)
    date_added: Mapped[date | None] = mapped_column(Date)
    url: Mapped[str | None] = mapped_column(String)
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


# Connect SQLAlchemy to the same PostgreSQL database used by load_data.py.
engine = create_engine(DATABASE_URL)

# Create database sessions for ORM queries and the Flask application.
Session = sessionmaker(
    bind=engine,
    expire_on_commit=False,
)
