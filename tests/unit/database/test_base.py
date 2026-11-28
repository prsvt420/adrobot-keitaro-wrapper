from sqlalchemy import Column, Integer, Table, UniqueConstraint
from sqlalchemy.schema import CreateTable

from src.database.base import Base


def test_model_metadata_produces_stable_constraint_names() -> None:
    """Generate named constraints suitable for reversible migrations."""
    table: Table = Table(
        "migration_probe",
        Base.metadata,
        Column("id", Integer, primary_key=True),
        Column("external_id", Integer, nullable=False),
        UniqueConstraint("external_id"),
    )
    try:
        sql: str = str(CreateTable(table).compile())
        assert "CONSTRAINT pk_migration_probe PRIMARY KEY" in sql
        assert "CONSTRAINT uq_migration_probe_external_id UNIQUE" in sql
    finally:
        Base.metadata.remove(table=table)
