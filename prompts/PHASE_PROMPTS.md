# Phase Prompt Queue

Use the generic prompts in `APPENDIX_CODEX_PROMPTS.md`. Replace `[NN]` and `[NAME]` with the phase number/title below.

| Phase | Phase brief | Primary agent | Optional subagent |
|---|---|---|---|
| 00 | `PHASE_00_REPOSITORY_AND_DATA_AUDIT.md` | Main orchestrator | Dataset Auditor + NLP Researcher |
| 01 | `PHASE_01_PROJECT_FOUNDATION.md` | Main implementer | Code Reviewer after completion |
| 02 | `PHASE_02_DATA_PIPELINE.md` | Main implementer | Dataset Auditor for read-only review |
| 03 | `PHASE_03_BASELINE_QA.md` | Main implementer | NLP Researcher for model comparison |
| 04 | `PHASE_04_TEMPORAL_EXTRACTION.md` | Main implementer | NLP Researcher for parser comparison |
| 05 | `PHASE_05_TEMPORAL_REASONING.md` | Main implementer | Test Reviewer |
| 06 | `PHASE_06_CONSISTENCY_VERIFICATION.md` | Main implementer | Code Reviewer |
| 07 | `PHASE_07_ANSWERABILITY_ABSTENTION.md` | Main implementer | Test Reviewer |
| 08 | `PHASE_08_END_TO_END_INTEGRATION.md` | Main implementer | Code Reviewer |
| 09 | `PHASE_09_EVALUATION_AND_REPORTING.md` | Main implementer | NLP Researcher |
| 10 | `PHASE_10_FINAL_HANDOFF.md` | Main implementer | Code Reviewer |

Parallelize only independent research/review. Main agent remains the only writer/integration owner.
