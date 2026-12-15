"""Exercise revision selection without contacting GitHub or pushing commits."""

import json
import unittest
from unittest.mock import call, patch

import preview

OLD = "1" * 40
NEW = "2" * 40
LOCK = {"repository": preview.SOURCE, "channel": "preview", "commit": OLD}
TIP = {"object": {"sha": NEW}}
AHEAD = {"status": "ahead", "merge_base_commit": {"sha": OLD}}


def success(path):
    return {"path": f".github/workflows/{path}.yml", "event": "push", "head_branch": "master",
            "head_sha": NEW, "run_number": 1, "status": "completed", "conclusion": "success", "html_url": "run"}


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.runs = [success(name) for name in ("codeql", "website-ci", "repository-hygiene")]
        self.results = {"total_count": len(self.runs), "workflow_runs": self.runs}

    def test_plan_and_approved_revision_resolve_the_same_source(self):
        for approval in (None, NEW):
            with patch("preview.api", side_effect=[TIP, AHEAD, self.results]):
                self.assertEqual(preview.select(LOCK, approval), NEW)

    def test_current_lock_needs_no_new_commit(self):
        with patch("preview.api", return_value=TIP) as api:
            self.assertIsNone(preview.select(dict(LOCK, commit=NEW), NEW))
            api.assert_called_once()

    def test_no_implicit_stable_switch_or_rollback(self):
        for lock in (dict(LOCK, channel="stable"), dict(LOCK, repository="another/source")):
            with patch("preview.api") as api, self.assertRaises(SystemExit):
                preview.select(lock, NEW)
            api.assert_not_called()
        with patch("preview.api", return_value=TIP), self.assertRaises(SystemExit):
            preview.select(LOCK, OLD)
        for status in ("behind", "diverged"):
            with patch("preview.api", side_effect=[TIP, dict(AHEAD, status=status)]), self.assertRaises(SystemExit):
                preview.select(LOCK, NEW)

    def test_fail_closed_on_incomplete_or_mismatched_evidence(self):
        for change in ({"head_sha": OLD}, {"status": "queued"}, {"conclusion": "cancelled"},
                       {"event": "pull_request"}, {"conclusion": "failure"}, {"path": "wrong.yml"}):
            self.runs[1] = dict(success("website-ci"), **change)
            with self.subTest(change=change), patch("preview.api", side_effect=[TIP, AHEAD, self.results]), \
                    self.assertRaises(SystemExit):
                preview.select(LOCK, NEW)
        self.runs[1] = success("website-ci")
        with patch("preview.api", side_effect=[TIP, AHEAD, dict(self.results, total_count=101)]), \
                self.assertRaises(SystemExit):
            preview.select(LOCK, NEW)

    def test_website_dispatch_can_verify_a_later_source_without_rerunning_unrelated_jobs(self):
        self.runs.append(dict(success("durable-ci"), conclusion="failure"))
        self.runs.append(dict(success("website-ci"), event="workflow_dispatch", run_number=2))
        self.runs[1]["conclusion"] = "failure"
        self.results["total_count"] = len(self.runs)
        with patch("preview.api", return_value=self.results):
            preview.check_runs(NEW)
        self.runs.append(dict(success("workbench-ci"), status="queued"))
        self.results["total_count"] = len(self.runs)
        with patch("preview.api", return_value=self.results), self.assertRaises(SystemExit):
            preview.check_runs(NEW)

    def test_newer_workbench_failure_blocks_publication(self):
        self.runs.append(success("workbench-ci"))
        self.runs.append(dict(success("workbench-ci"), event="workflow_dispatch",
                              run_number=2, conclusion="failure"))
        self.results["total_count"] = len(self.runs)
        with patch("preview.api", return_value=self.results), self.assertRaises(SystemExit):
            preview.check_runs(NEW)

    def test_only_one_site_push_target_is_allowed(self):
        site = f"https://github.com/{preview.SITE}.git"
        with patch("preview.output", side_effect=["main", "", site + "\n" + site]) as output, \
                self.assertRaisesRegex(SystemExit, "Unexpected site origin"):
            preview.site_tip()
        output.assert_called_with("git", "remote", "get-url", "--push", "--all", "origin")

    def test_both_repositories_must_still_match_before_writing(self):
        for current, upstream, tip, saved in ((NEW, NEW, OLD, LOCK), (OLD, OLD, OLD, LOCK),
                                               (OLD, NEW, NEW, LOCK), (OLD, NEW, OLD, dict(LOCK, commit=NEW))):
            answers = ["main", "", f"https://github.com/{preview.SITE}.git", OLD, current]
            with patch("preview.output", side_effect=answers), patch("preview.api", return_value={"object": {"sha": upstream}}), \
                    patch("preview.LOCK") as lock, self.assertRaises(SystemExit):
                lock.read_text.return_value = json.dumps(saved)
                preview.publish(NEW, tip, LOCK)
            lock.write_text.assert_not_called()

    def test_publish_updates_only_the_reviewed_lock(self):
        with patch("preview.api", return_value=TIP), patch("preview.site_tip", return_value=OLD), \
                patch("preview.LOCK") as lock, patch("preview.subprocess.run") as run:
            lock.read_text.return_value = json.dumps(LOCK)
            lock.__str__.return_value = "source.lock.json"
            preview.publish(NEW, OLD, LOCK)
            lock.write_text.assert_called_once_with(json.dumps(dict(LOCK, commit=NEW), indent=2) + "\n")
            self.assertEqual(run.call_args_list, [
                call(["git", "commit", "--signoff", "-m", f"Publish preview {NEW[:12]}", "--",
                      "source.lock.json"], check=True),
                call(["git", "push", "origin", "HEAD:refs/heads/main"], check=True),
            ])
