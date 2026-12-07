# tagging-policy

Enforces the brief's tagging policy: EC2 instances must carry a `CostCenter` tag. It does this with two layers that work together:

- **IAM prevents.** A deny policy stops `ec2:RunInstances` when no `CostCenter` tag is supplied, and stops the tag being removed.
- **Config detects.** A Config rule flags any instance that is untagged anyway.

Neither is the whole answer alone. IAM only binds the principals it is attached to; Config sees every instance in the account but only after launch. Together they cover both.

## What it creates

### Prevention: `aws_iam_policy.require_costcenter`

| Statement | Effect |
|---|---|
| `DenyRunInstancesWithoutCostCenter` | Denies `ec2:RunInstances` on `instance/*` when `aws:RequestTag/CostCenter` is absent (`Null` condition) |
| `DenyRemovingCostCenterTag` | Denies `ec2:DeleteTags` when the tag keys include `CostCenter` |

The policy is **created but not attached to anything**. Attach it deliberately using the `require_costcenter_policy_arn` output, for example with `aws_iam_role_policy_attachment` or `aws_iam_user_policy_attachment`. The account is shared, so attaching it to someone else's role would block their launches.

Limits to know about:
- A `Null` check only tests that the tag key is present, not that its value is non-empty.
- An explicit deny only affects principals the policy is attached to; admins who don't have it attached can still launch untagged.
- `ec2:CreateTags` can still overwrite the value of an existing `CostCenter` tag.
- The deny applies to the instance resource; launches via other APIs (Auto Scaling, Spot Fleet) are evaluated against the launching role, so the role that Auto Scaling uses needs the policy too.

### Detection: `aws_config_config_rule.ec2_costcenter_tag`

Managed rule `REQUIRED_TAGS` with `tag1Key = CostCenter`, scoped to `AWS::EC2::Instance`. It marks an untagged instance `NON_COMPLIANT` shortly after launch. It does not stop the launch.

When `manage_config_recorder = true` (default) the module also creates what the rule needs to run: a configuration recorder restricted to `AWS::EC2::Instance` (keeps Config charges minimal), a delivery channel with an encrypted, public-access-blocked S3 bucket (TLS-only, `force_destroy` because the history is disposable), and an IAM role using the AWS managed `AWS_ConfigRole` policy.

The tag key `CostCenter` is hardcoded: it is fixed by the brief and nobody should be able to point the rules at a different tag.

## Org-level alternative: SCPs

The brief allows Config rules or SCPs. An SCP would be the stronger form of prevention, since it denies the API call for every principal in the member accounts, not just those with a policy attached. This module uses Config plus IAM because **SCPs require access to the AWS Organizations management account**, which a user of a shared training sandbox does not normally have. If that access becomes available, the same two statements can be reused as an SCP.

## Inputs

| Name | Description | Default |
|---|---|---|
| `name_prefix` | Prefix for rule, recorder, role, policy and bucket names | `cost-detective` |
| `manage_config_recorder` | Create the recorder, delivery channel, bucket and role | `true` |

## Outputs

| Name | Description |
|---|---|
| `config_rule_name` | Config rule name |
| `config_rule_arn` | Config rule ARN |
| `require_costcenter_policy_arn` | ARN of the IAM deny policy, to attach to roles or users |

## Recorder caveat for shared accounts

AWS allows **one configuration recorder per region**. If this account already has one, set `manage_config_recorder = false` and the rule is created against the existing recorder. If that recorder does not record `AWS::EC2::Instance`, the rule will not evaluate.

Because the sandbox is shared, `REQUIRED_TAGS` also flags other people's untagged EC2 instances. It only reports; it changes nothing.

## Verifying (after an approved apply)

- **Prevention:** with the policy attached to a test role, `aws ec2 run-instances` without a `CostCenter` tag specification fails with `UnauthorizedOperation`; with the tag it succeeds.
- **Detection:** launch a test instance without `CostCenter` from a principal that does not have the policy, then check the rule in the Config console (or `aws configservice get-compliance-details-by-config-rule`). Evaluation can take a few minutes. Screenshots of both results are evidence for the audit.
