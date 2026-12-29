import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from flowdown import layout
from flowdown.statistics_view import History


class RC2(unittest.TestCase):
    def test_layout_persistence_and_validation(self):
        with TemporaryDirectory() as folder:
            def fresh():
                app = SimpleNamespace(engine=SimpleNamespace(data_dir=folder), hidden_columns=set(),
                                      full_table=False, show_details=True)
                layout.restore(app)
                return app
            app = fresh()
            app.preferred_order = ('file','speed')+tuple(k for k in layout.COLUMNS if k not in ('file','speed'))
            app.hidden_columns = {'eta'}
            app.widths = {'speed':134}
            app.full_table, app.show_details = True, False
            self.assertTrue(layout.save(app))
            self.assertEqual(vars(fresh()),vars(app))
            for bad in ({'hidden':['file']},{'order':['file','file']},{'widths':{'speed':9}},{'widths':{'url':99}}):
                layout.save(app)
                data = json.loads(app.layout_path.read_text())
                app.layout_path.write_text(json.dumps({**data,**bad}))
                self.assertFalse(fresh().full_table)
            app.layout_path.write_text('{')
            self.assertFalse(fresh().full_table)

    def test_speed_history_excludes_previous_sessions(self):
        history = History()
        a = dict(id='a',state='downloading',started=1,downloaded=600)
        b = dict(id='b',state='downloading',started=1,downloaded=150)
        history.sample([a,b],0)
        a.update(downloaded=700)
        b.update(downloaded=250,state='completed')
        history.sample([a,b],.5)
        self.assertEqual(history.samples[-1][1],400)
        a.update(started=2,downloaded=900)
        history.sample([a,b],1)
        self.assertEqual(history.samples[-1][1],0)
        history.sample([],302)
        self.assertEqual(len(history.samples),1)


class Signing(unittest.TestCase):
    def test_opt_in_and_verify_authority(self):
        from tools.mac_signing import identity, verify
        from unittest.mock import patch
        signer = 'Developer ID Application: Example (TEST)'
        with patch.dict('os.environ',VIETFETCH_DEVELOPER_ID=''):
            self.assertEqual(identity(),'')
        with patch.dict('os.environ',VIETFETCH_DEVELOPER_ID='-'):
            with self.assertRaises(ValueError):
                identity()
        with patch.dict('os.environ',VIETFETCH_DEVELOPER_ID=signer), patch('subprocess.run') as run:
            run.return_value.stderr = 'Authority='+signer+'\n'
            verify('test.app',identity())
            run.return_value.stderr = 'Signature=adhoc'
            with self.assertRaises(RuntimeError):
                verify('test.app',identity())
