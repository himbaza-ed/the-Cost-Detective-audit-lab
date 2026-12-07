# tagging-policy

Enforces the brief's tagging policy: EC2 instances must carry a `CostCenter` tag. It does this with two layers that work together:

- **IAM prevents.** A deny policy stops `ec2:RunInstances` when no `CostCenter` tag is supplied, and stops the tag being removed.
- **Config detects.** A Config rule flags any instance that is untagged anyway.

Neither is the whole answer alone. IAM only binds the principals it is attached to; Config sees every instance in the account but only after launch. Together they cover both.

## What it creates

### Prevention: `aws_iam_policy.require_costcenter` and the launcher role

| Statement | Effect |
|---|---|
| `DenyRunInstancesWithoutCostCenter` | Denies `ec2:RunInstances` on `instance/*` when `aws:RequestTag/CostCenter` is absent (`Null` condition) |
| `DenyRunInstancesWithEmptyCostCenter` | Denies the same when the tag is present but empty |
| `DenyRemovingCostCenterTag` | Denies `ec2:DeleteTags` when the tag keys include `CostCenter` |

The policy is attached only to **`aws_iam_role.launcher`**, a role this project owns (`launcher_role_arn` output). Assume it to launch lab instances: an untagged launch is denied, a tagged one succeeds. The role can run instances, tag them at launch only, describe, and terminate instances tagged with this project's `Project` value. Its trust policy names only the principals in `launcher_trusted_principal_arns` (required, no default, account root rejected), so other teams' roles cannot assume it. `ec2:RunInstances` on the instance is limited to `launcher_allowed_instance_types` (default `t3.micro`, `t3.small`, `t3.medium`, `m5.large`; validation accepts only an allow-list: families `t3`, `t3a`, `t4g`, `m5`, `m6i`, `m7i` in sizes `nano` to `xlarge`, and rejects an empty list, so anything larger or specialised needs a code change). Trusted principals must belong to this account (checked by a precondition on the role). Launches are allowed only in the configured region, the one the Config rule watches.

The policy is **not attached to any shared principal**: the account is shared, and attaching it to someone else's role would block their launches. Its ARN is also exposed (`require_costcenter_policy_arn`) if you choose to attach it elsewhere.

Limits to know about:
- An explicit deny only affects principals the policy is attached to; admins and other teams' roles can still launch untagged. The Config rule catches those.
- `ec2:CreateTags` can still overwrite the value of an existing `CostCenter` tag (the launcher role itself can only tag at launch).
- The launcher role cannot use launch templates or Spot (`--instance-market-options`): those resource ARNs are not allowed. A plain `run-instances` with an AMI, subnet and security group works. This keeps the prevention demo free of unrelated `UnauthorizedOperation` errors.
- **Auto Scaling is not covered by this policy.** ASGs launch instances through the service-linked role `AWSServiceRoleForAutoScaling`, and customer policies cannot be attached to service-linked roles. For the ASG, enforce the tag through the launch template's `tag_specifications` (and `propagate_at_launch` on ASG tags), and rely on the Config rule to catch misses.

### Detection: `aws_config_config_rule.ec2_costcenter_tag`

Managed rule `REQUIRED_TAGS` with `tag1Key = CostCenter`, scoped to `AWS::EC2::Instance`. It marks an untagged instance `NON_COMPLIANT` shortly after launch. It does not stop the launch.

When `manage_config_recorder = true` the module also creates what the rule needs to run: a configuration recorder restricted to `AWS::EC2::Instance` (keeps Config charges minimal), a delivery channel with an encrypted, public-access-blocked S3 bucket (TLS-only, `force_destroy` because the history is disposable), and an IAM role with the AWS managed `AWS_ConfigRole` policy plus an inline policy allowing it to write to the bucket (Config delivers as the recorder's own role, so the bucket policy for the service principal alone is not enough).

The tag key `CostCenter` is hardcoded: it is fixed by the brief and nobody should be able to point the rules at a different tag.

## Org-level alternative: SCPs

The brief allows Config rules or SCPs. An SCP would be the stronger form of prevention, since it denies the API call for every principal in the member accounts, not just those with a policy attached. This module uses Config plus IAM because **SCPs require access to the AWS Organizations management account**, which a user of a shared training sandbox does not normally have. If that access becomes available, the same two statements can be reused as an SCP.

## Inputs

| Name | Description | Default |
|---|---|---|
| `name_prefix` | Prefix for rule, recorder, role, policy and bucket names | `cost-detective` |
| `manage_config_recorder` | Create the recorder, delivery channel, bucket and role. No default: choose deliberately | required |
| `launcher_trusted_principal_arns` | IAM role or user ARNs allowed to assume the launcher role | required |
| `launcher_allowed_instance_types` | Instance types the launcher may start | `t3.micro`, `t3.small`, `t3.medium`, `m5.large` |

## Outputs

| Name | Description |
|---|---|
| `config_rule_name` | Config rule name |
| `config_rule_arn` | Config rule ARN |
| `require_costcenter_policy_arn` | ARN of the IAM deny policy, to attach to roles or users |
| `launcher_role_arn` | ARN of the project-owned launcher role that has the deny policy attached |

## Recorder caveat for shared accounts

AWS allows **one configuration recorder per region**, and the recorder here records only `AWS::EC2::Instance`. With `manage_config_recorder = true` this project owns the region's only recorder: other teams' Config rules on other resource types will not evaluate, and `terraform destroy` removes the recorder. There is deliberately no default, so the choice is explicit. If this account already has one, set `manage_config_recorder = false` and the rule is created against the existing recorder. If that recorder does not record `AWS::EC2::Instance`, the rule will not evaluate.

Because the sandbox is shared, `REQUIRED_TAGS` also flags other people's untagged EC2 instances. It only reports; it changes nothing.

## Verifying (after an approved apply)

- **Prevention:** assume the launcher role (`launcher_role_arn`) and run `aws ec2 run-instances` without a `CostCenter` tag specification: it fails with `UnauthorizedOperation`. With the tag it succeeds.
- **Detection:** launch a test instance without `CostCenter` from a principal that does not have the policy (not the launcher role), then check the rule in the Config console (or `aws configservice get-compliance-details-by-config-rule`). Evaluation can take a few minutes. Screenshots of both results are evidence for the audit.
