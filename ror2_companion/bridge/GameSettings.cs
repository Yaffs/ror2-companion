using System;
using System.IO;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;

// The bridge is the sole writer of gameplay settings. The desktop app owns a
// separate preferences file. Read the old shared file only for migration.
public sealed class GameSettings {
    public static readonly string[] Categories={"Chest","Shrine","Newt","Printer","Scrapper","Drone","Shop","Barrel","Teleporter","Portal","Other"};
    readonly Dictionary<string,string> values=new Dictionary<string,string>{
        {"enabled","1"},{"rules","1"},{"expansions","0"},{"artifacts","0"},{"right","1"},{"opacity","0.85"},{"scale","1"},{"picks","2"},
        {"radar_enabled","1"},{"radar_labels","1"},{"radar_distances","1"},{"radar_display","Both"},{"radar_interval","10"},{"radar_range","0"},{"radar_limit","36"},{"radar_status_badge","0"},
        {"enemy_enabled","1"},{"enemy_range","100"}
    };
    public readonly string FileName;
    public string Error {get;private set;}="";
    public int Revision {get;private set;}
    public GameSettings(string root){
        FileName=Path.Combine(root,"game-settings.cfg");
        foreach(var category in Categories)values["radar_cat_"+category]="1";
        try{
            string source=File.Exists(FileName)?FileName:Path.Combine(root,"hud.cfg");
            if(File.Exists(source))foreach(var line in File.ReadAllLines(source)){
                var kv=line.Split(new[]{'='},2);
                if(kv.Length==2&&values.ContainsKey(kv[0]))values[kv[0]]=Normalize(kv[0],kv[1]);
            }
            if(!File.Exists(FileName))Save();
        }catch(Exception e){Error=e.Message;}
    }
    string Normalize(string key,string value){
        if(key=="radar_display")return value=="Outline"||value=="Icons"||value=="Both"?value:"Both";
        if(key=="opacity"||key=="scale"){
            if(!float.TryParse(value,NumberStyles.Float,CultureInfo.InvariantCulture,out float f)||float.IsNaN(f)||float.IsInfinity(f))return values[key];
            return Mathf.Clamp(f,key=="opacity"?.35f:.75f,key=="opacity"?1f:1.5f).ToString("0.##",CultureInfo.InvariantCulture);
        }
        if(key=="radar_interval"||key=="radar_range"||key=="radar_limit"||key=="enemy_range"||key=="picks"){
            if(!float.TryParse(value,NumberStyles.Float,CultureInfo.InvariantCulture,out float f)||float.IsNaN(f)||float.IsInfinity(f))return values[key];
            int n=Mathf.RoundToInt(Mathf.Clamp(f,0,1000));
            switch(key){
                case "radar_interval":n=Mathf.Clamp(Mathf.FloorToInt(n/10f+.5f)*10,10,240);break;
                case "radar_range":n=n==0?0:n<=150?100:200;break;
                case "radar_limit":n=n<=27?18:n<=48?36:60;break;
                case "enemy_range":n=Mathf.Clamp(Mathf.RoundToInt(n/50f)*50,50,200);break;
                case "picks":n=Mathf.Clamp(n,1,4);break;
            }
            return n.ToString(CultureInfo.InvariantCulture);
        }
        return value=="1"?"1":"0";
    }
    public string Get(string key){return values[key];}
    public bool Flag(string key){return Get(key)=="1";}
    public int Int(string key){return int.Parse(Get(key),CultureInfo.InvariantCulture);}
    public float Float(string key){return float.Parse(Get(key),CultureInfo.InvariantCulture);}
    public void Set(string key,string value){
        string normalized=Normalize(key,value);
        if(values[key]==normalized)return;
        string previous=values[key];values[key]=normalized;
        try{Save();Revision++;Error="";}catch(Exception e){values[key]=previous;Error=e.Message;}
    }
    public void Toggle(string key){Set(key,Flag(key)?"0":"1");}
    void Save(){
        string temp=FileName+".tmp";
        try{
            var lines=new List<string>();
            foreach(var kv in values)lines.Add(kv.Key+"="+kv.Value);
            File.WriteAllLines(temp,lines);
            if(File.Exists(FileName))File.Replace(temp,FileName,null);else File.Move(temp,FileName);
        }finally{if(File.Exists(temp))File.Delete(temp);}
    }
}
