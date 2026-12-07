variable "enabled" {
  description = "Create the deliberately wasteful resources. Off by default: they cost real money while they exist. Turn on for the audit walkthrough, then destroy."
  type        = bool
  default     = false
}

variable "name_prefix" {
  description = "Prefix for resource Name tags."
  type        = string
  default     = "cost-detective-zombie"
}

variable "unattached_volume_count" {
  description = "Number of unattached EBS volumes to create."
  type        = number
  default     = 2

  validation {
    condition     = var.unattached_volume_count >= 0 && var.unattached_volume_count <= 5
    error_message = "unattached_volume_count must be between 0 and 5."
  }
}

variable "unattached_volume_size_gb" {
  description = "Size of each unattached EBS volume in GiB. Kept small: the audit only needs them to exist."
  type        = number
  default     = 8

  validation {
    condition     = var.unattached_volume_size_gb >= 1 && var.unattached_volume_size_gb <= 20
    error_message = "unattached_volume_size_gb must be between 1 and 20 so the demo stays cheap."
  }
}

variable "unassociated_eip_count" {
  description = "Number of unassociated Elastic IPs to allocate."
  type        = number
  default     = 2

  validation {
    condition     = var.unassociated_eip_count >= 0 && var.unassociated_eip_count <= 5
    error_message = "unassociated_eip_count must be between 0 and 5."
  }
}

variable "idle_instance_type" {
  description = "Instance type of the idle 'large' EC2 instance. Large enough to be a visible finding, small enough to be cheap for a short demo."
  type        = string
  default     = "m5.large"
}
