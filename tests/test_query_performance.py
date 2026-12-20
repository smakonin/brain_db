"""Check the benchmark protocol with a fixed clock and no database."""

import csv
from types import SimpleNamespace

import pytest

import query_performance as benchmark


class Result(list):
    def all(self):
        return self


class Connection:
    def execute(self, statement, parameters=None):
        if parameters is None:
            return Result([("example", "1", 42)])
        if parameters:
            assert parameters == {"rid": 11}
            return Result(SimpleNamespace(ordinal=i, payload=b"sample") for i in range(3))
        return Result([("example", "1", 42)])

    def scalar(self, statement):
        return 11


def test_different_inventory_stops_before_timing(monkeypatch):
    monkeypatch.setattr(benchmark.time, "perf_counter_ns", lambda: pytest.fail("timed"))
    with pytest.raises(ValueError, match="Catalogue differs"):
        benchmark.measure(Connection(), {("example", "1"): 41}, 30)


def test_timing_export_omits_warmup_and_query_data(tmp_path, monkeypatch):
    # The slower warm-up would skew the maximum if it were included.
    ticks = iter(
        tick
        for _ in benchmark.QUERIES
        for ms in [500, *range(1, 31)]
        for tick in (0, ms * 1_000_000)
    )
    monkeypatch.setattr(benchmark.time, "perf_counter_ns", lambda: next(ticks))
    trials = []
    rows = benchmark.measure(Connection(), {("example", "1"): 42}, 30, trials)
    assert len(rows) == len(benchmark.QUERIES)
    for row in rows:
        assert [row[key] for key in ("min_ms", "median_ms", "p95_ms", "max_ms")] == [
            1, 15.5, 29, 30
        ]
    assert rows[-1]["payload_bytes"] == 18
    path = tmp_path / "trials.csv"
    benchmark.write_csv(path, trials)
    with path.open(newline="") as stream:
        assert list(csv.DictReader(stream)) == [
            {"query": name, "trial": str(i), "elapsed_ns": str(i * 1_000_000)}
            for name in benchmark.QUERIES
            for i in range(1, 31)
        ]
    with pytest.raises(FileExistsError):
        benchmark.write_csv(path, trials)
