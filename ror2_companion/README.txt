0.2.24 — Dedicated desktop Keybinds tab; capture supported single keys, prevent duplicates, restore defaults, atomic local config with hot reload. Replaces hardcoded feature hotkeys and updates menu labels. Enemy-only outline repair uses game hostility relationships, combines designated character renderers and child meshes, isolates enemy rendering from interactable failures, and exposes model/renderer counts and errors. Solo restriction and 32 enemy cap retained. Interactable radar discovery, settings ownership and updater retained. Native shader visibility and game compilation require local verification.

0.2.23 — In-game settings ownership. F7 opens the settings menu using the existing native pause session (solo runs and lobby); Overlay, Stage radar and Highlights tabs, mouse layout preview, save/close, automatic persistence. F5/F6/F8 toggle the same saved settings outside the menu. Game owns game-settings.cfg, desktop owns companion.cfg; both migrate relevant values from legacy hud.cfg, which remains read-only. Desktop navigation is Live detection, Updates, Settings; tray no longer changes game options. Automatic updater and bridge installer retained. Existing radar_preferences.py is retained for compatibility with older release validators. The new UI is Unity IMGUI and requires actual game-side compilation and input/render verification. Multiplayer active-run settings menu remains unavailable.

0.2.22 — Command-only compact recommendations; no idle HUD or proximity suggestions. F7 editor shows a sample panel. Replaces old mode/hide-idle controls. Scores supported items using survivor, inventory, difficulty, stage and implemented artifact bonuses; actual unlocked options are authoritative. Unknown item and artifact effects are not guessed. Enemy outline option (F5) shares native outline callback, solo only, 100m default / 50–200m options, nearest 32 hostile living Monster/Lunar/Void bodies, no icons, 0.5s cache refresh. Wall visibility depends on native shader/render pipeline. Radar status badge hidden by default. Auto bridge update retained. Game compilation and runtime testing required.

0.2.21 — F7 native pause/resume hotfix. Replaces the editor's manual time-scale freezing and active-run cursor ownership with the game's PauseManager. F7 opens native pause, mouse layout editing overlays it, F7 again closes only the editor-owned pause screen; existing pauses remain under game control. Escape/native resume and scene changes release the editor. The editor refuses to freeze gameplay if native pause is unavailable. Mouse resizing, radar and saved presets remain unchanged. Bridge now 0.2.21; automatic bridge reconciliation from 0.2.20 installs the new DLL after the game closes. Game-side compile and repeated pause/resume testing remain required.

0.2.20 — Unified update experience: release notes, download progress, one-click installation and verified restart, saved repository, optional automatic bridge reconciliation using the confirmed installation preset. Defers game-side changes while Risk of Rain 2 is running, retries when closed while the companion stays active, and tracks actual installed DLL hash/version per profile. Existing untracked plugins are rebuilt once to establish a receipt. Failed builds retain the original DLL; previous DLL backed up outside plugin folders. Game bridge remains 0.2.19. Manual bridge install still available. No automatic application download without user action; Windows game compile and runtime remain local tests.

0.2.19 — Smaller 20px radar icons (previously 32px), anchored above model bounds with compact labels. Replaces keyboard-only HUD editing with mouse dragging and proportional corner resizing. F7 pauses active solo gameplay, unlocks the cursor and blocks underlying UI clicks; F7 again saves and restores the previous game/cursor state. Home resets layout. In multiplayer active runs editing is intentionally unavailable to avoid forcing a network pause; use the lobby or desktop settings. Editor releases on focus loss, scene change, HUD hide, plugin disable or render failure. Existing layout file format and scan intervals unchanged. Runtime compilation and input behavior require verification in the installed game.

0.2.18 — Stage radar scan interval now uses a reusable stepped slider from 10 to 240 seconds (24 choices, 10-second increments). Default 10 seconds. Old sub-10-second settings migrate to 10 seconds; other values round to the nearest valid step. Bridge independently normalizes the interval. New stages still scan immediately; outline rendering and cached target refresh are unchanged. Reinstall the bridge after updating. Existing faster interval controls replaced.

0.2.17 — Native model outlines and configurable stage scan interval. Radar modes: Both (default, outline plus on-screen icons), Outline (no icons unless outline initialization fails), Icons (legacy markers and edge hints). Category colors, filters and range retained. Scan intervals 0.5/1/1.5/2/3/5/10/15 seconds, default 1.5; stage changes scan immediately, eligible targets refreshed independently every 0.2 seconds. Native outline callback is registered once and removed on shutdown; no persistent materials or game-object components are altered. Native outline visibility depends on game rendering and model support. Actual game compilation/rendering still requires local verification. Reinstall bridge with saved preset.

0.2.16 — Fix CS0104 in StageRadar.cs by aliasing System.IO.Path explicitly. Bridge version 0.2.16; reinstall using the saved preset in Updates. No changes to radar logic, recommendation behavior, Horizon UI or updater architecture. Source checked for the same namespace collision elsewhere; actual game compilation requires the local installed game assemblies.

0.2.15 — Saved bridge installation preset. Updates page includes editable game/BepInEx directories, folder browsing, safe auto-detection, local bridge-paths.json, and an in-app background build with status and log access. The game must be closed; validates paths, compiles in a temporary directory, verifies DLL before replacing previous plugin. Settings are local and not uploaded. The standalone legacy BAT is unchanged; use the app's install button to reuse paths. Bridge remains 0.2.14 (no code changes to game plugin). Windows .NET build requires local verification.

0.2.14 — Stage radar recovery: in-game status badge, camera fallback, offscreen edge markers (up to 8), dynamic scan of game IInteractable types including DLC interactables, isolated failures and scene/camera diagnostics. Supports discovery without DLC allowlists (base game, Survivors of the Void, Seekers of the Storm, Alloyed Collective, Hallowed Concepts); individual object coverage and runtime compile unverified. Reinstall the bridge; old HUD showing only F8 indicates older bridge. Not a full expansion item recommendation catalog. Radar uses projected markers, not mesh outlines. Existing desktop design and updater unchanged.

0.2.13 — Horizon desktop redesign. Six pages, live overview metrics, rounded blue navigation, autosaved settings, Windows notification area integration. X hides to tray by default; Open Companion restores it; Exit Companion stops desktop monitoring. The Unity bridge continues drawing independently until disabled or the game closes. Tray menu updates use a queue to keep Tk on its main thread. If the tray cannot initialize, the app stays visible. Requires no bridge reinstall if 0.2.12 already installed. Packaged EXE includes pystray/Pillow; source launch requires pip install -r requirements.txt. Windows smoke test exercises navigation and hide/restore logic with a simulated tray-ready state, not the actual Explorer tray shell. Existing update architecture unchanged. No Windows startup option or single-instance enforcement in this release.

0.2.12 — Stage radar preview. F6 toggles radar visibility for the current game session. Scans spawned purchase interactions, barrels, generic interactions, teleporters and portals when stages change and every 1.5 seconds; filters unavailable objects and clears old-stage markers. Shows on-screen world-position markers through terrain, with native ping sprites where accessible, category-letter fallback, optional labels/distances, category filters and range. Defaults: all categories, unlimited range, up to 36 nonoverlapping nearest visible markers. Does not add mesh outlines or off-screen arrows. Coverage of modded/special objects depends on their exposed interaction components. Radar is read-only and isolated from the existing HUD; no extra dependencies. Reinstall bridge. Actual game compile and rendering not verified by desktop CI. Use with other players' agreement in multiplayer.

0.2.11 — Yellow boss-item advice and in-game layout controls. F7 enters/exits editing; arrows move, Page Up/Down resize, Home resets, F8 hides. Save on exiting edit mode; independent hud-layout.cfg overrides desktop side and scale until reset. Reset from desktop after exiting edit mode. Rankings are heuristic, cover 16 useful boss items including Operator drone synergies, and exclude locked choices in Auto mode. Unranked boss items are not guessed. No change to updater architecture. Reinstall the bridge. Game compile and runtime verification required.

0.2.10 — Windows executable update recovery. Download and extract the full release ZIP once, keep RoR2Companion.exe alongside the bridge installer and source, and point your shortcut at this new EXE. Future packages contain their own Windows executable; the launcher selects newer installed EXEs, confirms startup before closing the previous window, and skips failed versions on next launch. Settings and old versions are retained. If startup fails, startup-error.log and .launch-failed diagnostics are available. Bridge version remains 0.2.9; this release does not modify game code. Python is not required for the packaged Windows executable; it is still needed for manual source builds. Game bridge builds require .NET SDK and BepInEx.

0.2.9 — Command reader compatibility fix. Read typed controller options and UniquePickup.pickupIndex directly; use a typed local panel fallback when controller options are empty. Report slot counts and locked/unresolved options; source rarity is diagnostic only when choices cannot be read. Requires bridge reinstallation. Game-side compile and runtime not verified in CI.

0.2.8 — Contextual HUD preview. Auto mode shows compact run information until a nearby Command essence or selection is observed, then filters ranked picks to the available options; ordinary fixed drops only show their name and rarity. No automatic item selection. Compact and Full modes, 1–4 picks, independent rule toggles and idle hiding. Pickup scan radius 10 Unity units; polling every 0.4 seconds. Rankings still cover the 31-item heuristic catalog; unreadable/unsupported choices are not guessed. Install the new bridge after updating. Windows/game compilation and live picker detection need verification on the player's PC.

0.2.7 — HUD recovery and diagnostics. Close the game and reinstall the bridge after updating. A small HUD test badge appears in menus/lobby when enabled. The HUD is rendered on a dedicated persistent Unity object; game-data and rules errors are reported separately. Use Copy HUD diagnostics if a problem persists. The installer saves its build log and verifies the copied DLL. Game compilation/rendering requires testing on your PC.

0.2.3: Desktop rounded settings dashboard and telemetry activity history. Compatible with bridge 0.2.2; no bridge reinstall required. Unknown rule fields remain unknown; saving settings does not prove the game applied them. Activity is session-only.

ROR2 COMPANION 0.2.2 — NATIVE HUD PREVIEW
Update desktop app, close game, run Install_Bridge.bat again. Use the same game and Thunderstore BepInEx paths. Start modded. F8 toggles the native Unity HUD; desktop app is optional after saving settings. Rules are read from the lobby rulebook when available and active run. Unknown rule state is explicitly displayed. Rankings cover 31 supported items and are heuristic, not nearby pickup detection. Windows/game compilation and runtime not verified by release CI. The previous release is retained on GitHub.

ROR2 COMPANION 0.2.1 — CLEAN UI UPDATE

WHAT'S NEW
- Redesigned desktop UI with cleaner layout and improved readability.
- Keeps the live bridge, in-game overlay, and updater.
- Uses the last working bridge hotfix 2 base.

HOW TO RUN
1. Extract the ZIP.
2. Install Python 3 for Windows with Tkinter and the py launcher.
3. Run Launch.bat.
4. If the bridge was already installed from the previous build and still works,
   you can launch the app immediately. If you update the bridge later, rerun
   Install_Bridge.bat.

LIVE BRIDGE SETUP
Automatic mode requires:
- Risk of Rain 2
- BepInEx 5
- .NET SDK 8 or newer
- The installed bridge from Install_Bridge.bat

Start the modded game from Thunderstore/r2modman, then open the companion.
Keep Follow live bridge checked. Start a run and the app should detect:
- selected survivor
- stage number
- current inventory

GITHUB UPDATER SETUP
The updater expects a PUBLIC GitHub repository and a normal GitHub Release.
Recommended repository name: Yaffs/ror2-companion

How to set it up:
1. Create a public GitHub repo.
2. Upload the application source/build to that repo.
3. When releasing a new version, create a GitHub Release with a stable tag,
   for example: v0.2.2 or v0.3.0
4. Attach a ZIP asset named exactly like this pattern:
   RoR2_Companion_v0.2.2.zip
   Example for v0.3.0:
   RoR2_Companion_v0.3.0.zip
5. The ZIP must contain a top-level folder named:
   ror2_companion
6. That folder must include at least:
   app.py
   engine.py
   updater.py
   Launch.bat
7. GitHub must show a SHA-256 digest for that asset. The in-app updater checks
   GitHub's asset digest before installing.
8. In the app, click Check for updates and enter the repo in owner/repository
   format, for example:
   Yaffs/ror2-companion

IMPORTANT NOTES ABOUT THE UPDATER
- Releases must use stable semantic versions only, like v0.2.1, v0.2.2, v0.3.0.
- Pre-release tags or custom names are not supported by the current updater.
- The app compares the GitHub tag against its internal VERSION.
- Installed updates go to:
  %LOCALAPPDATA%\Yaffs\RoR2Companion\versions
- Older versions are kept so updates are non-destructive.
- Python is still required to launch updated source versions.

TESTING / LIMITATIONS
- The bridge was previously confirmed compiling on the user's PC after hotfix 2.
- This package updates the UI only; it keeps the same bridge base.
- Windows GUI behavior and GitHub live update downloading were not retested here.
