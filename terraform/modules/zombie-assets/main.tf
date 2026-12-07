# Deliberately wasteful resources for the audit. Every one carries Project and
# CostCenter through the provider's default_tags, which is what lets the garbage
# collector and the tagging policy treat them as this project's.

locals {
  create = var.enabled ? 1 : 0
}

data "aws_vpc" "default" {
  count   = local.create
  default = true
}

data "aws_subnets" "default" {
  count = local.create

  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default[0].id]
  }
}

data "aws_subnet" "first" {
  count = local.create
  id    = sort(data.aws_subnets.default[0].ids)[0]
}

data "aws_ssm_parameter" "al2023" {
  count = local.create
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# Zombie 1: unattached EBS volumes. Billed per GB-month while attached to nothing.
resource "aws_ebs_volume" "unattached" {
  count = local.create * var.unattached_volume_count

  availability_zone = data.aws_subnet.first[0].availability_zone
  size              = var.unattached_volume_size_gb
  type              = "gp3"
  encrypted         = true

  tags = {
    Name    = "${var.name_prefix}-volume-${count.index + 1}"
    Purpose = "audit-zombie-unattached-volume"
  }
}

# Zombie 2: Elastic IPs that are not associated with anything. Public IPv4
# addresses are billed hourly whether or not they are in use.
resource "aws_eip" "unassociated" {
  count  = local.create * var.unassociated_eip_count
  domain = "vpc"

  tags = {
    Name    = "${var.name_prefix}-eip-${count.index + 1}"
    Purpose = "audit-zombie-unassociated-eip"
  }
}

# Zombie 3: an oversized instance doing nothing. It runs no workload, so CPU
# stays near zero, which is what Cost Explorer rightsizing and Compute Optimizer
# flag as an idle/over-provisioned instance.
resource "aws_instance" "idle_large" {
  count = local.create

  ami                         = data.aws_ssm_parameter.al2023[0].value
  instance_type               = var.idle_instance_type
  subnet_id                   = data.aws_subnet.first[0].id
  associate_public_ip_address = false

  # Security-critical settings are hardcoded, not variables.
  metadata_options {
    http_tokens   = "required" # IMDSv2 only
    http_endpoint = "enabled"
  }

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = 8
  }

  tags = {
    Name    = "${var.name_prefix}-idle-large"
    Purpose = "audit-zombie-idle-instance"
  }
}
