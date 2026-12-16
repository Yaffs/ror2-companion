using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RoR2;
using UnityEngine;

public sealed class NativeHud {
    readonly string settings;
    readonly HudLayout layout;
    public string LayoutStatus {get{return layout.Editing ? (layout.Paused?"Editing — paused":"Editing") : !string.IsNullOrEmpty(layout.Notice)?layout.Notice:layout.Custom ? "Custom" : "Desktop default";}}
    public string LayoutError {get{return layout.Error;}}
    public void LayoutHotkey() {if(Input.GetKeyDown(KeyCode.F7)){hiddenByHotkey=false;layout.Toggle(right,scale);}layout.Tick(right,scale);}
    public void SaveLayout() {layout.Finish();}
    public void KeepEditorCursor(){layout.KeepCursor();}
    bool visible = true, showRules = true, right = true;
    bool hiddenByHotkey;
    bool showExpansions=false, showArtifacts=false;
    public PickupContext Choice {get;private set;} = PickupContext.Empty();
    List<Tuple<string,string,double>> ranked = new List<Tuple<string,string,double>>();
    public void SetChoice(PickupContext choice) { Choice=choice??PickupContext.Empty(); }
    float opacity = .85f, scale = 1f;
    int picks = 2;
    string survivor = "", difficulty = "Unknown";
    int stage;
    bool active;
    List<string> expansions = new List<string>(), artifacts = new List<string>();

    public string RulesJson = "";
    bool drawn;
    float lastDraw = -100f;
    public int Frames { get; private set; }
    public string RuleError { get; private set; } = "";
    public string Status { get { return layout.Editing ? "Editing overlay layout" : !visible ? "Disabled in settings" : hiddenByHotkey ? "Hidden by F8" : !ShouldShow ? "Hidden — waiting for Command selection" : drawn && Time.realtimeSinceStartup-lastDraw<3f ? (active ? "Rendered in game" : "Lobby test rendered") : "Waiting for Unity draw"; } }
    bool ShouldShow {get{return active && PickupObserver.CommandEnabled && Choice.Kind=="selection";}}
    public NativeHud(string root) { settings = System.IO.Path.Combine(root, "hud.cfg"); layout=new HudLayout(root); }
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
                    if (choice == null) continue;
                    if ((int)choice.artifactIndex != -1) {
                        var a = ArtifactCatalog.GetArtifactDef(choice.artifactIndex);
                        if (a && (Run.instance && RunArtifactManager.instance ? RunArtifactManager.instance.IsArtifactEnabled(a) : choice.localName=="On")) {
                            string label=Language.GetString(a.nameToken);if(!artifacts.Contains(label))artifacts.Add(label);
                        }
                    }
                    if(choice.localName!="On")continue;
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
        RulesJson = ",\"phase\":"+Q(phase)+",\"difficulty\":"+Q(difficulty)+",\"rules_known\":"+(known?"true":"false")+",\"expansions\":"+Names(expansions)+",\"artifacts\":"+Names(artifacts)+",\"bridge_version\":\"0.2.22\"";
        rulesKnown = known;
    }
    bool rulesKnown;
    public void ReadSettings() {
        layout.Load();
        try {
            if (!File.Exists(settings)) return;
            foreach (var line in File.ReadAllLines(settings)) {
                var kv = line.Split(new[]{'='},2);
                if(kv.Length!=2) continue;
                float f; int n;
                switch(kv[0]) {
                    case "enabled": visible=kv[1]=="1"; break;
                    case "rules": showRules=kv[1]=="1"; break;
                    case "expansions": showExpansions=kv[1]=="1"; break;
                    case "artifacts": showArtifacts=kv[1]=="1"; break;
                    case "right": right=kv[1]=="1"; break;
                    case "opacity": if(float.TryParse(kv[1],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out f)) opacity=Mathf.Clamp(f,.35f,1f); break;
                    case "scale": if(float.TryParse(kv[1],System.Globalization.NumberStyles.Float,System.Globalization.CultureInfo.InvariantCulture,out f)) scale=Mathf.Clamp(f,.75f,1.5f); break;
                    case "picks": if(int.TryParse(kv[1],out n)) picks=Math.Max(1,Math.Min(4,n)); break;
                }
            }
        } catch(IOException) {}
    }
    public void Clear() { if(active) drawn=false; active=false; SetChoice(PickupContext.Empty()); }
    public void Toggle() { layout.Finish(); hiddenByHotkey=!hiddenByHotkey; drawn=false; }
    public void Snapshot(string s,int st,Dictionary<string,int> inv) {
        survivor=s;stage=st;active=true;ranked=ItemAdvisor.Rank(s,st,difficulty,artifacts,inv);
    }
    GUIStyle titleStyle, smallStyle, bodyStyle, headingStyle;
    static readonly Color Mint=new Color(.42f,.94f,.82f);
    static readonly Color Muted=new Color(.68f,.77f,.83f);
    static Color TierColor(string tier) {
        switch(tier) {
            case "Green":return new Color(.49f,.91f,.59f);
            case "Red":return new Color(1f,.48f,.49f);
            case "Void":return new Color(.79f,.58f,1f);
            case "Yellow":return new Color(1f,.84f,.37f);
            case "Lunar":return new Color(.45f,.72f,1f);
            default:return new Color(.91f,.94f,.98f);
        }
    }
    void Styles() {
        if(titleStyle!=null)return;
        titleStyle=new GUIStyle(GUI.skin.label){fontSize=15,fontStyle=FontStyle.Bold};
        titleStyle.normal.textColor=Mint;
        smallStyle=new GUIStyle(GUI.skin.label){fontSize=13,wordWrap=true};
        smallStyle.normal.textColor=Muted;
        bodyStyle=new GUIStyle(GUI.skin.label){fontSize=14,wordWrap=true};
        bodyStyle.normal.textColor=Color.white;
        headingStyle=new GUIStyle(bodyStyle){fontSize=14,fontStyle=FontStyle.Bold};
    }
    static void Bubble(Rect r,Color color,float radius) {
        GUI.DrawTexture(r,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,color,0,radius);
    }
    string RuleSummary() {
        if(!showRules)return "";
        var tags=new List<string>();
        if(showExpansions) {
            if(!rulesKnown)tags.Add("DLC unknown");
            else if(expansions.Count==0)tags.Add("No DLC");
            else tags.AddRange(expansions.Select(x=>x=="Survivors of the Void"?"SotV":x=="Seekers of the Storm"?"SotS":x=="Alloyed Collective"||x=="Alloy Collective"?"AC":x=="Hallowed Concepts"?"HC":x));
        }
        if(showArtifacts) {
            if(!rulesKnown)tags.Add("Artifacts unknown");
            else if(artifacts.Count==0)tags.Add("No artifacts");
            else tags.AddRange(artifacts.Select(x=>x.Replace("Artifact of ","")));
        }
        return string.Join("  •  ",tags);
    }
    List<Tuple<string,string>> Recommendations() {
        var result=new List<Tuple<string,string>>();
        if(!ShouldShow)return result;
        foreach(var tier in Choice.Options.Values.Distinct().OrderBy(x=>x)){
            var choices=ranked.Where(x=>x.Item1==tier && Choice.Options.TryGetValue(x.Item2,out string availableTier) && availableTier==tier)
                .OrderByDescending(x=>x.Item3).ThenBy(x=>x.Item2).Take(picks).ToArray();
            result.Add(Tuple.Create(tier,""));
            if(choices.Length==0)result.Add(Tuple.Create("","No ranked choices in catalog"));
            else for(int i=0;i<choices.Length;i++)result.Add(Tuple.Create("",(i+1)+".  "+choices[i].Item2));
        }
        return result;
    }
    // Layout is calculated before drawing, so long item names and rule labels wrap.
    public bool Draw() {
        if((!layout.Editing&&(!visible||hiddenByHotkey))||Event.current==null||Event.current.type!=EventType.Repaint)return false;
        if(!layout.Editing&&!ShouldShow){drawn=false;return false;}
        if(Screen.width<1||Screen.height<1)return false;
        float baseFactor=Mathf.Min(Screen.width/1920f,Screen.height/1080f);
        float factor=baseFactor*(layout.Custom||layout.Editing?layout.Scale:scale);
        var old=GUI.matrix;var oldColor=GUI.color;var oldBg=GUI.backgroundColor;var oldContent=GUI.contentColor;var oldDepth=GUI.depth;
        try {
            GUI.depth=-10000;GUI.matrix=Matrix4x4.TRS(Vector3.zero,Quaternion.identity,new Vector3(factor,factor,1));
            GUI.color=Color.white;GUI.contentColor=Color.white;
            Styles();
            float width=300,inner=width-28;
            string subtitle=active?survivor+"  •  "+difficulty:"Layout preview";
            string rules=active?RuleSummary():"";
            string notice=ShouldShow&&Choice.Options.Count==0?"Choices unreadable":"";
            var rec=Recommendations();
            if(layout.Editing&&rec.Count==0){
                rec.Add(Tuple.Create("Green",""));rec.Add(Tuple.Create("","1.  Sample recommendation"));rec.Add(Tuple.Create("","2.  Sample recommendation"));
            }
            float H(string value,GUIStyle style) {return string.IsNullOrEmpty(value)?0:Mathf.Max(17,style.CalcHeight(new GUIContent(value),inner))+2;}
            string footer=layout.Editing?(layout.Paused?"PAUSED — Drag panel or corner":"Drag panel or corner")+" \nF7: save & exit  •  Home: reset":"";
            float height=43+H(subtitle,bodyStyle)+H(rules,smallStyle)+H(notice,smallStyle)+H(footer,smallStyle);
            foreach(var row in rec)height+=row.Item1!=""?28:H(row.Item2,bodyStyle);
            float maxFactor=Mathf.Min(Screen.width/(width+44),Screen.height/(height+20));
            if(factor>maxFactor) {
                factor=maxFactor;
                GUI.matrix=Matrix4x4.TRS(Vector3.zero,Quaternion.identity,new Vector3(factor,factor,1));
            }
            float x=right?Screen.width/factor-width-22:22;
            float y=Mathf.Max(10,Mathf.Min(active?Screen.height/factor*.30f:22,Screen.height/factor-height-10));
            if(layout.Custom||layout.Editing) {
                x=10+layout.X*Mathf.Max(0,Screen.width/factor-width-20);
                y=10+layout.Y*Mathf.Max(0,Screen.height/factor-height-20);
            }
            var panelRect=new Rect(x,y,width,height);
            layout.SetBounds(panelRect,factor,baseFactor,width,height);
            if(layout.Editing)Bubble(new Rect(x-2,y-2,width+4,height+4),Mint,18);
            Bubble(new Rect(x,y,width,height),new Color(.045f,.075f,.11f,opacity),16);
            Bubble(new Rect(x+14,y+14,7,7),Mint,4);
            GUI.Label(new Rect(x+27,y+7,inner-13,26),"TOP PICKS",titleStyle);
            float cursor=y+35;
            void Line(string value,GUIStyle style) {
                float hh=H(value,style);
                if(hh==0)return;
                GUI.Label(new Rect(x+14,cursor,inner,hh),value,style);cursor+=hh;
            }
            Line(subtitle,bodyStyle);Line(rules,smallStyle);Line(notice,smallStyle);
            foreach(var row in rec) {
                if(row.Item1!="") {
                    Color color=TierColor(row.Item1);
                    Bubble(new Rect(x+14,cursor+3,inner,22),new Color(color.r*.26f,color.g*.26f,color.b*.26f,opacity),8);
                    headingStyle.normal.textColor=color;
                    GUI.Label(new Rect(x+22,cursor+2,inner-14,25),row.Item1.ToUpperInvariant()+"  •  TOP PICKS",headingStyle);
                    cursor+=28;
                } else Line(row.Item2,bodyStyle);
            }
            Line(footer,smallStyle);
            if(layout.Editing){
                // Visible corner handle matches the 24-unit mouse hit area.
                Bubble(new Rect(x+width-24,y+height-24,22,22),new Color(.13f,.34f,.35f,1f),6);
                GUI.Label(new Rect(x+width-21,y+height-24,20,23),"↘",smallStyle);
            }
            drawn=true;lastDraw=Time.realtimeSinceStartup;Frames++;return true;
        } finally {GUI.matrix=old;GUI.color=oldColor;GUI.backgroundColor=oldBg;GUI.contentColor=oldContent;GUI.depth=oldDepth;}
    }
}
