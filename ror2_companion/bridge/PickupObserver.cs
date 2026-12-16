using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RoR2;
using UnityEngine;

// Read-only local observer. Never opens a menu, selects a choice or grants an item.
public sealed class PickupContext {
    public string Kind = "idle", Name = "", Rarity = "", Detail = "";
    public int Total, Locked, Unresolved;
    public readonly Dictionary<string,string> Options = new Dictionary<string,string>();
    public static PickupContext Empty() { return new PickupContext(); }
}
public static class PickupObserver {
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
    static bool DescribeIndex(PickupIndex index,out string name,out string tier) {
        name="";tier="";
        var def=PickupCatalog.GetPickupDef(index);
        if(def==null)return false;
        var item=ItemCatalog.GetItemDef(def.itemIndex);
        if(!item)return false;
        string raw=item.tier.ToString();
        switch(raw) {
            case "Tier1":tier="White";break;
            case "Tier2":tier="Green";break;
            case "Tier3":tier="Red";break;
            case "Boss":tier="Yellow";break;
            case "Lunar":tier="Lunar";break;
            default:if(raw.StartsWith("Void",StringComparison.Ordinal))tier="Void";else return false;break;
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
    // Prefer the actual typed options from the Alloyed Collective pickup API.
    // A local panel can have its own copy of the choices on a network client.
    static PickupPickerController.Option[] PanelOptions(PickupPickerController picker) {
        var instance=Read(picker,"panelInstance");
        GameObject go=instance as GameObject;
        if(!go && instance is Component c)go=c.gameObject;
        if(!go)return null;
        foreach(var component in go.GetComponentsInChildren<Component>(true)) {
            if(!component || component.GetType().Name!="PickupPickerPanel")continue;
            foreach(var field in component.GetType().GetFields(Flags)) {
                if(field.FieldType==typeof(PickupPickerController.Option[])) {
                    var found=field.GetValue(component) as PickupPickerController.Option[];
                    if(found!=null && found.Length>0)return found;
                }
            }
        }
        return null;
    }
    static PickupContext Choices(PickupPickerController picker) {
        var ctx=new PickupContext{Kind="selection"};
        var options=picker.options;
        string source="controller";
        if(options==null || options.Length==0) {
            options=PanelOptions(picker);source="panel";
        }
        if(options!=null) {
            ctx.Total=options.Length;
            foreach(var option in options) {
                if(!option.available){ctx.Locked++;continue;}
                string name,tier;
                try {
                    if(DescribeIndex(option.pickup.pickupIndex,out name,out tier))ctx.Options[name]=tier;
                    else ctx.Unresolved++;
                } catch {ctx.Unresolved++;}
            }
        }
        ctx.Rarity=string.Join(" / ",ctx.Options.Values.Distinct().OrderBy(x=>x));
        // Identify the source rarity even if its selectable options cannot be read.
        // Never treat this fallback as a list of unlocked choices.
        if(string.IsNullOrEmpty(ctx.Rarity)) {
            try {
                string name,tier;
                if(DescribeIndex(picker.GetPickupIndex(),out name,out tier))ctx.Rarity=tier;
            } catch {}
        }
        ctx.Detail=source+": "+ctx.Total+" slots, "+ctx.Locked+" locked, "+ctx.Unresolved+" unresolved, "+ctx.Options.Count+" readable";
        return ctx;
    }
    public static bool CommandEnabled {
        get { return Run.instance && RunArtifactManager.instance && RoR2Content.Artifacts.Command
            && RunArtifactManager.instance.IsArtifactEnabled(RoR2Content.Artifacts.Command); }
    }
    public static PickupContext Scan(CharacterBody body,CharacterMaster master) {
        if(!body || !master || !CommandEnabled)return PickupContext.Empty();
        foreach(var picker in UnityEngine.Object.FindObjectsOfType<PickupPickerController>()) {
            if(!picker || !picker.gameObject.activeInHierarchy || !IsCommand(picker))continue;
            if(!ActivePanel(Read(picker,"panelInstance"))&&!ActivePanel(Read(picker,"panelInstanceController")))continue;
            object prompt=picker.GetComponents<Component>().FirstOrDefault(c=>c && c.GetType().Name=="NetworkUIPromptController");
            var owner=Read(prompt,"currentParticipantMaster");
            if(Alive(owner) && !object.Equals(owner,master))continue;
            return Choices(picker);
        }
        return PickupContext.Empty();
    }
}
