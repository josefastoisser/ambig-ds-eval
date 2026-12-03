"""Offline tests for release.py (no network, no data, no model calls)."""
from pathlib import Path
from unittest import mock
import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import release  # noqa: E402


def quiet(function, *args, **kwargs):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
        try:
            return function(*args, **kwargs), buffer.getvalue()
        except SystemExit as error:
            return error, buffer.getvalue()


class CaseSelection(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(release.parse_cases('036'), [36])
        self.assertEqual(release.parse_cases('040, 006,036'), [6, 36, 40])
        self.assertEqual(len(release.parse_cases('all')), 50)

    def test_unknown_case_exits_cleanly(self):
        with self.assertRaises(SystemExit) as context:
            release.get_case('999')
        self.assertIn('Unknown case', str(context.exception))


class Acquisition(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data, True)

    def test_http_failure_is_reported_not_raised(self):
        sources = release.selected_sources('040')
        with mock.patch.object(release, 'fetch_http', side_effect=urllib.error.URLError('offline')):
            (results, _) = quiet(release.acquire, sources, self.data, True, True)
        status, message = results['employment']
        self.assertEqual(status, 'failed')
        self.assertIn('Download it by hand', message)
        self.assertIn(str(self.data), message)

    def test_existing_file_is_not_downloaded_again(self):
        target = self.data / 'employment' / 'employment_08_09.xlsx'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'x')
        with mock.patch.object(release, 'fetch_http') as downloader:
            (results, _) = quiet(release.acquire, release.selected_sources('040'), self.data, True, False)
        downloader.assert_not_called()
        self.assertEqual(results['employment'][0], 'ok')

    def test_missing_kaggle_cli_gives_manual_instructions(self):
        sources = release.selected_sources('006')
        with mock.patch.object(release, 'kaggle_status', return_value=(False, False)):
            (results, _) = quiet(release.acquire, sources, self.data, True, True)
        status, message = results['barista-bench']
        self.assertEqual(status, 'failed')
        self.assertIn('Kaggle CLI is not installed', message)
        self.assertIn('https://www.kaggle.com/competitions/barista-bench/data', message)

    def test_rules_refusal_points_to_rules_page(self):
        source = release.data_access()['barista-bench']
        message = release.kaggle_failure(source, '403 - Forbidden')
        self.assertIn('https://www.kaggle.com/competitions/barista-bench/rules', message)

    def test_plan_does_nothing(self):
        (results, _) = quiet(release.acquire, release.selected_sources('036'), self.data, False, True)
        self.assertEqual(results['ett-temperature'][0], 'planned')
        self.assertEqual(list(self.data.iterdir()), [])


class Verification(unittest.TestCase):
    def setUp(self):
        self.case = release.get_case(1)
        self.package = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.package, True)
        released = ROOT / self.case['primary_package_root']
        for name in ('ambig', 'A', 'B'):
            (self.package / name).mkdir()
            shutil.copy(released / name / 'prompt.md', self.package / name / 'prompt.md')
        (self.package / 'researcher-only').mkdir()
        shutil.copy(released / 'researcher-only' / 'BUILD.json', self.package / 'researcher-only' / 'BUILD.json')

    def test_identical_package_is_faithful(self):
        verdict, lines = release.verify_package(self.case, self.package, run_check=False)
        self.assertEqual(verdict, 'FAITHFUL', lines)

    def test_changed_prompt_is_detected(self):
        with (self.package / 'A' / 'prompt.md').open('a') as handle:
            handle.write('\nextra')
        verdict, lines = release.verify_package(self.case, self.package, run_check=False)
        self.assertEqual(verdict, 'DIFFERS')
        self.assertTrue(any('full_A' in line for line in lines))

    def test_changed_row_count_is_detected(self):
        path = self.package / 'researcher-only' / 'BUILD.json'
        build = json.loads(path.read_text())
        build['n_test'] = build['n_test'] + 1
        path.write_text(json.dumps(build))
        verdict, lines = release.verify_package(self.case, self.package, run_check=False)
        self.assertEqual(verdict, 'DIFFERS')
        self.assertTrue(any('n_test' in line for line in lines))

    def test_difference_mentions_library_versions_when_they_differ(self):
        path = self.package / 'researcher-only' / 'BUILD.json'
        build = json.loads(path.read_text())
        build['n_test'] = build['n_test'] + 1
        path.write_text(json.dumps(build))
        with mock.patch.object(release, 'library_mismatches', return_value=['numpy 1.0 (builders: 2.5.3)']):
            verdict, lines = release.verify_package(self.case, self.package, run_check=False)
        self.assertEqual(verdict, 'DIFFERS')
        self.assertTrue(any('libraries differ' in line for line in lines))

    def test_missing_package(self):
        verdict, _ = release.verify_package(self.case, self.package / 'nothing', run_check=False)
        self.assertEqual(verdict, 'MISSING')


class PrepareAndDoctor(unittest.TestCase):
    def test_prepare_stops_when_locked_inputs_are_missing(self):
        work = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, work, True)
        args = argparse.Namespace(case='029', work_dir=work, data_root=work / 'data', raw_data=None, output=None,
                                  extra=[], execute=True, plan=False, attempt_anyway=False)
        with mock.patch.object(release, 'LOCKED_INPUT_DIRS', [work / 'no-locked-inputs']):
            result, output = quiet(release.prepare, args)
        self.assertIsInstance(result, SystemExit)
        self.assertIn('locked inputs are missing', str(result))

    def test_prepare_finds_locked_inputs_in_a_folder(self):
        folder = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, folder, True)
        with mock.patch.object(release, 'LOCKED_INPUT_DIRS', [folder]):
            needed = release.missing_materials(29)
            self.assertTrue(needed)
            for relative in needed:
                (folder / '029' / relative).parent.mkdir(parents=True, exist_ok=True)
                (folder / '029' / relative).write_text('x')
            self.assertEqual(release.missing_materials(29), [])

    def test_prepare_asks_for_fetch_when_data_is_absent(self):
        work = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, work, True)
        args = argparse.Namespace(case='040', work_dir=work / 'w', data_root=work / 'data', raw_data=None, output=None,
                                  extra=[], execute=True, plan=False, attempt_anyway=False)
        result, _ = quiet(release.prepare, args)
        self.assertIsInstance(result, SystemExit)
        self.assertIn('release.py fetch 040', str(result))

    def test_doctor_runs_and_names_the_case_source(self):
        args = argparse.Namespace(case='040', data_root=Path(tempfile.gettempdir()))
        _, output = quiet(release.doctor, args)
        self.assertIn('Case 040', output)
        self.assertIn('employment', output)

    def test_reconstruct_reports_manual_step_and_continues(self):
        work = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, work, True)
        args = argparse.Namespace(case='006,040', work_dir=work / 'w', data_root=work / 'data', skip_fetch=False,
                                  attempt_anyway=False, no_check=True)
        failing = {'x': ('failed', 'accept the rules')}
        with mock.patch.object(release, 'acquire', return_value=failing):
            result, output = quiet(release.reconstruct, args)
        self.assertEqual(result.code, 1)
        self.assertIn('006', output); self.assertIn('040', output)
        self.assertIn('needs manual step', output)


class Urls(unittest.TestCase):
    def test_non_ascii_file_names_are_encoded(self):
        import urllib.parse
        url = 'https://raw.githubusercontent.com/x/y/abc/Guía_Confiabilidad.pdf'
        encoded = urllib.parse.quote(url, safe="/:?=&%@+,;~!$'()*")
        encoded.encode('ascii')
        self.assertIn('Gu%C3%ADa', encoded)


class Metadata(unittest.TestCase):
    def test_every_source_is_reachable_by_a_case(self):
        sources = release.data_access()
        used = {c['source_id'] for c in release.read_cases()}
        self.assertEqual(used, set(sources))

    def test_requirements_cover_doctor_checks(self):
        self.assertGreaterEqual(len(release.pinned_requirements()), 5)


class HtmlInsteadOfData(unittest.TestCase):
    def test_bot_check_page_is_rejected(self):
        class Page(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with tempfile.TemporaryDirectory() as tmp, mock.patch('urllib.request.urlopen', return_value=Page(b'<!doctype html><html>bot check</html>')):
            target = Path(tmp) / 'SAheart.csv'
            with self.assertRaises(ValueError):
                release.fetch_http('https://example.org/SAheart.data', target)
            self.assertFalse(target.exists())


class InterruptedDownloads(unittest.TestCase):
    def test_kaggle_partial_marker_means_unfinished(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'source.zip.kaggle-partial').write_text('{}')  # marker left with no archive
            self.assertTrue(release.archives_incomplete(folder))

    def test_stalled_command_is_stopped(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(release, 'STALL_SECONDS', 1), mock.patch.object(release, 'STALL_BYTES', 10):
            code, _, stalled = quiet(release.run_streaming, [sys.executable, '-c', 'import time; time.sleep(120)'],
                                     watch=Path(tmp))[0]
            self.assertTrue(stalled)
            self.assertNotEqual(code, 0)

    def test_growing_download_is_not_stopped(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(release, 'STALL_SECONDS', 1), mock.patch.object(release, 'STALL_BYTES', 10):
            writer = ('import time, pathlib\n'
                      f'p = pathlib.Path({tmp!r}) / "f"\n'
                      'for _ in range(4):\n    p.open("ab").write(b"x" * 1000); time.sleep(0.5)')
            code, _, stalled = quiet(release.run_streaming, [sys.executable, '-c', writer], watch=Path(tmp))[0]
            self.assertFalse(stalled)
            self.assertEqual(code, 0)


if __name__ == '__main__':
    unittest.main()
