"""Write standalone TikZ from the same metadata as brain_db.sql."""

from pathlib import Path

from sqlalchemy.dialects.mysql import dialect

from brain_import.schema import schema

layout = {
    "dataset": (0, 0, "ink"),
    "dataset_release": (0, 100, "ink"),
    "use_policy": (0, 204, "plum"),
    "audit_log": (0, 386, "plum"),
    "experiment": (215, 0, "gold"),
    "split_member": (215, 100, "gold"),
    "subject": (215, 204, "ink"),
    "recording": (215, 308, "ink"),
    "channel": (430, 0, "teal"),
    "signal_block": (430, 204, "teal"),
    "annotation": (430, 343, "gold"),
    "action": (430, 476, "gold"),
    "channel_electrode": (645, 0, "teal"),
    "electrode": (645, 120, "teal"),
}


def tex(s):
    return s.replace("_", r"\_")


def tables():
    assert set(layout) == set(schema.tables)
    for name, (x, y, color) in layout.items():
        t = schema.tables[name]
        yield rf"\begin{{scope}}[shift={{({x},{y})}}]"
        yield rf"\entity{{{tex(name)}}}{{{len(t.columns)}}}{{{color}}}"
        for i, c in enumerate(t.columns, 1):
            key = ", ".join(
                k
                for k, v in [
                    ("PK", c.primary_key),
                    ("FK", c.foreign_keys),
                    ("UQ", c.unique),
                ]
                if v
            )
            typename = str(c.type.compile(dialect=dialect())).replace("INTEGER", "INT")
            yield rf"\field{{{i}}}{{{key}}}{{{tex(c.name)}}}{{{typename}}}"
        yield r"\end{scope}"


if __name__ == "__main__":
    docs = Path(__file__).parent / "docs"
    template = (docs / "layout.tikz").read_text()
    (docs / "brain_db_erd.tex").write_text(
        template.replace("% TABLES", "\n".join(tables()))
    )
