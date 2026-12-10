import json

import pytest

from scripts.aggregate_benchmark import (
    aggregate_results,
    calculate_stats,
    generate_benchmark,
    generate_markdown,
    load_run_results,
)


def write_run(root, eval_name, config, run, grading, timing=None):
    d = root / eval_name / config / f"run-{run}"
    d.mkdir(parents=True)
    (d / "grading.json").write_text(json.dumps(grading))
    if timing is not None:
        (d / "timing.json").write_text(json.dumps(timing))
    return d


def grading(pass_rate, passed=1, failed=0, total=1, **extra):
    return {"summary": {"pass_rate": pass_rate, "passed": passed, "failed": failed, "total": total}, **extra}


class TestCalculateStats:
    def test_empty(self):
        assert calculate_stats([]) == {"mean": 0.0, "stddev": 0.0, "min": 0.0, "max": 0.0}

    def test_single_value_has_zero_stddev(self):
        assert calculate_stats([0.5]) == {"mean": 0.5, "stddev": 0.0, "min": 0.5, "max": 0.5}

    def test_uses_sample_stddev(self):
        s = calculate_stats([1, 2, 3, 4])
        assert s["mean"] == 2.5
        assert s["stddev"] == pytest.approx(1.291, abs=1e-3)
        assert (s["min"], s["max"]) == (1, 4)

    def test_rounds_to_four_places(self):
        assert calculate_stats([1 / 3, 1 / 3])["mean"] == 0.3333


class TestLoadRunResults:
    def test_no_eval_dirs(self, tmp_path, capsys):
        assert load_run_results(tmp_path) == {}
        assert "No eval directories found" in capsys.readouterr().out

    def test_workspace_layout(self, tmp_path):
        write_run(tmp_path, "eval-1", "with_skill", 1, grading(1.0))
        write_run(tmp_path, "eval-1", "without_skill", 1, grading(0.5, passed=1, failed=1, total=2))
        res = load_run_results(tmp_path)
        assert set(res) == {"with_skill", "without_skill"}
        r = res["without_skill"][0]
        assert (r["eval_id"], r["run_number"], r["pass_rate"]) == (1, 1, 0.5)
        assert (r["passed"], r["failed"], r["total"]) == (1, 1, 2)

    def test_legacy_runs_layout(self, tmp_path):
        write_run(tmp_path / "runs", "eval-3", "new_skill", 2, grading(1.0))
        res = load_run_results(tmp_path)
        assert res["new_skill"][0]["eval_id"] == 3
        assert res["new_skill"][0]["run_number"] == 2

    def test_eval_metadata_overrides_dir_name(self, tmp_path):
        write_run(tmp_path, "eval-1", "with_skill", 1, grading(1.0))
        (tmp_path / "eval-1" / "eval_metadata.json").write_text(json.dumps({"eval_id": 42}))
        assert load_run_results(tmp_path)["with_skill"][0]["eval_id"] == 42

    def test_bad_metadata_falls_back_to_enumeration_index(self, tmp_path):
        # Unreadable metadata uses the eval dir's position, not the number in its name.
        write_run(tmp_path, "eval-7", "with_skill", 1, grading(1.0))
        (tmp_path / "eval-7" / "eval_metadata.json").write_text("{not json")
        assert load_run_results(tmp_path)["with_skill"][0]["eval_id"] == 0

    def test_non_numeric_eval_dir_falls_back_to_index(self, tmp_path):
        write_run(tmp_path, "eval-abc", "with_skill", 1, grading(1.0))
        assert load_run_results(tmp_path)["with_skill"][0]["eval_id"] == 0

    def test_skips_dirs_without_runs_and_files(self, tmp_path):
        write_run(tmp_path, "eval-1", "with_skill", 1, grading(1.0))
        (tmp_path / "eval-1" / "inputs").mkdir()
        (tmp_path / "eval-1" / "notes.txt").write_text("x")
        assert set(load_run_results(tmp_path)) == {"with_skill"}

    def test_missing_grading_warns_and_skips(self, tmp_path, capsys):
        (tmp_path / "eval-1" / "with_skill" / "run-1").mkdir(parents=True)
        assert load_run_results(tmp_path) == {"with_skill": []}
        assert "grading.json not found" in capsys.readouterr().out

    def test_invalid_json_warns_and_skips(self, tmp_path, capsys):
        d = tmp_path / "eval-1" / "with_skill" / "run-1"
        d.mkdir(parents=True)
        (d / "grading.json").write_text("{oops")
        assert load_run_results(tmp_path) == {"with_skill": []}
        assert "Invalid JSON" in capsys.readouterr().out

    def test_timing_from_grading(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0, timing={"total_duration_seconds": 12.5}))
        assert load_run_results(tmp_path)["c"][0]["time_seconds"] == 12.5

    def test_timing_falls_back_to_timing_json(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0),
                  timing={"total_duration_seconds": 9.0, "total_tokens": 500})
        r = load_run_results(tmp_path)["c"][0]
        assert (r["time_seconds"], r["tokens"]) == (9.0, 500)

    def test_bad_timing_json_is_ignored(self, tmp_path):
        d = write_run(tmp_path, "eval-1", "c", 1, grading(1.0))
        (d / "timing.json").write_text("{bad")
        assert load_run_results(tmp_path)["c"][0]["time_seconds"] == 0.0

    def test_tokens_fall_back_to_output_chars(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1,
                  grading(1.0, execution_metrics={"total_tool_calls": 3, "output_chars": 99, "errors_encountered": 2}))
        r = load_run_results(tmp_path)["c"][0]
        assert (r["tokens"], r["tool_calls"], r["errors"]) == (99, 3, 2)

    def test_defaults_when_summary_missing(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, {})
        r = load_run_results(tmp_path)["c"][0]
        assert (r["pass_rate"], r["passed"], r["failed"], r["total"]) == (0.0, 0, 0, 0)
        assert r["expectations"] == [] and r["notes"] == []

    def test_expectation_missing_fields_warns(self, tmp_path, capsys):
        exps = [{"text": "ok", "passed": True, "evidence": "e"}, {"text": "no passed"}]
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0, expectations=exps))
        r = load_run_results(tmp_path)["c"][0]
        assert r["expectations"] == exps
        out = capsys.readouterr().out
        assert out.count("missing required fields") == 1

    def test_notes_are_concatenated_in_order(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0, user_notes_summary={
            "uncertainties": ["u"], "needs_review": ["n"], "workarounds": ["w"]}))
        assert load_run_results(tmp_path)["c"][0]["notes"] == ["u", "n", "w"]

    def test_runs_sorted_by_name(self, tmp_path):
        for n in (2, 1, 3):
            write_run(tmp_path, "eval-1", "c", n, grading(1.0))
        assert [r["run_number"] for r in load_run_results(tmp_path)["c"]] == [1, 2, 3]


class TestAggregateResults:
    def run(self, pass_rate, time, tokens):
        return {"pass_rate": pass_rate, "time_seconds": time, "tokens": tokens}

    def test_delta_between_first_two_configs(self):
        res = {
            "with_skill": [self.run(1.0, 10.0, 1000), self.run(0.8, 20.0, 2000)],
            "without_skill": [self.run(0.5, 5.0, 500)],
        }
        out = aggregate_results(res)
        assert out["with_skill"]["pass_rate"]["mean"] == 0.9
        assert out["with_skill"]["time_seconds"]["mean"] == 15.0
        assert out["delta"] == {"pass_rate": "+0.40", "time_seconds": "+10.0", "tokens": "+1000"}

    def test_negative_delta_keeps_sign(self):
        res = {"a": [self.run(0.2, 1.0, 10)], "b": [self.run(0.7, 3.0, 50)]}
        assert aggregate_results(res)["delta"] == {"pass_rate": "-0.50", "time_seconds": "-2.0", "tokens": "-40"}

    def test_single_config_compares_to_zero_baseline(self):
        out = aggregate_results({"only": [self.run(0.5, 2.0, 10)]})
        assert out["delta"] == {"pass_rate": "+0.50", "time_seconds": "+2.0", "tokens": "+10"}

    def test_empty_config_gets_zeroed_stats(self):
        out = aggregate_results({"a": [], "b": [self.run(1.0, 1.0, 1)]})
        assert out["a"]["pass_rate"]["mean"] == 0.0
        assert out["delta"]["pass_rate"] == "-1.00"

    def test_no_configs(self):
        assert aggregate_results({}) == {"delta": {"pass_rate": "+0.00", "time_seconds": "+0.0", "tokens": "+0"}}

    def test_missing_tokens_treated_as_zero(self):
        out = aggregate_results({"a": [{"pass_rate": 1.0, "time_seconds": 1.0}]})
        assert out["a"]["tokens"]["mean"] == 0


class TestGenerateBenchmarkAndMarkdown:
    @pytest.fixture
    def bench(self, tmp_path):
        write_run(tmp_path, "eval-2", "with_skill", 1, grading(1.0), timing={"total_duration_seconds": 10, "total_tokens": 100})
        write_run(tmp_path, "eval-1", "with_skill", 1, grading(0.5), timing={"total_duration_seconds": 20, "total_tokens": 300})
        write_run(tmp_path, "eval-1", "without_skill", 1, grading(0.0, passed=0, failed=1))
        return generate_benchmark(tmp_path, "demo", "/p/demo")

    def test_metadata(self, bench):
        m = bench["metadata"]
        assert (m["skill_name"], m["skill_path"]) == ("demo", "/p/demo")
        assert m["evals_run"] == [1, 2]
        assert m["timestamp"].endswith("Z")

    def test_placeholder_names_when_not_given(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0))
        m = generate_benchmark(tmp_path)["metadata"]
        assert (m["skill_name"], m["skill_path"]) == ("<skill-name>", "<path/to/skill>")

    def test_runs_flattened(self, bench):
        assert len(bench["runs"]) == 3
        first = bench["runs"][0]
        assert first["configuration"] == "with_skill"
        assert set(first["result"]) == {
            "pass_rate", "passed", "failed", "total", "time_seconds", "tokens", "tool_calls", "errors"}

    def test_summary_present(self, bench):
        assert bench["run_summary"]["with_skill"]["pass_rate"]["mean"] == 0.75
        assert bench["run_summary"]["delta"]["pass_rate"] == "+0.75"

    def test_markdown(self, bench):
        md = generate_markdown(bench)
        assert "# Skill Benchmark: demo" in md
        assert "| Metric | With Skill | Without Skill | Delta |" in md
        assert "| Pass Rate | 75% ± 35% | 0% ± 0% | +0.75 |" in md
        assert "| Time | 15.0s ± 7.1s | 0.0s ± 0.0s | +15.0s |" in md
        assert "## Notes" not in md

    def test_markdown_notes(self, bench):
        bench["notes"] = ["first", "second"]
        md = generate_markdown(bench)
        assert md.endswith("## Notes\n\n- first\n- second")

    def test_markdown_with_single_config_uses_placeholder_label(self, tmp_path):
        write_run(tmp_path, "eval-1", "c", 1, grading(1.0))
        md = generate_markdown(generate_benchmark(tmp_path))
        assert "| Metric | C | Config B | Delta |" in md
