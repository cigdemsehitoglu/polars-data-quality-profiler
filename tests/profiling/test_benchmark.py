import pytest
from conftest import assert_json_safe

from polars_profiler import ReaderOptionError, benchmark_dataset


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
    timings, memory = result["timings"], result["memory"]
    stages = ("load", "schema", "statistics", "type_analysis")
    assert set(timings) == {*stages, "total"}
    assert set(memory) == {"baseline_rss", "peak_rss_after_load", "peak_rss_total"}
    for i, total in enumerate(timings["total"]["values"]):
        assert total == pytest.approx(sum(timings[stage]["values"][i] for stage in stages))
    for summary in [*timings.values(), *memory.values()]:
        assert len(summary["values"]) == 2
        assert 0 < summary["min"] <= summary["median"] <= summary["max"]


def test_repetitions_must_be_positive(orders):
    with pytest.raises(ValueError, match="repetitions"):
        benchmark_dataset(orders, repetitions=0)


def test_file_format_is_used_for_files_without_a_known_extension(orders):
    data = orders.rename(orders.with_suffix(".data"))
    result = benchmark_dataset(data, repetitions=1, file_format="csv", separator=";")
    assert result["source"]["file_format"] == "csv"
    assert result["dataset"] == {"row_count": 3, "column_count": 2}


def test_loader_errors_in_the_benchmark_process_are_raised_unchanged(orders):
    with pytest.raises(ReaderOptionError, match="delimiter"):
        benchmark_dataset(orders, delimiter=";")
