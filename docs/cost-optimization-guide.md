# Cost optimization guide

A practical, end-to-end guide to controlling AWS spend, written for an account you have inherited. Each step says what to do, how to check it, and where this repository implements it. Work top to bottom the first time, then use the [recurring checklist](#6-recurring-checklist).

> **Prices.** Numbers below are us-east-1 Linux On-Demand list prices as remembered at the time of writing, used to show the arithmetic. Prices change and Spot prices move constantly. Check the [AWS Pricing Calculator](https://calculator.aws/) and the Spot price history before relying on any figure. Savings figures in this guide are illustrative, not measured.

## 1. Make spend attributable (tag everything)

You cannot cut what you cannot attribute.

1. Pick a small mandatory tag set. Here: `Project` and `CostCenter`.
2. **Activate them as cost allocation tags** in Billing and Cost Management. Until you do, they do not appear in Cost Explorer or in tag-filtered budgets. Activation can take up to 24 hours.
3. Apply tags automatically. In Terraform, put them in the provider's `default_tags` so no resource can forget them (`terraform/providers.tf`).
4. Enforce them. Detection catches what slips through; prevention stops it at launch.

Here: `terraform/modules/tagging-policy`. An AWS Config rule (`REQUIRED_TAGS`) detects EC2 instances without `CostCenter`, and an IAM deny policy prevents `ec2:RunInstances` without it. Service Control Policies would be the org-wide version, but they need the Organizations management account.

Check: Cost Explorer, group by tag `Project`. A large "No tag key" slice means untagged spend you still cannot attribute.

## 2. Put guardrails in front of the bill

Do this before cleaning up, so a mistake pages you instead of surprising you.

1. Create a monthly cost **budget** with alerts at 80% of actual spend, 100% of actual spend, and 100% of **forecasted** spend. The forecast alert is the early one: it fires while there is still month left to act.
2. Send alerts to an SNS topic with an email subscriber, and **confirm the subscription**. An unconfirmed subscription delivers nothing.
3. Scope the budget. In a shared account an account-wide budget is triggered by everyone's spend. Filter by the `Project` tag once it is activated.
4. Optionally enable Cost Anomaly Detection for sudden spikes that a monthly budget would only catch late.

Here: `terraform/modules/budget` (`limit_amount` default 50, `project_tag_filter` for the scoped version).

Forecasts need usage history, so a brand-new account may not forecast at first. The actual-spend alerts still work.

## 3. Find the waste

Look in this order; the first three are usually the biggest and simplest.

| Zombie | Why it costs | How to find it |
|---|---|---|
| Idle or oversized EC2 instances | Billed per hour whatever the CPU does | CloudWatch `CPUUtilization` near zero for days; Compute Optimizer and Cost Explorer rightsizing |
| Unattached EBS volumes | Billed per GB-month attached to nothing | `status = available` |
| Unassociated Elastic IPs | Public IPv4 addresses are billed hourly (about $0.005/hour, around $3.65/month) whether or not they are in use | No association |
| Old snapshots and AMIs | Storage keeps accruing after the instance is gone | Snapshots whose source volume or AMI no longer exists |
| Idle load balancers and NAT gateways | Hourly charge plus data processing | Zero request or byte counts |
| Oversized or forgotten databases, buckets without lifecycle rules | Provisioned capacity or cold data on expensive storage | Utilization metrics; S3 Storage Lens |

### With the console

- **Cost Explorer**: group by Service, then by Usage Type. Idle addresses show up under a usage type containing `IdleAddress`; unattached volumes under `EBS:VolumeUsage`. Turn on rightsizing recommendations in Cost Explorer preferences, and Compute Optimizer for instance and volume recommendations.
- **Trusted Advisor**: the cost optimization checks (low-utilization EC2 instances, unassociated Elastic IP addresses, underutilized EBS volumes, idle load balancers) are only available on Business, Enterprise On-Ramp or Enterprise Support. On Basic or Developer support you only see the core checks. If that is your account, use Cost Explorer, Compute Optimizer and the CLI below instead, and say so in your evidence.

### With the CLI (read-only)

```bash
# Unattached volumes
aws ec2 describe-volumes --filters Name=status,Values=available \
  --query 'Volumes[].{Id:VolumeId,GiB:Size,Created:CreateTime,Tags:Tags}' --output table

# Unassociated Elastic IPs
aws ec2 describe-addresses \
  --query 'Addresses[?AssociationId==`null`].{Ip:PublicIp,Alloc:AllocationId,Tags:Tags}' --output table

# Average CPU of one instance over 7 days
aws cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization \
  --dimensions Name=InstanceId,Value=<instance-id> \
  --start-time "$(date -u -d '7 days ago' +%FT%TZ)" --end-time "$(date -u +%FT%TZ)" \
  --period 86400 --statistics Average
```

Here: `terraform/modules/zombie-assets` creates one of each of the first three, off by default, so there is something real to find.

## 4. Clean up safely

Deleting is irreversible, and **in a shared account most of what looks like waste belongs to someone else**. The rules:

1. **Identify the owner before deleting.** No tag, or someone else's tag, means do not touch it. Ask the owner, or tag it for review.
2. **Dry run first.** Look at the exact list.
3. **Scope by tag**, never by "everything unattached".
4. **Consider a grace period** (`--min-age-hours`) so a volume detached a minute ago is not collected.
5. **Snapshot anything you are unsure about** before deleting a volume. A snapshot costs far less than the volume and is recoverable.
6. Release unassociated Elastic IPs and stop or terminate idle instances the same way: owner first, then act.

Here: `scripts/gc_ebs_volumes.py`.

```bash
# Dry run (the default): prints what it would delete and what it refuses.
python scripts/gc_ebs_volumes.py --region us-east-1 \
  --project cost-detective-audit-lab --cost-center <your-cost-center>

# Delete, after reading the plan. Asks you to type 'delete' unless --yes is given.
python scripts/gc_ebs_volumes.py --region us-east-1 \
  --project cost-detective-audit-lab --cost-center <your-cost-center> --delete
```

It deletes a volume only if it is unattached and carries **both** tags with exactly your values. Untagged volumes and volumes tagged for another project are listed as refused, with the reason. Each volume is re-checked immediately before deletion.

## 5. Spend less on what you keep

### Rightsize
Move instances to the smallest type that fits the measured peak, not a guess. Check CPU, memory (needs the CloudWatch agent) and network over at least two weeks. Prefer current generations and, where the software supports it, Arm (Graviton, the `t4g`/`m7g` families), which is usually cheaper for the same work.

### Use Spot for what can be interrupted
Spot capacity is sold at a discount in exchange for a two-minute interruption warning. It suits **stateless, replaceable** work: web tiers behind a load balancer, workers pulling from a queue, batch jobs. It does not suit databases or anything holding the only copy of state.

The safe pattern is a small On-Demand floor plus Spot for everything above it, spread over several instance types and Availability Zones so one pool drying up does not stop you. Here: `terraform/modules/asg-spot` (1 On-Demand base, everything above it Spot, `price-capacity-optimized`, capacity rebalancing, four instance types).

Illustrative arithmetic for three `t3.micro` equivalents over a 730-hour month, assuming Spot is 65% below On-Demand (a placeholder, not a promise):

| Fleet | Calculation | Per month |
|---|---|---|
| 3 x On-Demand | 3 x $0.0104 x 730 | about $22.78 |
| 1 On-Demand + 2 Spot | $0.0104 x 730 + 2 x ($0.0104 x 0.35) x 730 | about $12.91 |

That is roughly a 43% saving on this fleet. The saving grows with fleet size and instance size, and shrinks if you raise the On-Demand base. Always check current Spot prices and the interruption frequency in the Spot Instance Advisor.

### Commit for the steady part
For load that runs all the time, a Compute Savings Plan or Reserved Instances beat On-Demand in exchange for a 1 or 3 year commitment. Commit only to the floor you are sure about; leave the variable part on Spot. Do not buy commitments for a lab or for a fleet you are about to rightsize.

### Storage
- Migrate `gp2` volumes to `gp3`: usually cheaper per GB with a better baseline, and online.
- Delete snapshots you cannot justify, and put lifecycle rules on the rest (Data Lifecycle Manager for EBS, lifecycle policies for S3).
- Move cold S3 data to cheaper classes; use Intelligent-Tiering when access is unpredictable.

### Network
- Idle public IPv4 addresses cost money: release them, or avoid public IPs where a private address will do.
- NAT gateways charge hourly plus per GB; share one per AZ only where needed, and use VPC endpoints for S3 and DynamoDB traffic.
- Watch cross-AZ and internet egress data transfer; it is easy to overlook.

### Switch off what is not in use
Stop non-production instances out of hours (Instance Scheduler or a scheduled Lambda/EventBridge rule), and `terraform destroy` lab environments when you finish.

## 6. Recurring checklist

| When | Do |
|---|---|
| Daily (automatic) | Budget and anomaly alerts reach a human who reads them |
| Weekly | Cost Explorer by service and by `Project`; look for new spikes. Run the GC script in dry-run mode and review the refusals |
| Monthly | Review rightsizing and Compute Optimizer recommendations; review unused Elastic IPs, snapshots, load balancers; check Spot interruption and savings; confirm tag coverage (anything in "No tag key") |
| Quarterly | Revisit Savings Plan or Reserved Instance coverage; delete or archive stale projects |

## 7. How this repository maps to the guide

| Guide step | Implemented by |
|---|---|
| 1. Tagging | `terraform/providers.tf` (`default_tags`), `modules/tagging-policy` |
| 2. Guardrails | `modules/budget` |
| 3. Find waste | `modules/zombie-assets`, `docs/evidence/README.md` (what to capture) |
| 4. Clean up safely | `scripts/gc_ebs_volumes.py` (and its tests) |
| 5. Spend less | `modules/asg-spot` |
| 6. Recurring | the checklist above |

The audit has not been run against a live account. Findings, screenshots and measured savings belong in `docs/evidence/` once the walkthrough is done. See `docs/final-report.md` for what is and is not verified.
