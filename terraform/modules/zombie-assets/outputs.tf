output "unattached_volume_ids" {
  description = "IDs of the unattached EBS volumes (empty when disabled)."
  value       = aws_ebs_volume.unattached[*].id
}

output "unassociated_eip_allocation_ids" {
  description = "Allocation IDs of the unassociated Elastic IPs (empty when disabled)."
  value       = aws_eip.unassociated[*].id
}

output "idle_instance_id" {
  description = "ID of the idle large EC2 instance (null when disabled)."
  value       = one(aws_instance.idle_large[*].id)
}
