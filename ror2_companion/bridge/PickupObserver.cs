using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RoR2;
using UnityEngine;

// Read-only local observer. Never opens a menu, selects a choice or grants an item.
public sealed class PickupContext {
    public string Kind = "idle", Name = "", Rarity = "";
    public readonly Dictionary<string,string> Options = new Dictionary<string,string>();
    public static PickupContext Empty() { return new PickupContext(); }
}
public static class PickupObserver {
    const float Radius = 10f;
    const BindingFlags Flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
    static object Read(object obj, params string[] names) {
        if(obj==null) return null;
        for(Type t=obj.GetType();t!=null;t=t.BaseType) {
            foreach(var name in names) {
                var field=t.GetField(name,Flags|BindingFlags.DeclaredOnly);
                if(field!=null) { var value=field.GetValue(obj); if(value!=null)return value; }
                var prop=t.GetProperty(name,Flags|BindingFlags.DeclaredOnly);
                if(prop!=null && prop.GetIndexParameters().Length==0) { var value=prop.GetValue(obj,null); if(value!=null)return value; }
            }
        }
        return null;
    }
    static bool Alive(object value) {
        if(value==null)return false;
        if(value is UnityEngine.Object unity)return unity!=null;
        return true;
    }
    static bool ActivePanel(object value) {
        if(!Alive(value))return false;
        if(value is GameObject go)return go.activeInHierarchy;
        if(value is Component c)return c.gameObject.activeInHierarchy;
        return false;
    }
    static bool TryIndex(object value,out PickupIndex index,int depth=0) {
        if(value is PickupIndex p) {index=p;return true;}
        if(value!=null && depth<4) {
            foreach(var name in new[]{"pickupIndex","pickup","pickupState","NetworkpickupState","NetworkPickupState","NetworkpickupIndex"}) {
                var next=Read(value,name);
                if(next!=null && TryIndex(next,out index,depth+1))return true;
            }
        }
        index=default(PickupIndex);return false;
    }
    static bool Describe(object value,out string name,out string tier) {
        name="";tier="";
        PickupIndex index;
        if(!TryIndex(value,out index))return false;
        var def=PickupCatalog.GetPickupDef(index);
        if(def==null)return false;
        var item=ItemCatalog.GetItemDef(def.itemIndex);
        if(!item)return false;
        var raw=Read(item,"tier");
        switch(raw==null?"":raw.ToString()) {
            case "Tier1":tier="White";break;
            case "Tier2":tier="Green";break;
            case "Tier3":tier="Red";break;
            case "Boss":tier="Yellow";break;
            case "Lunar":tier="Lunar";break;
            default:if(raw!=null && raw.ToString().StartsWith("Void",StringComparison.Ordinal))tier="Void";else return false;break;
        }
        name=Language.GetString(item.nameToken);
        return !string.IsNullOrEmpty(name);
    }
    static bool IsCommand(PickupPickerController picker) {
        if(picker.gameObject.name.IndexOf("CommandCube",StringComparison.OrdinalIgnoreCase)>=0 ||
           picker.gameObject.name.IndexOf("CommandEssence",StringComparison.OrdinalIgnoreCase)>=0)return true;
        var prefab=Read(picker,"panelPrefab") as UnityEngine.Object;
        return prefab && prefab.name.IndexOf("CommandPicker",StringComparison.OrdinalIgnoreCase)>=0;
    }
    static PickupContext Choices(PickupPickerController picker,bool open) {
        var ctx=new PickupContext{Kind=open?"selection":"essence"};
        var options=Read(picker,"options","_options") as IEnumerable;
        if(options!=null)foreach(var option in options) {
            if(!(Read(option,"available") is bool available) || !available)continue;
            string name,tier;
            if(Describe(option,out name,out tier))ctx.Options[name]=tier;
        }
        ctx.Rarity=string.Join(" / ",ctx.Options.Values.Distinct().OrderBy(x=>x));
        return ctx;
    }
    public static PickupContext Scan(CharacterBody body,CharacterMaster master) {
        if(!body || !master || !Run.instance)return PickupContext.Empty();
        PickupPickerController nearest=null;
        float best=Radius*Radius;
        foreach(var picker in UnityEngine.Object.FindObjectsOfType<PickupPickerController>()) {
            if(!picker || !picker.gameObject.activeInHierarchy || !IsCommand(picker))continue;
            object prompt=picker.GetComponents<Component>().FirstOrDefault(c=>c && c.GetType().Name=="NetworkUIPromptController");
            var owner=Read(prompt,"currentParticipantMaster");
            if(Alive(owner) && !object.Equals(owner,master))continue;
            bool panel=ActivePanel(Read(picker,"panelInstance")) || ActivePanel(Read(picker,"panelInstanceController"));
            // A local active panel is more relevant than any nearby ground drop.
            if(panel)return Choices(picker,true);
            float dist=(picker.transform.position-body.transform.position).sqrMagnitude;
            if(dist<best){best=dist;nearest=picker;}
        }
        if(nearest)return Choices(nearest,false);
        PickupContext fixedDrop=null;best=Radius*Radius;
        foreach(var pickup in UnityEngine.Object.FindObjectsOfType<GenericPickupController>()) {
            if(!pickup || !pickup.gameObject.activeInHierarchy)continue;
            float dist=(pickup.transform.position-body.transform.position).sqrMagnitude;
            if(dist>=best)continue;
            string name,tier;
            if(!Describe(pickup,out name,out tier))continue;
            best=dist;fixedDrop=new PickupContext{Kind="fixed",Name=name,Rarity=tier};
        }
        return fixedDrop??PickupContext.Empty();
    }
}
