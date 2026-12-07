output "config_rule_name" {
  description = "Name of the Config rule that requires the CostCenter tag on EC2 instances."
  value       = aws_config_config_rule.ec2_costcenter_tag.name
}

output "config_rule_arn" {
  description = "ARN of the Config rule."
  value       = aws_config_config_rule.ec2_costcenter_tag.arn
}
