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
