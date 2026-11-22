# Phase 08 — End-to-End Pipeline and CLI/Demo

**Prerequisites:** Phases 03–07 complete.

## Goal
Connect modules into one usable single-document QA workflow.

## Tasks
- Define pipeline service API.
- Validate request and document.
- Wire parser, evidence extraction, fact builder, interval engine, verifier, answerability, and decision policy.
- Add CLI input for one question and one document.
- Return readable and machine-readable JSON.
- Add sample fixtures for ANSWER, QUALIFIED_ANSWER (if enabled), and ABSTAIN.
- Optional UI only after CLI behavior is stable and owner approves the framework.

## Acceptance
- End-to-end command works from documented setup.
- All decision paths work.
- Answer evidence is traceable.
- Abstention reasons are understandable.
- No multi-document or web retrieval is performed.
