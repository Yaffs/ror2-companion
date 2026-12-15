using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using RoR2;
using UnityEngine;

public sealed class StageRadar {
    sealed class Target {
        public Component Source;
        public string Category, Label;
        public Sprite Icon;
    }
    struct Visible {
        public Target Target;
        public Vector3 ScreenPoint;
        public float Distance;
    }
    readonly string settings;
    readonly List<Target> targets=new List<Target>();
    readonly HashSet<int> seen=new HashSet<int>();
    readonly Dictionary<int,Sprite> icons=new Dictionary<int,Sprite>();
    readonly Dictionary<string,bool> filters=new Dictionary<string,bool>();
    readonly List<Visible> visibleTargets=new List<Visible>();
    readonly List<Rect> occupied=new List<Rect>();
    static readonly string[] Categories={"Chest","Shrine","Newt","Printer","Scrapper","Drone","Shop","Barrel","Teleporter","Portal","Other"};
    bool enabled=true, hidden=false, labels=true, distances=true;
    int range=0, maxMarkers=36;
    int runId=-1, stageId=-1, stageNumber=-1;
    float nextScan, nextSettings;
    Camera camera;
    CharacterBody body;
    GUIStyle textStyle, fallbackStyle;
    MethodInfo iconMethod;
    bool iconResolved;
    public string Status {get;private set;}="Waiting for stage";
    public string Error {get;private set;}="";
    public int Count {get{return targets.Count;}}
    public int Displayed {get;private set;}
    public int ScanCount {get;private set;}
    public string Summary {get;private set;}="";
    public StageRadar(string root) {
        settings=Path.Combine(root,"hud.cfg");
        foreach(string c in Categories)filters[c]=true;
    }
    public void Toggle(){hidden=!hidden;nextScan=0;}
    public void ReadSettings(){
        if(Time.unscaledTime<nextSettings)return;
        nextSettings=Time.unscaledTime+1f;
        if(!File.Exists(settings))return;
        foreach(string line in File.ReadAllLines(settings)){
            var kv=line.Split(new[]{'='},2);
            if(kv.Length!=2)continue;
            int n;
            switch(kv[0]){
                case "radar_enabled":enabled=kv[1]=="1";break;
                case "radar_labels":labels=kv[1]=="1";break;
                case "radar_distances":distances=kv[1]=="1";break;
                case "radar_range":if(int.TryParse(kv[1],out n))range=Math.Max(0,Math.Min(1000,n));break;
                case "radar_limit":if(int.TryParse(kv[1],out n))maxMarkers=Math.Max(8,Math.Min(80,n));break;
                default:
                    if(kv[0].StartsWith("radar_cat_",StringComparison.Ordinal)){
                        string c=kv[0].Substring(10);
                        if(filters.ContainsKey(c))filters[c]=kv[1]=="1";
                    }
                    break;
            }
        }
    }
    void Clear(){
        targets.Clear();visibleTargets.Clear();icons.Clear();seen.Clear();
        Displayed=0;Summary="";camera=null;body=null;
    }
    static string Classify(string value){
        string n=(value??"").ToLowerInvariant();
        if(n.Contains("newt")||n.Contains("altar")||n.Contains("statue"))return "Newt";
        if(n.Contains("teleporter"))return "Teleporter";
        if(n.Contains("portal"))return "Portal";
        if(n.Contains("shrine"))return "Shrine";
        if(n.Contains("scrap")||n.Contains("cauldron"))return "Scrapper";
        if(n.Contains("duplicator")||n.Contains("printer"))return "Printer";
        if(n.Contains("drone")||n.Contains("turret"))return "Drone";
        if(n.Contains("multishop")||n.Contains("shopterminal")||n.Contains("shop terminal")||n.Contains("vendor")||n.Contains("seers")||n.Contains("seer station"))return "Shop";
        if(n.Contains("equipmentbarrel")||n.Contains("equipment barrel"))return "Chest";
        if(n.Contains("chest")||n.Contains("lockbox")||n.Contains("void cradle")||n.Contains("voidcradle")||n.Contains("lunarpod")||n.Contains("lunar pod"))return "Chest";
        if(n.Contains("barrel"))return "Barrel";
        return "Other";
    }
    static bool Usable(Component c){
        if(!c||!c.gameObject.activeInHierarchy)return false;
        if(c is PurchaseInteraction p)return p.available;
        if(c is BarrelInteraction barrel)return !barrel.Networkopened;
        if(c is GenericInteraction g)return Convert.ToInt32(g.interactability)!=0;
        if(c is SceneExitController){
            var g2=c.GetComponent<GenericInteraction>();
            if(g2)return Convert.ToInt32(g2.interactability)!=0;
        }
        return true;
    }
    static string Name(Component c,string fallback){
        var provider=c.GetComponent<IDisplayNameProvider>();
        if(provider!=null){
            string name=provider.GetDisplayName();
            if(!string.IsNullOrWhiteSpace(name))return name;
        }
        return fallback;
    }
    Sprite Icon(Component c){
        int id=c.gameObject.GetInstanceID();
        Sprite sprite;
        if(icons.TryGetValue(id,out sprite))return sprite;
        try{
            if(!iconResolved){
                iconResolved=true;
                var assembly=typeof(Run).Assembly;
                var type=assembly.GetType("RoR2.UI.PingIndicator")??assembly.GetType("RoR2.PingIndicator");
                if(type!=null)iconMethod=type.GetMethod("GetInteractableIcon",BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static,null,new[]{typeof(GameObject)},null);
            }
            if(iconMethod!=null)sprite=iconMethod.Invoke(null,new object[]{c.gameObject}) as Sprite;
        }catch{sprite=null;}
        icons[id]=sprite;
        return sprite;
    }
    void Add(Component source,string category,string label){
        if(!Usable(source)||!seen.Add(source.gameObject.GetInstanceID()))return;
        if(!filters[category])return;
        targets.Add(new Target{Source=source,Category=category,Label=label,Icon=Icon(source)});
    }
    void Scan(){
        targets.Clear();seen.Clear();
        foreach(var p in UnityEngine.Object.FindObjectsOfType<PurchaseInteraction>()){
            if(!p||!p.available)continue;
            string label=Name(p,"Interactable");
            Add(p,Classify(p.gameObject.name+" "+label),label);
        }
        foreach(var barrel in UnityEngine.Object.FindObjectsOfType<BarrelInteraction>()){
            if(!barrel||barrel.Networkopened)continue;
            Add(barrel,"Barrel",Name(barrel,"Money barrel"));
        }
        var teleporter=TeleporterInteraction.instance;
        if(teleporter)Add(teleporter,"Teleporter",Name(teleporter,"Teleporter"));
        foreach(var portal in UnityEngine.Object.FindObjectsOfType<SceneExitController>()){
            if(!portal||portal.GetComponent<TeleporterInteraction>())continue;
            Add(portal,"Portal",Name(portal,"Portal"));
        }
        foreach(var g in UnityEngine.Object.FindObjectsOfType<GenericInteraction>()){
            if(!g||!Usable(g)||g.GetComponentInParent<PurchaseInteraction>()||g.GetComponentInParent<BarrelInteraction>()||g.GetComponentInParent<TeleporterInteraction>()||g.GetComponentInParent<SceneExitController>())continue;
            if(g.GetComponentInParent<CharacterBody>())continue;
            string label=Name(g,"Interactable");
            Add(g,Classify(g.gameObject.name+" "+label),label);
        }
        Summary=string.Join(", ",targets.GroupBy(t=>t.Category).OrderBy(g=>g.Key).Select(g=>g.Key+" "+g.Count()));
        ScanCount++;
        // Drop icon cache entries for destroyed or no longer scanned objects.
        foreach(int id in icons.Keys.Where(id=>!seen.Contains(id)).ToArray())icons.Remove(id);
    }
    Camera LocalCamera(){
        var user=LocalUserManager.GetFirstLocalUser();
        if(user==null)return null;
        foreach(var rig in CameraRigController.readOnlyInstancesList)
            if(rig && object.Equals(rig.localUserViewer,user) && rig.sceneCam)return rig.sceneCam;
        return Camera.main;
    }
    public void Tick(){
        ReadSettings();
        var run=Run.instance;
        var stage=Stage.instance;
        int r=run?run.GetInstanceID():-1,s=stage?stage.GetInstanceID():-1,n=run?run.stageClearCount:-1;
        if(r!=runId||s!=stageId||n!=stageNumber){
            Clear();runId=r;stageId=s;stageNumber=n;ScanCount=0;nextScan=0;
        }
        if(!run||!stage){Clear();Status="Waiting for stage";return;}
        if(!enabled||hidden){Clear();Status=enabled?"Hidden by F6":"Disabled in settings";return;}
        var user=LocalUserManager.GetFirstLocalUser();
        var master=user==null?null:user.cachedMaster;
        body=master?master.GetBody():null;
        if(!body){Clear();Status="Waiting for player";return;}
        if(Time.unscaledTime>=nextScan){
            nextScan=Time.unscaledTime+1.5f;
            Scan();Error="";
        }
        if(!camera||!camera.isActiveAndEnabled)camera=LocalCamera();
        Status=camera?"Scanning stage "+(n+1):"Waiting for game camera";
        if(!string.IsNullOrEmpty(Error))Status="Radar retry pending";
    }
    public void Fail(Exception e){Error=e.Message;Status="Radar error";Clear();nextScan=Time.unscaledTime+2f;}
    static Color Tint(string c){
        switch(c){
            case "Chest":return new Color(1f,.83f,.38f);
            case "Shrine":return new Color(.91f,.65f,1f);
            case "Newt":return new Color(.53f,.71f,1f);
            case "Printer":return new Color(.5f,1f,.65f);
            case "Scrapper":return new Color(1f,.67f,.4f);
            case "Drone":return new Color(.42f,.9f,1f);
            case "Shop":return new Color(.65f,.94f,.72f);
            case "Barrel":return new Color(.9f,.9f,.6f);
            case "Teleporter":return new Color(1f,.49f,.49f);
            case "Portal":return new Color(.74f,.65f,1f);
            default:return new Color(.9f,.94f,1f);
        }
    }
    static string Glyph(string c){
        switch(c){
            case "Chest":return "C";case "Shrine":return "S";case "Newt":return "N";
            case "Printer":return "P";case "Scrapper":return "R";case "Drone":return "D";
            case "Shop":return "$";case "Barrel":return "B";case "Teleporter":return "T";
            case "Portal":return "O";default:return "!";
        }
    }
    bool DrawIcon(Sprite sprite,Rect rect){
        if(!sprite||!sprite.texture)return false;
        try{
            if(sprite.packed && sprite.packingRotation!=SpritePackingRotation.None)return false;
            var t=sprite.texture;var p=sprite.textureRect;
            GUI.DrawTextureWithTexCoords(rect,t,new Rect(p.x/t.width,p.y/t.height,p.width/t.width,p.height/t.height),true);
            return true;
        }catch{return false;}
    }
    public void Draw(){
        if(!enabled||hidden||!body||!camera){Displayed=0;return;}
        if(Event.current==null||Event.current.type!=EventType.Repaint)return;
        var oldMatrix=GUI.matrix;var oldColor=GUI.color;var oldDepth=GUI.depth;
        try{
            GUI.matrix=Matrix4x4.identity;GUI.depth=-9000;
            if(textStyle==null){
                textStyle=new GUIStyle(GUI.skin.label){alignment=TextAnchor.MiddleCenter,fontSize=12,fontStyle=FontStyle.Bold};
                fallbackStyle=new GUIStyle(textStyle){fontSize=16};
            }
            visibleTargets.Clear();
            Vector3 origin=body.transform.position;
            foreach(var t in targets){
                if(!Usable(t.Source))continue;
                Vector3 pos=t.Source.transform.position+Vector3.up*1.5f;
                float d=(pos-origin).sqrMagnitude;
                if(range>0&&d>range*range)continue;
                Vector3 p=camera.WorldToScreenPoint(pos);
                if(p.z<=0||p.x<20||p.x>Screen.width-20||p.y<20||p.y>Screen.height-20)continue;
                visibleTargets.Add(new Visible{Target=t,ScreenPoint=p,Distance=d});
            }
            visibleTargets.Sort((a,b)=>a.Distance.CompareTo(b.Distance));
            occupied.Clear();Displayed=0;
            foreach(var v in visibleTargets){
                if(Displayed>=maxMarkers)break;
                float x=v.ScreenPoint.x,y=Screen.height-v.ScreenPoint.y;
                float size=28f;
                var marker=new Rect(x-size/2,y-size/2,size,size);
                // Prefer the closest marker if several objects project onto the same pixels.
                bool overlaps=false;
                foreach(var rect in occupied)if(rect.Overlaps(marker)){overlaps=true;break;}
                if(overlaps)continue;
                occupied.Add(new Rect(marker.x-5,marker.y-5,marker.width+10,marker.height+10));
                var tint=Tint(v.Target.Category);
                GUI.color=Color.white;
                GUI.DrawTexture(new Rect(marker.x-2,marker.y-2,marker.width+4,marker.height+4),Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(tint.r,tint.g,tint.b,.9f),0,9);
                GUI.DrawTexture(marker,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(.035f,.06f,.09f,.92f),0,7);
                if(!DrawIcon(v.Target.Icon,new Rect(marker.x+3,marker.y+3,size-6,size-6))){
                    fallbackStyle.normal.textColor=tint;
                    GUI.Label(marker,Glyph(v.Target.Category),fallbackStyle);
                }
                string label=labels?v.Target.Label:"";
                if(distances)label+=(label.Length>0?"  ":"")+Mathf.RoundToInt(Mathf.Sqrt(v.Distance))+"m";
                if(label.Length>0){
                    textStyle.normal.textColor=tint;
                    float w=Mathf.Min(240,textStyle.CalcSize(new GUIContent(label)).x+12);
                    var box=new Rect(Mathf.Clamp(x-w/2,0,Mathf.Max(0,Screen.width-w)),y+size/2+3,w,20);
                    GUI.DrawTexture(box,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(.025f,.045f,.07f,.83f),0,5);
                    GUI.Label(box,label,textStyle);
                }
                Displayed++;
            }
        }finally{GUI.matrix=oldMatrix;GUI.color=oldColor;GUI.depth=oldDepth;}
    }
}
