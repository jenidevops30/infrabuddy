# Deploying InfraBuddy on AWS Lambda + API Gateway

This guide covers AWS SAM, Terraform, and Docker/AWS CLI deployment options.

## Prerequisites

1. AWS CLI configured with an appropriate deployment role.
2. AWS SAM CLI, Terraform 1.5+, or Docker, depending on the method.
3. Amazon Bedrock model access for amazon.nova-pro-v1:0 in the target region.

## Method 1: Deploy with AWS SAM (Recommended)

```bash
sam build
sam deploy --guided
```

Provide a bearer token of at least 32 characters for ApiKey and optional Slack or Microsoft Teams credentials when prompted. SAM outputs the API, Slack, and Teams endpoint URLs.

## Method 2: Deploy Container Directly to ECR & Lambda via AWS CLI

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
aws ecr create-repository --repository-name infrabuddy --region us-east-1
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin ${ACCOUNT_ID}.dkr.ecr.us-east-1.amazonaws.com
docker build -t infrabuddy .
docker tag infrabuddy:latest ${ACCOUNT_ID}.dkr.ecr.us-east-1.amazonaws.com/infrabuddy:latest
docker push ${ACCOUNT_ID}.dkr.ecr.us-east-1.amazonaws.com/infrabuddy:latest
```

Create the Lambda function pointing to the ECR image with handler server.handler.

## Method 3: Deploy with Terraform

Terraform deploys a ZIP-based Python 3.12 Lambda package. Build it from the repository root before running Terraform:

```bash
bash scripts/build_lambda_zip.sh
terraform -chdir=terraform init
```

The script installs the project and chatops dependencies into a clean build directory and creates infrabuddy_lambda.zip at the repository root. Re-run it after changing application code or dependencies.

Export the required bearer token and optional ChatOps credentials before planning and applying:

```bash
export API_KEY="$(openssl rand -hex 32)"
export SLACK_BOT_TOKEN=""
export SLACK_SIGNING_SECRET=""
export MICROSOFT_APP_ID=""
export MICROSOFT_APP_PASSWORD=""

terraform -chdir=terraform plan \
  -var="api_key=$API_KEY" \
  -var="slack_bot_token=$SLACK_BOT_TOKEN" \
  -var="slack_signing_secret=$SLACK_SIGNING_SECRET" \
  -var="microsoft_app_id=$MICROSOFT_APP_ID" \
  -var="microsoft_app_password=$MICROSOFT_APP_PASSWORD"

terraform -chdir=terraform apply \
  -var="api_key=$API_KEY" \
  -var="slack_bot_token=$SLACK_BOT_TOKEN" \
  -var="slack_signing_secret=$SLACK_SIGNING_SECRET" \
  -var="microsoft_app_id=$MICROSOFT_APP_ID" \
  -var="microsoft_app_password=$MICROSOFT_APP_PASSWORD"
```

Terraform's sensitive flag redacts values from normal CLI output, but secrets can still be stored in state. Use a remote backend with encryption at rest, tightly scoped access, and state locking. Do not commit state files, plan files, or secret-bearing tfvars files.

The Terraform HTTP API uses the $default stage and matches SAM throttling: 25 requests/second with a burst limit of 50.

## Testing Your Live Deployment

```bash
curl https://<your-api-id>.execute-api.<region>.amazonaws.com/health
```

Expected response:

```json
{
  "status": "healthy",
  "service": "infrabuddy-chatops",
  "region": "<region>",
  "provider": "bedrock"
}
```
