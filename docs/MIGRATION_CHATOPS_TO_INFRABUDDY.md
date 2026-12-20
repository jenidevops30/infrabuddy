# ChatOps to InfraBuddy Migration Plan

## Objective

Make InfraBuddy the canonical AWS infrastructure investigation platform and migrate the useful capabilities from `infrastructure-agent-chatops` without duplicating diagnosis engines or enabling unsafe remediation by default.

## Target architecture

```text
CLI / REST API / Slack
        |
Interface adapters
        |
Investigation Orchestrator
        |
Domain specialist routing
        |
Evidence collection + normalized evidence
        |
Structured diagnosis + response validation
        |
Read-only response (default)
        |
Policy gate -> durable approval -> remediation executor (future opt-in)
        |
Execution verification + immutable audit record
```

## Migration decisions

| ChatOps capability | Decision | Target |
|---|---|---|
| Specialist agents (EC2/OS, network, database, storage, serverless, observability) | Refactor and migrate | `agent/specialists/` behind one specialist interface |
| Orchestrator | Reuse concepts, not a second runtime | Extend InfraBuddy's existing investigation orchestration |
| Evidence collector | Reconcile and consolidate | Keep InfraBuddy's broader evidence pipeline as canonical; port only missing collectors and schemas |
| Diagnosis models and response validator | Consolidate | One strict diagnosis contract in InfraBuddy |
| Slack integration | Migrate | `chatops/slack/` as an interface adapter |
| MCP domains | Migrate selectively | `mcp/` with explicit tool contracts and per-tool permissions |
| Approval workflow | Redesign before migration | Durable state, authenticated actor, expiry, replay protection, atomic transitions |
| SSM session manager | Harden before migration | No model-generated shell; typed, allowlisted operations only |
| Remediation dispatcher | Replace unsafe parsing | Structured action IDs and validated parameters, never regex-parsed natural-language authorization |
| Sample fixtures | Migrate selectively | Preserve deterministic offline tests, clearly label sample evidence |

## Non-negotiable safety boundaries

1. Read-only investigation is the default execution mode.
2. The LLM may recommend an action but cannot authorize or directly execute it.
3. Remediation requests must use typed action schemas, validated resource identifiers, and an explicit policy decision.
4. Approval must bind to the exact action, parameters, target, requester, and expiry; approval is single-use.
5. Slack identity and request origin must be verified before accepting approval decisions.
6. Expired, rejected, duplicate, or replayed approvals must never dispatch an action.
7. SSM execution must use a fixed allowlist of operation templates; arbitrary shell strings are prohibited.
8. Every action must be audited and followed by independent post-action verification.
9. No AWS credentials, tokens, or sensitive outputs may be committed or exposed in logs.

## Phased implementation

### Phase 0 — Baseline and contracts
- Confirm InfraBuddy's current entrypoints, providers, evidence contract, dependencies, and CI.
- Inventory ChatOps runtime paths and identify duplicate/unused agent implementations.
- Define specialist, evidence, diagnosis, approval, and remediation interfaces.

### Phase 1 — Unified investigation architecture
- Introduce a specialist interface and registry.
- Route domain-specific investigations through the existing InfraBuddy evidence and diagnosis pipeline.
- Keep all specialists read-only.
- Add unit tests for routing, unavailable specialists, partial evidence, and schema validation.

### Phase 2 — Slack and MCP adapters
- Add Slack as an adapter over the same investigation service used by CLI/API.
- Migrate only MCP tools that have explicit schemas, ownership, and least-privilege permissions.
- Add adapter contract tests; do not fork the diagnosis engine.

### Phase 3 — Approval and remediation (disabled by default)
- Replace in-memory/timer-only approval state with a durable store and atomic transitions.
- Verify Slack actor identity and enforce approver authorization.
- Introduce typed remediation actions and fixed SSM command templates.
- Add replay, expiry, concurrency, target-binding, and audit tests.
- Keep execution behind an explicit feature flag and default it off.

### Phase 4 — Cutover
- Run offline/unit/integration/security tests and compare investigation outputs.
- Document configuration and deployment migration.
- Keep the source repository read-only during the transition; do not delete or archive it until parity and rollback are verified.

## Acceptance criteria

- One canonical orchestrator and one diagnosis contract.
- CLI, API, and Slack use the same investigation service.
- Specialists cannot bypass evidence collection or tool policy.
- Read-only mode is the default and is test-enforced.
- No arbitrary model-generated command can reach SSM.
- Approval decisions are authenticated, durable, atomic, target-bound, expiring, and single-use.
- CI passes, including security and regression tests.
- Migration and rollback instructions are documented.

## Initial source-review findings

- ChatOps `main.py` starts `OrchestratorAgent` for CLI, while the investigation service also instantiates `InfraBuddyAgent`; these are two reasoning paths that must be reconciled before porting specialists.
- ChatOps contains both `ApprovalEngine` (in-memory state) and `ApprovalHandler` with an `ApprovalStore`; the latter is the Slack path. They should not both be migrated as separate approval systems.
- `RemediationDispatcher` recognizes actions from natural-language descriptions, and `SSMSessionManager` exposes generic command execution. These are not safe migration candidates as-is.
- The specialist and MCP modules are candidates for selective migration, subject to call-graph and permission review.

## Scope of this branch

This branch establishes the migration contract and phased implementation plan. It does not enable AWS mutations, alter production infrastructure, merge changes to `main`, or delete the source repository.
