import re
import unittest
from pathlib import Path
import bridge_setup

class BridgeSourceTests(unittest.TestCase):
    def test_path_aliases(self):
        for path in (Path(__file__).parent/'bridge').glob('*.cs'):
            source=path.read_text(encoding='utf-8-sig')
            if 'using RoR2;' in source and 'using System.IO;' in source:
                with self.subTest(file=path.name):
                    if re.search(r'(?<![\w.])Path\s*\.',source):
                        self.assertIn('using Path = System.IO.Path;',source)
    def test_bridge_version(self):
        root=Path(__file__).parent/'bridge'
        for name in ('Bridge.cs','NativeHud.cs'):
            self.assertIn(bridge_setup.BRIDGE_VERSION,(root/name).read_text(encoding='utf-8-sig'))
