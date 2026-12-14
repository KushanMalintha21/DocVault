"""Declarative base. Import every model module in app/models/__init__.py for Alembic."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
