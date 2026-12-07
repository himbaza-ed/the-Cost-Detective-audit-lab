#!/usr/bin/env python3
"""Garbage-collect unattached EBS volumes that belong to THIS project.

The AWS account is shared. A script that deletes every unattached volume would
delete other people's data, so this one is deliberately narrow:

* It only ever considers volumes in state "available" (attached to nothing).
* A volume is deleted only if its tags match BOTH --project and --cost-center.
* Untagged volumes, and volumes tagged for another project or cost center, are
  refused and reported with the reason. They are never touched.
* It is a dry run by default. Deleting needs the explicit --delete flag.
* It prints the full plan (what it would delete and what it refuses) before it
  deletes anything, and asks for confirmation unless --yes is given.
* Each volume is re-checked immediately before deletion, so a volume that was
  attached or re-tagged after the plan was printed is skipped.

Examples
--------
Dry run (the default; nothing is deleted)::

    python gc_ebs_volumes.py --region us-east-1 \
        --project cost-detective-audit-lab --cost-center CC-1234

Actually delete, after reviewing the plan::

    python gc_ebs_volumes.py --region us-east-1 \
        --project cost-detective-audit-lab --cost-center CC-1234 --delete

Exit codes: 0 success (including "nothing to do"), 1 a deletion failed,
2 bad usage or a safety check refused to run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from dataclasses import dataclass
from typing import Any, Iterable, Optional

PROJECT_TAG = "Project"
COST_CENTER_TAG = "CostCenter"

DELETE = "DELETE"
SKIP = "SKIP"


@dataclass(frozen=True)
class Decision:
    """What the script intends to do with one volume, and why."""

    volume_id: str
    action: str  # DELETE or SKIP
    reason: str
    size_gib: int
    created: Optional[dt.datetime]
    tags: dict


def tags_to_dict(raw_tags: Optional[Iterable[dict]]) -> dict:
    """Convert the EC2 API's [{'Key': k, 'Value': v}] into a plain dict."""
    return {t["Key"]: t["Value"] for t in (raw_tags or [])}


def classify(
    volume: dict,
    project: str,
    cost_center: str,
    min_age_hours: float = 0,
    now: Optional[dt.datetime] = None,
) -> Decision:
    """Decide DELETE or SKIP for one volume. Pure function: no AWS calls.

    The order of checks matters: ownership is decided before anything else, so
    a volume that is not ours is always reported as "not ours" and never as
    something that merely needs more time.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    tags = tags_to_dict(volume.get("Tags"))
    vid = volume["VolumeId"]
    created = volume.get("CreateTime")
    size = volume.get("Size", 0)

    def decide(action: str, reason: str) -> Decision:
        return Decision(vid, action, reason, size, created, tags)

    # 1. Ownership. Missing or different tags mean it is not ours: refuse.
    if PROJECT_TAG not in tags:
        return decide(SKIP, f"REFUSED: no {PROJECT_TAG} tag (untagged volumes are never touched)")
    if tags[PROJECT_TAG] != project:
        return decide(
            SKIP,
            f"REFUSED: tagged for another project ({PROJECT_TAG}={tags[PROJECT_TAG]!r}, expected {project!r})",
        )
    if COST_CENTER_TAG not in tags:
        return decide(SKIP, f"REFUSED: no {COST_CENTER_TAG} tag")
    if tags[COST_CENTER_TAG] != cost_center:
        return decide(
            SKIP,
            f"REFUSED: other cost center ({COST_CENTER_TAG}={tags[COST_CENTER_TAG]!r}, expected {cost_center!r})",
        )

    # 2. Must really be unattached. The API filter already asks for this; this
    #    is a second, independent check.
    if volume.get("State") != "available" or volume.get("Attachments"):
        return decide(SKIP, f"not unattached (state={volume.get('State')})")

    # 3. Optional grace period, so a volume that was just detached is not
    #    collected before anyone has noticed.
    if min_age_hours and created is not None:
        age_hours = (now - created).total_seconds() / 3600
        if age_hours < min_age_hours:
            return decide(
                SKIP, f"younger than --min-age-hours ({age_hours:.1f}h < {min_age_hours}h)"
            )

    return decide(DELETE, "unattached and tagged for this project")


def list_available_volumes(ec2: Any) -> list[dict]:
    """Every unattached ("available") volume in the region, across all pages.

    Deliberately NOT filtered by tag on the server: untagged and foreign volumes
    must be listed so they can be shown as refused in the plan.
    """
    volumes: list[dict] = []
    paginator = ec2.get_paginator("describe_volumes")
    for page in paginator.paginate(Filters=[{"Name": "status", "Values": ["available"]}]):
        volumes.extend(page["Volumes"])
    return volumes


def print_plan(decisions: list[Decision], project: str, cost_center: str, region: str, delete: bool) -> None:
    mode = "DELETE MODE" if delete else "DRY RUN (nothing will be deleted)"
    print(f"== EBS garbage collection: {mode} ==")
    print(f"Region: {region}   Scope: {PROJECT_TAG}={project}  {COST_CENTER_TAG}={cost_center}")
    print(f"Unattached volumes found in region: {len(decisions)}\n")

    to_delete = [d for d in decisions if d.action == DELETE]
    skipped = [d for d in decisions if d.action == SKIP]

    print(f"Would delete ({len(to_delete)}):" if not delete else f"Will delete ({len(to_delete)}):")
    for d in to_delete:
        print(f"  {d.volume_id}  {d.size_gib:>4} GiB  {d.reason}")
    if not to_delete:
        print("  (none)")

    print(f"\nWill NOT touch ({len(skipped)}):")
    for d in skipped:
        print(f"  {d.volume_id}  {d.size_gib:>4} GiB  {d.reason}")
    if not skipped:
        print("  (none)")

    total = sum(d.size_gib for d in to_delete)
    print(f"\nTotal to delete: {len(to_delete)} volume(s), {total} GiB\n")


def recheck(ec2: Any, volume_id: str, project: str, cost_center: str) -> Decision:
    """Re-read one volume and classify it again just before deleting it."""
    vol = ec2.describe_volumes(VolumeIds=[volume_id])["Volumes"][0]
    return classify(vol, project, cost_center, min_age_hours=0)


def delete_volumes(
    ec2: Any, decisions: list[Decision], project: str, cost_center: str
) -> tuple[list[str], list[tuple[str, str]]]:
    """Delete each planned volume after re-verifying it. Returns (deleted, failed)."""
    deleted: list[str] = []
    failed: list[tuple[str, str]] = []
    for d in decisions:
        if d.action != DELETE:
            continue
        try:
            now_state = recheck(ec2, d.volume_id, project, cost_center)
            if now_state.action != DELETE:
                print(f"  SKIPPED {d.volume_id}: changed since the plan ({now_state.reason})")
                continue
            ec2.delete_volume(VolumeId=d.volume_id)
            print(f"  DELETED {d.volume_id}")
            deleted.append(d.volume_id)
        except Exception as exc:  # noqa: BLE001 - report every failure, keep going
            print(f"  FAILED  {d.volume_id}: {exc}")
            failed.append((d.volume_id, str(exc)))
    return deleted, failed


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Delete unattached EBS volumes that belong to this project. Dry run by default.",
    )
    p.add_argument("--project", required=True, help=f"Value of the {PROJECT_TAG} tag a volume must carry.")
    p.add_argument("--cost-center", required=True, help=f"Value of the {COST_CENTER_TAG} tag a volume must carry.")
    p.add_argument("--region", help="AWS region (defaults to the profile/environment region).")
    p.add_argument("--profile", help="AWS named profile to use.")
    p.add_argument(
        "--delete",
        action="store_true",
        help="Actually delete. Without this flag the script only prints what it would do.",
    )
    p.add_argument("--yes", action="store_true", help="With --delete, skip the confirmation prompt.")
    p.add_argument(
        "--min-age-hours",
        type=float,
        default=0,
        help="Skip volumes created less than this many hours ago (default: 0, no grace period).",
    )
    return p.parse_args(argv)


def main(argv: Optional[list[str]] = None, ec2_client: Any = None) -> int:
    args = parse_args(argv)

    if not args.project.strip() or not args.cost_center.strip():
        print("error: --project and --cost-center must not be empty.", file=sys.stderr)
        return 2
    if args.yes and not args.delete:
        print("error: --yes only makes sense together with --delete.", file=sys.stderr)
        return 2
    if args.min_age_hours < 0:
        print("error: --min-age-hours cannot be negative.", file=sys.stderr)
        return 2

    ec2 = ec2_client
    if ec2 is None:
        import boto3  # imported here so the pure logic can be tested without boto3

        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        if not session.region_name:
            print("error: no region. Pass --region or set AWS_REGION.", file=sys.stderr)
            return 2
        ec2 = session.client("ec2")
        region = session.region_name
    else:
        region = args.region or "test-region"

    volumes = list_available_volumes(ec2)
    decisions = [
        classify(v, args.project, args.cost_center, args.min_age_hours) for v in volumes
    ]
    # Stable order so repeated runs print the same plan.
    decisions.sort(key=lambda d: (d.action != DELETE, d.volume_id))

    print_plan(decisions, args.project, args.cost_center, region, args.delete)

    to_delete = [d for d in decisions if d.action == DELETE]
    if not args.delete:
        print("Dry run complete. Re-run with --delete to delete the volumes listed above.")
        return 0
    if not to_delete:
        print("Nothing to delete.")
        return 0

    if not args.yes:
        answer = input(f"Type 'delete' to permanently delete {len(to_delete)} volume(s): ")
        if answer.strip() != "delete":
            print("Aborted. Nothing was deleted.")
            return 0

    deleted, failed = delete_volumes(ec2, decisions, args.project, args.cost_center)
    print(f"\nDeleted {len(deleted)} volume(s); {len(failed)} failure(s).")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
