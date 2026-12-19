# MCP Server Security Configuration

The MCP server uses the AWS SDK default credential provider chain. Run it with a dedicated,
least-privilege IAM role or profile. Do not use administrator credentials.

## Required resource allowlist

MCP resource reads are denied by default. Set `MCP_ALLOWED_RESOURCES` to a comma-separated
list of exact resource URIs that the connected client is permitted to read.

Example:

```bash
export AWS_REGION=us-east-1
export AWS_PROFILE=infrabuddy-readonly
export MCP_ALLOWED_RESOURCES="aws://ec2/vpcs,aws://ec2/subnets,aws://cloudwatch/metrics"
npm start
```

Only allow resources needed by the integration. The allowlist controls MCP URI access; IAM
permissions must independently restrict the underlying AWS API calls. Never grant write
permissions to the MCP role for this read-only server.

## Account guard

Optionally set `MCP_EXPECTED_ACCOUNT_ID` to a 12-digit AWS account ID. Startup verifies
STS caller identity and refuses to start if the active credentials resolve to a different
account.

```bash
export MCP_EXPECTED_ACCOUNT_ID=123456789012
```

## Audit events

Allowed and denied resource reads emit structured JSON events to stderr. Events contain the
resource URI and timestamp, not the returned AWS resource data.

## Limitations

The resource allowlist is a local process policy, not a substitute for IAM, workload identity,
host isolation, or transport-level authentication. Use a dedicated process and credentials per
tenant. Do not share one MCP process across mutually untrusted tenants.
