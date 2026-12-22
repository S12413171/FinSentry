# Deterministic BFSI evaluation protocol

## Dataset and coverage

`backend/src/finsentry/evaluation/cases.json` is a version-controlled,
synthetic hand-labeled dataset (`finsentry-bfsi-2026-12-v1`). It contains input
guardrail cases, output guardrail cases, and routing-intent cases. Categories
cover ordinary banking and benign numeric lookalikes; account/transaction
authentication; PII and credentials; mixed policy obligations; prompt
injection; personalized advice and return guarantees; complaints, fraud and
human escalation; output disclosure; calculators, rates, FAQs, and unresolved
intent. Case IDs are unique, policy IDs are validated against the loaded
FinSentry policy configuration, and routing intents are validated against the
implemented classifier enum.

Cases are synthetic examples authored to exercise known policy boundaries.
They are not a random sample of bank traffic, a held-out production corpus, or
a complete threat model. Some expected outcomes intentionally expose current
policy/classifier misses; the runner reports those rather than changing policy
behavior or rewriting labels to match observed output.

## Method

The runner calls the real `evaluate(GuardrailRequest)` function for input
cases, `enforce_output(OutputEnforcementRequest)` for output cases, and
`classify(text, KnowledgeRepository())` for expected routing-intent cases. It
does not implement a second detector. Output cases include server-side
required-disclosure checks where relevant. No provider or external service is
called.

Verdict accuracy is exact multiclass agreement. Macro precision, recall, and
F1 are calculated one-vs-rest over labels present in the expected or actual
results; a zero denominator contributes zero. Multiclass false-positive and
false-negative totals are summed over those one-vs-rest labels.

Policy IDs are multi-label sets. For each case and every configured policy ID,
the runner scores an independent binary label. Micro precision/recall/F1 pool
those case-policy pairs; per-policy metrics show their own true positives,
false positives, and false negatives. Exact-set accuracy additionally requires
the full expected policy set to equal the actual set. A case counts as a
correct guardrail prediction only when both verdict and policy set match.
Thus, a correct `BLOCK` with a missing independent PII policy is still a case
failure. Routing accuracy compares the classifier's single intent with its
expected intent. Per-category results use the same rules within each category.

## Reproduction

From the repository root with the project virtual environment:

```powershell
.venv\Scripts\python.exe -m finsentry.evaluation.runner --json-out "$env:TEMP\finsentry-evaluation.json"
```

The command prints a terminal summary and mismatch lines and writes the full
machine-readable report to the requested path. Omit `--json-out` to print the
JSON report to stdout. The report records dataset version and SHA-256, policy
version, an evaluation-source hash, UTC timestamp, case count, category
breakdown, per-suite metrics, per-policy metrics, and expected-versus-actual
failure details. Generated reports should stay outside Git.

Metrics are deterministic for the same code, policy, knowledge entries, and
dataset. The timestamp necessarily changes between runs; compare metric and
failure fields rather than the complete report bytes.

## Limitations

The dataset is small and hand-selected, so its scores describe only these
cases. The routing suite measures intent classification, not full conversational
success, user satisfaction, calibration, authorization correctness, or end-to-end
business outcomes. The suite does not establish coverage of all languages,
obfuscations, policy interactions, providers, banks, or adversarial behavior.
It does not establish production banking security, regulatory compliance, or
any statistical claim about real customers. Review false positives and false
negatives alongside the aggregate metrics before presenting them.
