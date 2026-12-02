# InfraBuddy

An AI-powered DevOps sidekick for AWS — collects live infrastructure evidence from EC2, ALB, ASG, RDS, and CloudWatch, then uses Amazon Bedrock (**Amazon Nova**) to diagnose issues and recommend safe remediation steps.

![InfraBuddy Diagnosis in Action](docs/infrabuddy_terminal_run.jpg)

## Overview

The repository contains the code for an agent that can interact with AWS resources, support infrastructure automation tasks, and help developers and operators work more efficiently in cloud-native environments.

## How We Use the Agent

This agent is used as part of an AWS operations workflow to:

- review AWS resource state and operational issues
- suggest safe remediation steps and automation actions
- help generate infrastructure changes and deployment guidance
- support troubleshooting for incidents, rollout issues, and environment drift
- accelerate developer and DevOps decision making with context-aware AWS recommendations

I also use Jev as part of the broader workflow to help validate environment assumptions, support operational checks, and complement the agent with additional hands-on review and execution patterns.

## Related Projects & References

This project shares conceptual similarities with the [EKS Troubleshooting Agentic AI ChatOps](https://github.com/aws-solutions-library-samples/eks-troubleshooting-agentic-ai-chatops) solution from AWS Solutions Library, which provides:

- Agentic AI workflow for Kubernetes troubleshooting using Strands Agent framework
- Integration with EKS MCP server for real-time cluster interaction
- Amazon Bedrock for AI model orchestration
- S3 Vectors for knowledge base of historical troubleshooting cases
- Slack-based ChatOps interface for team collaboration

While the EKS troubleshooting agent focuses specifically on Kubernetes cluster issues, this AWS AI DevOps Agent provides broader infrastructure analysis across multiple AWS services (EC2, ALB, ASG, EBS, RDS) with similar LLM-powered analysis capabilities.

## Project Structure

```
infrabuddy/
├── agent/            # Evidence processing, prompts, LLM providers (NVIDIA NIM / Sample)
├── aws/              # AWS clients and collectors (EC2, ALB, ASG, RDS, CloudWatch, EBS)
├── chatops/          # Slack Bolt & Microsoft Teams Bot Framework integration
│   ├── slack/        # Slack app handlers and /slack router
│   └── teams/        # Teams bot handler and /teams router
├── tests/            # Test suite (pytest + pytest-asyncio + moto)
├── mcp-server/       # Model Context Protocol (MCP) server integration
├── docs/             # Technical guides and implementation plans
├── main.py           # CLI diagnosis entry point
├── server.py         # Unified FastAPI ChatOps server
├── pyproject.toml    # Project dependencies and tool configurations
├── .env.example      # Environment variables template
├── ARCHITECTURE.md   # Architectural design documentation
└── WORKFLOW.md       # Operational workflow documentation
```

## Features

- AWS-aware automation workflows
- AI-assisted operational guidance
- DevOps task support for deployments and troubleshooting
- Extensible architecture for integrating additional services and tools
- Ready for local development and cloud deployment
- Foundation for extension to EKS-specific troubleshooting (see Extension Opportunities below)

## Tech Stack

- Python 3.14+ agent runtime
- AWS SDK / Boto3 / AWS services integration
- LLM orchestration via OpenAI-compatible API (NVIDIA NIM)
- CI/CD-friendly project layout

## Getting Started

1. Clone the repository
2. Create and activate a virtual environment
3. Install dependencies
4. Configure AWS credentials and environment variables
5. Run the application or test suite

Example:

```bash
git clone https://github.com/<your-username>/infrabuddy.git
cd infrabuddy
uv sync
```

## Configuration

Set up the required environment variables for AWS access and model integration:

```bash
# AWS credentials & region (standard boto3 credential chain)
export AWS_REGION=us-east-1
export AWS_PROFILE=default  # or set AWS_ACCESS_KEY_ID & AWS_SECRET_ACCESS_KEY

# Model provider (AWS Bedrock using Amazon Nova)
export MODEL_PROVIDER=bedrock
export MODEL_NAME=amazon.nova-pro-v1:0
# export MODEL_NAME=amazon.nova-lite-v1:0  # lighter alternative
```

## Usage

Run the project locally or integrate it into your DevOps workflow.

```bash
uv run python main.py
# or after installing the package
uv run infrabuddy
```

## Strands-powered troubleshooting (new)

InfraBuddy now includes an additive Strands Agents runtime that reuses the
existing AWS collectors. Its initial tools are read-only and cover the
infrastructure snapshot, EC2 CPU metrics, RDS metrics, and ALB target health.
The original CLI and provider abstraction remain available.

Install and run the Strands entry point:

~~~bash
uv sync
uv run infrabuddy-strands
uv run infrabuddy-strands "Investigate unhealthy targets behind my ALB"
~~~

The initial Strands runtime uses Amazon Bedrock. Configure AWS credentials,
read-only AWS permissions, Bedrock model access, and the existing
MODEL_PROVIDER=bedrock / MODEL_NAME settings first.

See [Strands integration details](docs/STRANDS_INTEGRATION.md) for setup,
available tools, and security notes.

## Strands-powered troubleshooting

InfraBuddy includes a Strands Agents runtime that reuses the existing AWS
collectors for multi-step, read-only investigation. It correlates ALB target
health with matching EC2 instance state and CPU metrics, inspects RDS metrics
when relevant, and returns a validated incident report with evidence gaps and
recommended next checks. A privacy-conscious tool trace records tool names,
outcomes, and duration without storing tool arguments or response payloads.

~~~bash
uv sync
uv run infrabuddy-strands
uv run infrabuddy-strands "Investigate elevated application latency across ALB, EC2, and RDS"
uv run pytest tests/test_strands_agent.py
~~~

See [Strands integration details](docs/STRANDS_INTEGRATION.md) for architecture,
setup, tools, report schema, trace behavior, and security notes.

### Local incident history (opt-in)

Enable local history when you want InfraBuddy to compare an investigation
with earlier sanitized reports:

~~~bash
uv run infrabuddy-strands --history "Investigate elevated ALB latency"
~~~

History uses SQLite on the local machine; it does not require S3 or other AWS
storage. It stores sanitized report summaries only, with a default limit of
200 records and 90-day retention. Without `--history`, nothing is persisted.
See the [history and privacy notes](docs/STRANDS_INTEGRATION.md#milestone-3-local-incident-history).

## Testing

Use the project test suite to verify behavior before deployment:

```bash
pytest
```

## Deployment

This project is designed to be deployed in AWS environments with infrastructure automation and operational monitoring in mind. Adjust deployment configuration to fit your environment, security requirements, and team workflows.

## ChatOps Integration (Slack & Microsoft Teams)

InfraBuddy includes a built-in ChatOps interface supporting both Slack and Microsoft Teams via FastAPI and Bot Framework / Bolt.

### 1. Installation
Install with ChatOps optional dependencies:
```bash
uv sync --extra chatops
```

### 2. Configure ChatOps Variables
Copy `.env.example` to `.env` and set:
- **Slack**: `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET` (and `SLACK_APP_TOKEN` for Socket Mode)
- **Teams**: `MICROSOFT_APP_ID`, `MICROSOFT_APP_PASSWORD`

### 3. Start the ChatOps Server
```bash
uv run uvicorn server:app --host 0.0.0.0 --port 8000 --reload
# or using console script
uv run infrabuddy-server
```

Endpoints available:
- `GET /health` — Health check
- `POST /slack/events` — Slack Webhook / Interactivity endpoint
- `POST /teams/messages` — Microsoft Teams Messaging endpoint

### 4. Bot Commands
- `/infrabuddy analyze [service]` (Slack) or `@InfraBuddy analyze [service]` (Teams)
- `/infrabuddy status` or `@InfraBuddy status`
- `/infrabuddy help` or `@InfraBuddy help`

## Extension Opportunities

Based on the EKS Troubleshooting Agentic AI ChatOps reference architecture, this project could be extended to include:

1. **EKS-specific analysis**: Add modules for EKS cluster, node group, and workload inspection
2. **MCP server integration**: Connect to EKS MCP server for real-time kubectl command execution
3. **Knowledge base**: Implement S3 Vectors or similar for storing historical analysis patterns
4. **Multi-model orchestration**: Use different models for different tasks (analysis vs. embeddings)
6. **Agentic workflow**: Implement specialized agents for different AWS service domains

See `ARCHITECTURE.md` and `WORKFLOW.md` for detailed technical documentation.

## License

This project is provided as-is for development and experimentation. Add your preferred license if you plan to distribute it.

## Contributing

Contributions are welcome. Please keep changes focused, add tests where appropriate, and document any new configuration or operational requirements.
