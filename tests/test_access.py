import pytest
import sqlalchemy as sa

from brain_import.cli import ingest
from brain_import.schema import schema


def test_no_legacy_writes():
    engine = sa.create_engine("sqlite://")
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE eeg (id INT)")
    with pytest.raises(ValueError, match="Legacy"):
        ingest(engine, "demo", "1", [], None, b"key", {})
    assert sa.inspect(engine).get_table_names() == ["eeg"]


def test_canonical_tables():
    assert len(schema.tables) == 14
    assert all(not name.startswith("v2_") for name in schema.tables)
    assert "dataset_id" not in schema.tables["subject"].columns
