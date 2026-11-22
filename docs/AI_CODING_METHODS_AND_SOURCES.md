# AI Coding Methodology and Source Register

## Selected workflow

This project uses a lightweight Spec-Driven Development lifecycle:

1. Specify product outcomes and constraints (`PRD.md`).
2. Plan architecture and milestones (`ARCHITECTURE.md`, `IMPLEMENTATION_ROADMAP.md`).
3. Break work into phase briefs and acceptance criteria (`phases/`).
4. Implement one approved phase at a time.
5. Verify with tests and evaluation.
6. Converge: review findings, fix failures, update status/decisions/build log.

This follows the core Spec Kit sequence: Specify → Plan → Tasks → Implement → Converge. Full adoption of the Spec Kit CLI is optional; the project uses compatible Markdown artifacts to avoid adding unnecessary tooling.

## Why this is efficient for Codex

- Persistent, concise repository instructions reduce repeated explanations.
- Detailed PRD/plan/phase files keep the always-loaded instruction file small.
- Milestone acceptance criteria prevent scope drift.
- One main writer avoids conflicting edits.
- Narrow subagents are reserved for independent audits/reviews.
- Test and evaluation evidence is required at every gate.
- Build/status/decision logs make sessions resumable.

OpenAI's Codex long-horizon workflow recommends durable Markdown memory for the specification, plan, execution instructions, and status; small milestones; and verification at each milestone. Codex's iterative workflow recipe also recommends phase files, acceptance criteria, explicit boundaries, and phase context records.

## TDD and ML-specific testing

Apply red-green-refactor to deterministic temporal logic, schema validation, offsets, and decision rules. For learned models, isolate data preparation and serving code, test infrastructure independently, use small fixtures for unit tests, and run expensive model evaluation at designated milestones.

Google's Rules of Machine Learning emphasizes reliable end-to-end pipelines, metrics, simple baselines, and testing infrastructure independently from the model. Hugging Face's evaluation guidance emphasizes correct train/validation/test separation and choosing metrics suited to class balance and task. pytest recommends a clear test layout separated from application code.

## Source register

1. OpenAI, **Iterating Development Workflows with Codex**  
   https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex  
   Used for AGENTS.md, goals/plans/prompts, phase files, acceptance criteria, human gating, phase context, and audit trail.

2. OpenAI, **Run long horizon tasks with Codex**  
   https://developers.openai.com/blog/run-long-horizon-tasks-with-codex  
   Used for durable project memory, spec/plan/implement/status file roles, small milestones, and verification at every milestone.

3. OpenAI, **Custom instructions with AGENTS.md**  
   https://learn.chatgpt.com/docs/agent-configuration/agents-md  
   Used for persistent repository instructions and keeping the instruction file concise.

4. OpenAI, **Codex Subagents**  
   https://learn.chatgpt.com/docs/agent-configuration/subagents  
   Used for custom agent TOML location/schema, narrow agent roles, concurrency settings, token-cost trade-off, and inherited parent permissions.

5. GitHub, **Spec Kit**  
   https://github.github.com/spec-kit/  
   Used for the Specify → Plan → Tasks → Implement → Converge process.

6. Google, **Rules of Machine Learning**  
   https://developers.google.com/machine-learning/guides/rules-of-ml  
   Used for simple baselines, reliable pipelines, metrics, and independent infrastructure testing.

7. Hugging Face, **Considerations for model evaluation**  
   https://huggingface.co/docs/evaluate/considerations  
   Used for split discipline, imbalance-aware metrics, and evaluation design.

8. pytest, **Good integration practices**  
   https://pytest.org/en/stable/explanation/goodpractices.html  
   Used for test directory/layout guidance.

## Notes
- Official Codex documentation and features can change. Recheck the current docs before relying on advanced configuration.
- Agent definitions in `.codex/agents/` are optional. If custom agents are unavailable in a user's Codex client/version, use the role prompts in `APPENDIX_CODEX_PROMPTS.md`.
- The parent session's permission/sandbox configuration governs subagents; custom instructions do not create an isolated security boundary.
