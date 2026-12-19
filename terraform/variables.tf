variable "aws_region" {
  type        = string
  default     = "us-east-1"
  description = "AWS Region for deployment"
}

variable "app_name" {
  type        = string
  default     = "infrabuddy"
  description = "Application name prefix"
}

variable "model_provider" {
  type        = string
  default     = "bedrock"
  description = "LLM provider: bedrock or sample"
}

variable "model_name" {
  type        = string
  default     = "amazon.nova-pro-v1:0"
  description = "Bedrock Model ID"
}

variable "slack_bot_token" {
  type        = string
  default     = ""
  sensitive   = true
  description = "Slack Bot OAuth Token (xoxb-...)"
}

variable "slack_signing_secret" {
  type        = string
  default     = ""
  sensitive   = true
  description = "Slack Signing Secret"
}

variable "api_key" {
  type        = string
  sensitive   = true
  description = "Bearer token for protected API routes (minimum 32 characters)."

  validation {
    condition     = length(var.api_key) >= 32
    error_message = "api_key must be at least 32 characters long."
  }
}

variable "microsoft_app_id" {
  type        = string
  default     = ""
  description = "Microsoft Teams / Azure Bot application ID."
}

variable "microsoft_app_password" {
  type        = string
  default     = ""
  sensitive   = true
  description = "Microsoft Teams / Azure Bot application password."
}
