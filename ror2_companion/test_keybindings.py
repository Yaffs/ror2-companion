import tempfile
import unittest
from pathlib import Path
import keybindings as kb
class KeybindingTests(unittest.TestCase):
    def test_roundtrip_and_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(kb.load(root),kb.DEFAULTS)
            changed=dict(kb.DEFAULTS,settings='F9')
            kb.save(root,changed)
            self.assertEqual(kb.load(root),changed)
            with self.assertRaises(ValueError):kb.save(root,dict(changed,settings='F5'))
            self.assertEqual(kb.load(root),changed)
    def test_capture(self):
        for raw,expected in [('Prior','PageUp'),('Next','PageDown'),('a','A'),('2','Alpha2'),('F12','F12'),('Escape',None),('Shift_L',None)]:
            self.assertEqual(kb.from_event(raw),expected)
    def test_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'keybinds.cfg').write_text('settings=F5')
            self.assertEqual(kb.load(root),kb.DEFAULTS)
