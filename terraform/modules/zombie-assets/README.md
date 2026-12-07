# zombie-assets

Creates the "wasteful" resources the brief asks for, so there is something real for Cost Explorer, Trusted Advisor and the garbage-collection script to find.

| Resource | Why it is waste |
|---|---|
| `aws_ebs_volume.unattached` (default 2 x 8 GiB gp3) | Billed per GB-month while attached to nothing |
| `aws_eip.unassociated` (default 2) | Public IPv4 addresses are billed hourly even when not in use |
| `aws_instance.idle_large` (default `m5.large`) | Runs no workload, CPU stays near zero, billed per hour |

## Off by default

`enabled = false` creates nothing. These resources cost real money while they exist, so turn them on for the walkthrough and `terraform destroy` afterwards. Sizes and counts are validated to stay small.

## Tagging

Nothing here sets `Project` or `CostCenter` itself: they come from the provider's `default_tags`. That is deliberate. The garbage collector (`scripts/gc_ebs_volumes.py`) only deletes volumes carrying this project's `Project` **and** `CostCenter` tags, so these volumes are collectable and nobody else's are.

## Network and defaults

Uses the account's default VPC and its first subnet (sorted by ID); the module fails at plan time if there is no default VPC. The instance has no public IP, requires IMDSv2, and encrypts its root volume. These are hardcoded.

## Inputs

| Name | Description | Default |
|---|---|---|
| `enabled` | Create the resources | `false` |
| `name_prefix` | Name tag prefix | `cost-detective-zombie` |
| `unattached_volume_count` | Volumes to create (0 to 5) | `2` |
| `unattached_volume_size_gb` | GiB per volume (1 to 20) | `8` |
| `unassociated_eip_count` | Elastic IPs to allocate (0 to 5) | `2` |
| `idle_instance_type` | Idle instance type | `m5.large` |

## Outputs

`unattached_volume_ids`, `unassociated_eip_allocation_ids`, `idle_instance_id`.

## Cost of leaving it on

Roughly (us-east-1 list prices, verify in the AWS Pricing Calculator): the instance dominates, about $2.30 a day for an `m5.large` (about $0.096 an hour); each idle Elastic IP is about $3.65 a month; each 8 GiB gp3 volume is well under a dollar a month. Destroy it when the walkthrough is done.
