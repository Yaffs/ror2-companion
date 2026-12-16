using System;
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
        public Renderer[] Renderers;
        public Vector3 IconAnchor;
    }
    struct Visible {
        public Target Target;
        public Vector3 ScreenPoint;
        public float Distance;
    }
    readonly GameSettings settings;
    readonly Keybindings keys;
    int settingsRevision=-1;
    readonly List<Target> targets=new List<Target>();
    readonly HashSet<int> seen=new HashSet<int>();
    readonly Dictionary<int,Sprite> icons=new Dictionary<int,Sprite>();
    readonly Dictionary<string,bool> filters=new Dictionary<string,bool>();
    readonly List<Visible> visibleTargets=new List<Visible>();
    readonly List<Rect> occupied=new List<Rect>();
    static readonly string[] Categories=GameSettings.Categories;
    bool enabled=true, labels=true, distances=true;
    bool enemyEnabled=true, showStatus=false;
    int enemyRange=100;
    float nextEnemies;
    readonly List<CharacterBody> enemies=new List<CharacterBody>();
    readonly Dictionary<int,Renderer[]> enemyModels=new Dictionary<int,Renderer[]>();
    public int EnemiesOutlined {get;private set;}
    public string EnemyStatus {get;private set;}="Waiting for run";
    public string EnemyError {get;private set;}="";
    int enemyRendererCount;
    float lastEnemyRender=-100f;
    int range=0, maxMarkers=36;
    int runId=-1, stageId=-1, stageNumber=-1;
    float nextScan, nextRefresh;
    const float MinScanSeconds=10f, MaxScanSeconds=240f, ScanStepSeconds=10f;
    float scanInterval=MinScanSeconds;
    string displayMode="Both";
    readonly List<Target> eligible=new List<Target>();
    readonly HashSet<int> outlinedRenderers=new HashSet<int>();
    public float ScanInterval {get{return scanInterval;}}
    public string DisplayMode {get{return displayMode;}}
    public int Outlined {get;private set;}
    public string OutlineError {get;private set;}="";
    bool outlineSubscribed;
    float lastOutlineFrame=-100f;
    bool WantsOutline {get{return displayMode!="Icons";}}
    bool WantsIcons {get{return displayMode!="Outline";}}
    Camera camera;
    Type[] interactionTypes;
    int scanWarnings;
    public int ScanWarnings {get{return scanWarnings;}}
    public string CameraName {get{return camera?camera.name:"none";}}
    public string SceneName {get;private set;}="";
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
    public StageRadar(GameSettings settings,Keybindings keys) {
        this.settings=settings;this.keys=keys;
        foreach(string c in Categories)filters[c]=true;
    }
    public void Start(){
        if(outlineSubscribed)return;
        try { OutlineHighlight.onPreRenderOutlineHighlight += RenderOutlines;outlineSubscribed=true;OutlineError=""; }
        catch(Exception e){OutlineError=e.Message;}
    }
    public void Dispose(){
        if(outlineSubscribed){
            try { OutlineHighlight.onPreRenderOutlineHighlight -= RenderOutlines; }
            catch(Exception){}
            outlineSubscribed=false;
        }
        Clear();
    }
    public void ReadSettings(){
        if(settingsRevision==settings.Revision)return;settingsRevision=settings.Revision;
        bool newEnabled=settings.Flag("radar_enabled"),newEnemy=settings.Flag("enemy_enabled");
        int newEnemyRange=settings.Int("enemy_range");
        if(enabled!=newEnabled){nextScan=0;nextRefresh=0;}
        if(enemyEnabled!=newEnemy||enemyRange!=newEnemyRange)nextEnemies=0;
        enabled=newEnabled;enemyEnabled=newEnemy;enemyRange=newEnemyRange;
        showStatus=settings.Flag("radar_status_badge");displayMode=settings.Get("radar_display");
        float seconds=Mathf.Floor(Mathf.Clamp(settings.Float("radar_interval"),MinScanSeconds,MaxScanSeconds)/ScanStepSeconds+.5f)*ScanStepSeconds;
        if(Mathf.Abs(seconds-scanInterval)>.001f){scanInterval=seconds;if(nextScan>0)nextScan=Time.unscaledTime+scanInterval;}
        labels=settings.Flag("radar_labels");distances=settings.Flag("radar_distances");
        int newRange=settings.Int("radar_range");if(range!=newRange)nextRefresh=0;range=newRange;
        maxMarkers=settings.Int("radar_limit");
        foreach(string c in Categories)if(filters[c]!=settings.Flag("radar_cat_"+c)){
            filters[c]=settings.Flag("radar_cat_"+c);nextScan=0;nextRefresh=0;
        }
    }
    void Clear(){
        enemies.Clear();enemyModels.Clear();EnemiesOutlined=0;nextEnemies=0;enemyRendererCount=0;lastEnemyRender=-100f;EnemyError="";
        targets.Clear();eligible.Clear();outlinedRenderers.Clear();visibleTargets.Clear();icons.Clear();seen.Clear();
        Outlined=0;Displayed=0;Summary="";camera=null;body=null;lastOutlineFrame=-100f;
    }
    static string Classify(string value){
        string n=(value??"").ToLowerInvariant();
        if(n.Contains("newt")||n.Contains("statue")||n.Contains("altar")&&!n.Contains("gold"))return "Newt";
        if(n.Contains("teleporter"))return "Teleporter";
        if(n.Contains("portal"))return "Portal";
        if(n.Contains("shrine")||n.Contains("wake")||n.Contains("ritual")||n.Contains("halcyon")||n.Contains("beacon")||n.Contains("gold altar"))return "Shrine";
        if(n.Contains("accessnode")||n.Contains("access node")||n.Contains("distributor")||n.Contains("refiner")||n.Contains("dronecombiner")||n.Contains("drone combiner")||n.Contains("droneupgrade")||n.Contains("drone upgrade"))return "Shop";
        if(n.Contains("scrap")||n.Contains("cauldron"))return "Scrapper";
        if(n.Contains("duplicator")||n.Contains("printer"))return "Printer";
        if(n.Contains("drone")||n.Contains("turret"))return "Drone";
        if(n.Contains("multishop")||n.Contains("shopterminal")||n.Contains("shop terminal")||n.Contains("vendor")||n.Contains("seers")||n.Contains("seer station"))return "Shop";
        if(n.Contains("equipmentbarrel")||n.Contains("equipment barrel"))return "Chest";
        if(n.Contains("potential")||n.Contains("hallowed chest")||n.Contains("geode")||n.Contains("cache")||n.Contains("chest")||n.Contains("lockbox")||n.Contains("void cradle")||n.Contains("voidcradle")||n.Contains("lunarpod")||n.Contains("lunar pod"))return "Chest";
        if(n.Contains("barrel"))return "Barrel";
        return "Other";
    }
    const BindingFlags Members=BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic;
    static object Read(object obj,params string[] names){
        if(obj==null)return null;
        foreach(string name in names)try{
            for(Type t=obj.GetType();t!=null;t=t.BaseType){
                var p=t.GetProperty(name,Members|BindingFlags.DeclaredOnly);
                if(p!=null&&p.GetIndexParameters().Length==0){var v=p.GetValue(obj,null);if(v!=null)return v;}
                var f=t.GetField(name,Members|BindingFlags.DeclaredOnly);
                if(f!=null){var v=f.GetValue(obj);if(v!=null)return v;}
            }
        }catch{}
        return null;
    }
    static bool Usable(Component c){
        if(!c||!c.gameObject.activeInHierarchy)return false;
        if(c is Behaviour behaviour&&!behaviour.isActiveAndEnabled)return false;
        if(c is PurchaseInteraction p)return p.available;
        var available=Read(c,"Networkavailable","available");
        if(available is bool av&&!av)return false;
        var opened=Read(c,"Networkopened","opened","hasBeenOpened","consumed");
        if(opened is bool op&&op)return false;
        var interactability=Read(c,"interactability");
        if(interactability!=null&&interactability.ToString()=="Disabled")return false;
        return true;
    }
    static string Name(Component c,string fallback){
        try{
            var provider=c.GetComponent<IDisplayNameProvider>();
            if(provider!=null){
                string name=provider.GetDisplayName();
                if(!string.IsNullOrWhiteSpace(name)&&!name.StartsWith("UNIDENTIFIED"))return name;
            }
            var token=Read(c,"displayNameToken","nameToken","NetworkdisplayNameToken") as string;
            if(!string.IsNullOrEmpty(token))return Language.GetString(token);
        }catch{}
        return fallback;
    }
    static string HumanName(Component c){
        return System.Text.RegularExpressions.Regex.Replace(c.gameObject.name.Replace("(Clone)","").Replace("_"," "),"([a-z])([A-Z])","$1 $2").Trim();
    }
    Type[] Discover(){
        var types=new List<Type>();
        var assembly=typeof(Run).Assembly;
        Type contract=assembly.GetType("RoR2.IInteractable");
        Type[] all;
        try{all=assembly.GetTypes();}catch(ReflectionTypeLoadException e){all=e.Types.Where(t=>t!=null).ToArray();}
        foreach(var t in all){
            if(t.IsAbstract||t.ContainsGenericParameters||!typeof(Component).IsAssignableFrom(t))continue;
            if(t==typeof(PurchaseInteraction)||(contract!=null&&contract.IsAssignableFrom(t))||t.Name=="GenericInteraction"||t.Name=="SceneExitController"||t.Name=="TeleporterInteraction"||t.Name=="BarrelInteraction")types.Add(t);
        }
        return types.OrderBy(t=>t==typeof(PurchaseInteraction)?0:t.Name=="TeleporterInteraction"?1:t.Name=="SceneExitController"?2:3).ToArray();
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
        if(!sprite)try{
            foreach(var c2 in c.GetComponentsInChildren<Component>(true)){
                if(!c2||c2.GetType().Name.IndexOf("Ping",StringComparison.OrdinalIgnoreCase)<0)continue;
                sprite=Read(c2,"pingIcon","icon","iconSprite","sprite") as Sprite;
                if(sprite)break;
            }
        }catch{}
        icons[id]=sprite;
        return sprite;
    }
    static bool ModelRenderer(Renderer renderer){
        return renderer && (renderer is MeshRenderer || renderer is SkinnedMeshRenderer)
            && renderer.gameObject.activeInHierarchy && renderer.enabled;
    }
    static Renderer[] FindRenderers(Component source){
        // Respect the game's designated highlight models first; avoid particles and UI.
        var found=new HashSet<Renderer>();
        foreach(var highlight in source.GetComponentsInChildren<Highlight>(true)){
            if(!highlight)continue;
            if(ModelRenderer(highlight.targetRenderer))found.Add(highlight.targetRenderer);
            if(Read(highlight,"targetRendererList","targetRenderers") is System.Collections.IEnumerable list){
                foreach(var entry in list)if(entry is Renderer renderer&&ModelRenderer(renderer))found.Add(renderer);
            }
        }
        if(found.Count==0){
            foreach(var renderer in source.GetComponentsInChildren<Renderer>()){
                if(ModelRenderer(renderer))found.Add(renderer);
            }
        }
        return found.ToArray();
    }
    bool Current(Target target){
        var c=target.Source;
        if(!c||!c.gameObject.activeInHierarchy||!filters[target.Category])return false;
        if(c is PurchaseInteraction purchase&&!purchase.available)return false;
        if(c is BarrelInteraction barrel&&barrel.Networkopened)return false;
        return !(c is Behaviour behaviour)||behaviour.isActiveAndEnabled;
    }
    static Vector3 MarkerAnchor(Target target){
        Vector3 fallback=target.Source.transform.position+Vector3.up*1.5f;
        if(target.Renderers==null)return fallback;
        bool found=false;Bounds bounds=new Bounds();
        foreach(var renderer in target.Renderers){
            if(!ModelRenderer(renderer))continue;
            if(!found){bounds=renderer.bounds;found=true;}else bounds.Encapsulate(renderer.bounds);
        }
        return found?new Vector3(bounds.center.x,bounds.max.y+.30f,bounds.center.z):fallback;
    }
    void RefreshEligible(){
        eligible.Clear();
        if(!body)return;
        Vector3 origin=body.transform.position;
        foreach(var target in targets){
            if(!Current(target)||!Usable(target.Source))continue;
            float distance=(target.Source.transform.position-origin).sqrMagnitude;
            if(range==0||distance<=range*range){target.IconAnchor=MarkerAnchor(target);eligible.Add(target);}
        }
        eligible.Sort((a,b)=>(a.Source.transform.position-origin).sqrMagnitude.CompareTo((b.Source.transform.position-origin).sqrMagnitude));
    }
    bool EnemyEligible(CharacterBody other){
        if(!other||other==body||!other.teamComponent||!body||!body.teamComponent||!other.healthComponent||!other.healthComponent.alive)return false;
        var team=other.teamComponent.teamIndex;
        if(team==body.teamComponent.teamIndex || team==TeamIndex.Player || team==TeamIndex.Neutral)return false;
        // Use the game's team hostility relationship, including DLC-specific teams.
        if(!TeamMask.GetEnemyTeams(body.teamComponent.teamIndex).HasTeam(team))return false;
        return (other.transform.position-body.transform.position).sqrMagnitude<=enemyRange*enemyRange;
    }
    static Renderer[] EnemyRenderers(CharacterBody other){
        var found=new HashSet<Renderer>();
        var model=other.modelLocator?other.modelLocator.modelTransform:null;
        if(model){
            foreach(var character in model.GetComponentsInChildren<CharacterModel>(true)){
                if(!character||character.baseRendererInfos==null)continue;
                foreach(var info in character.baseRendererInfos)
                    if(ModelRenderer(info.renderer))found.Add(info.renderer);
            }
            foreach(var renderer in model.GetComponentsInChildren<Renderer>(true))
                if(ModelRenderer(renderer))found.Add(renderer);
        }
        if(found.Count==0)
            foreach(var renderer in other.GetComponentsInChildren<Renderer>(true))
                if(ModelRenderer(renderer))found.Add(renderer);
        return found.ToArray();
    }
    void RefreshEnemies(){
        enemies.Clear();enemyModels.Clear();enemyRendererCount=0;EnemyError="";
        if(!enemyEnabled){EnemiesOutlined=0;EnemyStatus="Disabled";return;}
        if(!RoR2Application.isInSinglePlayer){EnemiesOutlined=0;EnemyStatus="Solo only";return;}
        if(!body){EnemiesOutlined=0;EnemyStatus="Waiting for player";return;}
        foreach(var other in CharacterBody.readOnlyInstancesList)
            if(EnemyEligible(other))enemies.Add(other);
        var origin=body.transform.position;
        enemies.Sort((a,b)=>(a.transform.position-origin).sqrMagnitude.CompareTo((b.transform.position-origin).sqrMagnitude));
        if(enemies.Count>32)enemies.RemoveRange(32,enemies.Count-32);
        foreach(var other in enemies)try{
            var renderers=EnemyRenderers(other);
            if(renderers.Length==0)continue;
            enemyModels[other.GetInstanceID()]=renderers;enemyRendererCount+=renderers.Length;
        }catch(Exception e){EnemyError=e.Message;}
        EnemyStatus=enemies.Count+" hostile bodies / "+enemyModels.Count+" models / "+enemyRendererCount+" renderers";
    }
    void RenderEnemies(OutlineHighlight outline){
        if(!enemyEnabled||!RoR2Application.isInSinglePlayer){EnemiesOutlined=0;return;}
        EnemiesOutlined=0;lastEnemyRender=Time.unscaledTime;
        foreach(var other in enemies){
            if(!EnemyEligible(other)||!enemyModels.TryGetValue(other.GetInstanceID(),out Renderer[] renderers))continue;
            bool added=false;
            foreach(var renderer in renderers){
                if(!ModelRenderer(renderer)||!outlinedRenderers.Add(renderer.GetInstanceID()))continue;
                try{outline.AddHighlight(renderer,new Color(1f,.18f,.14f));added=true;}
                catch(Exception e){EnemyError=e.Message;}
            }
            if(added)EnemiesOutlined++;
        }
    }
    void RenderOutlines(OutlineHighlight outline){
        if(!body||!Run.instance||!outline)return;
        var renderCamera=outline.GetComponent<Camera>();
        if(renderCamera&&(!renderCamera.isActiveAndEnabled||renderCamera.targetTexture!=null))return;
        bool mainView=camera&&(!renderCamera||renderCamera==camera);
        outlinedRenderers.Clear();
        try{
            if(mainView){
            Outlined=0;lastOutlineFrame=Time.unscaledTime;
            if(enabled&&WantsOutline)foreach(var target in eligible){
                if(Outlined>=maxMarkers)break;
                if(!Current(target)||target.Renderers==null)continue;
                if(range>0&&(target.Source.transform.position-body.transform.position).sqrMagnitude>range*range)continue;
                bool added=false;
                foreach(var renderer in target.Renderers){
                    if(!ModelRenderer(renderer)||!outlinedRenderers.Add(renderer.GetInstanceID()))continue;
                    outline.AddHighlight(renderer,Tint(target.Category));added=true;
                }
                if(added)Outlined++;
            }
            OutlineError="";
            }
        }catch(Exception e){OutlineError=e.Message;}
        // An interactable submission failure must not prevent hostile model outlines.
        try{if(!renderCamera||mainView||renderCamera.name.IndexOf("UI",StringComparison.OrdinalIgnoreCase)<0)RenderEnemies(outline);}catch(Exception e){EnemyError=e.Message;}
    }
    void Add(Component source,string category,string label){
        if(!Usable(source)||!seen.Add(source.gameObject.GetInstanceID()))return;
        if(!filters[category])return;
        targets.Add(new Target{Source=source,Category=category,Label=label,Icon=Icon(source),Renderers=FindRenderers(source)});
    }
    void Scan(){
        targets.Clear();seen.Clear();scanWarnings=0;
        if(interactionTypes==null)interactionTypes=Discover();
        foreach(var type in interactionTypes){
            UnityEngine.Object[] found;
            try{found=UnityEngine.Object.FindObjectsOfType(type);}catch{scanWarnings++;continue;}
            foreach(var obj in found){
                try{
                    var c=obj as Component;
                    if(!c||!Usable(c)||c.GetComponentInParent<CharacterBody>())continue;
                    string typeName=type.Name;
                    // Ignore loose item drops and command cubes; the item advisor handles them.
                    if(typeName=="GenericPickupController"||typeName=="PickupPickerController"||typeName=="VehicleSeat")continue;
                    if(!(c is PurchaseInteraction)&&c.GetComponentInParent<PurchaseInteraction>())continue;
                    string name=Name(c,HumanName(c));
                    if(string.IsNullOrEmpty(name))name="Interactable";
                    string category=typeName=="TeleporterInteraction"?"Teleporter":typeName=="SceneExitController"?"Portal":typeName=="BarrelInteraction"?"Barrel":Classify(c.gameObject.name+" "+name+" "+typeName);
                    Add(c,category,name);
                }catch{scanWarnings++;}
            }
        }
        Summary=string.Join(", ",targets.GroupBy(t=>t.Category).OrderBy(g=>g.Key).Select(g=>g.Key+" "+g.Count()));
        ScanCount++;
        foreach(int id in icons.Keys.Where(id=>!seen.Contains(id)).ToArray())icons.Remove(id);
    }
    Camera LocalCamera(){
        var user=LocalUserManager.GetFirstLocalUser();
        try{
            foreach(var rig in UnityEngine.Object.FindObjectsOfType<CameraRigController>()){
                if(!rig)continue;
                var viewer=Read(rig,"localUserViewer");
                if(viewer!=null&&!object.Equals(viewer,user))continue;
                var cam=Read(rig,"sceneCam","sceneCamera");
                if(cam is Camera direct&&direct.isActiveAndEnabled)return direct;
                if(cam is GameObject go){var cc=go.GetComponent<Camera>();if(cc&&cc.isActiveAndEnabled)return cc;}
            }
        }catch{}
        var main=Camera.main;if(main&&main.isActiveAndEnabled&&main.targetTexture==null)return main;
        return Camera.allCameras.Where(c=>c&&c.isActiveAndEnabled&&c.targetTexture==null&&c.cullingMask!=0&&c.pixelWidth>100&&c.pixelHeight>100&&c.name.IndexOf("UI",StringComparison.OrdinalIgnoreCase)<0)
            .OrderByDescending(c=>c.name.IndexOf("Scene",StringComparison.OrdinalIgnoreCase)>=0).ThenByDescending(c=>c.pixelWidth*c.pixelHeight).FirstOrDefault();
    }
    public void Tick(){
        ReadSettings();
        var run=Run.instance;
        var stage=Stage.instance;
        int r=run?run.GetInstanceID():-1,s=stage?stage.GetInstanceID():-1,n=run?run.stageClearCount:-1;
        string scene=UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
        if(r!=runId||s!=stageId||n!=stageNumber||scene!=SceneName){
            SceneName=scene;
            Clear();runId=r;stageId=s;stageNumber=n;ScanCount=0;nextScan=0;
        }
        if(!run){Clear();Status="Waiting for stage";EnemyStatus="Waiting for run";return;}
        var user=LocalUserManager.GetFirstLocalUser();
        var master=user==null?null:user.cachedMaster;
        body=master?master.GetBody():null;
        if(!body){Clear();nextScan=0;Status="Waiting for player";EnemyStatus="Waiting for player";return;}
        if(!camera||!camera.isActiveAndEnabled||camera.targetTexture!=null)camera=LocalCamera();
        if(Time.unscaledTime>=nextEnemies){nextEnemies=Time.unscaledTime+.5f;RefreshEnemies();}
        if(!enemyEnabled||!RoR2Application.isInSinglePlayer||Time.unscaledTime-lastEnemyRender>3f)EnemiesOutlined=0;
        if(enemyEnabled&&enemyModels.Count>0&&Time.unscaledTime-lastEnemyRender>3f&&!EnemyStatus.Contains("waiting for native"))EnemyStatus+=" / waiting for native outline callback";
        if(!enabled){targets.Clear();eligible.Clear();icons.Clear();seen.Clear();Outlined=0;Displayed=0;nextScan=0;Status="Disabled in settings";return;}
        if(Time.unscaledTime>=nextScan){
            nextScan=Time.unscaledTime+scanInterval;
            Scan();Error="";nextRefresh=0;
        }
        if(Time.unscaledTime>=nextRefresh){nextRefresh=Time.unscaledTime+.2f;RefreshEligible();}
        if(!camera||!camera.isActiveAndEnabled||camera.targetTexture!=null)camera=LocalCamera();
        if(!WantsOutline||Time.unscaledTime-lastOutlineFrame>3f)Outlined=0;
        Status=camera?"Scanning stage "+(n+1):"Waiting for game camera";
        if(!string.IsNullOrEmpty(Error))Status="Radar retry pending";
    }
    public void Fail(Exception e){Error=e.Message;Status="Radar error";eligible.Clear();Outlined=0;Displayed=0;nextScan=Time.unscaledTime+scanInterval;}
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
    void DrawStatus(){
        string message="RADAR  •  "+(!enabled?"Disabled":!string.IsNullOrEmpty(Error)?"Error — check diagnostics":!body?"Waiting for player":!camera?"Waiting for camera":Count+" found / "+Outlined+" outlined / "+Displayed+" icons"+(string.IsNullOrEmpty(OutlineError)?"":" / outline error"))+"  •  "+keys.Label("radar");
        GUI.color=Color.white;
        float w=Mathf.Min(Screen.width-16,textStyle.CalcSize(new GUIContent(message)).x+24);
        if(w<=0)return;
        var rect=new Rect((Screen.width-w)*.5f,8,w,25);
        GUI.DrawTexture(rect,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(.035f,.06f,.09f,.9f),0,8);
        textStyle.normal.textColor=new Color(.48f,.8f,1f);
        GUI.Label(rect,message,textStyle);
    }
    public void Draw(){
        if(Event.current==null||Event.current.type!=EventType.Repaint)return;
        if(!Run.instance){Displayed=0;return;}
        var oldMatrix=GUI.matrix;var oldColor=GUI.color;var oldDepth=GUI.depth;
        try{
            GUI.matrix=Matrix4x4.identity;GUI.depth=-9000;
            if(textStyle==null){
                textStyle=new GUIStyle(GUI.skin.label){alignment=TextAnchor.MiddleCenter,fontSize=10,fontStyle=FontStyle.Bold};
                fallbackStyle=new GUIStyle(textStyle){fontSize=11};
            }
            if(showStatus)DrawStatus();
            if(!enabled||!body||!camera||(!WantsIcons&&string.IsNullOrEmpty(OutlineError)&&outlineSubscribed&&Time.unscaledTime-lastOutlineFrame<=3f)){Displayed=0;return;}
            visibleTargets.Clear();
            Vector3 origin=body.transform.position;
            foreach(var t in eligible){
                if(!Current(t))continue;
                Vector3 pos=t.IconAnchor;
                float d=(t.Source.transform.position-origin).sqrMagnitude;
                if(range>0&&d>range*range)continue;
                Vector3 p=camera.WorldToScreenPoint(pos);
                if(p.z<=0||p.x<24||p.x>Screen.width-24||p.y<70||p.y>Screen.height-24){
                    if(displayMode=="Both" && outlineSubscribed && string.IsNullOrEmpty(OutlineError) && Time.unscaledTime-lastOutlineFrame<=3f)continue;
                    Vector2 delta=new Vector2(p.x-Screen.width*.5f,p.y-Screen.height*.5f);
                    if(p.z<=0)delta=-delta;
                    if(delta.sqrMagnitude<1)delta=Vector2.down;
                    float f=Mathf.Min((Screen.width*.5f-38)/Mathf.Max(1,Mathf.Abs(delta.x)),(Screen.height*.5f-76)/Mathf.Max(1,Mathf.Abs(delta.y)));
                    p.x=Screen.width*.5f+delta.x*f;p.y=Screen.height*.5f+delta.y*f;p.z=-1;
                }
                visibleTargets.Add(new Visible{Target=t,ScreenPoint=p,Distance=d});
            }
            visibleTargets.Sort((a,b)=>a.Distance.CompareTo(b.Distance));
            occupied.Clear();Displayed=0;
            int edgeCount=0;
            foreach(var v in visibleTargets){
                bool edge=v.ScreenPoint.z<0;
                if(edge&&edgeCount>=8)continue;
                if(Displayed>=maxMarkers)break;
                float x=v.ScreenPoint.x,y=Screen.height-v.ScreenPoint.y;
                float size=20f;
                y=Mathf.Clamp(y-(edge?0:12f),28f,Mathf.Max(28f,Screen.height-14f));
                var marker=new Rect(x-size/2,y-size/2,size,size);
                // Prefer the closest marker if several objects project onto the same pixels.
                bool overlaps=false;
                foreach(var rect in occupied)if(rect.Overlaps(marker)){overlaps=true;break;}
                if(overlaps)continue;
                occupied.Add(new Rect(marker.x-5,marker.y-5,marker.width+10,marker.height+10));
                var tint=Tint(v.Target.Category);
                GUI.color=Color.white;
                GUI.DrawTexture(new Rect(marker.x-1,marker.y-1,marker.width+2,marker.height+2),Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(tint.r,tint.g,tint.b,.8f),0,5);
                GUI.DrawTexture(marker,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(.035f,.06f,.09f,.78f),0,4);
                if(!DrawIcon(v.Target.Icon,new Rect(marker.x+2,marker.y+2,size-4,size-4))){
                    fallbackStyle.normal.textColor=tint;
                    GUI.Label(marker,Glyph(v.Target.Category),fallbackStyle);
                }
                string label=labels?v.Target.Label:"";
                if(edge)label="› "+label;
                if(distances)label+=(label.Length>0?"  ":"")+Mathf.RoundToInt(Mathf.Sqrt(v.Distance))+"m";
                if(label.Length>0){
                    textStyle.normal.textColor=tint;
                    float w=Mathf.Min(240,textStyle.CalcSize(new GUIContent(label)).x+12);
                    var box=new Rect(Mathf.Clamp(x-w/2,0,Mathf.Max(0,Screen.width-w)),y-size/2-16,w,14);
                    GUI.DrawTexture(box,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,new Color(.025f,.045f,.07f,.68f),0,4);
                    GUI.Label(box,label,textStyle);
                }
                Displayed++;if(edge)edgeCount++;
            }
        }finally{GUI.matrix=oldMatrix;GUI.color=oldColor;GUI.depth=oldDepth;}
    }
}
