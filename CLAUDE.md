# the-Cost-Detective-audit-lab

The "Cost Detective" audit. An AWS account inherited from a team that was reckless with
spending: find the waste, put governance in place, and propose a savings plan.

Brief: <https://github.com/AmaliTech-Training-Academy/DevOps-Labs/blob/main/Cost%20optimization%20finops/The-Cost%20Detective-audit.md>

## State of this repo

**Built (written, `fmt`/`validate` only — never planned or applied):**

- Root skeleton: `providers.tf`, `variables.tf`, `versions.tf`, `main.tf`, `terraform.tfvars.example`
- `modules/budget/` — monthly AWS Budget (default $50), SNS topic + email subscription,
  notifies on FORECASTED >100% and ACTUAL at 80% and 100%. Outputs: `budget_name`, `sns_topic_arn`.
- `modules/tagging-policy/` — Config detects, IAM prevents. An AWS Config `REQUIRED_TAGS` rule
  flags EC2 instances without `CostCenter` (plus an optional recorder/bucket/role,
  `manage_config_recorder`); an `aws_iam_policy` denies `ec2:RunInstances` without the tag and
  `ec2:DeleteTags` for it (output `require_costcenter_policy_arn`). The policy is attached only
  to a project-owned launcher role (`launcher_role_arn`) and never to shared principals; it only
  binds principals it is attached to. Config + IAM were chosen over SCPs because SCPs need
  Organizations management-account access (see its README).
- Root `main.tf` wires both modules; root `outputs.tf` passes their outputs through.
  `manage_config_recorder` and `launcher_trusted_principal_arns` have no default: the operator
  must choose. The launcher role is limited to `launcher_allowed_instance_types`.

**Not built yet — what the brief still asks for:**

- Deliberately wasteful resources in a sandbox (unattached EBS volumes, unassociated
  Elastic IPs, an idle large EC2 instance)
- Cost Explorer / Trusted Advisor findings, captured as evidence
- A **garbage-collection script** (Python/Boto3 or Bash) for unattached EBS volumes
- An **Auto Scaling Group with a Mixed Instances Policy** combining On-Demand with Spot
- An end-to-end, implementable cost optimization guide

## The garbage-collection script — read this before writing it

The brief asks for a script that deletes unattached EBS volumes. **The AWS account is shared
and holds other people's services.** A script that deletes every unattached volume it finds
will delete theirs.

The script must:

- Filter on this project's `Project`/`CostCenter` tag and act only on matching volumes
- **Refuse** to touch untagged volumes or volumes tagged for another project
- Default to a dry run, requiring an explicit flag to delete
- Print exactly what it would delete before deleting anything

The brief already requires a tagging policy, so scoping the script by tag is also the
stronger answer. Deleting every unattached volume in a shared account is what a real FinOps
review would reject.

## The three labs

This repo is one of three AmaliTech DevOps labs, all owned by `himbaza-ed`, all Terraform with modules:

| Repo | Lab |
|---|---|
| `finCorp-lab` | Immutable artifact pipeline + cross-region DR |
| `tech-stream-lab` | Self-healing monitoring and remediation |
| `the-Cost-Detective-audit-lab` | FinOps audit and cost controls |

The briefs are public and are the **source of truth**:
<https://github.com/AmaliTech-Training-Academy/DevOps-Labs>

**Read this repo's brief before building anything.** Do not build from a paraphrase or a
summary in a prompt. A previous orchestration run built three modules from a prompt-author's
description instead of the brief, and missed requirements the brief states explicitly.

## AWS

- The account is a **shared sandbox that also holds other people's services.**
- Every resource carries `Project` and `CostCenter` tags via `default_tags` in the root `providers.tf`.
- Anything destructive must be **scoped by tag**. Never delete, stop, or modify resources
  broadly, and never act on untagged resources or resources tagged for another project.
- Never run `terraform plan`, `terraform apply`, or any AWS API call without explicit
  approval from the repo owner in the current conversation.

## Terraform conventions

- Modules live under `modules/<name>/`, each self-contained:
  `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `README.md`.
- The `terraform {}` block goes in `versions.tf`, never in `main.tf`.
- `required_version >= 1.5`, AWS provider `~> 5.0`.
- The repo root holds only `providers.tf`, `variables.tf`, `versions.tf`, `outputs.tf` and module calls.
- `*.tfvars` is gitignored; `terraform.tfvars.example` is committed and documents the inputs.
- Prefer hardcoding a security-critical setting over exposing it as a variable someone can
  set wrong (for example `storage_encrypted`, `publicly_accessible`, ECR tag immutability).
- Commit `.terraform.lock.hcl` at the repo root (HashiCorp's guidance for root modules: it pins
  provider hashes). Do not add one inside child modules under `modules/`.
- `.gitattributes` enforces LF endings. Do not commit line-ending-only changes.

## Working in parallel

When work is split across multiple agents (Orca orchestration):

- **Each worker owns exactly one directory.** It must not touch root `.tf` files, the README,
  or another worker's module. This is what lets the branches merge without conflicts.
- **Never run `terraform init` in parallel.** `TF_PLUGIN_CACHE_DIR` is shared and is not
  concurrency-safe. Run `fmt` and `validate` serially, after merging.
- Deterministic checks (`terraform fmt -check`, `terraform validate`) belong in CI, not in a
  scheduled agent run. They need no judgment and an agent only adds non-determinism.

## Commits

- Commit as the repo owner only.
- **No `Co-Authored-By` trailer, no "Generated with Claude Code" line, no AI attribution anywhere** —
  not in commit messages, PR descriptions, or file headers.
