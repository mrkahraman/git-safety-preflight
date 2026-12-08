"""Tests using disposable local Git repositories; no remote GitHub contact."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from git_safety_preflight import InspectionError, github_destination, inspect, preflight


REPO_URL = 'https://github.com/example-org/example-project.git'


def git(where, *args):
    cp = subprocess.run(['git', '-C', str(where), *args], capture_output=True,
                        text=True, check=False)
    if cp.returncode:
        raise AssertionError('Temporary Git setup failed')
    return cp.stdout.strip()


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        git(self.repo, 'init', '--quiet')
        git(self.repo, 'checkout', '-b', 'feature/demo')
        git(self.repo, '-c', 'user.name=Demo', '-c', 'user.email=demo@example.invalid',
            'commit', '--allow-empty', '--quiet', '-m', 'Initial synthetic commit')
        git(self.repo, 'remote', 'add', 'origin', REPO_URL)

    def run_check(self, **overrides):
        settings = {'source_branch': 'feature/demo', 'target_branch': 'feature/demo',
                    'remote_name': 'origin', 'expected_remote_url': REPO_URL}
        settings.update(overrides)
        return preflight(self.repo, **settings)

    def test_clean_repo_passes_local_only(self):
        r = self.run_check()
        self.assertEqual(r['result'], 'LOCAL_PREFLIGHT_PASSED')
        self.assertIs(r['push_authorized'], False)
        self.assertEqual(r['network_requests'], 0)

    def test_observed_branch_is_not_approval(self):
        git(self.repo, 'checkout', '-b', 'feature/other')
        r = self.run_check()
        self.assertEqual(r['observed']['current_branch'], 'feature/other')
        self.assertFalse(r['checks']['approved_source_branch'])

    def test_untracked_file_blocks(self):
        (self.repo / 'untracked.txt').write_text('hello')
        self.assertEqual(self.run_check()['result'], 'BLOCKED')

    def test_tracked_edit_blocks(self):
        (self.repo / 'tracked.txt').write_text('initial')
        git(self.repo, 'add', 'tracked.txt')
        git(self.repo, '-c', 'user.name=Demo', '-c', 'user.email=demo@example.invalid',
            'commit', '--quiet', '-m', 'Add synthetic file')
        (self.repo / 'tracked.txt').write_text('modified')
        self.assertFalse(self.run_check()['checks']['clean_worktree'])

    def test_main_protected(self):
        git(self.repo, 'checkout', '-b', 'main')
        r = self.run_check(source_branch='main', target_branch='main')
        self.assertEqual(r['result'], 'BLOCKED')

    def test_wrong_remote_blocks(self):
        self.assertFalse(self.run_check(expected_remote_url='https://github.com/elsewhere/repo.git')['checks']['approved_remote'])

    def test_missing_remote_blocks(self):
        self.assertFalse(self.run_check(remote_name='missing')['checks']['approved_remote'])

    def test_different_push_url_blocks(self):
        git(self.repo, 'remote', 'set-url', '--push', 'origin',
            'https://github.com/example-org/other-project.git')
        r = self.run_check()
        self.assertFalse(r['checks']['approved_remote'])
        self.assertEqual(r['result'], 'BLOCKED')

    def test_git_inspection_error_fails_closed(self):
        with patch('git_safety_preflight.git_local', side_effect=InspectionError('simulated')):
            r = self.run_check()
        self.assertEqual(r['result'], 'BLOCKED')
        self.assertEqual(r['observed']['working_tree'], 'UNKNOWN')
        self.assertIn('Local repository state unavailable', r['blockers'])

    def test_proposed_remote_does_not_authorize_push(self):
        r = self.run_check()
        self.assertTrue(r['checks']['approved_remote'])
        self.assertIs(r['push_authorized'], False)

    def test_invalid_branch_blocks(self):
        self.assertFalse(self.run_check(target_branch='main')['checks']['target_allowed'])

    def test_bad_branch_format_blocks(self):
        self.assertFalse(self.run_check(source_branch='feature/a..b', target_branch='feature/a..b')['checks']['target_allowed'])

    def test_credentials_not_exposed(self):
        git(self.repo, 'remote', 'set-url', 'origin', 'https://user:secret@github.com/example-org/example-project.git')
        rendered = json.dumps(self.run_check())
        self.assertNotIn('secret', rendered)
        self.assertNotIn('user:', rendered)
        self.assertEqual(self.run_check()['result'], 'BLOCKED')

    def test_missing_repo_fails_closed(self):
        r = preflight(self.repo / 'missing', source_branch='feature/demo',
                      target_branch='feature/demo', remote_name='origin',
                      expected_remote_url=REPO_URL)
        self.assertEqual(r['result'], 'BLOCKED')
        self.assertEqual(r['observed']['working_tree'], 'UNKNOWN')

    def test_inspection_minimizes_path(self):
        r = inspect(self.repo)
        self.assertNotIn(str(self.repo.parent), json.dumps(r))
        self.assertEqual(r['current_branch'], 'feature/demo')

    def test_detects_new_worktree(self):
        worktree = self.repo.parent / (self.repo.name + '-linked')
        self.addCleanup(lambda: git(self.repo, 'worktree', 'remove', '--force', str(worktree)) if worktree.exists() else None)
        git(self.repo, 'worktree', 'add', '--quiet', '-b', 'feature/linked', str(worktree))
        self.assertEqual(inspect(self.repo)['worktree_count'], 2)

    def test_all_inspections_are_local(self):
        with patch('subprocess.run', wraps=subprocess.run) as called:
            self.run_check()
        commands = [args[0][0] for args in called.call_args_list]
        self.assertTrue(all(isinstance(x, list) and x[0] == 'git' for x in commands))
        self.assertFalse(any('push' in x or 'fetch' in x for x in commands))


class UrlTests(unittest.TestCase):
    def test_valid_destination(self):
        self.assertEqual(github_destination(REPO_URL), 'github.com/example-org/example-project')

    def test_reject_userinfo(self):
        self.assertIsNone(github_destination('https://user:token@github.com/example/project.git'))

    def test_reject_query(self):
        self.assertIsNone(github_destination('https://github.com/example/project.git?token=x'))

    def test_reject_lookalike(self):
        self.assertIsNone(github_destination('https://github.com.example.invalid/example/repo'))

    def test_reject_local_url(self):
        self.assertIsNone(github_destination('file:///home/demo/git'))

    def test_reject_dot_owner(self):
        self.assertIsNone(github_destination('https://github.com/./repo.git'))

    def test_reject_ambiguous_path(self):
        self.assertIsNone(github_destination('https://github.com//owner/repo.git'))


if __name__ == '__main__':
    unittest.main()
