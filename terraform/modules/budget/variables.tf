variable "budget_name" {
  description = "Name of the AWS Budget. Also used to name the SNS topic."
  type        = string
  default     = "cost-detective-monthly"
}

variable "limit_amount" {
  description = "Monthly cost limit in USD. The brief's limit is 50."
  type        = number
  default     = 50

  validation {
    condition     = var.limit_amount > 0
    error_message = "limit_amount must be greater than 0."
  }
}

variable "alert_email" {
  description = "Email address subscribed to the SNS topic. AWS sends a confirmation email that must be accepted before alerts are delivered."
  type        = string

  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+[.][^@ ]+$", var.alert_email))
    error_message = "alert_email must be a valid email address."
  }
}

variable "project_tag_filter" {
  description = "When set, the budget only counts spend on resources whose Project tag equals this value, instead of the whole account. The Project tag must first be activated as a cost allocation tag in the Billing console (it can take up to 24 hours to take effect). Null means account-wide."
  type        = string
  default     = null
}
