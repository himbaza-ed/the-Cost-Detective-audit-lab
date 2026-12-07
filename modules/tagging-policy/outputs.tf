output "config_rule_name" {
  description = "Name of the Config rule that requires the CostCenter tag on EC2 instances."
  value       = aws_config_config_rule.ec2_costcenter_tag.name
}

output "config_rule_arn" {
  description = "ARN of the Config rule."
  value       = aws_config_config_rule.ec2_costcenter_tag.arn
}

output "require_costcenter_policy_arn" {
  description = "ARN of the IAM policy that denies launching EC2 without a CostCenter tag. Attach it to the roles or users that launch instances."
  value       = aws_iam_policy.require_costcenter.arn
}

output "launcher_role_arn" {
  description = "ARN of the project-owned role for launching lab EC2 instances. It has the CostCenter deny policy attached."
  value       = aws_iam_role.launcher.arn
}
