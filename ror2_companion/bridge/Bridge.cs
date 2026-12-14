using System;
using System.IO;
using Path = System.IO.Path;
using System.Text;
using System.Collections.Generic;
using BepInEx;
using RoR2;
using UnityEngine;

[BepInPlugin("com.yaffs.ror2companion", "RoR2 Companion Bridge", "0.2.5")]
public class Bridge : BaseUnityPlugin {
    NativeHud hud;
    float next;
    string hudError = "";
    bool inputFailed;
    bool drawFailed;
    string HudJson() { return ",\"hud_status\":"+Q(hud.Status)+",\"hud_error\":"+Q(hudError); }
    string path;
    void Awake() {
        path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Yaffs", "RoR2Companion", "run.json");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        hud = new NativeHud(Path.GetDirectoryName(path));
        Logger.LogInfo("Native HUD 0.2.5 initialized");
    }
    static string Q(string s) {
        var b = new StringBuilder("\"");
        foreach(char c in s ?? "") { if(c=='"' || c=='\\') b.Append('\\').Append(c); else if(c<32) b.Append("\\u").Append(((int)c).ToString("x4")); else b.Append(c); }
        return b.Append('"').ToString();
    }
    void Update() {
        if (!inputFailed) {
            try { if (Input.GetKeyDown(KeyCode.F8)) hud?.Toggle(); }
            catch(Exception e) { inputFailed=true; Logger.LogWarning("HUD hotkey unavailable: "+e); }
        }
        if(Time.unscaledTime < next) return;
        next = Time.unscaledTime + 1f;
        try {
            hud.ReadSettings();
            hud.ReadRules();
            var user = LocalUserManager.GetFirstLocalUser();
            var master = user == null ? null : user.cachedMaster;
            if(!Run.instance || !master || !master.inventory) { hud.Clear(); Publish("{\"active\":false"+hud.RulesJson+HudJson()+"}"); return; }
            var body = master.GetBody();
            var prefab = master.bodyPrefab;
            var cb = body ? body : (prefab ? prefab.GetComponent<CharacterBody>() : null);
            if(!cb) { hud.Clear(); Publish("{\"active\":false"+hud.RulesJson+HudJson()+"}"); return; }
            var items = new List<string>();
            var inventory = new Dictionary<string,int>();
            for(int i=0;i<ItemCatalog.itemCount;i++) {
                var def = ItemCatalog.GetItemDef((ItemIndex)i);
                int count=master.inventory.GetItemCountEffective((ItemIndex)i);
                if(def && count>0) { var name=Language.GetString(def.nameToken); inventory[name]=count; items.Add(Q(name)+":"+count); }
            }
            hud.Snapshot(Language.GetString(cb.baseNameToken), Run.instance.stageClearCount+1, inventory);
            Publish("{\"active\":true,\"survivor\":"+Q(Language.GetString(cb.baseNameToken))+",\"stage\":"+(Run.instance.stageClearCount+1)+",\"inventory\":{"+string.Join(",",items)+"}"+hud.RulesJson+HudJson()+"}");
        } catch(Exception e) { Logger.LogWarning(e.Message); }
    }
    void OnGUI() { try { hud?.Draw(); if(drawFailed) { drawFailed=false; hudError=""; } } catch(Exception e) { hudError=e.Message; if(!drawFailed) Logger.LogError("HUD rendering: "+e); drawFailed=true; } }
    void Publish(string json) {
        string temp=path+".tmp";
        File.WriteAllText(temp,json,new UTF8Encoding(false));
        if(File.Exists(path)) File.Replace(temp,path,null); else File.Move(temp,path);
    }
    void OnDestroy() { try { if(File.Exists(path)) File.Delete(path); } catch {} }
}
