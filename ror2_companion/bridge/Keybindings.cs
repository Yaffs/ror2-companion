using System;
using System.IO;
using System.Collections.Generic;
using UnityEngine;

public sealed class Keybindings {
    readonly string path;
    readonly Dictionary<string,KeyCode> defaults=new Dictionary<string,KeyCode>{{"enemies",KeyCode.F5},{"radar",KeyCode.F6},{"settings",KeyCode.F7},{"hud",KeyCode.F8},{"reset",KeyCode.Home}};
    Dictionary<string,KeyCode> current;
    float nextRead;
    string lastText;
    public string Error {get;private set;}="";
    public Keybindings(string root){path=Path.Combine(root,"keybinds.cfg");current=new Dictionary<string,KeyCode>(defaults);}
    static bool Allowed(string key){
        if(key.Length==1&&key[0]>='A'&&key[0]<='Z')return true;
        if(key.Length==6&&key.StartsWith("Alpha")&&key[5]>='0'&&key[5]<='9')return true;
        if(key.StartsWith("F")&&int.TryParse(key.Substring(1),out int f)&&f>=1&&f<=12&&key=="F"+f)return true;
        return key=="Home"||key=="End"||key=="Insert"||key=="Delete"||key=="PageUp"||key=="PageDown";
    }
    public void Refresh(){
        if(Time.unscaledTime<nextRead)return;
        nextRead=Time.unscaledTime+1f;
        try{
            string text=File.Exists(path)?File.ReadAllText(path):"";
            if(text==lastText)return;
            var candidate=new Dictionary<string,KeyCode>(defaults);
            if(text.Length>0){
                candidate.Clear();
                foreach(string line in text.Split(new[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries)){
                    var kv=line.Split(new[]{'='},2);
                    if(kv.Length!=2||!defaults.ContainsKey(kv[0])||candidate.ContainsKey(kv[0])||!Allowed(kv[1])||!Enum.TryParse(kv[1],out KeyCode key))
                        throw new InvalidDataException("Invalid keybind file");
                    candidate.Add(kv[0],key);
                }
                if(candidate.Count!=defaults.Count||new HashSet<KeyCode>(candidate.Values).Count!=defaults.Count)throw new InvalidDataException("Incomplete or duplicate keybinds");
            }
            current=candidate;lastText=text;Error="";
        }catch(Exception e){Error=e.Message;}
    }
    public bool Pressed(string action){return Application.isFocused&&Input.GetKeyDown(current[action]);}
    public string Label(string action){string key=current[action].ToString();return key.StartsWith("Alpha")?key.Substring(5):key;}
}
