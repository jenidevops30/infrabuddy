# ChatOps to InfraBuddy Platform Migration

## Objective

Evolve InfraBuddy into the canonical AWS infrastructure operations platform by integrating the advanced orchestration, specialist-agent, ChatOps, and MCP capabilities from infrastructure-agent-chatops. This is a capability-preserving migration, not a rewrite that reduces ChatOps to a few specialist modules.

**Architecture assessment:** Infrastructure Agent ChatOps currently has the broader application architecture: multi-agent orchestration, domain specialists, REST API/dashboard, Slack Socket Mode, MCP server modes, approval workflow, and SSM execution components. InfraBuddy contributes a stronger evidence-first diagnosis foundation and multi-provider design. The target combines both strengths under the InfraBuddy product identity.

## Migration decisions

| Capability | Decision | Target |
|---|---|---|
| Multi-agent orchestrator | Migrate and refactor | Single orchestration runtime in InfraBuddy |
| EC2/OS, network, database, storage, serverless, observability specialists | Migrate | Common specialist interface and registry |
| InfraBuddy evidence pipeline | Preserve and expand | Canonical evidence collection, provenance, freshness, partial-failure semantics |
| Diagnosis and response validation | Consolidate | One structured diagnosis contract |
| REST API/dashboard and CLI | Preserve and integrate | Shared investigation service |
| Slack integration | Migrate | Adapter over the shared investigation service |
| MCP registry and domains | Migrate selectively | Explicit schemas, allowlists, and least-privilege permissions |
| Approval workflow | Redesign before enabling | Durable state, authenticated actor, expiry, replay protection, atomic transitions |
| SSM execution and remediation dispatcher | Harden and replace unsafe paths | Typed allowlisted operations; no arbitrary model-generated shell |

## Target architecture

CLI / REST API + Dashboard / Slack / MCP

-> Interface adapters

-> Unified investigation orchestrator

-> Intent classification and domain specialist routing

-> Tool policy and MCP gateway

-> Canonical evidence collection and normalized provenance

-> Diagnosis engine and response validator

-> Findings, recommendations, and runbooks

-> Read-only response by default

-> Policy gate -> durable human approval -> typed remediation executor (future opt-in)

-> Post-action verification and audit record

## Phased implementation

### Phase 0 — Architecture and runtime baseline
- Map every entrypoint and runtime call path in both repositories.
- Identify which ChatOps orchestrator and agent path is used by CLI, API, and Slack.
- Inventory specialist tools, MCP servers, dependencies, configuration, and tests.
- Define common contracts for orchestrator, specialist, evidence, diagnosis, tools, approvals, and actions.

### Phase 1 — Bring advanced orchestration into InfraBuddy
- Migrate/refactor the ChatOps orchestrator into InfraBuddy as the single orchestration runtime.
- Add a specialist registry and common specialist interface.
- Migrate specialist agents while keeping their tools read-only.
- Route every specialist through the canonical evidence pipeline and structured diagnosis validator.
- Remove duplicate reasoning paths only after call-path tests demonstrate parity.

### Phase 2 — Evidence and MCP integration
- Expand InfraBuddy evidence collection for specialist-specific needs.
- Standardize evidence schemas, provenance, timestamps, collection status, and partial-failure semantics.
- Migrate MCP registry and servers with per-tool schemas, allowlists, timeouts, and least-privilege permissions.
- Ensure specialists cannot bypass tool policy or call unregistered tools.

### Phase 3 — Unified interfaces
- Integrate CLI, REST API/dashboard, and Slack with the same investigation service.
- Preserve request context and incident correlation across interfaces.
- Add contract tests so interfaces return consistent normalized diagnosis semantics.
- Ensure MCP is an explicit tool interface, not a second hidden reasoning runtime.

### Phase 4 — Approval and remediation hardening (disabled by default)
- Replace in-memory/timer-only approval state with durable storage and atomic transitions.
- Verify Slack actor identity and enforce approver authorization.
- Bind approval to the exact action payload, target, expiry, requester, and policy version.
- Introduce typed remediation actions and fixed SSM command templates.
- Add replay, expiry, concurrency, target-binding, idempotency, audit, and post-action verification tests.
- Keep execution behind an explicit feature flag and default it off.

### Phase 5 — Validation and cutover
- Run offline, unit, integration, security, and regression tests.
- Compare investigation output and evidence coverage against both implementations.
- Validate API, CLI, Slack, and MCP workflows in a non-production environment.
- Document configuration, deployment, rollback, and operational runbooks.
- Keep the source repository read-only until parity and rollback are verified; do not delete or archive it prematurely.

## Non-negotiable security boundaries

1. Read-only investigation is the default.
2. The LLM may classify, investigate, and recommend; it cannot authorize or directly execute mutations.
3. Every tool has an explicit schema, permission tier, target validation, and audit event.
4. Remediation uses typed action schemas, validated resource identifiers, and policy evaluation.
5. Approval binds to the exact action, parameters, target, requester, and expiry; approval is single-use.
6. Slack identity and request origin are verified before accepting approval decisions.
7. Expired, rejected, duplicate, or replayed approvals never dispatch actions.
8. SSM execution uses fixed allowlisted operation templates; arbitrary shell strings are prohibited.
9. Every action is audited and followed by independent post-action verification.
10. Credentials, tokens, and sensitive outputs must not be committed or exposed in logs.

## Initial source-review findings

- ChatOps main.py starts OrchestratorAgent for CLI, while investigation_service.py also instantiates InfraBuddyAgent. These are two reasoning paths that must be mapped and consolidated.
- ChatOps specialist agents and its broader interface/MCP structure are core capabilities to preserve and migrate, not discard.
- ChatOps contains both ApprovalEngine (in-memory state) and ApprovalHandler with ApprovalStore; the Slack path uses the latter. They should not both be migrated as separate approval systems.
- RemediationDispatcher recognizes actions from natural-language descriptions, and SSMSessionManager exposes generic command execution. These are not safe migration candidates as-is.
- The source review has not established live AWS end-to-end behavior or production-grade approval guarantees. Mock-based tests do not prove those properties.

## Acceptance criteria

- InfraBuddy contains the broader ChatOps platform capabilities, not just a subset of specialists.
- One canonical orchestrator and one diagnosis contract.
- CLI, API/dashboard, Slack, and MCP use a coherent shared service and policy model.
- Domain specialists are modular, testable, and cannot bypass evidence or tool policy.
- Evidence includes provenance, freshness, collection status, and partial-failure details.
- Read-only mode is the default and is enforced by tests.
- No arbitrary model-generated command can reach SSM.
- Approval decisions are authenticated, durable, atomic, target-bound, expiring, idempotent, and single-use.
- CI and security checks pass; production readiness is not claimed without integration evidence.
- Migration and rollback instructions are documented.

## Scope

This branch establishes the revised platform migration architecture and plan. It does not enable AWS mutations, alter production infrastructure, merge changes to main, or delete the source repository. Application-code migration and test execution remain subsequent work.