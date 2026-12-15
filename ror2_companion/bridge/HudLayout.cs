using System;
using System.IO;
using System.Globalization;
using UnityEngine;

// Separate file prevents the desktop settings writer from overwriting in-game placement.
public sealed class HudLayout {
    readonly string path;
    public bool Editing {get;private set;}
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
        if(Editing){Editing=false;Save();return;}
        if(!Custom){X=right?1f:0f;Y=.30f;Scale=Mathf.Clamp(defaultScale,.65f,1.8f);}
        Editing=true;
    }
    public void Finish() {if(Editing){Editing=false;Save();}}
    public void Tick(bool right,float defaultScale) {
        if(!Editing)return;
        if(Input.GetKeyDown(KeyCode.Home)){
            Custom=false;X=right?1f:0f;Y=.30f;Scale=Mathf.Clamp(defaultScale,.65f,1.8f);
            Save();return;
        }
        float dt=Mathf.Min(.05f,Time.unscaledDeltaTime);
        float dx=(Input.GetKey(KeyCode.RightArrow)?1f:0f)-(Input.GetKey(KeyCode.LeftArrow)?1f:0f);
        float dy=(Input.GetKey(KeyCode.DownArrow)?1f:0f)-(Input.GetKey(KeyCode.UpArrow)?1f:0f);
        float ds=(Input.GetKey(KeyCode.PageUp)?1f:0f)-(Input.GetKey(KeyCode.PageDown)?1f:0f);
        if(dx!=0||dy!=0||ds!=0){Custom=true;X=Mathf.Clamp01(X+dx*dt*.65f);Y=Mathf.Clamp01(Y+dy*dt*.65f);Scale=Mathf.Clamp(Scale+ds*dt*.75f,.65f,1.8f);}
    }
}
