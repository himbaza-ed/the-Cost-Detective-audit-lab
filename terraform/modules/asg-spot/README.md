# asg-spot

An Auto Scaling Group with a **Mixed Instances Policy**: a small On-Demand base plus Spot for everything above it, running a stateless workload. This is the brief's "cost-aware architecture".

## How the mix works

| Setting | Value | Effect |
|---|---|---|
| `on_demand_base_capacity` | `1` | The first instance is always On-Demand: the reliable floor |
| `on_demand_percentage_above_base_capacity` | `0` | Every instance above the base is Spot |
| `spot_allocation_strategy` | `price-capacity-optimized` | Picks Spot pools with a good balance of low price and low interruption risk |
| `capacity_rebalance` | `true` | Proactively replaces a Spot instance when AWS signals elevated interruption risk |
| Overrides | `t3.micro`, `t3a.micro`, `t3.small`, `t3a.small` | Several similar types give Spot more capacity pools to draw from |

With the defaults (`min 1`, `desired 3`, `max 4`) the steady state is 1 On-Demand plus 2 Spot. A target-tracking policy on average CPU (60%) scales out; the extra instances are Spot.

## Why it is safe to use Spot

The workload is **stateless**: nothing is stored on an instance (the only data is a static response generated at boot) and any instance can be terminated and replaced without loss. Spot instances can be reclaimed with two minutes' notice, so Spot is only suitable because of that. Do not put databases or single-copy state on this fleet.

## Tagging

An ASG launches through the service-linked role `AWSServiceRoleForAutoScaling`, which the IAM deny policy in `tagging-policy` cannot reach. So the tag requirement is met at launch instead: the launch template's `tag_specifications` tag the instance and its volume, and the ASG `tag` blocks propagate the tags. The values come from the provider's `default_tags`, so they cannot drift from the rest of the project. The Config rule is the backstop.

## Other choices

- Default VPC and all its subnets, so the fleet spreads across Availability Zones (more Spot pools).
- No inbound security-group rules. IMDSv2 required and encrypted volumes are hardcoded.
- `max_size` is capped at 10 to bound the worst-case cost in a shared sandbox.

## Inputs

| Name | Description | Default |
|---|---|---|
| `name_prefix` | Name prefix | `cost-detective-spot` |
| `instance_types` | Types to use (at least two) | `t3.micro`, `t3a.micro`, `t3.small`, `t3a.small` |
| `min_size` / `desired_capacity` / `max_size` | Fleet size | `1` / `3` / `4` |
| `on_demand_base_capacity` | Always-On-Demand instances | `1` |
| `on_demand_percentage_above_base` | On-Demand share above the base | `0` |

## Outputs

`autoscaling_group_name`, `launch_template_id`.

## Showing the saving

See `docs/cost-optimization-guide.md` for the arithmetic and `docs/walkthrough-runbook.md` for how to show the On-Demand/Spot split live (`aws ec2 describe-instances` filtered by `instance-lifecycle`, or the ASG's activity history).
