import json

import pytest
from conftest import assert_json_safe

from polars_profiler import ReaderOptionError, UnsupportedFormatError, benchmark_dataset
from polars_profiler.profiling import benchmark


@pytest.fixture
def orders(tmp_path):
    path = tmp_path / "orders.csv"
    path.write_text("order_id;quantity\n1001;3\n1002;five\n1003;-1\n")
    return path


@pytest.mark.parametrize("lazy", [False, True])
def test_every_repetition_is_measured(orders, lazy):
    result = benchmark_dataset(orders, repetitions=2, lazy=lazy, separator=";")
    assert_json_safe(result)
    assert result["dataset"] == {"row_count": 3, "column_count": 2}
    assert result["source"]["reader_options"] == {"separator": ";"}
    assert result["units"] == {"time": "seconds", "memory": "bytes"}
    assert result["settings"] == {
        "mode": "lazy" if lazy else "eager",
        "repetitions": 2,
        "warmup_runs": 1,
        "process_per_run": True,
    }
    assert {"python_version", "polars_version", "platform"} <= set(result["environment"])
    assert set(result["timings"]) == {"load", "schema", "statistics", "type_analysis", "total"}
    for summary in [*result["timings"].values(), *result["memory"].values()]:
        assert len(summary["values"]) == 2
        assert 0 < summary["min"] <= summary["median"] <= summary["max"]


def test_credentials_reach_the_reader_but_not_the_result(orders, monkeypatch):
    storage = {"aws_secret_access_key": "FAKE_SECRET", "aws_region": "us-east-1"}
    received = []
    run = benchmark._run

    def record(path, options):
        received.append(options["storage_options"])
        return run(path, options)

    monkeypatch.setattr(benchmark, "_run", record)
    result = benchmark_dataset(orders, repetitions=1, lazy=True, storage_options=storage)
    assert received == [storage, storage]  # warm-up and one measured run
    assert storage["aws_secret_access_key"] == "FAKE_SECRET"
    assert "FAKE_SECRET" not in json.dumps(result)
    assert result["source"]["reader_options"]["storage_options"]["aws_region"] == "us-east-1"


def test_repetitions_must_be_positive(orders):
    with pytest.raises(ValueError, match="repetitions"):
        benchmark_dataset(orders, repetitions=0)


def test_file_format_is_used_for_files_without_a_known_extension(orders):
    data = orders.rename(orders.with_suffix(".data"))
    with pytest.raises(UnsupportedFormatError):
        benchmark_dataset(data, separator=";")
    result = benchmark_dataset(data, repetitions=1, file_format="csv", separator=";")
    assert result["source"]["file_format"] == "csv"
    assert result["dataset"] == {"row_count": 3, "column_count": 2}


def test_loader_errors_in_the_benchmark_process_are_raised_unchanged(orders):
    with pytest.raises(ReaderOptionError, match="delimiter"):
        benchmark_dataset(orders, delimiter=";")
