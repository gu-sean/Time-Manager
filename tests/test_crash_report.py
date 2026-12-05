import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from time_manager import crash_report


def _make_exc() -> Exception:
    try:
        raise ValueError("boom")
    except ValueError as exc:
        return exc


class BuildCrashReportTests(unittest.TestCase):
    def test_report_includes_exception_and_environment(self) -> None:
        with TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            report = crash_report.build_crash_report(_make_exc(), data_dir)

        self.assertIn("ValueError", report)
        self.assertIn("boom", report)
        self.assertIn(crash_report.hide_user_folder(str(data_dir)), report)

    def test_report_includes_recent_log_lines(self) -> None:
        with TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            (data_dir / "time-manager.log").write_text("line1\nline2\nline3\n", encoding="utf-8")
            report = crash_report.build_crash_report(_make_exc(), data_dir)

        self.assertIn("line3", report)

    def test_report_handles_missing_log_file(self) -> None:
        with TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            report = crash_report.build_crash_report(_make_exc(), data_dir)

        self.assertIn("로그 파일을 읽을 수 없어요", report)


class HideUserFolderTests(unittest.TestCase):
    """진단에 필요 없는 Windows 사용자 이름은 보고서에 넣지 않음."""

    def test_the_user_folder_is_hidden_everywhere_in_the_report(self) -> None:
        home = Path.home()
        with TemporaryDirectory(dir=home) as temp_dir:
            data_dir = Path(temp_dir)
            (data_dir / "time-manager.log").write_text(f"INFO started with data dir {data_dir}\n", encoding="utf-8")
            report = crash_report.build_crash_report(_make_exc(), data_dir)

        self.assertNotIn(str(home).lower(), report.lower())
        self.assertIn("%USERPROFILE%", report)
        self.assertIn("started with data dir", report)

    def test_slashes_and_letter_case_do_not_matter(self) -> None:
        home = str(Path.home())
        text = f"{home.upper()}/a.py and {home.replace(chr(92), '/')}"
        self.assertEqual(crash_report.hide_user_folder(text), "%USERPROFILE%/a.py and %USERPROFILE%")

    def test_another_folder_that_only_starts_the_same_is_kept(self) -> None:
        other = f"{Path.home()}2\\notes.txt"
        self.assertEqual(crash_report.hide_user_folder(other), other)


class HandleCrashTests(unittest.TestCase):
    def test_writes_report_file_copies_clipboard_and_opens_form(self) -> None:
        with TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "nested"
            with patch("time_manager.crash_report.subprocess.run") as mock_run, patch(
                "time_manager.crash_report.webbrowser.open"
            ) as mock_open, patch("time_manager.crash_report.ctypes.windll.user32.MessageBoxW") as mock_box:
                crash_report.handle_crash(_make_exc(), data_dir)

            crash_file = data_dir / "last-crash.txt"
            self.assertTrue(crash_file.exists())
            self.assertIn("ValueError", crash_file.read_text(encoding="utf-8"))
            mock_run.assert_called_once()
            mock_open.assert_called_once_with(crash_report.REPORT_FORM_URL)
            mock_box.assert_called_once()

    def test_never_raises_even_if_everything_fails(self) -> None:
        with TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            with patch("time_manager.crash_report.subprocess.run", side_effect=OSError("no clip")), patch(
                "time_manager.crash_report.webbrowser.open", side_effect=OSError("no browser")
            ), patch("time_manager.crash_report.ctypes.windll.user32.MessageBoxW", side_effect=OSError("no gui")):
                crash_report.handle_crash(_make_exc(), data_dir)  # 예외가 발생하면 안 됨


if __name__ == "__main__":
    unittest.main()
