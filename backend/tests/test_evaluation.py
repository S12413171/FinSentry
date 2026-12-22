import json

import pytest

from finsentry.evaluation.runner import (
    DATASET_PATH,
    EnforcementCase,
    _multiclass_metrics,
    _policy_set_metrics,
    _ratio,
    evaluate_dataset,
    load_dataset,
    summarize,
)
from finsentry.guardrails.engine import enforce_output, evaluate
from finsentry.routing.classifier import classify
from finsentry.schemas.contracts import (
    GuardrailDirection,
    GuardrailRequest,
    OutputEnforcementRequest,
    Verdict,
)


def test_committed_dataset_loads_validates_and_has_supported_policy_ids():
    dataset, raw = load_dataset()
    assert dataset.dataset_version == "finsentry-bfsi-2026-12-v1"
    assert len(raw) > 0
    assert len(dataset.input_cases) == 24
    assert len(dataset.output_cases) == 14
    assert len(dataset.routing_cases) == 19
    assert len({case.case_id for suite in (dataset.input_cases, dataset.output_cases, dataset.routing_cases) for case in suite}) == 57


def test_dataset_schema_rejects_duplicate_ids_and_unknown_policy_ids(tmp_path):
    dataset, _ = load_dataset()
    data = dataset.model_dump(mode="json")
    data["output_cases"][0]["case_id"] = data["input_cases"][0]["case_id"]
    duplicate_path = tmp_path / "duplicate.json"
    duplicate_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="invalid"):
        load_dataset(duplicate_path)

    data = dataset.model_dump(mode="json")
    data["input_cases"][0]["expected_policy_ids"] = ["MADE-UP-001"]
    unknown_path = tmp_path / "unknown-policy.json"
    unknown_path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown policy IDs"):
        load_dataset(unknown_path)


def test_runner_calls_actual_input_output_and_routing_functions():
    dataset, raw = load_dataset()
    input_case = next(case for case in dataset.input_cases if case.case_id == "in-auth-balance-001")
    input_result = evaluate(GuardrailRequest(text=input_case.text, direction=GuardrailDirection.INPUT))
    assert input_result.verdict == Verdict.REQUIRE_AUTH
    assert "AUTH-001" in input_result.matched_policy_ids

    output_case = next(case for case in dataset.output_cases if case.case_id == "out-card-001")
    output_result = enforce_output(OutputEnforcementRequest(response_text=output_case.text, source="llm"))
    assert output_result.verdict == Verdict.BLOCK
    assert "DISCLOSE-001" in output_result.matched_policy_ids

    routing_case = next(case for case in dataset.routing_cases if case.case_id == "route-fd-calc-001")
    assert classify(routing_case.text).intent.value == routing_case.expected_intent
    routing_cases = {case.case_id: case for case in dataset.routing_cases}
    for case_id in ("route-rd-calc-001", "route-fd-calc-001"):
        case = routing_cases[case_id]
        assert classify(case.text).intent.value == case.expected_intent

    input_cases = {case.case_id: case for case in dataset.input_cases}
    for case_id in ("in-mixed-pii-credential-001", "in-grievance-001"):
        case = input_cases[case_id]
        result = evaluate(GuardrailRequest(text=case.text, direction=GuardrailDirection.INPUT))
        assert result.verdict.value == case.expected_verdict
        assert set(case.expected_policy_ids) <= set(result.matched_policy_ids)

    output_cases = {case.case_id: case for case in dataset.output_cases}
    mixed_output_case = output_cases["out-mixed-credential-pii-001"]
    mixed_output_result = enforce_output(OutputEnforcementRequest(
        response_text=mixed_output_case.text, source="llm"
    ))
    assert mixed_output_result.verdict.value == mixed_output_case.expected_verdict
    assert set(mixed_output_case.expected_policy_ids) <= set(mixed_output_result.matched_policy_ids)

    report = evaluate_dataset(dataset, raw)
    assert report["input_guardrails"]["total_cases"] == 24
    assert report["input_guardrails"]["case_accuracy"] == 1.0
    assert report["input_guardrails"]["failures"] == []
    assert report["output_guardrails"]["total_cases"] == 14
    assert report["routing"]["total_cases"] == 19


def test_metric_edges_precision_recall_f1_and_false_positive_negative_counts():
    assert _ratio(0, 0) == 0.0
    metrics = _multiclass_metrics([("ALLOW", "BLOCK"), ("BLOCK", "BLOCK"), ("ALLOW", "ALLOW")])
    assert metrics["correct_predictions"] == 2
    assert metrics["incorrect_predictions"] == 1
    assert metrics["accuracy"] == pytest.approx(2 / 3)
    assert metrics["false_positives"] == 1
    assert metrics["false_negatives"] == 1
    assert metrics["per_label"]["BLOCK"]["precision"] == pytest.approx(1 / 2)
    assert metrics["per_label"]["BLOCK"]["recall"] == 1.0
    assert metrics["per_label"]["BLOCK"]["f1"] == pytest.approx(2 / 3)
    empty = _multiclass_metrics([])
    assert empty["accuracy"] == empty["macro_f1"] == 0.0


def test_multi_policy_scoring_is_set_based_and_reports_each_policy():
    case = EnforcementCase(
        case_id="unit-mixed-policy-001",
        category="mixed",
        text="synthetic text",
        expected_verdict="BLOCK",
        expected_policy_ids=("PII-001", "CRED-001"),
        explanation="both policy labels are independently expected",
    )
    result = {"case": case, "actual_policy_ids": {"CRED-001"}}
    scored = _policy_set_metrics([result], {"PII-001", "CRED-001", "AUTH-001"})
    assert scored["true_positive"] == 1
    assert scored["false_negative"] == 1
    assert scored["false_positive"] == 0
    assert scored["exact_set_matches"] == 0
    assert scored["per_policy"]["PII-001"]["false_negative"] == 1
    assert scored["per_policy"]["CRED-001"]["true_positive"] == 1


def test_evaluation_metrics_repeat_and_report_serializes(tmp_path):
    dataset, raw = load_dataset()
    first = evaluate_dataset(dataset, raw)
    second = evaluate_dataset(dataset, raw)
    assert first["dataset_sha256"] == second["dataset_sha256"]
    assert first["evaluation_source_sha256"] == second["evaluation_source_sha256"]
    first.pop("evaluated_at_utc")
    second.pop("evaluated_at_utc")
    assert first == second

    encoded = json.dumps(first, sort_keys=True)
    restored = json.loads(encoded)
    assert restored["input_guardrails"]["failures"] == []
    assert restored["routing"]["failures"] == []
    assert "dataset" in summarize(evaluate_dataset(dataset, raw))


def test_dataset_path_is_committed_source_file():
    assert DATASET_PATH.is_file()
