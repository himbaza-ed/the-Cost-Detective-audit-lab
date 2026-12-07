"""Tests for gc_ebs_volumes.py. They use a fake EC2 client: no AWS calls, no boto3.

Run from the scripts/ directory:  python -m unittest -v
"""

import contextlib
import datetime as dt
import io
import unittest
from unittest import mock

import gc_ebs_volumes as gc

PROJECT = "cost-detective-audit-lab"
CC = "CC-1234"
NOW = dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.timezone.utc)
OLD = NOW - dt.timedelta(days=3)


def vol(vid, tags=None, state="available", attachments=None, created=OLD, size=8):
    v = {
        "VolumeId": vid,
        "State": state,
        "Attachments": attachments or [],
        "CreateTime": created,
        "Size": size,
    }
    if tags is not None:
        v["Tags"] = [{"Key": k, "Value": val} for k, val in tags.items()]
    return v


OURS = {"Project": PROJECT, "CostCenter": CC}


class FakeEC2:
    """Just enough of the EC2 client for the script."""

    def __init__(self, volumes):
        self.volumes = {v["VolumeId"]: v for v in volumes}
        self.deleted = []
        self.delete_calls = 0

    def get_paginator(self, name):
        assert name == "describe_volumes"
        outer = self

        class Paginator:
            def paginate(self, Filters):
                assert Filters == [{"Name": "status", "Values": ["available"]}]
                avail = [v for v in outer.volumes.values() if v["State"] == "available"]
                # two pages, to prove pagination is handled
                yield {"Volumes": avail[: len(avail) // 2]}
                yield {"Volumes": avail[len(avail) // 2 :]}

        return Paginator()

    def describe_volumes(self, VolumeIds):
        return {"Volumes": [self.volumes[i] for i in VolumeIds]}

    def delete_volume(self, VolumeId):
        self.delete_calls += 1
        self.deleted.append(VolumeId)
        del self.volumes[VolumeId]


def run(argv, ec2, stdin=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        if stdin is not None:
            with mock.patch("builtins.input", return_value=stdin):
                code = gc.main(argv, ec2_client=ec2)
        else:
            code = gc.main(argv, ec2_client=ec2)
    return code, out.getvalue()


BASE = ["--project", PROJECT, "--cost-center", CC, "--region", "us-east-1"]


class ClassifyTests(unittest.TestCase):
    def c(self, v, **kw):
        return gc.classify(v, PROJECT, CC, now=NOW, **kw)

    def test_matching_unattached_volume_is_deleted(self):
        self.assertEqual(self.c(vol("vol-1", OURS)).action, gc.DELETE)

    def test_untagged_volume_is_refused(self):
        d = self.c(vol("vol-1"))  # no Tags key at all
        self.assertEqual(d.action, gc.SKIP)
        self.assertIn("untagged", d.reason)

    def test_volume_with_only_unrelated_tags_is_refused(self):
        self.assertEqual(self.c(vol("vol-1", {"Name": "scratch"})).action, gc.SKIP)

    def test_other_project_is_refused(self):
        d = self.c(vol("vol-1", {"Project": "payments", "CostCenter": CC}))
        self.assertEqual(d.action, gc.SKIP)
        self.assertIn("another project", d.reason)

    def test_project_prefix_is_not_a_match(self):
        d = self.c(vol("vol-1", {"Project": PROJECT + "-2", "CostCenter": CC}))
        self.assertEqual(d.action, gc.SKIP)

    def test_missing_cost_center_is_refused(self):
        d = self.c(vol("vol-1", {"Project": PROJECT}))
        self.assertEqual(d.action, gc.SKIP)
        self.assertIn("CostCenter", d.reason)

    def test_other_cost_center_is_refused(self):
        d = self.c(vol("vol-1", {"Project": PROJECT, "CostCenter": "CC-9999"}))
        self.assertEqual(d.action, gc.SKIP)

    def test_tag_values_are_case_sensitive(self):
        d = self.c(vol("vol-1", {"Project": PROJECT.upper(), "CostCenter": CC}))
        self.assertEqual(d.action, gc.SKIP)

    def test_attached_volume_is_never_deleted_even_if_ours(self):
        v = vol("vol-1", OURS, state="in-use", attachments=[{"InstanceId": "i-1"}])
        self.assertEqual(self.c(v).action, gc.SKIP)

    def test_available_state_with_attachment_record_is_skipped(self):
        v = vol("vol-1", OURS, attachments=[{"InstanceId": "i-1"}])
        self.assertEqual(self.c(v).action, gc.SKIP)

    def test_min_age_skips_young_volume(self):
        young = vol("vol-1", OURS, created=NOW - dt.timedelta(hours=2))
        d = self.c(young, min_age_hours=24)
        self.assertEqual(d.action, gc.SKIP)
        self.assertIn("younger", d.reason)

    def test_min_age_allows_old_volume(self):
        self.assertEqual(self.c(vol("vol-1", OURS), min_age_hours=24).action, gc.DELETE)

    def test_foreign_young_volume_is_reported_as_not_ours(self):
        """Ownership is decided first, so a foreign volume is never described as just 'too young'."""
        young = vol("vol-1", {"Project": "payments", "CostCenter": CC}, created=NOW)
        self.assertIn("another project", self.c(young, min_age_hours=24).reason)


class EndToEndTests(unittest.TestCase):
    def fleet(self):
        return FakeEC2(
            [
                vol("vol-ours-1", OURS),
                vol("vol-ours-2", OURS),
                vol("vol-untagged"),
                vol("vol-other", {"Project": "payments", "CostCenter": CC}),
                vol("vol-wrong-cc", {"Project": PROJECT, "CostCenter": "CC-9999"}),
                vol("vol-inuse", OURS, state="in-use", attachments=[{"InstanceId": "i-1"}]),
            ]
        )

    def test_dry_run_is_the_default_and_deletes_nothing(self):
        ec2 = self.fleet()
        code, out = run(BASE, ec2)
        self.assertEqual(code, 0)
        self.assertEqual(ec2.delete_calls, 0)
        self.assertIn("DRY RUN", out)
        self.assertIn("vol-ours-1", out)

    def test_plan_lists_deletions_and_refusals_with_reasons(self):
        _, out = run(BASE, self.fleet())
        self.assertIn("Would delete (2):", out)
        self.assertIn("vol-untagged", out)
        self.assertIn("untagged", out)
        self.assertIn("vol-other", out)
        self.assertIn("another project", out)
        self.assertNotIn("vol-inuse", out)  # in-use is not even listed: it is not unattached

    def test_delete_removes_only_our_unattached_volumes(self):
        ec2 = self.fleet()
        code, _ = run(BASE + ["--delete", "--yes"], ec2)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(ec2.deleted), ["vol-ours-1", "vol-ours-2"])
        for foreign in ("vol-untagged", "vol-other", "vol-wrong-cc", "vol-inuse"):
            self.assertIn(foreign, ec2.volumes)

    def test_plan_is_printed_before_anything_is_deleted(self):
        ec2 = self.fleet()
        seen = {}
        original = ec2.delete_volume

        def spy(VolumeId):
            seen.setdefault("calls_before_first_delete", ec2.delete_calls)
            return original(VolumeId=VolumeId)

        ec2.delete_volume = spy
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            gc.main(BASE + ["--delete", "--yes"], ec2_client=ec2)
        text = out.getvalue()
        self.assertLess(text.index("Will delete (2):"), text.index("DELETED"))
        self.assertEqual(seen["calls_before_first_delete"], 0)

    def test_confirmation_prompt_abort_deletes_nothing(self):
        ec2 = self.fleet()
        code, out = run(BASE + ["--delete"], ec2, stdin="no")
        self.assertEqual(code, 0)
        self.assertEqual(ec2.delete_calls, 0)
        self.assertIn("Aborted", out)

    def test_confirmation_prompt_accepts_delete(self):
        ec2 = self.fleet()
        code, _ = run(BASE + ["--delete"], ec2, stdin="delete")
        self.assertEqual(code, 0)
        self.assertEqual(len(ec2.deleted), 2)

    def test_volume_attached_after_the_plan_is_skipped(self):
        ec2 = self.fleet()
        plan = [gc.classify(v, PROJECT, CC) for v in ec2.volumes.values()]
        # between the plan and the deletion, someone attaches vol-ours-1
        ec2.volumes["vol-ours-1"]["State"] = "in-use"
        ec2.volumes["vol-ours-1"]["Attachments"] = [{"InstanceId": "i-9"}]
        with contextlib.redirect_stdout(io.StringIO()):
            deleted, failed = gc.delete_volumes(ec2, plan, PROJECT, CC)
        self.assertNotIn("vol-ours-1", ec2.deleted)
        self.assertIn("vol-ours-2", deleted)
        self.assertEqual(failed, [])

    def test_volume_retagged_after_the_plan_is_skipped(self):
        ec2 = self.fleet()
        plan = [gc.classify(v, PROJECT, CC) for v in ec2.volumes.values()]
        ec2.volumes["vol-ours-2"]["Tags"] = [{"Key": "Project", "Value": "payments"}]
        with contextlib.redirect_stdout(io.StringIO()):
            gc.delete_volumes(ec2, plan, PROJECT, CC)
        self.assertNotIn("vol-ours-2", ec2.deleted)

    def test_failed_deletion_is_reported_and_exit_code_is_1(self):
        ec2 = self.fleet()
        original = ec2.delete_volume

        def flaky(VolumeId):
            if VolumeId == "vol-ours-1":
                raise RuntimeError("VolumeInUse")
            return original(VolumeId=VolumeId)

        ec2.delete_volume = flaky
        code, out = run(BASE + ["--delete", "--yes"], ec2)
        self.assertEqual(code, 1)
        self.assertIn("FAILED  vol-ours-1", out)
        self.assertIn("vol-ours-2", ec2.deleted)  # one failure does not stop the rest

    def test_nothing_to_delete_is_success(self):
        ec2 = FakeEC2([vol("vol-untagged")])
        code, out = run(BASE + ["--delete", "--yes"], ec2)
        self.assertEqual(code, 0)
        self.assertEqual(ec2.delete_calls, 0)
        self.assertIn("Nothing to delete", out)

    def test_yes_without_delete_is_rejected(self):
        code, _ = run(BASE + ["--yes"], FakeEC2([]))
        self.assertEqual(code, 2)

    def test_empty_scope_is_rejected(self):
        code, _ = run(["--project", " ", "--cost-center", CC, "--region", "x"], FakeEC2([]))
        self.assertEqual(code, 2)

    def test_project_and_cost_center_are_required(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                gc.parse_args(["--region", "us-east-1"])

    def test_min_age_flag_is_applied(self):
        ec2 = FakeEC2([vol("vol-new", OURS, created=dt.datetime.now(dt.timezone.utc))])
        code, out = run(BASE + ["--delete", "--yes", "--min-age-hours", "24"], ec2)
        self.assertEqual(code, 0)
        self.assertEqual(ec2.delete_calls, 0)
        self.assertIn("younger", out)


if __name__ == "__main__":
    unittest.main()
