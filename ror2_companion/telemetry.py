"""Pure telemetry decoding and change detection."""
FIELDS = ("phase", "survivor", "stage", "difficulty", "expansions", "artifacts", "inventory")
def decode(data):
    if not isinstance(data, dict) or not isinstance(data.get("active"), bool):
        raise ValueError("Invalid bridge packet")
    active = data["active"]
    known = data.get("rules_known") is True
    result = {"phase": str(data.get("phase", "run" if active else "menu")),
              "survivor": data.get("survivor") if active else None,
              "stage": data.get("stage") if active else None,
              "difficulty": data.get("difficulty") if data.get("difficulty") not in (None,"Unknown","") else None}
    for key in ("expansions","artifacts"):
        raw = data.get(key)
        result[key] = tuple(sorted(set(raw))) if known and isinstance(raw,list) and all(isinstance(x,str) for x in raw) else None
    inv = data.get("inventory")
    result["inventory"] = dict(sorted(inv.items())) if active and isinstance(inv,dict) and all(isinstance(k,str) and type(v) is int and v>=0 for k,v in inv.items()) else None
    return result

def display(value):
    if value is None: return "Not detected"
    if isinstance(value,tuple): return ", ".join(value) or "None enabled"
    if isinstance(value,dict): return str(sum(value.values()))+" items / "+str(len(value))+" types"
    return str(value)

def changes(old,new):
    events=[]
    for key in FIELDS:
        a,b=old.get(key),new.get(key)
        if a==b: continue
        if key=="inventory" and isinstance(a,dict) and isinstance(b,dict):
            for name in sorted(a.keys()|b.keys()):
                delta=b.get(name,0)-a.get(name,0)
                if delta: events.append(f"{name}: {delta:+d} (total {b.get(name,0)})")
        else:
            events.append(f"{key.title()}: {display(a)} → {display(b)}")
    return events
