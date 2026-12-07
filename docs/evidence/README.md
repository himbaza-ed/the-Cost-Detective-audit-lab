# Evidence

The brief asks for screenshots of the findings. **None have been captured yet**, because the infrastructure has not been applied and no AWS account calls have been made from this repository. This file lists what to capture during the live walkthrough ([`../walkthrough-runbook.md`](../walkthrough-runbook.md)) and records the status of each item.

Save each screenshot in this folder with the filename below, and change its status when done. Do not crop out account IDs or resource IDs you need to prove the shot is real; do blur anything sensitive.

| # | File | What it must show | Source | Status |
|---|---|---|---|---|
| 1 | `01-cost-explorer-usage-types.png` | Cost Explorer grouped by Service/Usage Type showing the EBS, idle IPv4 and EC2 spend from the zombie assets | Cost Explorer | Not captured |
| 2 | `02-trusted-advisor-or-optimizer.png` | Trusted Advisor cost optimization checks (Business/Enterprise support only), or Compute Optimizer flagging the idle `m5.large` | Trusted Advisor / Compute Optimizer | Not captured |
| 3 | `03-cli-unattached-volumes.png` | `describe-volumes` filtered to `available`, listing the two zombie volumes | CLI | Not captured |
| 4 | `04-cli-unassociated-eips.png` | `describe-addresses` with no association | CLI | Not captured |
| 5 | `05-gc-dry-run.png` | `gc_ebs_volumes.py` dry run: "Would delete" and "Will NOT touch" with reasons | Terminal | Not captured |
| 6 | `06-gc-delete.png` | The same script with `--delete`, plan printed first, volumes deleted | Terminal | Not captured |
| 7 | `07-budget-config.png` | The budget: $50 monthly, forecasted 100% and actual 80%/100% alerts, SNS topic | Budgets console | Not captured |
| 8 | `08-sns-subscription-confirmed.png` | The email subscription in `Confirmed` state | SNS console | Not captured |
| 9 | `09-tagging-prevention-denied.png` | `run-instances` as the launcher role without `CostCenter` failing with `UnauthorizedOperation` | Terminal | Not captured |
| 10 | `10-tagging-prevention-allowed.png` | The same launch with the tag succeeding | Terminal | Not captured |
| 11 | `11-config-noncompliant.png` | The Config rule showing an untagged instance `NON_COMPLIANT` | Config console | Not captured |
| 12 | `12-asg-mixed-instances.png` | The ASG's mixed instances policy (On-Demand base 1, Spot above) | EC2 Auto Scaling console | Not captured |
| 13 | `13-asg-ondemand-spot-split.png` | `describe-instances` showing 1 On-Demand and the rest Spot | Terminal | Not captured |

## Notes on what you may see

- **Cost Explorer lag.** New resources can take many hours to show up, and Cost Explorer must have been enabled (the first time takes up to 24 hours). If it is empty during the walkthrough, say so and rely on items 3 to 5, which are immediate.
- **Trusted Advisor depends on the support plan.** Cost optimization checks require Business, Enterprise On-Ramp or Enterprise Support. On Basic or Developer support, record that limitation and use item 2's Compute Optimizer alternative.
- **Config evaluation takes minutes.** Wait for the rule to evaluate before capturing item 11.

## Findings log

Fill in after the walkthrough.

| Finding | Where found | Monthly cost | Action taken |
|---|---|---|---|
| 2 unattached EBS volumes | | | |
| 2 unassociated Elastic IPs | | | |
| 1 idle `m5.large` | | | |
| Other findings in the shared account (do not delete; report to owner) | | | |
