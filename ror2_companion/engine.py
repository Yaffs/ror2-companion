# Heuristic advisor; scores are not simulated DPS.
ITEMS = {
"Soldier's Syringe":('White','damage',8,'Attack speed helps repeated attacks.'),
"Lens-Maker's Glasses":('White','damage',9,'Critical hits improve direct damage.'),
"Paul's Goat Hoof":('White','mobility',10,'Movement helps avoid attacks.'),
'Tougher Times':('White','defense',9,'Chance to block incoming damage.'),
'Tri-Tip Dagger':('White','damage',8,'Bleed rewards frequent hits.'),
'Gasoline':('White','area',9,'Kill-triggered area damage helps clear groups.'),
'Medkit':('White','healing',6,'Delayed healing after taking damage.'),
'Cautious Slug':('White','healing',7,'Recovery between engagements.'),
'Energy Drink':('White','mobility',7,'Improves sprint speed.'),
'Crowbar':('White','damage',7,'Strong opening hits against healthy enemies.'),
'Backup Magazine':('White','damage',6,'Extra secondary skill charges.'),
'Bustling Fungus':('White','healing',4,'Healing while stationary.'),
'Repulsion Armor Plate':('White','defense',7,'Reduces incoming damage.'),
'Ukulele':('Green','area',10,'Chain lightning helps against groups.'),
'AtG Missile Mk. 1':('Green','damage',10,'On-hit missile damage.'),
"Hopoo Feather":('Green','mobility',10,'Extra jump improves survival.'),
'Harvester\'s Scythe':('Green','healing',7,'Critical hits can restore health.'),
'Predatory Instincts':('Green','damage',7,'Critical hits improve attack speed.'),
'Wax Quail':('Green','mobility',7,'Boosts sprint jumps.'),
'Runald\'s Band':('Green','damage',8,'Rewards powerful single hits.'),
'Kjaro\'s Band':('Green','area',8,'Rewards powerful single hits.'),
'57 Leaf Clover':('Red','damage',10,'Improves many chance-based effects.'),
'Brilliant Behemoth':('Red','area',9,'Adds explosive damage.'),
'Dio\'s Best Friend':('Red','defense',9,'Provides a second chance after death.'),
'Hardlight Afterburner':('Red','mobility',8,'Extra utility skill charges.'),
'Ceremonial Dagger':('Red','area',9,'Kills generate seeking daggers.'),
'Mocha':('White','mobility',8,'Movement and attack speed.', 'Survivors of the Void'),
'Power Elixir':('White','healing',7,'Emergency healing.', 'Survivors of the Void'),
'Oddly-shaped Opal':('White','defense',8,'Protection against an initial hit.', 'Survivors of the Void'),
'Weeping Fungus':('Void','healing',9,'Healing while sprinting; replaces Bustling Fungus.', 'Survivors of the Void'),
'Safer Spaces':('Void','defense',9,'Rechargeable damage block; replaces Tougher Times.', 'Survivors of the Void'),
}
SURVIVORS=['Commando','Huntress','Bandit','MUL-T','Engineer','Artificer','Mercenary','REX','Loader','Acrid','Captain','Railgunner','Void Fiend','Seeker','False Son','CHEF','Other']
def rank(inventory, survivor, tier='All', dlc=False, stage=1):
    totals={k:0 for k in ['damage','mobility','defense','healing','area']}
    for name,count in inventory.items():
        if name in ITEMS: totals[ITEMS[name][1]]+=count
    results=[]
    for name,item in ITEMS.items():
        rarity,kind,base,reason=item[:4]
        if tier!='All' and rarity!=tier: continue
        if len(item)>4 and not dlc: continue
        count=inventory.get(name,0)
        score=base+ (min(max(stage-1,0),8)*0.25 if kind in ('damage','defense') else 0)+max(0,4-totals[kind])*0.8-count*0.55
        if name=="Lens-Maker's Glasses" and count>=10: score=-100
        if survivor=='Engineer' and name=='Bustling Fungus': score+=7
        if survivor in ['Commando','MUL-T','Huntress'] and name in ["Soldier's Syringe",'Tri-Tip Dagger','AtG Missile Mk. 1']: score+=2
        if survivor in ['Loader','Railgunner','Artificer'] and name in ['Crowbar',"Runald's Band","Kjaro's Band"]: score+=3
        if name in ["Harvester's Scythe",'Predatory Instincts'] and inventory.get("Lens-Maker's Glasses",0)>2: score+=2
        if survivor=='Bandit' and name=='Crowbar': score+=3
        if survivor=='Mercenary' and kind in ('mobility','defense'): score+=1.5
        if survivor=='Acrid' and name in ('Gasoline','Ukulele'): score+=2
        if name=='Weeping Fungus' and survivor=='Engineer': score-=4
        if name=='Tougher Times' and inventory.get('Safer Spaces',0): continue
        if name=='Bustling Fungus' and inventory.get('Weeping Fungus',0): continue
        results.append((round(score,1),name,reason,rarity))
    return sorted(results,reverse=True)
