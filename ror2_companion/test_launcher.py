import os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from launcher import newest, child_command, child_environment, await_ready, launch

class LauncherTests(unittest.TestCase):
    def test_select(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for v in ('0.2.4','0.2.5','0.10.0','bad'):
                p=root/'versions'/v;p.mkdir(parents=True)
                (p/'app.py').touch();(p/'updater.py').touch()
            self.assertEqual(newest(root,'0.2.4').name,'0.10.0')
            self.assertIsNone(newest(root,'0.10.0'))
            self.assertIsNone(newest(root,'0.2.4',require_exe=True))
            p=root/'versions'/'0.10.0';(p/'RoR2Companion.exe').touch()
            self.assertEqual(newest(root,'0.2.4',require_exe=True),p)
            (p/'.launch-failed').touch()
            self.assertIsNone(newest(root,'0.2.4',require_exe=True))
    def test_executable_preferred(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with self.assertRaises(OSError):child_command(p,frozen=True)
            (p/'RoR2Companion.exe').touch()
            self.assertEqual(child_command(p,frozen=True),[str(p/'RoR2Companion.exe')])
    def test_frozen_env(self):
        with patch.dict(os.environ,{'_PYI_APPLICATION_HOME_DIR':'old','_MEIPASS2':'old'}):
            env=child_environment()
            self.assertNotIn('_PYI_APPLICATION_HOME_DIR',env)
            self.assertNotIn('_MEIPASS2',env)
            self.assertEqual(env['PYINSTALLER_RESET_ENVIRONMENT'],'1')
    def test_ready_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            ready=Path(d)/'ready';ready.write_text('0.2.10')
            process=Mock();process.poll.return_value=None
            await_ready(process,ready,'0.2.10',timeout=1)
            process.poll.return_value=7
            with self.assertRaisesRegex(OSError,'code 7'):
                await_ready(process,ready,'0.2.10',timeout=1)
    def test_failed_launch_is_marked(self):
        with tempfile.TemporaryDirectory() as d, patch('launcher.spawn',side_effect=OSError('bad executable')):
            p=Path(d)
            with self.assertRaises(OSError):launch(p)
            self.assertTrue((p/'.launch-failed').is_file())
