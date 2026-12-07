"""Safety and failure boundaries for the runner; never invokes providers."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run


class RunnerTests(unittest.TestCase):
    def test_all_dry_run_modes_never_spawn_children_or_modify_files(self):
        modes = [[], ["--scrape-only"], ["--pipeline-only"], ["--social-only"],
                 ["--followup-only"], ["--generate"], ["--clutch"], ["--schedule"]]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "data").mkdir()
            path = root / "data" / "leads.csv"
            path.write_text("First Name,Email\nExample,person@example.test\n")
            original = path.read_bytes()
            for mode in modes:
                with self.subTest(mode=mode), patch.object(run, "ROOT", root), \
                        patch.object(run.subprocess, "run", side_effect=AssertionError("child started")), \
                        patch("socket.socket", side_effect=AssertionError("network used")), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(run.main(["--dry-run", *mode]), 0)
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(sorted(p.name for p in (root / "data").iterdir()), ["leads.csv"])

    def test_default_is_offline_preview(self):
        with patch.object(run.subprocess, "run", side_effect=AssertionError("child started")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run.main([]), 0)

    def test_preview_uses_custom_path_and_rejects_live_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary) / "synthetic.csv"
            data.write_text("Email\nperson@example.test\nother@example.test\n")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), patch.object(run.subprocess, "run") as launch:
                self.assertEqual(run.main(["--pipeline-only", "--leads", str(data)]), 0)
                self.assertIn("Local lead rows: 2", output.getvalue())
                self.assertNotIn("person@example.test", output.getvalue())
                launch.assert_not_called()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run.main(["--live", "--pipeline-only", "--leads", str(data)])

    def test_unreadable_or_empty_csv_returns_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary) / "empty.csv"
            data.write_text("")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run.main(["--dry-run", "--leads", str(data)]), 1)

    def test_live_requires_explicit_opt_in_and_flags_do_not_conflict(self):
        with patch.object(run, "run_module") as launch, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                run.main(["--live", "--dry-run"])
            with self.assertRaises(SystemExit):
                run.main(["--live", "--pipeline-only", "--social-only"])
            launch.assert_not_called()

    def test_live_failure_stops_following_steps_and_returns_failure(self):
        with patch.object(run, "run_module", side_effect=[True, False]) as launch, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run.main(["--live"]), 1)
            self.assertEqual(launch.call_count, 2)
            self.assertEqual(launch.call_args_list[0].args[0], "engine/lead_scraper.py")
            self.assertEqual(launch.call_args_list[1].args[0], "engine/pipeline.py")

    def test_single_live_mode_returns_child_failure(self):
        for mode in ["--followup-only", "--generate", "--clutch", "--schedule"]:
            with self.subTest(mode=mode), patch.object(run, "run_module", return_value=False), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run.main(["--live", mode]), 1)


if __name__ == "__main__":
    unittest.main()
