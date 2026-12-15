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

    def test_receipt_matches_actual_plugin(self):
        dll=bs.plugin_path(self.bep)
        dll.parent.mkdir(parents=True);dll.write_bytes(b'bridge')
        self.assertIsNone(bs.installed_version(self.root,self.bep))
        bs.write_receipt(self.root,self.bep,dll)
        self.assertEqual(bs.installed_version(self.root,self.bep),bs.BRIDGE_VERSION)
        with patch('bridge_setup.install') as install:
            bs.reconcile(self.root,self.root,(self.game,self.bep))
            install.assert_not_called()
        dll.write_bytes(b'changed')
        self.assertIsNone(bs.installed_version(self.root,self.bep))
        with patch('bridge_setup.install',return_value='updated') as install:
            self.assertEqual(bs.reconcile(self.root,self.root,(self.game,self.bep)),'updated')
            install.assert_called_once()
    def test_automatic_setup_requires_confirmed_preset(self):
        self.assertIsNone(bs.confirmed_preset(self.root))
        bs.save_preset(self.root,self.game,self.bep)
        self.assertEqual(bs.confirmed_preset(self.root),(self.game.resolve(),self.bep.resolve()))
    def test_running_game_defers_reconcile(self):
        with patch('bridge_setup.ensure_game_closed',side_effect=bs.GameRunning('running')):
            with self.assertRaises(bs.GameRunning):bs.reconcile(self.root,self.root,(self.game,self.bep))

    def test_newer_bridge_is_not_downgraded(self):
        import json
        dll=bs.plugin_path(self.bep)
        dll.parent.mkdir(parents=True);dll.write_bytes(b'newer bridge')
        bs.write_receipt(self.root,self.bep,dll)
        p=bs.receipt_path(self.root,self.bep)
        p.write_text(json.dumps({'version':'99.0.0','sha256':bs.digest(dll)}))
        with patch('bridge_setup.install') as install:
            self.assertIn('99.0.0',bs.reconcile(self.root,self.root,(self.game,self.bep)))
            install.assert_not_called()
