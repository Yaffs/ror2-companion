using System;
using System.IO;
using Path = System.IO.Path;
using System.Text;
using System.Collections.Generic;
using BepInEx;
using RoR2;
using UnityEngine;

[BepInPlugin("com.yaffs.ror2companion", "RoR2 Companion Bridge", "0.2.24")]
public class Bridge : BaseUnityPlugin {
    NativeHud hud;
    GameSettings gameSettings;
    Keybindings keys;
    StageRadar radar;
    GameObject hudObject;
    float next, nextPickup;
    string pickupError = "";
    string path;
    string dataError = "", ruleError = "", inputError = "", rendererError = "";
    string RulesFallback() { return ",\"phase\":\"unknown\",\"difficulty\":\"Unknown\",\"rules_known\":false,\"expansions\":[],\"artifacts\":[],\"bridge_version\":\"0.2.24\""; }
    string HudJson() {
        return ",\"hud_status\":"+Q(hud.Status)+",\"hud_error\":"+Q(rendererError)+",\"data_error\":"+Q(dataError)+",\"rule_error\":"+Q(ruleError)+",\"input_error\":"+Q(inputError)+",\"hud_frames\":"+hud.Frames+",\"choice_status\":"+Q(hud.Choice.Kind)+",\"choice_rarity\":"+Q(hud.Choice.Rarity)+",\"choice_count\":"+hud.Choice.Options.Count+",\"choice_error\":"+Q(pickupError)+",\"choice_detail\":"+Q(hud.Choice.Detail)+",\"layout_status\":"+Q(hud.LayoutStatus)+",\"layout_error\":"+Q(hud.LayoutError)+",\"radar_status\":"+Q(radar.Status)+",\"radar_count\":"+radar.Count+",\"radar_displayed\":"+radar.Displayed+",\"radar_scans\":"+radar.ScanCount+",\"radar_summary\":"+Q(radar.Summary)+",\"radar_error\":"+Q(radar.Error)+",\"radar_camera\":"+Q(radar.CameraName)+",\"radar_scene\":"+Q(radar.SceneName)+",\"radar_warnings\":"+radar.ScanWarnings+",\"radar_outlined\":"+radar.Outlined+",\"radar_interval\":"+radar.ScanInterval.ToString(System.Globalization.CultureInfo.InvariantCulture)+",\"radar_mode\":"+Q(radar.DisplayMode)+",\"radar_outline_error\":"+Q(radar.OutlineError)+",\"enemy_status\":"+Q(radar.EnemyStatus)+",\"enemy_outlined\":"+radar.EnemiesOutlined+",\"settings_error\":"+Q(gameSettings.Error)+",\"keybind_error\":"+Q(keys.Error)+",\"enemy_error\":"+Q(radar.EnemyError);
    }
    void Awake() {
        path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Yaffs", "RoR2Companion", "run.json");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        gameSettings=new GameSettings(Path.GetDirectoryName(path));
        keys=new Keybindings(Path.GetDirectoryName(path));
        hud = new NativeHud(Path.GetDirectoryName(path),gameSettings,keys);
        radar = new StageRadar(gameSettings,keys);
        radar.Start();
        // A minimal heartbeat does not depend on the rulebook, inventory or renderer.
        try { Publish("{\"active\":false"+RulesFallback()+HudJson()+"}"); }
        catch(Exception e) { Logger.LogError("Initial heartbeat: "+e); }
        try {
            hudObject = new GameObject("Yaffs Companion HUD");
            DontDestroyOnLoad(hudObject);
            var renderer = hudObject.AddComponent<CompanionHudRenderer>();
            renderer.DrawFrame = Render;
        } catch(Exception e) { rendererError=e.Message; Logger.LogError("HUD initialization: "+e); }
        Logger.LogInfo("RoR2 Companion Bridge 0.2.24 initialized");
    }
    static string Q(string s) {
        var b = new StringBuilder("\"");
        foreach(char c in s ?? "") { if(c=='"' || c=='\\') b.Append('\\').Append(c); else if(c<32) b.Append("\\u").Append(((int)c).ToString("x4")); else b.Append(c); }
        return b.Append('"').ToString();
    }
    void Hotkey() {
        keys.Refresh();
        bool wasOpen=hud.MenuOpen;
        hud.LayoutHotkey(keys.Pressed("settings"),keys.Pressed("reset"));
        if(wasOpen||hud.MenuOpen)return;
        if(keys.Pressed("hud"))gameSettings.Toggle("enabled");
        if(keys.Pressed("radar"))gameSettings.Toggle("radar_enabled");
        if(keys.Pressed("enemies"))gameSettings.Toggle("enemy_enabled");
    }
    void Update() {
        try { Hotkey(); hud.ReadSettings(); inputError=""; }
        catch(Exception e) { hud?.SaveLayout(); if(inputError!=e.Message)Logger.LogWarning("HUD hotkey unavailable: "+e); inputError=e.Message; }
        try { radar.Tick(); } catch(Exception e) { if(radar.Error!=e.Message)Logger.LogWarning("Radar scan: "+e); radar.Fail(e); }
        if(Time.unscaledTime >= nextPickup) {
            nextPickup=Time.unscaledTime+.15f;
            try { ScanPickup(); pickupError=""; }
            catch(Exception e) {
                hud.SetChoice(PickupContext.Empty());
                if(pickupError!=e.Message)Logger.LogWarning("Pickup observer: "+e);
                pickupError=e.Message;
            }
        }
        if(Time.unscaledTime < next) return;
        next = Time.unscaledTime + 1f;
        string rules=RulesFallback();
        try { hud.ReadRules(); rules=hud.RulesJson; ruleError=hud.RuleError; }
        catch(Exception e) {
            if(ruleError!=e.Message) Logger.LogWarning("Run rules: "+e);
            ruleError=e.Message;
        }
        string snapshot="{\"active\":false";
        try { snapshot=CollectRun(); dataError=""; }
        catch(Exception e) {
            hud.Clear();
            if(dataError!=e.Message) Logger.LogError("Run data: "+e);
            dataError=e.Message;
        }
        try { Publish(snapshot+rules+HudJson()+"}"); }
        catch(Exception e) { Logger.LogWarning("Heartbeat write: "+e.Message); }
    }
    void LateUpdate(){try{hud?.KeepEditorCursor();}catch(Exception e){hud?.SaveLayout();inputError=e.Message;}}
    void ScanPickup() {
        if(!Run.instance) { hud.SetChoice(PickupContext.Empty()); return; }
        var user=LocalUserManager.GetFirstLocalUser();
        var master=user==null?null:user.cachedMaster;
        var body=master?master.GetBody():null;
        hud.SetChoice(PickupObserver.Scan(body,master));
    }
    string CollectRun() {
        var user = LocalUserManager.GetFirstLocalUser();
        var master = user == null ? null : user.cachedMaster;
        if(!Run.instance || !master || !master.inventory) { hud.Clear(); return "{\"active\":false"; }
        var body = master.GetBody();
        var prefab = master.bodyPrefab;
        var cb = body ? body : (prefab ? prefab.GetComponent<CharacterBody>() : null);
        if(!cb) { hud.Clear(); return "{\"active\":false"; }
        var items = new List<string>();
        var inventory = new Dictionary<string,int>();
        for(int i=0;i<ItemCatalog.itemCount;i++) {
            var def = ItemCatalog.GetItemDef((ItemIndex)i);
            int count=master.inventory.GetItemCountEffective((ItemIndex)i);
            if(def && count>0) { var name=Language.GetString(def.nameToken); inventory[name]=count; items.Add(Q(name)+":"+count); }
        }
        hud.Snapshot(Language.GetString(cb.baseNameToken), Run.instance.stageClearCount+1, inventory);
        return "{\"active\":true,\"survivor\":"+Q(Language.GetString(cb.baseNameToken))+",\"stage\":"+(Run.instance.stageClearCount+1)+",\"inventory\":{"+string.Join(",",items)+"}";
    }
    void Render() {
        try { if(!hud.MenuOpen)radar.Draw(); } catch(Exception e) { radar.Fail(e); }
        try { if(hud.Draw()) rendererError=""; hud.DrawMenu(); }
        catch(Exception e) { hud?.SaveLayout(); if(rendererError!=e.Message) Logger.LogError("HUD rendering: "+e); rendererError=e.Message; }
    }
    void Publish(string json) {
        string temp=path+".tmp";
        File.WriteAllText(temp,json,new UTF8Encoding(false));
        if(File.Exists(path)) File.Replace(temp,path,null); else File.Move(temp,path);
    }
    void OnDisable(){hud?.SaveLayout();}
    void OnDestroy() {
        radar?.Dispose();
        hud?.SaveLayout();
        if(hudObject) Destroy(hudObject);
        try { if(File.Exists(path)) File.Delete(path); } catch {}
    }
}

public sealed class CompanionHudRenderer : MonoBehaviour {
    public Action DrawFrame;
    void OnGUI() { DrawFrame?.Invoke(); }
}
