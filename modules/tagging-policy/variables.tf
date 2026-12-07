variable "name_prefix" {
  description = "Prefix for the names of the Config rule, recorder, role and bucket."
  type        = string
  default     = "cost-detective"
}

variable "manage_config_recorder" {
  description = "Create the AWS Config recorder, delivery channel, S3 bucket and IAM role. AWS allows one recorder per region: set to false if the account already has one, otherwise creation fails. Without a recorder the rule never evaluates."
  type        = bool
  default     = true
}
