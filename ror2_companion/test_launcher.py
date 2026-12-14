import tempfile, unittest
from pathlib import Path
from launcher import newest
class LauncherTests(unittest.TestCase):
    def test_select(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ('0.2.4','0.2.5','0.10.0','bad'):
                p=root/'versions'/v;p.mkdir(parents=True)
                (p/'app.py').touch();(p/'updater.py').touch()
            self.assertEqual(newest(root,'0.2.4').name,'0.10.0')
            self.assertIsNone(newest(root,'0.10.0'))
