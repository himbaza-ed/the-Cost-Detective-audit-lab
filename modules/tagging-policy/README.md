# tagging-policy

Enforces the brief's tagging policy: every EC2 instance must carry a `CostCenter` tag. Implemented as an AWS Config rule.

## Why Config rules and not SCPs

The brief allows either. This module uses a Config rule because **Service Control Policies require access to the AWS Organizations management account**, which a user of a shared training sandbox does not normally have. A Config rule is created and managed entirely inside the sandbox account.

## What it creates

- `aws_config_config_rule`: managed rule `REQUIRED_TAGS` with `tag1Key = CostCenter`, scoped to `AWS::EC2::Instance`.
- When `manage_config_recorder = true` (default), the plumbing the rule needs to run:
  - Configuration recorder, restricted to `AWS::EC2::Instance` only, so Config's per-item charges stay minimal.
  - Delivery channel and an encrypted, public-access-blocked S3 bucket (TLS-only policy, `force_destroy` because the history is disposable).
  - IAM role using the AWS managed `AWS_ConfigRole` policy.

The tag key `CostCenter` is hardcoded on purpose: it is fixed by the brief and nobody should be able to point the rule at a different tag.

## Inputs

| Name | Description | Default |
|---|---|---|
| `name_prefix` | Prefix for rule, recorder, role and bucket names | `cost-detective` |
| `manage_config_recorder` | Create the recorder, delivery channel, bucket and role | `true` |

## Outputs

| Name | Description |
|---|---|
| `config_rule_name` | Config rule name |
| `config_rule_arn` | Config rule ARN |

## Limitation: this detects, it does not block

A Config rule is **detective**. It marks an untagged instance `NON_COMPLIANT` shortly after launch; it does not stop the launch. The brief says the policy "prevents launching" untagged instances, and only an SCP (or an IAM policy with a `aws:RequestTag/CostCenter` condition on `ec2:RunInstances`) can truly deny the API call. This module does not close that gap. Options if blocking is wanted:

- Attach an IAM policy to the sandbox users' roles denying `ec2:RunInstances` unless `aws:RequestTag/CostCenter` is present (needs IAM access, not Organizations).
- Add a Config remediation action (for example an SSM Automation that stops non-compliant instances).
- Use an SCP if management-account access becomes available.

## Recorder caveat for shared accounts

AWS allows **one configuration recorder per region**. If this account already has one, set `manage_config_recorder = false` and the rule will be created against the existing recorder. If the existing recorder does not record `AWS::EC2::Instance`, the rule will not evaluate.

Because the sandbox is shared, `REQUIRED_TAGS` also flags other people's untagged EC2 instances. It only reports; it changes nothing.

## Verifying (after an approved apply)

Launch a test instance without `CostCenter`, then check the rule's compliance in the Config console (or `aws configservice get-compliance-details-by-config-rule`). Evaluation can take a few minutes. Screenshots of the `NON_COMPLIANT` result are evidence for the audit.
