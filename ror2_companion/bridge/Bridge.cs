using System;
using System.IO;
using Path = System.IO.Path;
using System.Text;
using System.Collections.Generic;
using BepInEx;
using RoR2;
using UnityEngine;

[BepInPlugin("com.yaffs.ror2companion", "RoR2 Companion Bridge", "0.2.0")]
public class Bridge : BaseUnityPlugin {
    float next;
    string path;
    void Awake() {
        path = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Yaffs", "RoR2Companion", "run.json");
        Directory.CreateDirectory(Path.GetDirectoryName(path));
    }
    static string Q(string s) {
        var b = new StringBuilder("\"");
        foreach(char c in s ?? "") { if(c=='"' || c=='\\') b.Append('\\').Append(c); else if(c<32) b.Append("\\u").Append(((int)c).ToString("x4")); else b.Append(c); }
        return b.Append('"').ToString();
    }
    void Update() {
        if(Time.unscaledTime < next) return;
        next = Time.unscaledTime + 1f;
        try {
            var user = LocalUserManager.GetFirstLocalUser();
            var master = user == null ? null : user.cachedMaster;
            if(!Run.instance || !master || !master.inventory) { Publish("{\"active\":false}"); return; }
            var body = master.GetBody();
            var prefab = master.bodyPrefab;
            var cb = body ? body : (prefab ? prefab.GetComponent<CharacterBody>() : null);
            if(!cb) return;
            var items = new List<string>();
            for(int i=0;i<ItemCatalog.itemCount;i++) {
                var def = ItemCatalog.GetItemDef((ItemIndex)i);
                int count=master.inventory.GetItemCountEffective((ItemIndex)i);
                if(def && count>0) items.Add(Q(Language.GetString(def.nameToken))+":"+count);
            }
            Publish("{\"active\":true,\"survivor\":"+Q(Language.GetString(cb.baseNameToken))+",\"stage\":"+(Run.instance.stageClearCount+1)+",\"inventory\":{"+string.Join(",",items)+"}}");
        } catch(Exception e) { Logger.LogWarning(e.Message); }
    }
    void Publish(string json) {
        string temp=path+".tmp";
        File.WriteAllText(temp,json,new UTF8Encoding(false));
        if(File.Exists(path)) File.Replace(temp,path,null); else File.Move(temp,path);
    }
    void OnDestroy() { try { if(File.Exists(path)) File.Delete(path); } catch {} }
}
