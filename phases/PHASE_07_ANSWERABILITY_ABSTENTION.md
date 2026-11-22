# Phase 07 — Answerability and Evidence-Based Abstention

**Prerequisites:** Phases 03, 05, and 06 complete.

## Goal
Decide whether the supplied document contains sufficient evidence for the requested temporal constraint.

## Tasks
- Derive labels from audited dataset conventions.
- Build transparent answerability baseline.
- Combine evidence support, temporal match, conflict status, and calibrated score.
- Tune threshold on dev only.
- Implement decision/reason-code policy.
- Generate explanations grounded in actual evidence coverage.
- Evaluate coverage-risk trade-off.

## Acceptance
- Out-of-interval evidence cannot produce ANSWER.
- Missing time evidence triggers abstention according to policy.
- Unresolved conflicts abstain.
- Too-coarse evidence follows the approved granularity policy.
- Abstention precision/recall, answerability F1, coverage, selective risk, and risk-coverage curve are reported.
