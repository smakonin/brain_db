"""Print MariaDB DDL for a new database. No credentials or connection needed."""

from sqlalchemy import create_mock_engine

from brain_import.schema import schema


def ddl(sql, *args, **kwargs):
    statement = str(sql.compile(dialect=engine.dialect)).strip()
    print("\n".join(line.rstrip() for line in statement.splitlines()) + ";")


if __name__ == "__main__":
    engine = create_mock_engine("mysql+pymysql://", ddl)
    schema.create_all(engine, checkfirst=False)
