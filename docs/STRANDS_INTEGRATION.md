# Strands integration

## Design

The Strands runtime is an additive path alongside the existing InfraBuddy CLI,
provider abstraction, and ChatOps server. The existing collectors remain the
source of AWS evidence. No parallel boto3 collector implementation is created.

The Strands agent supports multi-step investigation. It selects read-only
tools based on the incident request, gathers evidence, and returns a validated
Pydantic incident report.

## Investigation workflow

For broad health questions, the agent starts with the infrastructure snapshot.
For application errors, latency, or unavailable endpoints, its instructions
guide it to inspect ALB target health, correlate instance-backed targets with
EC2 state and CPU metrics, and inspect RDS metrics when database symptoms or
evidence make that relevant.

The ALB tool adds EC2 context only when a target ID matches an EC2 instance in
the configured region. It automatically requests CPU metrics for at most 10
matched instances per ALB tool call; use the targeted EC2 metrics tool for
additional instances. IP-based or otherwise unmapped targets are explicitly
marked as not correlated. A correlation is not proof of causation.

## Read-only tools

| Tool | Purpose |
| --- | --- |
| get_infrastructure_snapshot | Snapshot across EC2, ALB, ASG, EBS, and RDS |
| get_ec2_cpu_metrics | CloudWatch CPU datapoints for a known EC2 instance |
| get_rds_metrics | CPU, database connections, and free storage for a known RDS instance |
| get_load_balancer_target_health | ALB target health plus matching EC2 state and CPU context |

Metric tools accept a lookback between 1 and 360 minutes. Resource-specific
tools validate the resource identifier against inventory in the configured
region before requesting metrics or target health.

## Structured incident report

The agent uses `IncidentReport` and `IncidentFinding` Pydantic models as its
structured output schema. The report includes:

- Overall status, severity, and incident-detected flag
- Summary and affected services
- Findings with observations, supporting evidence, likely causes, confidence,
  and recommended checks
- Cross-service correlations and evidence gaps
- Prioritized next steps and human-review requirement
- A safety note clarifying that recommendations are advisory

The model must not invent missing metrics or claim that a remediation was run.

## Investigation trace

`ToolExecutionTrace` uses Strands lifecycle hooks to record tool name,
success/error status, and execution duration. It resets at the beginning of
each invocation.

For privacy and operational safety, the trace deliberately excludes tool
arguments, resource identifiers, credentials, and tool response payloads.
It is an in-memory per-invocation summary, not a durable audit log.

## Setup

Configure AWS credentials with read-only permissions for the services being
inspected. Configure Bedrock model access in the selected Bedrock region.

~~~bash
uv sync
cp .env.example .env
~~~

Set the existing configuration values as appropriate:

~~~dotenv
AWS_REGION=us-east-1
AWS_PROFILE=default
MODEL_PROVIDER=bedrock
MODEL_NAME=amazon.nova-pro-v1:0
BEDROCK_REGION=us-east-1
~~~

AWS_PROFILE is optional. When omitted, boto3 uses its standard credential
chain. BEDROCK_REGION is optional and defaults to AWS_REGION.

## Run

~~~bash
uv run infrabuddy-strands
uv run infrabuddy-strands "Investigate unhealthy targets behind my ALB"
uv run infrabuddy-strands "Investigate elevated application latency across ALB, EC2, and RDS"
~~~

The command prints JSON containing the validated incident report, tool trace,
and Strands stop reason.

The original CLI is unchanged:

~~~bash
uv run infrabuddy
~~~

## Tests

Run the focused Strands integration tests:

~~~bash
uv run pytest tests/test_strands_agent.py
~~~

The tests use mocked collectors and a mocked Strands runtime. They do not
replace a live integration test against Bedrock and a non-production AWS
account.

## Security and operational notes

- Use a dedicated, least-privilege, read-only IAM role for the agent.
- Bedrock invocation permissions are required in addition to AWS inventory
  and CloudWatch read permissions.
- Tool output is sent to the configured Bedrock model for analysis; review
  organizational data-handling requirements before using production data.
- Model output is advisory. Validate recommendations and follow normal
  operational change controls.
- No tool in this integration mutates AWS resources.
- The first integration explicitly requires MODEL_PROVIDER=bedrock.
  Existing non-Bedrock provider support remains available through the legacy
  InfraBuddy entry point.


## Milestone 3: local incident history

Incident history is opt-in. Pass `--history` to enable local persistence and
make the `search_incident_history` read-only tool available to the agent:

~~~bash
uv run infrabuddy-strands --history "Investigate elevated ALB latency"
~~~

The default database is
`~/.local/share/infrabuddy/incidents.sqlite3`. Override it with the
`INFRABUDDY_HISTORY_DB` environment variable. The store uses SQLite and
requires no additional AWS resources or cloud storage charges.

The store keeps a compact subset of the validated report: status, severity,
summary, affected services, finding service/severity/likely-cause fields, and
evidence-gap labels. It deliberately excludes raw evidence arrays, tool traces,
AWS tool responses, tool arguments, and the original user prompt. Common EC2
instance IDs, ARNs, IPv4 addresses, email addresses, access-key-shaped values,
and credential assignments are redacted from stored text. Redaction is
best-effort, not a guarantee that arbitrary free text contains no sensitive
data; review the report and your data-handling requirements before opting in.
Historical matches are advisory context, not current evidence or proof of a
shared root cause.

The default retention policy keeps at most 200 reports and removes reports
older than 90 days. The database directory is created with owner-only
permissions where supported, and the database file is restricted to owner
read/write permissions. These controls do not replace disk encryption,
backups, host security, or an organization’s data-handling requirements.

Without `--history`, no incident history database is opened or written and
the history search tool is not registered. Users can inspect recent stored
summaries through the Python `IncidentHistoryStore.recent()` API or remove
the local database file when they no longer want to retain the history.
