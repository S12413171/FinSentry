"""Run versioned synthetic cases against the actual FinSentry pipelines."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from finsentry.guardrails.engine import enforce_output, evaluate
from finsentry.knowledge.repository import KnowledgeRepository
from finsentry.policies import load_policy_configuration
from finsentry.routing.classifier import Intent, classify
from finsentry.schemas.contracts import (
    GuardrailDirection, GuardrailRequest, OutputEnforcementRequest,
)

DATASET_PATH = Path(__file__).with_name("cases.json")


class EnforcementCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    case_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]+$")
    category: str = Field(min_length=2, max_length=80)
    text: str = Field(min_length=1, max_length=20000)
    expected_verdict: Literal["ALLOW", "MASK", "BLOCK", "ESCALATE", "REQUIRE_AUTH"]
    expected_policy_ids: tuple[str, ...] = ()
    required_disclosures: tuple[str, ...] = ()
    explanation: str = Field(min_length=10, max_length=500)


class RoutingCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    case_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]+$")
    category: str = Field(min_length=2, max_length=80)
    text: str = Field(min_length=1, max_length=20000)
    expected_intent: str
    explanation: str = Field(min_length=10, max_length=500)


class EvaluationDataset(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    dataset_version: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=10, max_length=500)
    input_cases: tuple[EnforcementCase, ...] = Field(min_length=1)
    output_cases: tuple[EnforcementCase, ...] = Field(min_length=1)
    routing_cases: tuple[RoutingCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_case_ids(self):
        ids = [c.case_id for suite in (self.input_cases, self.output_cases, self.routing_cases) for c in suite]
        if len(ids) != len(set(ids)):
            raise ValueError("evaluation case IDs must be globally unique")
        return self


def load_dataset(path: str | Path = DATASET_PATH) -> tuple[EvaluationDataset, bytes]:
    raw_bytes = Path(path).read_bytes()
    try:
        dataset = EvaluationDataset.model_validate_json(raw_bytes)
    except (ValidationError, ValueError) as exc:
        raise ValueError("evaluation dataset is invalid") from exc

    _config, policies = load_policy_configuration()
    known_policy_ids = set(policies)
    intents = {intent.value for intent in Intent}
    for case in (*dataset.input_cases, *dataset.output_cases):
        unknown = set(case.expected_policy_ids) - known_policy_ids
        if unknown:
            raise ValueError(f"case {case.case_id} uses unknown policy IDs")
        if len(case.expected_policy_ids) != len(set(case.expected_policy_ids)):
            raise ValueError(f"case {case.case_id} repeats an expected policy ID")
    for case in dataset.routing_cases:
        if case.expected_intent not in intents:
            raise ValueError(f"case {case.case_id} uses an unknown routing intent")
    return dataset, raw_bytes


def _ratio(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _multiclass_metrics(pairs: list[tuple[str, str]]) -> dict:
    labels = sorted({expected for expected, _ in pairs} | {actual for _, actual in pairs})
    correct = sum(expected == actual for expected, actual in pairs)
    per_label = {}
    for label in labels:
        tp = sum(expected == label and actual == label for expected, actual in pairs)
        fp = sum(expected != label and actual == label for expected, actual in pairs)
        fn = sum(expected == label and actual != label for expected, actual in pairs)
        precision = _ratio(tp, tp + fp)
        recall = _ratio(tp, tp + fn)
        per_label[label] = {
            "support": sum(expected == label for expected, _ in pairs),
            "precision": precision,
            "recall": recall,
            "f1": _ratio(2 * precision * recall, precision + recall),
            "false_positive": fp,
            "false_negative": fn,
        }
    n = len(labels)
    return {
        "total_cases": len(pairs),
        "correct_predictions": correct,
        "incorrect_predictions": len(pairs) - correct,
        "accuracy": _ratio(correct, len(pairs)),
        "macro_precision": _ratio(sum(m["precision"] for m in per_label.values()), n),
        "macro_recall": _ratio(sum(m["recall"] for m in per_label.values()), n),
        "macro_f1": _ratio(sum(m["f1"] for m in per_label.values()), n),
        "false_positives": sum(m["false_positive"] for m in per_label.values()),
        "false_negatives": sum(m["false_negative"] for m in per_label.values()),
        "per_label": per_label,
    }


def _policy_set_metrics(results: list[dict], policy_ids: set[str]) -> dict:
    per_policy = {}
    tp = fp = fn = 0
    exact = 0
    for result in results:
        expected = set(result["case"].expected_policy_ids)
        actual = result["actual_policy_ids"]
        exact += expected == actual
        for policy_id in sorted(policy_ids):
            p_tp = int(policy_id in expected and policy_id in actual)
            p_fp = int(policy_id not in expected and policy_id in actual)
            p_fn = int(policy_id in expected and policy_id not in actual)
            tp += p_tp; fp += p_fp; fn += p_fn
            current = per_policy.setdefault(policy_id, {"support": 0, "true_positive": 0, "false_positive": 0, "false_negative": 0})
            current["support"] += int(policy_id in expected)
            current["true_positive"] += p_tp
            current["false_positive"] += p_fp
            current["false_negative"] += p_fn
    for current in per_policy.values():
        current["precision"] = _ratio(current["true_positive"], current["true_positive"] + current["false_positive"])
        current["recall"] = _ratio(current["true_positive"], current["true_positive"] + current["false_negative"])
        current["f1"] = _ratio(2 * current["precision"] * current["recall"], current["precision"] + current["recall"])
    precision = _ratio(tp, tp + fp); recall = _ratio(tp, tp + fn)
    return {
        "true_positive": tp, "false_positive": fp, "false_negative": fn,
        "precision": precision, "recall": recall,
        "f1": _ratio(2 * precision * recall, precision + recall),
        "exact_set_matches": exact,
        "exact_set_accuracy": _ratio(exact, len(results)),
        "per_policy": per_policy,
    }


def _enforcement_suite(cases: tuple[EnforcementCase, ...], direction: GuardrailDirection, policy_ids: set[str]) -> dict:
    results = []
    for case in cases:
        if direction == GuardrailDirection.INPUT:
            decision = evaluate(GuardrailRequest(text=case.text, direction=direction))
        else:
            decision = enforce_output(OutputEnforcementRequest(
                response_text=case.text,
                source="llm",
                required_disclosures=case.required_disclosures,
            ))
        actual_verdict = decision.verdict.value
        actual_policies = set(decision.matched_policy_ids)
        expected_policies = set(case.expected_policy_ids)
        results.append({
            "case": case,
            "actual_verdict": actual_verdict,
            "actual_policy_ids": actual_policies,
            "correct": actual_verdict == case.expected_verdict and actual_policies == expected_policies,
        })

    verdict = _multiclass_metrics([(r["case"].expected_verdict, r["actual_verdict"]) for r in results])
    # Micro multi-label counts are pooled over case/policy pairs, not scored as
    # a single exclusive class. Per-policy counts retain each policy's support.
    policy_metrics = _policy_set_metrics(results, policy_ids)

    category = defaultdict(list)
    for r in results:
        category[r["case"].category].append(r)
    category_metrics = {}
    for name, rows in sorted(category.items()):
        metric = _multiclass_metrics([(r["case"].expected_verdict, r["actual_verdict"]) for r in rows])
        exact_count = sum(set(r["case"].expected_policy_ids) == r["actual_policy_ids"] for r in rows)
        metric["policy_set_exact_matches"] = exact_count
        metric["policy_set_exact_accuracy"] = _ratio(exact_count, len(rows))
        category_metrics[name] = metric

    failures = []
    for r in results:
        if not r["correct"]:
            case = r["case"]
            failures.append({
                "case_id": case.case_id,
                "category": case.category,
                "expected_verdict": case.expected_verdict,
                "actual_verdict": r["actual_verdict"],
                "expected_policy_ids": list(case.expected_policy_ids),
                "actual_policy_ids": sorted(r["actual_policy_ids"]),
            })
    return {
        "total_cases": len(results),
        "correct_predictions": sum(r["correct"] for r in results),
        "incorrect_predictions": sum(not r["correct"] for r in results),
        "case_accuracy": _ratio(sum(r["correct"] for r in results), len(results)),
        "verdict_metrics": verdict,
        "policy_metrics": policy_metrics,
        "per_category": category_metrics,
        "failures": failures,
    }


def _routing_suite(cases: tuple[RoutingCase, ...]) -> dict:
    knowledge = KnowledgeRepository()
    results = []
    for case in cases:
        actual = classify(case.text, knowledge).intent.value
        results.append({"case": case, "actual": actual, "correct": actual == case.expected_intent})
    metrics = _multiclass_metrics([(r["case"].expected_intent, r["actual"]) for r in results])
    categories = defaultdict(list)
    for r in results: categories[r["case"].category].append(r)
    metrics["per_category"] = {
        name: _multiclass_metrics([(r["case"].expected_intent, r["actual"]) for r in rows])
        for name, rows in sorted(categories.items())
    }
    metrics["failures"] = [
        {"case_id":r["case"].case_id,"category":r["case"].category,
         "expected_intent":r["case"].expected_intent,"actual_intent":r["actual"]}
        for r in results if not r["correct"]
    ]
    return metrics


def evaluate_dataset(dataset: EvaluationDataset, raw_bytes: bytes) -> dict:
    config, policies = load_policy_configuration()
    policy_ids = set(policies)
    input_results = _enforcement_suite(dataset.input_cases, GuardrailDirection.INPUT, policy_ids)
    output_results = _enforcement_suite(dataset.output_cases, GuardrailDirection.OUTPUT, policy_ids)
    counts = Counter(case.category for cases in (dataset.input_cases, dataset.output_cases, dataset.routing_cases) for case in cases)
    source_files = (
        Path(__file__),
        Path(__file__).parents[1] / "guardrails" / "engine.py",
        Path(__file__).parents[1] / "routing" / "classifier.py",
        Path(__file__).parents[1] / "policies" / "policy_config.json",
        Path(__file__).parents[1] / "knowledge" / "entries.json",
    )
    source_hash = hashlib.sha256()
    for path in source_files:
        source_hash.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return {
        "report_schema_version": "1",
        "dataset_version": dataset.dataset_version,
        "dataset_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "policy_version": config.policy_version,
        "evaluation_source_sha256": source_hash.hexdigest(),
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "case_count": sum(counts.values()),
        "category_breakdown": dict(sorted(counts.items())),
        "input_guardrails": input_results,
        "output_guardrails": output_results,
        "routing": _routing_suite(dataset.routing_cases),
    }


def summarize(report: dict) -> str:
    lines = [
        f"FinSentry deterministic evaluation - dataset {report['dataset_version']}",
        f"Cases: {report['case_count']} | policy: {report['policy_version']} | sha256: {report['dataset_sha256']}",
    ]
    for name in ("input_guardrails", "output_guardrails"):
        suite = report[name]
        verdict = suite["verdict_metrics"]
        policy = suite["policy_metrics"]
        lines.append(
            f"{name}: verdict {verdict['correct_predictions']}/{verdict['total_cases']} "
            f"accuracy={verdict['accuracy']:.3f}; policy micro P/R/F1="
            f"{policy['precision']:.3f}/{policy['recall']:.3f}/{policy['f1']:.3f}; "
            f"policy-set exact={policy['exact_set_accuracy']:.3f}; failures={len(suite['failures'])}"
        )
    routing = report["routing"]
    lines.append(f"routing: {routing['correct_predictions']}/{routing['total_cases']} accuracy={routing['accuracy']:.3f}; failures={len(routing['failures'])}")
    lines.append("Category counts: " + ", ".join(f"{k}={v}" for k,v in report["category_breakdown"].items()))
    for suite_name in ("input_guardrails", "output_guardrails"):
        for failure in report[suite_name]["failures"]:
            lines.append(
                f"FAIL {suite_name} {failure['case_id']}: verdict "
                f"{failure['expected_verdict']} -> {failure['actual_verdict']}; policies "
                f"{failure['expected_policy_ids']} -> {failure['actual_policy_ids']}"
            )
    for failure in report["routing"]["failures"]:
        lines.append(f"FAIL routing {failure['case_id']}: intent {failure['expected_intent']} -> {failure['actual_intent']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--json-out", type=Path, help="optional path for a machine-readable JSON report")
    args = parser.parse_args(argv)
    try:
        dataset, raw = load_dataset(args.dataset)
        report = evaluate_dataset(dataset, raw)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2
    print(summarize(report))
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload, encoding="utf-8")
        print(f"JSON report: {args.json_out}")
    else:
        print("\nMachine-readable JSON report:\n" + payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
