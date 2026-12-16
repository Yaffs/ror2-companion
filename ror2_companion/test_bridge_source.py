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

    def test_radar_lifecycle_and_interval_wiring(self):
        root=Path(__file__).parent
        radar=(root/'bridge'/'StageRadar.cs').read_text(encoding='utf-8-sig')
        bridge=(root/'bridge'/'Bridge.cs').read_text(encoding='utf-8-sig')
        app=(root/'app.py').read_text(encoding='utf-8-sig')
        self.assertEqual(radar.count('onPreRenderOutlineHighlight += RenderOutlines'),1)
        self.assertEqual(radar.count('onPreRenderOutlineHighlight -= RenderOutlines'),1)
        self.assertIn('radar.Start();',bridge)
        self.assertIn('radar?.Dispose();',bridge)
        self.assertIn('outline.AddHighlight(renderer,Tint(target.Category))',radar)
        self.assertIn('nextScan=Time.unscaledTime+scanInterval;',radar)
        menu=(root/'bridge'/'GameSettingsMenu.cs').read_text(encoding='utf-8-sig')
        for key in ('radar_interval','radar_display'):
            self.assertIn('"'+key+'"',radar)
            self.assertIn('"'+key+'"',menu)
            self.assertNotIn("f'"+key+"=",app)

    def test_radar_scan_bounds(self):
        radar=(Path(__file__).parent/'bridge'/'StageRadar.cs').read_text(encoding='utf-8-sig')
        self.assertIn('MinScanSeconds=10f, MaxScanSeconds=240f, ScanStepSeconds=10f',radar)
        self.assertIn('Mathf.Clamp(settings.Float("radar_interval"),MinScanSeconds,MaxScanSeconds)',radar)

    def test_mouse_editor_wiring(self):
        root=Path(__file__).parent/'bridge'
        layout=(root/'HudLayout.cs').read_text(encoding='utf-8-sig')
        hud=(root/'NativeHud.cs').read_text(encoding='utf-8-sig')
        bridge=(root/'Bridge.cs').read_text(encoding='utf-8-sig')
        self.assertIn('RoR2Application.isInSinglePlayer',layout)
        self.assertIn('PauseManager.TogglePauseScreen();',layout)
        self.assertIn('PauseManager.ClosePauseScreen(true);',layout)
        self.assertIn('ownsNativePause && nativePause && PauseManager.pauseScreenInstance==nativePause',layout)
        self.assertNotRegex(layout,r'Time\.timeScale\s*=(?!=)')
        self.assertNotIn('previousTimeScale',layout)
        self.assertNotIn('pauseScreenController',layout)
        self.assertIn('if(!Editing||!ownsCursor)return;',layout)
        self.assertIn('if(inputShield){inputShield.SetActive(false);',layout)
        self.assertIn('Input.GetMouseButtonDown(0)',layout)
        self.assertIn('Gesture.Resize',layout)
        self.assertIn('layout.SetBounds(panelRect,factor,baseFactor,width,height)',hud)
        self.assertIn('void OnDisable(){hud?.SaveLayout();}',bridge)
        self.assertNotIn('KeyCode.RightArrow',layout)

    def test_contextual_recommendation_wiring(self):
        root=Path(__file__).parent/'bridge'
        hud=(root/'NativeHud.cs').read_text(encoding='utf-8-sig')
        observer=(root/'PickupObserver.cs').read_text(encoding='utf-8-sig')
        advisor=(root/'ItemAdvisor.cs').read_text(encoding='utf-8-sig')
        radar=(root/'StageRadar.cs').read_text(encoding='utf-8-sig')
        self.assertIn('if(!layout.Editing&&!ShouldShow)',hud)
        self.assertIn('PickupObserver.CommandEnabled && Choice.Kind=="selection"',hud)
        self.assertNotIn('GenericPickupController',observer)
        self.assertIn('IsArtifactEnabled(RoR2Content.Artifacts.Command)',observer)
        self.assertIn('Choice.Options.TryGetValue',hud)
        self.assertIn('Has(artifacts,"Honor")',advisor)
        self.assertIn('BossAdvisor.Bonus',advisor)
        self.assertIn('RenderEnemies(outline);',radar)
        self.assertIn('!RoR2Application.isInSinglePlayer',radar)

    def test_game_settings_ownership(self):
        root=Path(__file__).parent
        config=(root/'bridge'/'GameSettings.cs').read_text(encoding='utf-8-sig')
        app=(root/'app.py').read_text(encoding='utf-8-sig')
        menu=(root/'bridge'/'GameSettingsMenu.cs').read_text(encoding='utf-8-sig')
        tray=(root/'tray.py').read_text(encoding='utf-8-sig')
        self.assertIn('game-settings.cfg',config)
        self.assertIn('hud.cfg',config)
        self.assertIn("ROOT/'companion.cfg'",app)
        self.assertNotIn("ROOT/'hud.cfg.tmp'",app)
        self.assertNotIn("self.pages['Overlay']",app)
        self.assertNotIn("self.pages['Stage radar']",app)
        self.assertNotIn("MenuItem('In-game overlay'",tray)
        self.assertIn('layout.Finish();End();',menu)
        self.assertIn('layout.CancelDrag()',menu)

    def test_keybinding_routing(self):
        root=Path(__file__).parent/'bridge'
        bridge=(root/'Bridge.cs').read_text()
        hud=(root/'NativeHud.cs').read_text()
        layout=(root/'HudLayout.cs').read_text()
        self.assertIn('keys.Refresh()',bridge)
        for action in ('enemies','radar','settings','hud','reset'):
            self.assertIn('keys.Pressed("'+action+'")',bridge)
        for source in (bridge,hud,layout):
            self.assertNotRegex(source,r'Input.GetKeyDown\(KeyCode\.(F[5678]|Home)\)')
    def test_enemy_renderers_and_isolation(self):
        radar=(Path(__file__).parent/'bridge'/'StageRadar.cs').read_text()
        self.assertIn('TeamMask.GetEnemyTeams',radar)
        self.assertIn('model.GetComponentsInChildren<Renderer>(true)',radar)
        self.assertIn('RenderEnemies(outline);}catch(Exception e){EnemyError=e.Message;}',radar)
        self.assertIn('EnemyError',radar)
