import importlib.util
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('export_sql', Path(__file__).parents[1] / 'scripts/export_sql.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


def page(body, **overrides):
    metadata = {'url': 'https://example.test/film/1', 'status': 200, 'success': True}
    metadata.update(overrides)
    return ('<!-- report-metadata: ' + json.dumps(metadata) + ' -->\n' + body).encode()


class ExportTests(unittest.TestCase):
    def test_title_entities_rating_unknown_and_failed(self):
        raw = page('<h1>O\'Brien &amp; <span>friends</span></h1><div class="film-rating-average">77 %</div>')
        row, status = exporter.parse_page(raw)
        self.assertEqual(row, ('https://example.test/film/1', "O'Brien & friends", 77))
        self.assertEqual(status, 'exported')
        self.assertIsNone(exporter.parse_page(page('<h1>X</h1><div class="film-rating-average">? %</div>'))[0][2])
        self.assertIsNone(exporter.parse_page(page('<h1>Creator</h1>'))[0][2])
        self.assertEqual(exporter.parse_page(page('error', success=False))[1], 'failed')
        self.assertEqual(exporter.parse_page(page('old', removedFromSitemapAt='2026-12-10'))[1], 'removed')
        with self.assertRaises(ValueError):
            exporter.parse_page(b'<h1>Missing metadata</h1>')

    def test_sql_escaping_and_idempotent_rows(self):
        rows = [('https://example.test/1', "O'Brien \\ film", None)]
        output = io.StringIO()
        exporter.write_rows(output, rows)
        connection = sqlite3.connect(':memory:')
        connection.execute('CREATE TABLE pages (url text PRIMARY KEY, title text, rating_percent integer)')
        connection.executescript(output.getvalue())
        connection.executescript(output.getvalue())
        self.assertEqual(connection.execute('SELECT * FROM pages').fetchall(), rows)

    def test_reads_branch_blobs_without_checkout(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get('RUNNER_TEMP')) as temporary:
            repo = Path(temporary)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()
            git('init', '--quiet')
            git('config', 'user.name', 'Test')
            git('config', 'user.email', 'test@example.test')
            (repo/'pages').mkdir()
            (repo/'pages/one.html').write_bytes(page('<h1>First</h1>'))
            (repo/'pages/ignored.txt').write_text('ignored')
            git('add', '.')
            git('commit', '--quiet', '-m', 'First')
            first = git('rev-parse', 'HEAD')
            expected = ['part-0001', 'part-0002', 'part-0003']
            self.assertEqual(exporter.available_branches(repo, expected), {})
            git('update-ref', 'refs/remotes/origin/main', first)
            git('update-ref', 'refs/remotes/origin/part-0001', first)
            git('update-ref', 'refs/remotes/origin/part-0003', first)
            self.assertEqual(exporter.available_branches(repo, expected),
                             {'part-0001': first, 'part-0003': first})
            (repo/'pages/one.html').write_bytes(page('<h1>Second</h1>'))
            git('add', '.')
            git('commit', '--quiet', '-m', 'Second')
            first_rows = list(exporter.read_pages(repo, first))
            second_rows = list(exporter.read_pages(repo, 'HEAD'))
            self.assertEqual(len(first_rows), 1)
            self.assertEqual(exporter.parse_page(first_rows[0][1])[0][1], 'First')
            self.assertEqual(exporter.parse_page(second_rows[0][1])[0][1], 'Second')


if __name__ == '__main__':
    unittest.main()
