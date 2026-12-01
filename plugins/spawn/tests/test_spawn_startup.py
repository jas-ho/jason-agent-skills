"""Offline startup checks using captured panes and mocked tmux/process results."""

import copy
import io
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from test_spawn_commands import SID, spawn

FIXTURES = Path(__file__).parent / "fixtures"


class StartupTests(unittest.TestCase):
    def status(
        self,
        text,
        *,
        agent="claude",
        title="Claude Code",
        command="bash",
        capture_rc=0,
        display_rc=0,
        child="codex",
        remote=False,
        expect_child=False,
        captures=3,
    ):
        entry = {
            "agent": agent,
            "pane_id": "%1",
            "server": "delegated",
            "remote": remote,
        }
        original = entry.copy()
        panes = text if isinstance(text, list) else [text] * 3
        with (
            patch.object(
                spawn,
                "tmux",
                side_effect=[
                    subprocess.CompletedProcess(
                        [], display_rc, f"{command}|{title}|123", ""
                    ),
                    *[
                        subprocess.CompletedProcess([], capture_rc, pane, "")
                        for pane in panes
                    ],
                ],
            ) as tmux,
            patch.object(spawn, "pane_child_command", return_value=child) as lookup,
            patch.object(spawn.time, "sleep") as sleep,
        ):
            status = spawn.check_status(entry)
        self.assertEqual(entry, original)
        if expect_child:
            lookup.assert_called_once_with("123")
        else:
            lookup.assert_not_called()
        # The status check only observes; it never sends input or changes settings.
        expected = ["display-message"]
        if display_rc == 0 and agent != "none":
            expected.extend(["capture-pane"] * captures)
            self.assertEqual(
                [call.args for call in sleep.call_args_list], [(1,)] * (captures - 1)
            )
        else:
            sleep.assert_not_called()
        self.assertEqual([call.args[0] for call in tmux.call_args_list], expected)
        for call in tmux.call_args_list:
            self.assertEqual(call.kwargs, {"server": "delegated"})
        return status

    def test_captured_blocking_panes_precede_title_and_process(self):
        for filename, kind in (
            ("claude-trust-dialog.txt", "folder-trust"),
            ("claude-reader-trust.txt", "folder-trust"),
            ("codex-trust-menu.txt", "folder-trust"),
            ("claude-permission.txt", "permission"),
        ):
            pane = (FIXTURES / filename).read_text()
            self.assertEqual(spawn.blocking_prompt(pane), kind)
            # Reuse real captures to test ordering for every harness. This does
            # not claim these captures represent OMP or agy menu layouts.
            for agent in ("claude", "codex", "omp", "agy"):
                for title, command in (
                    ("Claude Code", "bash"),
                    ("", "bash"),
                    ("", agent),
                ):
                    with self.subTest(
                        filename=filename, agent=agent, title=title, command=command
                    ):
                        self.assertTrue(
                            self.status(
                                pane,
                                agent=agent,
                                title=title,
                                command=command,
                                remote=True,
                                captures=1,
                            ).startswith(f"waiting at {kind}")
                        )

    def test_idle_captures_are_not_blocked(self):
        for filename, agent, title in (
            ("claude-empty.txt", "claude", "Claude Code"),
            ("codex-placeholder.txt", "codex", ""),
        ):
            with self.subTest(filename=filename):
                pane = (FIXTURES / filename).read_text()
                self.assertIsNone(spawn.blocking_prompt(pane))
                self.assertTrue(
                    self.status(
                        pane,
                        agent=agent,
                        title=title,
                        child=agent,
                        expect_child=not title,
                    ).startswith("up")
                )

    def test_case_wrapping_and_ansi(self):
        pane = (FIXTURES / "claude-reader-trust.txt").read_text()
        pane = pane.replace("trust this folder", "TRUST THIS\n FOLDER")
        self.assertEqual(
            spawn.blocking_prompt(f"\x1b[31m{pane}\x1b[0m"), "folder-trust"
        )

    def test_prompt_mentions_are_not_menus(self):
        text = 'The guide says "trust this folder" and "Do you want to proceed?"'
        self.assertIsNone(spawn.blocking_prompt(text))
        self.assertTrue(self.status(text).startswith("up"))

    def test_model_output_with_footer_substrings_stays_up(self):
        for text in (
            'The prompt was "Do you want to proceed?"\nYes, the description was entered.\nNo changes needed.',
            "Do you want to proceed?\n1. Yes, proceed\nThe description is in the center.",
            "Do you want to proceed?\nYes, that was the question.\nNo changes needed.\nEnter to confirm · Esc to cancel",
            "Do you want to proceed?\n1. Yes, proceed\nEnter to confirm\nEsc to cancel",
            "Do you want to proceed?\n1. Yes, proceed\nReenter to confirm · description to cancel",
        ):
            with self.subTest(text=text):
                self.assertIsNone(spawn.blocking_prompt(text))
                self.assertTrue(self.status(text).startswith("up"))

    def test_loading_then_menu_stops_retries(self):
        for filename, kind in (
            ("claude-reader-trust.txt", "folder-trust"),
            ("claude-permission.txt", "permission"),
        ):
            pane = (FIXTURES / filename).read_text()
            for captures in (2, 3):
                with self.subTest(filename=filename, captures=captures):
                    self.assertTrue(
                        self.status(
                            [""] * (captures - 1) + [pane], captures=captures
                        ).startswith(f"waiting at {kind}")
                    )

    def test_numbered_choice_without_cursor(self):
        pane = (FIXTURES / "claude-permission.txt").read_text().replace("❯", "")
        self.assertEqual(spawn.blocking_prompt(pane), "permission")

    def test_menu_requires_choices_and_footer(self):
        lines = (FIXTURES / "claude-reader-trust.txt").read_text().splitlines()
        without_choices = "\n".join(line for line in lines if "No, exit" not in line)
        without_choices = without_choices.replace(
            "Yes, I trust this folder", 'The guide says "trust this folder"'
        )
        self.assertIsNone(spawn.blocking_prompt(without_choices))
        self.assertIsNone(spawn.blocking_prompt("\n".join(lines[:-1])))

    def test_failed_capture_does_not_claim_startup(self):
        for title in ("Claude Code", ""):
            for command in ("bash", "agy"):
                for text in ("", (FIXTURES / "claude-empty.txt").read_text()):
                    with self.subTest(title=title, command=command, text=bool(text)):
                        self.assertIn(
                            "unverified",
                            self.status(
                                text,
                                title=title,
                                command=command,
                                capture_rc=1,
                                captures=1,
                            ),
                        )

    def test_launch_failure_takes_priority(self):
        text = (FIXTURES / "claude-reader-trust.txt").read_text()
        self.assertTrue(
            self.status(text + "\nexited with status 1", captures=1).startswith(
                "agent failed"
            )
        )

    def test_closed_window_and_plain_shell(self):
        self.assertTrue(self.status("", display_rc=1).startswith("window closed"))
        self.assertEqual(self.status("", agent="none"), "shell ready (bash)")

    def test_unblocked_process_and_remote_status(self):
        for agent in ("codex", "omp", "agy"):
            with self.subTest(agent=agent):
                self.assertEqual(
                    self.status(
                        "", agent=agent, title="", child=agent, expect_child=True
                    ),
                    f"up ({agent})",
                )
                self.assertEqual(
                    self.status("", agent=agent, title="", command=agent),
                    f"up ({agent})",
                )
        self.assertIn("remote control requested", self.status("", remote=True))
        self.assertTrue(
            self.status("", title="", child=None, expect_child=True).startswith(
                "agent not detected"
            )
        )

    def test_delegated_codex_requires_explicit_supported_policy(self):
        base = {"name": "task", "agent": "codex", "prompt": "work", "dir": "/"}
        self.assertEqual(spawn.validate([base]), [])
        for launch in (
            {},
            {"resume": SID, "prompt": ""},
            {"resume": SID, "branch": True},
        ):
            delegated = {**base, **launch, "mode": "delegated"}
            for policy in ({}, {"approval": None}, {"approval": ""}):
                with self.subTest(launch=launch, policy=policy):
                    errors = spawn.validate([{**delegated, **policy}])
                    self.assertTrue(
                        any("explicit 'approval'" in error for error in errors)
                    )
                    self.assertTrue(
                        any("'on-request' may wait" in error for error in errors)
                    )
            for approval in ("", "untrusted", "on-failure", "NEVER", False, 0, [], {}):
                with self.subTest(launch=launch, approval=approval):
                    self.assertTrue(
                        spawn.validate([{**delegated, "approval": approval}])
                    )
            for approval in ("never", "on-request"):
                task = {**delegated, "approval": approval}
                original = copy.deepcopy(task)
                self.assertEqual(spawn.validate([task]), [])
                self.assertEqual(task, original)
                self.assertNotIn("sandbox", task)
                command = spawn.build_command(
                    "codex",
                    task.get("branch", False),
                    task.get("resume"),
                    None,
                    None,
                    approval=approval,
                )
                self.assertIn(f"-a {approval}", command)
                self.assertNotIn(" -s ", command)

    def test_missing_or_invalid_policy_rejected_before_any_launch(self):
        task = {
            "name": "task",
            "agent": "codex",
            "prompt": "work",
            "dir": "/",
            "mode": "delegated",
        }
        for policy in (
            {},
            {"approval": None},
            {"approval": ""},
            {"approval": "invalid"},
        ):
            tasks = [{**task, "approval": "never"}, {**task, **policy}]
            with (
                self.subTest(policy=policy),
                patch.object(spawn.sys, "argv", ["spawn", "-"]),
                patch.object(spawn.sys, "stdin", io.StringIO(json.dumps(tasks))),
                patch.object(spawn.sys, "stderr", io.StringIO()),
                patch.object(spawn, "spawn") as launch,
                patch.object(spawn, "tmux") as tmux,
            ):
                self.assertEqual(spawn.main(), 2)
            launch.assert_not_called()
            tmux.assert_not_called()


if __name__ == "__main__":
    unittest.main()
