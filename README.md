# The "Cost Detective" Audit

You have inherited an AWS account from a team that was reckless with spending. This repository finds the waste, puts governance in place, and runs compute cost-aware.

Lab brief: [DevOps-Labs, Cost Detective audit](https://github.com/AmaliTech-Training-Academy/DevOps-Labs/blob/main/Cost%20optimization%20finops/The-Cost%20Detective-audit.md)

> **Status: written and validated, not applied.** The Terraform has been formatted and validated, and the script is unit-tested with a fake client, but nothing has been planned or applied and no AWS calls have been made. Screenshots and live findings are captured at the walkthrough. See [`docs/final-report.md`](docs/final-report.md) for exactly what is and is not verified.

![Architecture](docs/diagrams/architecture.png)

## What it does

| Brief requirement | Where it is |
|---|---|
| Launch wasteful resources (unattached EBS volumes, unassociated Elastic IPs, an idle large EC2 instance) | `terraform/modules/zombie-assets` (off by default) |
| Detect them with Cost Explorer or Trusted Advisor, with screenshots | [`docs/evidence/`](docs/evidence/README.md) (checklist; screenshots taken at the walkthrough) |
| Script that garbage-collects unattached EBS volumes | [`scripts/gc_ebs_volumes.py`](scripts/gc_ebs_volumes.py) |
| AWS Budget alerting via SNS/email on forecasted spend over $50 | `terraform/modules/budget` |
| Tagging policy that prevents launching EC2 without `CostCenter` | `terraform/modules/tagging-policy` (IAM prevents, Config detects) |
| Auto Scaling Group with a Mixed Instances Policy (On-Demand base plus Spot) | `terraform/modules/asg-spot` |
| End-to-end cost optimization guide | [`docs/cost-optimization-guide.md`](docs/cost-optimization-guide.md) |
| Documentation and a live walkthrough | this repo and [`docs/walkthrough-runbook.md`](docs/walkthrough-runbook.md) |

## Layout

```
.
├── README.md
├── scripts/
│   ├── gc_ebs_volumes.py            # tag-scoped EBS garbage collector (Python/Boto3)
│   └── test_gc_ebs_volumes.py       # 27 unit tests, no AWS calls
├── terraform/
│   ├── main.tf  providers.tf  variables.tf  outputs.tf  versions.tf
│   ├── terraform.tfvars.example
│   ├── .terraform.lock.hcl
│   └── modules/
│       ├── budget/                  # monthly budget, SNS topic, email
│       ├── tagging-policy/          # IAM deny + launcher role + Config rule
│       ├── zombie-assets/           # deliberate waste, off by default
│       └── asg-spot/                # On-Demand base + Spot ASG
└── docs/
    ├── cost-optimization-guide.md
    ├── walkthrough-runbook.md
    ├── final-report.md
    ├── evidence/README.md
    └── diagrams/
        ├── architecture.py
        └── architecture.png
```

## The safety rules

The AWS account is **shared** and holds other people's services. So:

- Every resource is tagged `Project` and `CostCenter` through the provider's `default_tags`.
- The garbage collector deletes only unattached volumes whose `Project` **and** `CostCenter` tags match exactly. It refuses untagged volumes and other teams' volumes, is a dry run by default, prints the full plan before acting, and re-checks each volume right before deleting it.
- The IAM deny policy is attached only to a project-owned launcher role, never to shared principals.
- The deliberately wasteful resources are off by default and capped in size and count.
- Security-critical settings (IMDSv2, encryption, the `CostCenter` tag key) are hardcoded, not variables.

## Quick start

Prerequisites: Terraform 1.5+, AWS provider `~> 5.0`, Python 3.9+ with `boto3`.

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars    # edit: region, cost center, alert email,
                                                # manage_config_recorder, launcher principal ARNs
terraform init
terraform plan
```

Only apply in the sandbox with the repo owner's approval; follow [`docs/walkthrough-runbook.md`](docs/walkthrough-runbook.md), and `terraform destroy` afterwards.

Garbage collector (a dry run unless you pass `--delete`):

```bash
python scripts/gc_ebs_volumes.py --region us-east-1 \
  --project cost-detective-audit-lab --cost-center <your-cost-center>
```

Run its tests:

```bash
cd scripts && python -m unittest -v
```

Regenerate the diagram (only needs `pip install matplotlib`):

```bash
python docs/diagrams/architecture.py
```

## Inputs you must set

| Variable | Why it has no default |
|---|---|
| `aws_region`, `cost_center` | Deployment-specific |
| `budget_alert_email` | Where alerts go |
| `manage_config_recorder` | AWS allows one Config recorder per region; `true` makes this project own it |
| `launcher_trusted_principal_arns` | Who may assume the launcher role; defaulting it would leave the role open in a shared account |

Optional: `budget_limit_usd` (50), `budget_filter_by_project` (false), `deploy_zombie_assets` (false), `launcher_allowed_instance_types`.

## Module documentation

Each module has its own README: [`budget`](terraform/modules/budget/README.md), [`tagging-policy`](terraform/modules/tagging-policy/README.md), [`zombie-assets`](terraform/modules/zombie-assets/README.md), [`asg-spot`](terraform/modules/asg-spot/README.md).
