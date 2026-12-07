output "budget_name" {
  description = "Name of the monthly cost budget."
  value       = module.budget.budget_name
}

output "budget_sns_topic_arn" {
  description = "ARN of the SNS topic that receives budget alerts."
  value       = module.budget.sns_topic_arn
}

output "require_costcenter_policy_arn" {
  description = "ARN of the IAM policy denying EC2 launches without a CostCenter tag."
  value       = module.tagging_policy.require_costcenter_policy_arn
}

output "ec2_launcher_role_arn" {
  description = "ARN of the project-owned role to assume when launching lab EC2 instances."
  value       = module.tagging_policy.launcher_role_arn
}
