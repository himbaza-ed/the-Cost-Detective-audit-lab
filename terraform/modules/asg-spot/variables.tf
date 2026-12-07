variable "name_prefix" {
  description = "Prefix for the launch template, security group and ASG names."
  type        = string
  default     = "cost-detective-spot"
}

variable "instance_types" {
  description = "Instance types the ASG may use, in priority order. Several similar types give Spot more capacity pools to draw from, which lowers the chance of interruption."
  type        = list(string)
  default     = ["t3.micro", "t3a.micro", "t3.small", "t3a.small"]

  validation {
    condition     = length(var.instance_types) >= 2
    error_message = "Provide at least two instance types so Spot can diversify across capacity pools."
  }
}

variable "min_size" {
  description = "Minimum number of instances."
  type        = number
  default     = 1
}

variable "desired_capacity" {
  description = "Desired number of instances."
  type        = number
  default     = 3
}

variable "max_size" {
  description = "Maximum number of instances. Caps the worst-case cost of scaling out."
  type        = number
  default     = 4

  validation {
    condition     = var.max_size <= 10
    error_message = "max_size is capped at 10 to bound cost in a shared sandbox."
  }
}

variable "on_demand_base_capacity" {
  description = "Instances that are always On-Demand. The reliable floor of the fleet."
  type        = number
  default     = 1
}

variable "on_demand_percentage_above_base" {
  description = "Percentage of capacity above the base that is On-Demand. 0 means everything above the base is Spot."
  type        = number
  default     = 0

  validation {
    condition     = var.on_demand_percentage_above_base >= 0 && var.on_demand_percentage_above_base <= 100
    error_message = "on_demand_percentage_above_base must be between 0 and 100."
  }
}
