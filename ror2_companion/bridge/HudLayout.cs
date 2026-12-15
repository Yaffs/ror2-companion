using System;
using System.IO;
using Path = System.IO.Path;
using RoR2;
using RoR2.UI;
using UnityEngine.UI;
using System.Globalization;
using UnityEngine;

// Separate file prevents the desktop settings writer from overwriting in-game placement.
public sealed class HudLayout {
    readonly string path;
    public bool Editing {get;private set;}
    public string Notice {get;private set;}="";
    public bool Paused {get{return Editing && Run.instance && Time.timeScale==0f;}}
    bool ownsPause, ownsCursor, previousCursorVisible, previousNavigation, cursorCountOwned, gamepadCountOwned, navigationOwned;
    float previousTimeScale;
    CursorLockMode previousCursorLock;
    MPEventSystem eventSystem;
    GameObject inputShield;
    int editRun;
    string editScene;
    Rect screenBounds;
    float logicalWidth, logicalHeight, baseFactor, drawnFactor;
    bool boundsReady;
    enum Gesture { None, Move, Resize }
    Gesture gesture;
    Vector2 startMouse, startPosition;
    float startFactor;
    public bool Custom {get;private set;}
    public float X {get;private set;}=1f;
    public float Y {get;private set;}=.30f;
    public float Scale {get;private set;}=1f;
    public string Error {get;private set;}="";
    public HudLayout(string root) {path=Path.Combine(root,"hud-layout.cfg");Load();}
    public void Load() {
        if(Editing)return;
        try {
            if(!File.Exists(path)){Custom=false;Scale=1f;Error="";return;}
            var parts=File.ReadAllText(path).Trim().Split('|');
            if(parts.Length!=3)throw new FormatException("Invalid HUD layout");
            float x=float.Parse(parts[0],CultureInfo.InvariantCulture),y=float.Parse(parts[1],CultureInfo.InvariantCulture),s=float.Parse(parts[2],CultureInfo.InvariantCulture);
            if(float.IsNaN(x)||float.IsNaN(y)||float.IsNaN(s)||float.IsInfinity(x)||float.IsInfinity(y)||float.IsInfinity(s))throw new FormatException("Invalid HUD layout");
            X=Mathf.Clamp01(x);Y=Mathf.Clamp01(y);Scale=Mathf.Clamp(s,.65f,1.8f);Custom=true;Error="";
        } catch(Exception e){Error=e.Message;}
    }
    public void Save() {
        try {
            if(!Custom) {if(File.Exists(path))File.Delete(path);Error="";return;}
            var temp=path+".tmp";
            File.WriteAllText(temp,string.Join("|",new[]{X.ToString("R",CultureInfo.InvariantCulture),Y.ToString("R",CultureInfo.InvariantCulture),Scale.ToString("R",CultureInfo.InvariantCulture)}));
            if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
            Error="";
        } catch(Exception e){Error=e.Message;}
    }
    public void Toggle(bool right,float defaultScale) {
        if(Editing){Finish();return;}
        if(Run.instance&&!RoR2Application.isInSinglePlayer){
            Notice="Layout editing is available in solo runs or the lobby.";
            return;
        }
        if(!Custom){X=right?1f:0f;Y=.30f;Scale=Mathf.Clamp(defaultScale,.65f,1.8f);}
        Notice="";Error="";gesture=Gesture.None;boundsReady=false;
        editRun=Run.instance?Run.instance.GetInstanceID():-1;
        editScene=UnityEngine.SceneManagement.SceneManager.GetActiveScene().name;
        try {
            // Leave an already-paused game paused. Only restore a pause we acquired.
            if(Run.instance&&Time.timeScale>0f){
                previousTimeScale=Time.timeScale;ownsPause=true;Time.timeScale=0f;
            }
            previousCursorVisible=Cursor.visible;previousCursorLock=Cursor.lockState;ownsCursor=true;
            eventSystem=MPEventSystemManager.primaryEventSystem;
            if(!eventSystem)eventSystem=MPEventSystemManager.kbmEventSystem;
            if(Run.instance&&!eventSystem)throw new InvalidOperationException("Game input system not ready");
            if(eventSystem){
                previousNavigation=eventSystem.sendNavigationEvents;
                eventSystem.cursorOpenerCount++;cursorCountOwned=true;
                eventSystem.cursorOpenerForGamepadCount++;gamepadCountOwned=true;
                eventSystem.sendNavigationEvents=false;navigationOwned=true;
            }
            inputShield=new GameObject("Yaffs HUD edit input shield",typeof(RectTransform),typeof(Canvas),typeof(GraphicRaycaster));
            var canvas=inputShield.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceOverlay;canvas.sortingOrder=32760;
            var blocker=new GameObject("Block underlying UI",typeof(RectTransform),typeof(Image));
            blocker.transform.SetParent(inputShield.transform,false);
            var rect=blocker.GetComponent<RectTransform>();
            rect.anchorMin=Vector2.zero;rect.anchorMax=Vector2.one;rect.offsetMin=Vector2.zero;rect.offsetMax=Vector2.zero;
            var image=blocker.GetComponent<Image>();image.color=Color.clear;image.raycastTarget=true;
            Editing=true;KeepCursor();
        }catch(Exception e){
            Editing=false;Release();Error=e.Message;Notice="Could not open layout editor.";
        }
    }
    public void KeepCursor(){
        if(!Editing)return;
        Cursor.lockState=CursorLockMode.None;Cursor.visible=true;
    }
    void Release(){
        // Release independently: a destroyed UI object must not leave time or cursor stuck.
        try {
            if(inputShield){inputShield.SetActive(false);UnityEngine.Object.Destroy(inputShield);}
        }catch(Exception){}
        inputShield=null;
        try{
            if(eventSystem){
                if(cursorCountOwned)eventSystem.cursorOpenerCount=Math.Max(0,eventSystem.cursorOpenerCount-1);
                if(gamepadCountOwned)eventSystem.cursorOpenerForGamepadCount=Math.Max(0,eventSystem.cursorOpenerForGamepadCount-1);
                if(navigationOwned)eventSystem.sendNavigationEvents=previousNavigation;
            }
        }catch(Exception){}
        eventSystem=null;cursorCountOwned=false;gamepadCountOwned=false;navigationOwned=false;
        try{
            if(ownsCursor){Cursor.lockState=previousCursorLock;Cursor.visible=previousCursorVisible;}
        }catch(Exception){}
        ownsCursor=false;
        try{
            if(ownsPause&&Time.timeScale==0f){
                var user=LocalUserManager.GetFirstLocalUser();
                // A real pause screen now owns the pause if one opened during editing.
                if(user==null||!user.pauseScreenController)Time.timeScale=previousTimeScale;
            }
        }catch(Exception){if(ownsPause&&Time.timeScale==0f)Time.timeScale=previousTimeScale;}
        ownsPause=false;gesture=Gesture.None;boundsReady=false;
    }
    public void Finish(){
        if(!Editing&&!ownsPause&&!ownsCursor)return;
        Editing=false;
        Release();
        Save();
    }
    // Called on repaint with the actual clamped/scaled rectangle used to render the HUD.
    public void SetBounds(Rect rect,float factor,float baseScale,float width,float height){
        if(!Editing)return;
        screenBounds=new Rect(rect.x*factor,rect.y*factor,rect.width*factor,rect.height*factor);
        logicalWidth=width;logicalHeight=height;baseFactor=baseScale;drawnFactor=factor;
        boundsReady=true;
    }
    void SetPosition(Vector2 position,float factor){
        float margin=10*factor;
        float roomX=Mathf.Max(0,Screen.width-logicalWidth*factor-2*margin);
        float roomY=Mathf.Max(0,Screen.height-logicalHeight*factor-2*margin);
        X=roomX>0?Mathf.Clamp01((position.x-margin)/roomX):0;
        Y=roomY>0?Mathf.Clamp01((position.y-margin)/roomY):0;
        Custom=true;
    }
    public void Tick(bool right,float defaultScale){
        if(!Editing)return;
        int run=Run.instance?Run.instance.GetInstanceID():-1;
        if(!Application.isFocused||run!=editRun||editScene!=UnityEngine.SceneManagement.SceneManager.GetActiveScene().name||(Run.instance&&!RoR2Application.isInSinglePlayer)){
            Finish();return;
        }
        // Do not fight another game menu or pause controller if it takes over.
        if(ownsPause&&Time.timeScale!=0f){Finish();Notice="Game resumed by another controller; layout saved.";return;}
        if(ownsPause){var user=LocalUserManager.GetFirstLocalUser();if(user!=null&&user.pauseScreenController){Finish();return;}}
        if(Input.GetKeyDown(KeyCode.Home)){
            gesture=Gesture.None;Custom=false;X=right?1f:0f;Y=.30f;Scale=Mathf.Clamp(defaultScale,.65f,1.8f);return;
        }
        if(!boundsReady)return;
        Vector3 input=Input.mousePosition;
        Vector2 mouse=new Vector2(input.x,Screen.height-input.y);
        if(Input.GetMouseButtonDown(0)&&screenBounds.Contains(mouse)){
            float grip=24*drawnFactor;
            var corner=new Rect(screenBounds.xMax-grip,screenBounds.yMax-grip,grip,grip);
            gesture=corner.Contains(mouse)?Gesture.Resize:Gesture.Move;
            startMouse=mouse;startPosition=screenBounds.position;startFactor=drawnFactor;
        }
        if(!Input.GetMouseButton(0)){gesture=Gesture.None;return;}
        if(gesture==Gesture.Move)SetPosition(startPosition+mouse-startMouse,drawnFactor);
        else if(gesture==Gesture.Resize){
            Vector2 delta=mouse-startMouse;
            float ratio=(delta.x*logicalWidth+delta.y*logicalHeight)/(logicalWidth*logicalWidth+logicalHeight*logicalHeight);
            Scale=Mathf.Clamp((startFactor+ratio)/Mathf.Max(.001f,baseFactor),.65f,1.8f);
            float factor=Mathf.Min(baseFactor*Scale,Mathf.Min(Screen.width/(logicalWidth+44),Screen.height/(logicalHeight+20)));
            SetPosition(startPosition,factor);
        }
    }
}
