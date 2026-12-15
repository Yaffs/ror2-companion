import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bridge_setup as bs

class BridgeSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.game=self.root/'Game with spaces'
        self.bep=self.root/'Default profile'/'BepInEx'
        managed=self.game/bs.MANAGED
        managed.mkdir(parents=True)
        (managed/'RoR2.dll').touch()
        (managed/'com.unity.multiplayer-hlapi.Runtime.dll').touch()
        (self.bep/'core').mkdir(parents=True)
        (self.bep/'core'/'BepInEx.dll').touch()
    def test_preset_roundtrip(self):
        expected=bs.save_preset(self.root,self.game,self.bep)
        self.assertEqual(bs.load_preset(self.root),tuple(map(str,expected)))
        with self.assertRaises(ValueError):bs.save_preset(self.root,self.game,self.root/'bad')
        self.assertEqual(bs.load_preset(self.root),tuple(map(str,expected)))
    def test_bad_preset_fallback(self):
        (self.root/'bridge-paths.json').write_text('{bad')
        with patch('bridge_setup.suggestions',return_value=('g','b')):
            self.assertEqual(bs.load_preset(self.root),('g','b'))
    def test_replace_verified(self):
        src=self.root/'new.dll';src.write_bytes(b'new')
        dest=self.root/'plugins'/'bridge.dll'
        dest.parent.mkdir();dest.write_bytes(b'old')
        with patch('bridge_setup.digest',side_effect=['a','b']):
            with self.assertRaises(OSError):bs.replace_plugin(src,dest)
        self.assertEqual(dest.read_bytes(),b'old')
        bs.replace_plugin(src,dest)
        self.assertEqual(dest.read_bytes(),b'new')
    def test_game_running_prevents_build(self):
        with patch('bridge_setup.ensure_game_closed',side_effect=OSError('game running')):
            with self.assertRaisesRegex(OSError,'game running'):
                bs.install(self.root,self.root,self.game,self.bep)
