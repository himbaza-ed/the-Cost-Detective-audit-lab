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
