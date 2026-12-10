import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import web


class DeleteRedirectTests(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        self.archive = Path(temporary_dir.name)
        config = self.archive / "watchman.conf"
        config.write_text("RETENTION_MODE=off\n", encoding="utf-8")
        patches = patch.multiple(
            web,
            ARCHIVE_DIR=self.archive,
            CONFIG_PATH=str(config),
            RETENTION_HISTORY_FILE=self.archive / ".retention_history.json",
            STARRED_FILE=self.archive / ".starred.json",
            create=True,
        )
        patches.start()
        self.addCleanup(patches.stop)
        self.client = web.app.test_client()
        self.date = "2026-01-02"

    def delete_clips(self, mode, filenames):
        if mode == "bulk":
            path = f"/bulk/{self.date}"
            data = {"action": "delete", "selected": filenames}
        else:
            path = f"/delete/{self.date}/{filenames[0]}"
            data = {}
        return self.client.post(
            path,
            data=data,
            headers={
                "Origin": "http://localhost",
                "X-Requested-With": "XMLHttpRequest",
            },
            follow_redirects=True,
        )

    def test_deleting_all_clips_returns_to_home(self):
        for mode in ("bulk", "single"):
            for other_day_exists in (False, True):
                with self.subTest(mode=mode, other_day_exists=other_day_exists):
                    other_day = self.archive / "2026-01-01"
                    if other_day.exists():
                        (other_day / "other.mp4").unlink()
                        other_day.rmdir()
                    if other_day_exists:
                        other_day.mkdir(exist_ok=True)
                        (other_day / "other.mp4").touch()
                    date_dir = self.archive / self.date
                    date_dir.mkdir()
                    filenames = ["first.mp4", "second.mp4"] if mode == "bulk" else ["first.mp4"]
                    for filename in filenames:
                        (date_dir / filename).touch()

                    response = self.delete_clips(mode, filenames)

                    self.assertFalse(date_dir.exists())
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.request.path, "/")

    def test_deleting_some_clips_stays_on_date(self):
        for mode in ("bulk", "single"):
            with self.subTest(mode=mode):
                date_dir = self.archive / self.date
                date_dir.mkdir(exist_ok=True)
                (date_dir / "first.mp4").touch()
                remaining = date_dir / "remaining.mp4"
                remaining.touch()

                response = self.delete_clips(mode, ["first.mp4"])

                self.assertFalse((date_dir / "first.mp4").exists())
                self.assertTrue(remaining.exists())
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.request.path, f"/date/{self.date}")


if __name__ == "__main__":
    unittest.main()
