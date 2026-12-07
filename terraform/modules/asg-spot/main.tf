# A stateless web-style workload on an Auto Scaling Group that mixes On-Demand
# (a small reliable base) with Spot (everything above the base). This is the
# brief's cost-aware architecture.

data "aws_default_tags" "current" {}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# No inbound rules: the demo workload needs no ingress. Egress is open so the
# instances can reach package mirrors and SSM.
resource "aws_security_group" "workload" {
  name_prefix = "${var.name_prefix}-"
  description = "Spot/On-Demand demo workload: no inbound, all outbound."
  vpc_id      = data.aws_vpc.default.id

  egress {
    description = "All outbound"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_launch_template" "workload" {
  name_prefix   = "${var.name_prefix}-"
  image_id      = data.aws_ssm_parameter.al2023.value
  instance_type = var.instance_types[0]

  vpc_security_group_ids = [aws_security_group.workload.id]

  # Stateless: nothing is stored on the instance. It serves a static response
  # and can be terminated at any time, which is what makes Spot safe here.
  user_data = base64encode(<<-EOT
    #!/bin/bash
    mkdir -p /srv/www
    echo "ok" > /srv/www/index.html
    cd /srv/www && nohup python3 -m http.server 8080 >/var/log/web.log 2>&1 &
  EOT
  )

  # Security-critical settings are hardcoded, not variables.
  metadata_options {
    http_tokens   = "required" # IMDSv2 only
    http_endpoint = "enabled"
  }

  block_device_mappings {
    device_name = "/dev/xvda"

    ebs {
      volume_size           = 8
      volume_type           = "gp3"
      encrypted             = true
      delete_on_termination = true
    }
  }

  # An ASG launches through its service-linked role, so the IAM deny policy in
  # tagging-policy does not apply to it. The tag requirement is therefore met
  # here, at launch: every instance and volume carries the project's tags.
  tag_specifications {
    resource_type = "instance"
    tags          = data.aws_default_tags.current.tags
  }

  tag_specifications {
    resource_type = "volume"
    tags          = data.aws_default_tags.current.tags
  }
}

resource "aws_autoscaling_group" "workload" {
  name_prefix         = "${var.name_prefix}-"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.desired_capacity
  vpc_zone_identifier = data.aws_subnets.default.ids

  # Replace Spot instances proactively when AWS signals elevated interruption risk.
  capacity_rebalance = true

  health_check_type         = "EC2"
  health_check_grace_period = 120

  mixed_instances_policy {
    instances_distribution {
      on_demand_base_capacity                  = var.on_demand_base_capacity
      on_demand_percentage_above_base_capacity = var.on_demand_percentage_above_base

      # Pick the Spot pools with the best balance of low price and low
      # interruption likelihood.
      spot_allocation_strategy = "price-capacity-optimized"
    }

    launch_template {
      launch_template_specification {
        launch_template_id = aws_launch_template.workload.id
        version            = aws_launch_template.workload.latest_version
      }

      dynamic "override" {
        for_each = var.instance_types

        content {
          instance_type = override.value
        }
      }
    }
  }

  # Tag the ASG itself and propagate the tags to the instances it launches.
  dynamic "tag" {
    for_each = data.aws_default_tags.current.tags

    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }

  lifecycle {
    create_before_destroy = true

    precondition {
      condition     = var.min_size <= var.desired_capacity && var.desired_capacity <= var.max_size
      error_message = "Require min_size <= desired_capacity <= max_size."
    }

    precondition {
      condition     = var.on_demand_base_capacity <= var.max_size
      error_message = "on_demand_base_capacity cannot exceed max_size."
    }
  }
}

# Scale out on CPU so the Spot portion does the elastic work.
resource "aws_autoscaling_policy" "cpu_target" {
  name                   = "${var.name_prefix}-cpu-target-60"
  autoscaling_group_name = aws_autoscaling_group.workload.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }

    target_value = 60
  }
}
