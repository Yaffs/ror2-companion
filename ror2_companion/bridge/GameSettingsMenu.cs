using System;
using System.Globalization;
using UnityEngine;

// Immediate-mode controls use the same native-pause session as the layout editor.
public sealed class GameSettingsMenu {
    readonly GameSettings settings;
    readonly HudLayout layout;
    readonly Keybindings keys;
    int tab;
    public bool Placement {get;private set;}
    public bool Open {get{return layout.Editing;}}
    public string Error {get{return settings.Error;}}
    GUIStyle label,heading,button,muted;
    static readonly Color Blue=new Color(.51f,.72f,1f);
    static readonly Color Panel=new Color(.085f,.145f,.22f,.98f);
    static readonly Color Background=new Color(.035f,.065f,.10f,.98f);
    public GameSettingsMenu(GameSettings settings,HudLayout layout,Keybindings keys){this.settings=settings;this.layout=layout;this.keys=keys;}
    public void Begin(){Placement=false;}
    public void End(){Placement=false;}
    public bool DragAllowed {get{return Placement && Screen.height-Input.mousePosition.y>55*Factor;}}
    static float Factor {get{return Mathf.Min(Screen.width/1280f,Screen.height/720f);}}
    static void Bubble(Rect r,Color c,float radius){if(Event.current.type==EventType.Repaint)GUI.DrawTexture(r,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,c,0,radius);}
    void Styles(){
        if(label!=null)return;
        label=new GUIStyle(GUI.skin.label){fontSize=15,alignment=TextAnchor.MiddleLeft};label.normal.textColor=Color.white;
        heading=new GUIStyle(label){fontSize=22,fontStyle=FontStyle.Bold};heading.normal.textColor=Blue;
        muted=new GUIStyle(label){fontSize=13,wordWrap=true};muted.normal.textColor=new Color(.65f,.73f,.83f);
        button=new GUIStyle(GUI.skin.button){fontSize=14,fontStyle=FontStyle.Bold};
        button.normal.background=null;button.hover.background=null;button.active.background=null;
        button.normal.textColor=Color.white;button.hover.textColor=Color.white;button.active.textColor=Blue;
    }
    bool Button(Rect rect,string title,bool selected=false){
        bool hover=rect.Contains(Event.current.mousePosition);
        Bubble(rect,selected?new Color(.17f,.31f,.49f):hover?new Color(.16f,.23f,.33f):Panel,8);
        return GUI.Button(rect,title,button);
    }
    void Toggle(float x,float y,float width,string key,string name,float height=30){
        GUI.Label(new Rect(x,y,width-64,height),name,label);
        if(Button(new Rect(x+width-60,y,60,height),settings.Flag(key)?"ON":"OFF",settings.Flag(key)))settings.Toggle(key);
    }
    void Choice(float x,float y,float width,string key,string title,string[] values,string[] labels=null){
        GUI.Label(new Rect(x,y,width,22),title,label);
        float w=(width-(values.Length-1)*5)/values.Length;
        for(int i=0;i<values.Length;i++)
            if(Button(new Rect(x+i*(w+5),y+26,w,30),labels==null?values[i]:labels[i],settings.Get(key)==values[i]))settings.Set(key,values[i]);
    }
    void Step(float x,float y,float width,string key,string title,float increment,bool percent=false){
        float n=settings.Float(key);
        string value=percent?Mathf.RoundToInt(n*100)+"%":n>=60?((int)n/60)+"m "+((int)n%60)+"s":((int)n)+"s";
        GUI.Label(new Rect(x,y,width-125,32),title,label);
        if(Button(new Rect(x+width-125,y,32,30),"−"))settings.Set(key,(n-increment).ToString(CultureInfo.InvariantCulture));
        GUI.Label(new Rect(x+width-88,y,56,32),value,label);
        if(Button(new Rect(x+width-32,y,32,30),"+"))settings.Set(key,(n+increment).ToString(CultureInfo.InvariantCulture));
    }
    public void Draw(){
        if(!Open||Event.current==null||Factor<=0)return;
        var old=GUI.matrix;var color=GUI.color;var depth=GUI.depth;
        try{
            GUI.matrix=Matrix4x4.TRS(Vector3.zero,Quaternion.identity,new Vector3(Factor,Factor,1));GUI.color=Color.white;GUI.depth=-11000;Styles();
            float sw=Screen.width/Factor,sh=Screen.height/Factor;
            if(Placement){
                Bubble(new Rect(0,0,sw,55),Background,0);
                GUI.Label(new Rect(18,7,sw-230,40),"Drag the preview or resize its corner. "+keys.Label("settings")+" saves and closes.",label);
                if(Button(new Rect(sw-194,10,178,34),"Back to settings")){Placement=false;layout.CancelDrag();}
                return;
            }
            float x=(sw-760)/2,y=(sh-510)/2;
            Bubble(new Rect(x,y,760,510),Background,18);
            GUI.Label(new Rect(x+22,y+12,530,34),"ROR2 / IN-GAME SETTINGS",heading);
            if(Button(new Rect(x+603,y+14,137,33),"Save & close")){layout.Finish();End();return;}
            string[] names={"Overlay","Stage radar","Highlights"};
            for(int j=0;j<names.Length;j++)if(Button(new Rect(x+20+j*242,y+60,236,37),names[j],tab==j))tab=j;
            float a=x+30,b=x+400,top=y+116,w=330;
            if(tab==0){
                Toggle(a,top,w,"enabled","Command recommendations");
                Toggle(a,top+40,w,"rules","Show run details");
                Toggle(a,top+80,w,"expansions","Show expansions");
                Toggle(a,top+120,w,"artifacts","Show artifacts");
                Choice(a,top+170,w,"picks","Recommendations per rarity",new[]{"1","2","3","4"});
                Choice(b,top,w,"right","Default side",new[]{"0","1"},new[]{"Left","Right"});
                Step(b,top+68,w,"opacity","Opacity",.05f,true);
                Step(b,top+108,w,"scale","Default scale",.05f,true);
                if(Button(new Rect(b,top+164,w,36),"Move / resize overlay")){Placement=true;layout.CancelDrag();}
                if(Button(new Rect(b,top+208,w,36),"Reset saved layout"))layout.Reset(settings.Flag("right"),settings.Float("scale"));
                GUI.Label(new Rect(a,top+248,700,42),"Recommendations only appear when a Command choice opens. A custom mouse layout overrides default side and scale until reset.",muted);
            }else if(tab==1){
                Toggle(a,top,w,"radar_enabled","Interactable radar");
                Toggle(a,top+38,w,"radar_labels","Object names");
                Toggle(a,top+76,w,"radar_distances","Distances");
                Toggle(a,top+114,w,"radar_status_badge","Radar status badge");
                Choice(a,top+161,w,"radar_display","Display style",new[]{"Outline","Both","Icons"});
                Step(a,top+230,w,"radar_interval","Scan interval",10);
                Choice(b,top,w,"radar_range","Marker range",new[]{"100","200","0"},new[]{"100m","200m","All"});
                Choice(b,top+68,w,"radar_limit","Maximum objects",new[]{"18","36","60"});
                GUI.Label(new Rect(b,top+145,w,90),"New stages scan immediately. The interval controls full scans only; existing outlines remain visible between scans.",muted);
            }else{
                Toggle(a,top,w,"enemy_enabled","Enemy outlines (solo)");
                Choice(a,top+47,w,"enemy_range","Enemy range",new[]{"50","100","150","200"},new[]{"50m","100m","150m","200m"});
                GUI.Label(new Rect(a,top+120,w,82),"Enemy outlines have no icons or names. Interactable colors and the radar display mode remain independent.",muted);
                GUI.Label(new Rect(b,top-10,w,24),"Interactable categories",label);
                for(int j=0;j<GameSettings.Categories.Length;j++){
                    string category=GameSettings.Categories[j];
                    Toggle(b,top+20+j*27,w,"radar_cat_"+category,category,25);
                }
            }
            GUI.Label(new Rect(x+24,y+465,712,32),string.IsNullOrEmpty(settings.Error)?"Changes save automatically  •  "+keys.Label("settings")+" closes  •  "+keys.Label("enemies")+" enemies / "+keys.Label("radar")+" radar / "+keys.Label("hud")+" HUD":"Save failed: "+settings.Error,muted);
        }finally{GUI.matrix=old;GUI.color=color;GUI.depth=depth;}
    }
}
