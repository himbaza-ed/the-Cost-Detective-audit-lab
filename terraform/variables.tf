variable "project_name" {
  description = "Project name, applied to every resource via the Project default tag."
  type        = string
  default     = "cost-detective-audit-lab"
}

variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
}

variable "cost_center" {
  description = "Cost center, applied to every resource via the CostCenter default tag."
  type        = string
}

variable "budget_alert_email" {
  description = "Email address that receives budget alerts via SNS. The subscription must be confirmed from the email AWS sends."
  type        = string
}

variable "budget_limit_usd" {
  description = "Monthly budget limit in USD."
  type        = number
  default     = 50
}

variable "manage_config_recorder" {
  description = "Create the AWS Config recorder the tagging rule needs. Must be set deliberately: false if the account already has a recorder in this region (AWS allows only one), true to create one (this project then owns the region's only recorder)."
  type        = bool
}

variable "launcher_trusted_principal_arns" {
  description = "ARNs of the IAM roles or users allowed to assume the EC2 launcher role (the principal used for the walkthrough)."
  type        = list(string)
}

variable "launcher_allowed_instance_types" {
  description = "EC2 instance types the launcher role may start."
  type        = list(string)
  default     = ["t3.micro", "t3.small", "t3.medium", "m5.large"]
}

variable "budget_filter_by_project" {
  description = "Restrict the budget to spend tagged Project = project_name instead of the whole account. Requires the Project tag to be activated as a cost allocation tag first (up to 24 hours)."
  type        = bool
  default     = false
}

variable "deploy_zombie_assets" {
  description = "Create the deliberately wasteful resources (unattached volumes, unassociated Elastic IPs, an idle large instance) for the audit. They cost real money while they exist."
  type        = bool
  default     = false
}
