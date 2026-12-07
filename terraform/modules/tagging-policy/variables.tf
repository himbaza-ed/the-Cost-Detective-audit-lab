variable "name_prefix" {
  description = "Prefix for the names of the Config rule, recorder, role and bucket."
  type        = string
  default     = "cost-detective"
}

variable "manage_config_recorder" {
  description = "Create the AWS Config recorder, delivery channel, S3 bucket and IAM role. AWS allows one recorder per region: set to false if the account already has one, otherwise creation fails. Without a recorder the rule never evaluates."
  type        = bool
}

variable "launcher_trusted_principal_arns" {
  description = "ARNs of the IAM roles or users allowed to assume the launcher role (for example the principal used for the walkthrough). No default, so the role cannot be left open to everyone in a shared account."
  type        = list(string)

  validation {
    condition     = length(var.launcher_trusted_principal_arns) > 0 && alltrue([for a in var.launcher_trusted_principal_arns : can(regex("^arn:aws:iam::[0-9]{12}:(role|user)/.+", a))])
    error_message = "Provide at least one IAM role or user ARN (arn:aws:iam::<account-id>:role/... or :user/...). Account root ARNs are not accepted."
  }
}

variable "launcher_allowed_instance_types" {
  description = "EC2 instance types the launcher role may start. Keeps the lab from launching expensive types by accident. The default covers small types plus one large type for the idle-instance demo."
  type        = list(string)
  default     = ["t3.micro", "t3.small", "t3.medium", "m5.large"]

  validation {
    condition     = length(var.launcher_allowed_instance_types) > 0
    error_message = "launcher_allowed_instance_types must contain at least one instance type."
  }

  validation {
    condition     = alltrue([for t in var.launcher_allowed_instance_types : can(regex("^(t3|t3a|t4g|m5|m6i|m7i)[.](nano|micro|small|medium|large|xlarge)$", t))])
    error_message = "Only the families t3, t3a, t4g, m5, m6i and m7i in sizes nano to xlarge are allowed for the launcher role. Larger or specialised types need a code change."
  }
}
