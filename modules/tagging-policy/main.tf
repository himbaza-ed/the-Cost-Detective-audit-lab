# The tag key is fixed by the brief and deliberately not a variable.
locals {
  required_tag_key = "CostCenter"
  recorder_name    = "${var.name_prefix}-recorder"
}

data "aws_caller_identity" "current" {}

# ---------------------------------------------------------------------------
# The rule. Flags any EC2 instance that does not carry a CostCenter tag.
# ---------------------------------------------------------------------------
resource "aws_config_config_rule" "ec2_costcenter_tag" {
  name        = "${var.name_prefix}-ec2-require-costcenter-tag"
  description = "EC2 instances must carry a CostCenter tag."

  source {
    owner             = "AWS"
    source_identifier = "REQUIRED_TAGS"
  }

  input_parameters = jsonencode({
    tag1Key = local.required_tag_key
  })

  scope {
    compliance_resource_types = ["AWS::EC2::Instance"]
  }

  depends_on = [aws_config_configuration_recorder_status.this]
}

# ---------------------------------------------------------------------------
# Recorder plumbing. Config rules only evaluate resources the recorder records.
# Only EC2 instances are recorded, to keep Config's per-item cost minimal.
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "config" {
  count = var.manage_config_recorder ? 1 : 0

  bucket        = "${var.name_prefix}-config-${data.aws_caller_identity.current.account_id}"
  force_destroy = true # lab account: configuration history is disposable
}

resource "aws_s3_bucket_public_access_block" "config" {
  count = var.manage_config_recorder ? 1 : 0

  bucket                  = aws_s3_bucket.config[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "config" {
  count = var.manage_config_recorder ? 1 : 0

  bucket = aws_s3_bucket.config[0].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

data "aws_iam_policy_document" "bucket" {
  count = var.manage_config_recorder ? 1 : 0

  statement {
    sid       = "AWSConfigAclCheck"
    actions   = ["s3:GetBucketAcl", "s3:ListBucket"]
    resources = [aws_s3_bucket.config[0].arn]

    principals {
      type        = "Service"
      identifiers = ["config.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }

  statement {
    sid       = "AWSConfigWrite"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.config[0].arn}/AWSLogs/${data.aws_caller_identity.current.account_id}/Config/*"]

    principals {
      type        = "Service"
      identifiers = ["config.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-acl"
      values   = ["bucket-owner-full-control"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }

  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.config[0].arn, "${aws_s3_bucket.config[0].arn}/*"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }

    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "config" {
  count = var.manage_config_recorder ? 1 : 0

  bucket     = aws_s3_bucket.config[0].id
  policy     = data.aws_iam_policy_document.bucket[0].json
  depends_on = [aws_s3_bucket_public_access_block.config]
}

data "aws_iam_policy_document" "assume" {
  count = var.manage_config_recorder ? 1 : 0

  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["config.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_iam_role" "config" {
  count = var.manage_config_recorder ? 1 : 0

  name               = "${var.name_prefix}-config-role"
  assume_role_policy = data.aws_iam_policy_document.assume[0].json
}

resource "aws_iam_role_policy_attachment" "config" {
  count = var.manage_config_recorder ? 1 : 0

  role       = aws_iam_role.config[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWS_ConfigRole"
}

resource "aws_config_configuration_recorder" "this" {
  count = var.manage_config_recorder ? 1 : 0

  name     = local.recorder_name
  role_arn = aws_iam_role.config[0].arn

  recording_group {
    all_supported  = false
    resource_types = ["AWS::EC2::Instance"]
  }
}

resource "aws_config_delivery_channel" "this" {
  count = var.manage_config_recorder ? 1 : 0

  name           = "${var.name_prefix}-channel"
  s3_bucket_name = aws_s3_bucket.config[0].bucket

  depends_on = [
    aws_config_configuration_recorder.this,
    aws_s3_bucket_policy.config,
  ]
}

resource "aws_config_configuration_recorder_status" "this" {
  count = var.manage_config_recorder ? 1 : 0

  name       = aws_config_configuration_recorder.this[0].name
  is_enabled = true

  depends_on = [aws_config_delivery_channel.this]
}

# ---------------------------------------------------------------------------
# Prevention. An IAM policy to attach to the roles/users that launch EC2.
# It is created here but attached nowhere: attach it deliberately, because in a
# shared account attaching it to the wrong principal blocks someone else's work.
# ---------------------------------------------------------------------------
data "aws_iam_policy_document" "require_costcenter" {
  statement {
    sid       = "DenyRunInstancesWithoutCostCenter"
    effect    = "Deny"
    actions   = ["ec2:RunInstances"]
    resources = ["arn:aws:ec2:*:*:instance/*"]

    condition {
      test     = "Null"
      variable = "aws:RequestTag/${local.required_tag_key}"
      values   = ["true"]
    }
  }

  statement {
    sid       = "DenyRemovingCostCenterTag"
    effect    = "Deny"
    actions   = ["ec2:DeleteTags"]
    resources = ["*"]

    condition {
      test     = "ForAnyValue:StringEquals"
      variable = "aws:TagKeys"
      values   = [local.required_tag_key]
    }
  }
}

resource "aws_iam_policy" "require_costcenter" {
  name        = "${var.name_prefix}-require-costcenter-tag"
  description = "Denies ec2:RunInstances without a CostCenter request tag and denies ec2:DeleteTags for the CostCenter key."
  policy      = data.aws_iam_policy_document.require_costcenter.json
}
