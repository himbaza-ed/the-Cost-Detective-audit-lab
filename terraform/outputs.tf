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

output "zombie_volume_ids" {
  description = "IDs of the unattached EBS volumes created for the audit (empty unless deploy_zombie_assets = true)."
  value       = module.zombie_assets.unattached_volume_ids
}

output "zombie_eip_allocation_ids" {
  description = "Allocation IDs of the unassociated Elastic IPs created for the audit."
  value       = module.zombie_assets.unassociated_eip_allocation_ids
}

output "zombie_idle_instance_id" {
  description = "ID of the idle large EC2 instance created for the audit (null unless deploy_zombie_assets = true)."
  value       = module.zombie_assets.idle_instance_id
}

output "asg_name" {
  description = "Name of the On-Demand plus Spot Auto Scaling Group."
  value       = module.asg_spot.autoscaling_group_name
}
