# Strands integration

## Design

The Strands runtime is an additive path alongside the existing InfraBuddy CLI,
provider abstraction, and ChatOps server. The existing collectors remain the
source of AWS evidence:

- EC2 inventory and CloudWatch CPU metrics
- ALB target-group and target-health inspection
- RDS inventory and CloudWatch CPU, connection, and free-storage metrics
- The existing combined infrastructure health snapshot (EC2, ALB, ASG, EBS, RDS)

The new Strands tools call these collectors rather than creating parallel
boto3 implementations. All tools in this first integration are read-only.
No restart, modification, deployment, or remediation-execution tool is exposed.

The initial Strands runtime uses Amazon Bedrock. The existing legacy LLM
provider abstraction remains in place; NVIDIA and sample-provider users can
continue to use the legacy entry point.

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
uv run infrabuddy-strands "Check CPU and storage indicators for my RDS instance"
~~~

The original CLI is unchanged:

~~~bash
uv run infrabuddy
~~~

## Available tools

| Tool | Purpose |
| --- | --- |
| get_infrastructure_snapshot | Read-only snapshot across EC2, ALB, ASG, EBS, and RDS |
| get_ec2_cpu_metrics | CloudWatch CPU datapoints for a known EC2 instance |
| get_rds_metrics | CPU, database connections, and free storage for a known RDS instance |
| get_load_balancer_target_health | ALB target groups and target health |

The metric tools accept a lookback between 1 and 360 minutes. Resource-specific
tools validate the resource identifier against inventory in the configured
region before requesting its metrics or target health.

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
