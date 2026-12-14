using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RoR2;
using UnityEngine;

public sealed class NativeHud {
    readonly string settings;
    bool visible = true, showRules = true, right = true;
    bool hiddenByHotkey;
    float opacity = .85f, scale = 1f;
    int picks = 2;
    string survivor = "", difficulty = "Unknown";
    int stage;
    bool active;
    List<string> expansions = new List<string>(), artifacts = new List<string>();
    List<string> lines = new List<string>();
    public string RulesJson = "";
    bool drawn;
    float lastDraw = -100f;
    public int Frames { get; private set; }
    public string RuleError { get; private set; } = "";
    public string Status { get { return !visible ? "Disabled in settings" : hiddenByHotkey ? "Hidden by F8" : drawn && Time.realtimeSinceStartup-lastDraw<3f ? (active ? "Rendered in game" : "Lobby test rendered") : "Waiting for Unity draw"; } }
    public NativeHud(string root) { settings = System.IO.Path.Combine(root, "hud.cfg"); }
    static object Member(object obj, string name) {
        if (obj == null) return null;
        var t = obj.GetType();
        var flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
        var p = t.GetProperty(name, flags);
        if (p != null) return p.GetValue(obj, null);
        var f = t.GetField(name, flags);
        return f == null ? null : f.GetValue(obj);
    }
    static string Q(string s) {
        return "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r","\\r").Replace("\n","\\n").Replace("\t","\\t") + "\"";
    }
    static string Names(List<string> names) { return "[" + string.Join(",", names.Select(Q)) + "]"; }
    static string Label(object def) {
        var token = Member(def,"nameToken") as string;
        return token == null ? "Unknown" : Language.GetString(token);
    }
    public void ReadRules() {
        difficulty = "Unknown"; expansions.Clear(); artifacts.Clear();
        bool known = false;
        RuleError = "";
        string phase = "menu";
        try {
            RuleBook rules = null;
            if (Run.instance) { rules = Run.instance.ruleBook; phase = "run"; }
            else if (PreGameController.instance) {
                phase = "lobby";
                rules = (Member(PreGameController.instance,"readOnlyRuleBook") ?? Member(PreGameController.instance,"ruleBook")) as RuleBook;
            }
            if (rules != null) {
                var d = DifficultyCatalog.GetDifficultyDef(rules.FindDifficulty());
                if (d != null) difficulty = Language.GetString(d.nameToken);
                foreach (var choice in rules.choices) {
                    if (choice == null || choice.localName != "On") continue;
                    if ((int)choice.artifactIndex != -1) {
                        var a = ArtifactCatalog.GetArtifactDef(choice.artifactIndex);
                        if (a) artifacts.Add(Language.GetString(a.nameToken));
                    }
                    var index = Member(choice,"expansionIndex");
                    if (index != null && Convert.ToInt32(index) >= 0) {
                        var catalog = typeof(Run).Assembly.GetType("RoR2.ExpansionManagement.ExpansionCatalog") ??
                                      typeof(Run).Assembly.GetType("RoR2.ExpansionCatalog");
                        if (catalog == null) throw new Exception("Expansion catalog unavailable");
                        var method = catalog.GetMethods(BindingFlags.Public | BindingFlags.Static).FirstOrDefault(m=>m.Name=="GetExpansionDef" && m.GetParameters().Length==1 && m.GetParameters()[0].ParameterType==index.GetType());
                        if (method == null) throw new Exception("Expansion lookup unavailable");
                        var def = method.Invoke(null,new[]{index});
                        if (def != null) expansions.Add(Label(def));
                    }
                }
                // In an active run, use the authoritative expansion catalogue rather than lobby votes.
                if (Run.instance) {
                    var catalog = typeof(Run).Assembly.GetType("RoR2.ExpansionManagement.ExpansionCatalog") ??
                                  typeof(Run).Assembly.GetType("RoR2.ExpansionCatalog");
                    if (catalog == null) throw new Exception("Expansion catalog unavailable");
                    var flags = BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static;
                    var defs = (catalog.GetField("expansionDefs",flags)?.GetValue(null) ??
                                catalog.GetProperty("expansionDefs",flags)?.GetValue(null,null)) as System.Collections.IEnumerable;
                    if (defs == null) throw new Exception("Expansion definitions unavailable");
                    expansions.Clear();
                    foreach (var def in defs) {
                        if (def == null) continue;
                        var check = typeof(Run).GetMethods().FirstOrDefault(m=>m.Name=="IsExpansionEnabled" && m.GetParameters().Length==1 && m.GetParameters()[0].ParameterType.IsInstanceOfType(def));
                        if (check == null) throw new Exception("Expansion check unavailable");
                        if ((bool)check.Invoke(Run.instance,new[]{def})) expansions.Add(Label(def));
                    }
                }
                known = true;
            }
        } catch (Exception e) { known = false; RuleError = e.Message; }
        RulesJson = ",\"phase\":"+Q(phase)+",\"difficulty\":"+Q(difficulty)+",\"rules_known\":"+(known?"true":"false")+",\"expansions\":"+Names(expansions)+",\"artifacts\":"+Names(artifacts)+",\"bridge_version\":\"0.2.7\"";
        rulesKnown = known;
    }
    bool rulesKnown;
    public void ReadSettings() {
        try {
            if (!File.Exists(settings)) return;
            foreach (var line in File.ReadAllLines(settings)) {
                var kv = line.Split(new[]{'='},2);
                if(kv.Length!=2) continue;
                float f; int n;
                switch(kv[0]) {
                    case "enabled": visible=kv[1]=="1"; break;
                    case "rules": showRules=kv[1]=="1"; break;
                    case "right": right=kv[1]=="1"; break;
                    case "opacity": if(float.TryParse(kv[1],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out f)) opacity=Mathf.Clamp(f,.35f,1f); break;
                    case "scale": if(float.TryParse(kv[1],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out f)) scale=Mathf.Clamp(f,.75f,1.5f); break;
                    case "picks": if(int.TryParse(kv[1],out n)) picks=Math.Max(1,Math.Min(3,n)); break;
                }
            }
        } catch(IOException) {}
    }
    public void Clear() { if(active) drawn=false; active=false; }
    public void Toggle() { hiddenByHotkey=!hiddenByHotkey; drawn=false; }
    static readonly string[] Data = new string[] {
        "Soldier's Syringe|White|damage|8|0",
        "Lens-Maker's Glasses|White|damage|9|0",
        "Paul's Goat Hoof|White|mobility|10|0",
        "Tougher Times|White|defense|9|0",
        "Tri-Tip Dagger|White|damage|8|0",
        "Gasoline|White|area|9|0",
        "Medkit|White|healing|6|0",
        "Cautious Slug|White|healing|7|0",
        "Energy Drink|White|mobility|7|0",
        "Crowbar|White|damage|7|0",
        "Backup Magazine|White|damage|6|0",
        "Bustling Fungus|White|healing|4|0",
        "Repulsion Armor Plate|White|defense|7|0",
        "Ukulele|Green|area|10|0",
        "AtG Missile Mk. 1|Green|damage|10|0",
        "Hopoo Feather|Green|mobility|10|0",
        "Harvester's Scythe|Green|healing|7|0",
        "Predatory Instincts|Green|damage|7|0",
        "Wax Quail|Green|mobility|7|0",
        "Runald's Band|Green|damage|8|0",
        "Kjaro's Band|Green|area|8|0",
        "57 Leaf Clover|Red|damage|10|0",
        "Brilliant Behemoth|Red|area|9|0",
        "Dio's Best Friend|Red|defense|9|0",
        "Hardlight Afterburner|Red|mobility|8|0",
        "Ceremonial Dagger|Red|area|9|0",
        "Mocha|White|mobility|8|1",
        "Power Elixir|White|healing|7|1",
        "Oddly-shaped Opal|White|defense|8|1",
        "Weeping Fungus|Void|healing|9|1",
        "Safer Spaces|Void|defense|9|1"
    };
    static int Count(Dictionary<string,int> inv,string name) { int n; return inv.TryGetValue(name,out n)?n:0; }
    public void Snapshot(string s,int st,Dictionary<string,int> inv) {
        survivor=s; stage=st; active=true; lines.Clear();
        bool dlc=rulesKnown && expansions.Any(x=>x.IndexOf("Survivors of the Void",StringComparison.OrdinalIgnoreCase)>=0);
        var totals=new Dictionary<string,int>();
        foreach(var row in Data) { var a=row.Split('|'); int n; totals.TryGetValue(a[2],out n); totals[a[2]]=n+Count(inv,a[0]); }
        var ranked=new List<Tuple<string,string,double>>();
        foreach(var row in Data) {
            var a=row.Split('|'); string name=a[0],tier=a[1],kind=a[2]; int count=Count(inv,name);
            if(a[4]=="1"&&!dlc) continue;
            if(name=="Tougher Times"&&Count(inv,"Safer Spaces")>0 || name=="Bustling Fungus"&&Count(inv,"Weeping Fungus")>0) continue;
            double score=int.Parse(a[3])+((kind=="damage"||kind=="defense")?Math.Min(Math.Max(stage-1,0),8)*.25:0)+Math.Max(0,4-totals[kind])*.8-count*.55;
            if(s=="Engineer"&&name=="Bustling Fungus") score+=7;
            if(new[]{"Commando","MUL-T","Huntress"}.Contains(s)&&new[]{"Soldier's Syringe","Tri-Tip Dagger","AtG Missile Mk. 1"}.Contains(name)) score+=2;
            if(new[]{"Loader","Railgunner","Artificer"}.Contains(s)&&new[]{"Crowbar","Runald's Band","Kjaro's Band"}.Contains(name)) score+=3;
            if((name=="Harvester's Scythe"||name=="Predatory Instincts")&&Count(inv,"Lens-Maker's Glasses")>2) score+=2;
            if(s=="Bandit"&&name=="Crowbar")score+=3;
            if(s=="Mercenary"&&(kind=="mobility"||kind=="defense"))score+=1.5;
            if(s=="Acrid"&&(name=="Gasoline"||name=="Ukulele"))score+=2;
            if(s=="Engineer"&&name=="Weeping Fungus")score-=4;
            if(name=="Lens-Maker's Glasses"&&count>=10) continue;
            if(difficulty.IndexOf("Monsoon",StringComparison.OrdinalIgnoreCase)>=0 || difficulty.IndexOf("Eclipse",StringComparison.OrdinalIgnoreCase)>=0) {
                if(kind=="mobility"||kind=="defense")score+=1;
            }
            if(artifacts.Any(x=>x.IndexOf("Glass",StringComparison.OrdinalIgnoreCase)>=0)&&kind=="defense")score+=2;
            ranked.Add(Tuple.Create(tier,name,score));
        }
        foreach(var tier in new[]{"White","Green","Red","Void"}) {
            var best=ranked.Where(x=>x.Item1==tier).OrderByDescending(x=>x.Item3).ThenBy(x=>x.Item2).Take(picks).Select(x=>x.Item2).ToArray();
            if(best.Length>0) lines.Add(tier+": "+string.Join(" / ",best));
        }
    }
    public bool Draw() {
        if(!visible||hiddenByHotkey||Event.current==null||Event.current.type!=EventType.Repaint) return false;
        if(Screen.width<1||Screen.height<1) return false;
        float factor=Mathf.Min(Screen.width/1920f,Screen.height/1080f)*scale;
        var old=GUI.matrix; var oldColor=GUI.color; var oldBg=GUI.backgroundColor; var oldContent=GUI.contentColor; var oldDepth=GUI.depth;
        try {
            GUI.depth=-10000;
            GUI.matrix=Matrix4x4.TRS(Vector3.zero,Quaternion.identity,new Vector3(factor,factor,1));
            float width=420, height=active ? 112+lines.Count*29+(showRules?105:0) : 76;
            float x=right?Screen.width/factor-width-24:24;
            var rect=new Rect(x,active ? Mathf.Max(8,Mathf.Min(Screen.height/factor*.34f,Screen.height/factor-height-8)) : 24,width,height);
            GUI.color=new Color(.035f,.075f,.12f,opacity);
            GUI.DrawTexture(rect,Texture2D.whiteTexture);
            GUI.color=Color.white; GUI.contentColor=Color.white;
            var title=new GUIStyle(GUI.skin.label){fontSize=20,fontStyle=FontStyle.Bold};
            title.normal.textColor=new Color(.4f,1f,.88f);
            var text=new GUIStyle(GUI.skin.label){fontSize=15,wordWrap=true};
            text.normal.textColor=Color.white;
            float y=rect.y+10;
            if(!active) {
                GUI.Label(new Rect(x+14,y,width-28,30),"ROR2 / HUD CONNECTED",title);
                GUI.Label(new Rect(x+14,y+32,width-28,28),"Start a run for item picks  |  F8: hide",text);
                drawn=true; lastDraw=Time.realtimeSinceStartup; Frames++;
                return true;
            }
            GUI.Label(new Rect(x+14,y,width-28,30),"ROR2  /  TOP PICKS",title); y+=32;
            GUI.Label(new Rect(x+14,y,width-28,25),survivor+"  |  Stage "+stage+"  |  "+difficulty,text); y+=28;
            if(showRules) {
                GUI.Label(new Rect(x+14,y,width-28,48),"Expansions: "+(rulesKnown?(expansions.Count==0?"None":string.Join(", ",expansions)):"Unknown"),text);y+=48;
                GUI.Label(new Rect(x+14,y,width-28,57),"Artifacts: "+(rulesKnown?(artifacts.Count==0?"None":string.Join(", ",artifacts)):"Unknown"),text);y+=57;
            }
            foreach(var line in lines){GUI.Label(new Rect(x+14,y,width-28,29),line,text);y+=29;}
            GUI.Label(new Rect(x+14,y,width-28,28),"F8: hide / show  |  Suggested items",text);
            drawn=true; lastDraw=Time.realtimeSinceStartup; Frames++;
            return true;
        } finally {GUI.matrix=old; GUI.color=oldColor;GUI.backgroundColor=oldBg;GUI.contentColor=oldContent;GUI.depth=oldDepth;}
    }
}
