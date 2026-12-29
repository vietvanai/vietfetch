import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from flowdown.app import App, WORDS, sorted_downloads
from flowdown.engine import Engine, DownloadError
from flowdown.messages import VI, diagnostic


class DisplayTests(unittest.TestCase):
    def test_languages_and_diagnostics(self):
        self.assertEqual(WORDS['vi'].keys(), WORDS['en'].keys())
        for module in ('batch', 'schedule', 'engine', 'vault'):
            source = Path(__file__).resolve().parents[1] / 'flowdown' / (module + '.py')
            for node in ast.walk(ast.parse(source.read_text(encoding='utf8'))):
                if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args:
                    arg = node.exc.args[0]
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        self.assertIn(arg.value, VI)
        msg = 'HTTP 503: temporary server error. Retry budget exhausted or server requested a long delay.'
        self.assertEqual(diagnostic(msg, 'en'), msg)
        self.assertIn('Đã hết lượt', diagnostic(msg, 'vi'))
        self.assertIn('HTTP 503', diagnostic(msg, 'vi'))
        self.assertEqual(diagnostic(None, 'vi'), '—')

    def test_sort(self):
        rows = [dict(name=n, state='downloading', speed=v, total=t, downloaded=d)
                for n, v, t, d in [('B', 2, 100, 95), ('a', 9, 10, 2), ('C', 0, None, 0)]]
        for column, names in [('size','aBC'), ('speed','BaC'), ('eta','aBC'),
                              ('file','aBC'), ('progress','aBC'), ('status','BaC')]:
            self.assertEqual(''.join(r['name'] for r in sorted_downloads(rows,column,False,str)), names)
        self.assertEqual(sorted_downloads(rows,'size',True,str), rows)
        self.assertIs(sorted_downloads(rows,None,False,str), rows)

    def test_all_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Engine(Path(folder))
            try:
                with patch.object(engine, '_dispatch'):
                    for i in range(3):
                        item = engine.add('https://example.org/a', Path(folder)/str(i), start=False)
                        if i:
                            engine.set_queue(item, 'A', 0)
                    with self.assertRaises(DownloadError):
                        engine.group_action(None, 'pause')
                    self.assertEqual(engine.all_action('resume')['changed'], 3)
                    self.assertEqual(engine.group_action('A', 'pause')['changed'], 2)
                    self.assertEqual(engine.all_action('pause')['changed'], 1)
                    engine.urls.pop(item)
                    result = engine.all_action('resume')
                    self.assertEqual((result['changed'],result['needs_link']), (2,1))
            finally:
                engine.close()
