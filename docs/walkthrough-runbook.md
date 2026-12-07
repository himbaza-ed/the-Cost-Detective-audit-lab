# Live walkthrough runbook

Steps for the live demonstration. **Nothing here has been run yet**: Terraform in this repository has been formatted and validated but never planned or applied, and no AWS calls have been made. Run it in the shared sandbox only with the repo owner's approval, because it creates billable resources in an account that holds other people's services.

Estimated time: 25 to 30 minutes. Estimated cost while the zombie assets exist: about $2.60 per day (see [Cost of the demo](#cost-of-the-demo)). Destroy everything at the end.

## 0. Before you start

- [ ] Approval from the repo owner to deploy into the sandbox.
- [ ] AWS credentials for the sandbox, region chosen (the examples use `us-east-1`).
- [ ] Cost Explorer enabled in the account (first enablement takes up to 24 hours to populate).
- [ ] `Project` and `CostCenter` activated as cost allocation tags if you want the project-filtered budget (up to 24 hours).
- [ ] Python 3.9+ with `boto3` for the garbage collector.
- [ ] Decide `manage_config_recorder`: ask whether the account already has an AWS Config recorder in this region (only one is allowed). If it does, use `false`.
- [ ] Know the ARN of the IAM role or user you will use to assume the launcher role. It must be in the same account.

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # then edit it
```

Set in `terraform.tfvars`: `aws_region`, `cost_center`, `budget_alert_email`, `manage_config_recorder`, `launcher_trusted_principal_arns`, and `deploy_zombie_assets = true` for the waste demo.

## 1. Deploy

```bash
terraform init
terraform plan -out tfplan      # read it: confirm nothing outside this project changes
terraform apply tfplan
```

Then **confirm the SNS email subscription** from the message AWS sends. No alert is delivered until you do. Capture `terraform output`.

## 2. Show the waste exists (Analysis)

1. Console: Cost Explorer, group by Service and by Usage Type. Capture the zombie spend. (New resources can take hours to appear in Cost Explorer; if it is empty, say so and use steps 2 and 3.)
2. Trusted Advisor: capture the cost optimization checks **if** the account has Business, Enterprise On-Ramp or Enterprise Support. On Basic or Developer support those checks are not available; state that on screen and use Compute Optimizer and the CLI instead.
3. CLI:

```bash
aws ec2 describe-volumes --filters Name=status,Values=available --output table
aws ec2 describe-addresses --query 'Addresses[?AssociationId==`null`]' --output table
```

Save screenshots as listed in [`evidence/README.md`](evidence/README.md).

## 3. Garbage-collect the volumes (the safe way)

```bash
# 1. Dry run (the default). Read the output aloud: what it would delete, what it refuses and why.
python ../scripts/gc_ebs_volumes.py --region us-east-1 \
  --project cost-detective-audit-lab --cost-center <your-cost-center>

# 2. Delete. It prints the plan again and asks you to type 'delete'.
python ../scripts/gc_ebs_volumes.py --region us-east-1 \
  --project cost-detective-audit-lab --cost-center <your-cost-center> --delete
```

Point out: other teams' unattached volumes (if any) appear under "Will NOT touch" with the reason, and only this project's two volumes are deleted. Re-run the dry run to show nothing is left to collect.

## 4. Governance

### Tagging policy: prevention
Assume the launcher role and try to launch without a tag:

```bash
aws sts assume-role --role-arn "$(terraform output -raw ec2_launcher_role_arn)" --role-session-name demo
# export the returned credentials, then:
aws ec2 run-instances --image-id <ami> --instance-type t3.micro --subnet-id <subnet>
#   expected: UnauthorizedOperation (no CostCenter tag)
aws ec2 run-instances --image-id <ami> --instance-type t3.micro --subnet-id <subnet> \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=CostCenter,Value=<your-cost-center>}]'
#   expected: succeeds. Terminate it afterwards.
```

Also try `--instance-type m5.4xlarge` to show the allow-list refusing it. Capture the error.

### Tagging policy: detection
From a principal that does **not** have the deny policy, launch an instance without `CostCenter`, wait a few minutes, then open Config, Rules, `cost-detective-ec2-require-costcenter-tag` and capture the `NON_COMPLIANT` result. Terminate the instance afterwards. (This also shows the Config rule is a safety net for principals the IAM policy does not cover.)

### Budget
Console: Budgets, the monthly budget. Capture the thresholds (forecasted 100%, actual 80% and 100%) and the SNS topic. Do not try to trigger a real alert by overspending. Optionally publish a test message to the topic to show the email arrives:

```bash
aws sns publish --topic-arn "$(terraform output -raw budget_sns_topic_arn)" \
  --subject "Budget test" --message "Test message from the walkthrough"
```

Note that the budget is account-wide unless `budget_filter_by_project = true` and the tag is activated.

## 5. Optimization: the On-Demand plus Spot fleet

```bash
ASG="$(terraform output -raw asg_name)"
aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" \
  --query 'AutoScalingGroups[0].MixedInstancesPolicy' --output json

# Show the split between On-Demand and Spot instances
aws ec2 describe-instances --filters "Name=tag:Project,Values=cost-detective-audit-lab" \
  "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].{Id:InstanceId,Type:InstanceType,Lifecycle:InstanceLifecycle}' --output table
```

`Lifecycle` is `spot` for Spot instances and empty or `normal` for On-Demand. With the defaults expect 1 On-Demand and 2 Spot. Capture the table and the ASG's Activity history. Walk through the arithmetic in the [guide](cost-optimization-guide.md#5-spend-less-on-what-you-keep), stating clearly that the saving is illustrative until measured with real Spot prices.

## 6. Tear down

```bash
terraform destroy
```

Confirm in the console that the volumes, Elastic IPs, instances, ASG and Config recorder are gone. If `manage_config_recorder` was `true`, destroy removes the region's recorder.

## Cost of the demo

| Item | Approx. cost |
|---|---|
| Idle `m5.large` | about $0.096/hour, $2.30/day |
| 2 idle Elastic IPs | about $0.01/hour, $0.24/day |
| 2 x 8 GiB gp3 volumes | about $1.28/month |
| ASG: 1 On-Demand + 2 Spot small instances | about $13/month (illustrative) |
| AWS Config (EC2 only) | per configuration item recorded; small |

At about $2.60 a day the zombie assets alone pass a $50 monthly budget in about 19 days, which is what the forecast alert should flag. Destroy them as soon as you have your evidence.

## If something goes wrong

- `terraform apply` fails on the Config delivery channel or recorder: the account probably already has one. Set `manage_config_recorder = false` and re-apply.
- Plan fails with "no default VPC": the zombie and ASG modules use the default VPC. Create one or adapt the modules.
- Budget forecast alert never fires: AWS needs usage history to forecast. The actual-spend alerts still apply.
- Launcher role assume fails: your principal ARN is not in `launcher_trusted_principal_arns`, or it lacks `sts:AssumeRole` on the role.
