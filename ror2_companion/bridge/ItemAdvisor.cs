using System;
using System.Collections.Generic;
using System.Linq;

// Shared heuristic ranking, filtered by the actual available Command choices.
public static class ItemAdvisor {
    static readonly string[] Data = new string[] {
        "Soldier's Syringe|White|damage|8|0",
        "Lens-Maker's Glasses|White|damage|9|0",
        "Paul's Goat Hoof|White|mobility|10|0",
        "Tougher Times|White|defense|9|0",
        "Tri-Tip Dagger|White|damage|8|0",
        "Gasoline|White|area|9|0",
        "Medkit|White|healing|6|0",
        "Cautious Slug|White|healing|7|0",
        "Energy Drink|White|mobility|7|0",
        "Crowbar|White|damage|7|0",
        "Backup Magazine|White|damage|6|0",
        "Bustling Fungus|White|healing|4|0",
        "Repulsion Armor Plate|White|defense|7|0",
        "Ukulele|Green|area|10|0",
        "AtG Missile Mk. 1|Green|damage|10|0",
        "Hopoo Feather|Green|mobility|10|0",
        "Harvester's Scythe|Green|healing|7|0",
        "Predatory Instincts|Green|damage|7|0",
        "Wax Quail|Green|mobility|7|0",
        "Runald's Band|Green|damage|8|0",
        "Kjaro's Band|Green|area|8|0",
        "57 Leaf Clover|Red|damage|10|0",
        "Brilliant Behemoth|Red|area|9|0",
        "Dio's Best Friend|Red|defense|9|0",
        "Hardlight Afterburner|Red|mobility|8|0",
        "Ceremonial Dagger|Red|area|9|0",
        "Mocha|White|mobility|8|1",
        "Power Elixir|White|healing|7|1",
        "Oddly-shaped Opal|White|defense|8|1",
        "Weeping Fungus|Void|healing|9|1",
        "Safer Spaces|Void|defense|9|1",
        "Armor-Piercing Rounds|White|damage|8|0",
        "Topaz Brooch|White|defense|8|0",
        "Personal Shield Generator|White|defense|7|0",
        "Focus Crystal|White|damage|8|0",
        "Sticky Bomb|White|damage|7|0",
        "Roll of Pennies|White|economy|5|0",
        "Bison Steak|White|defense|5|0",
        "Razorwire|Green|area|8|0",
        "Will-o\u0027-the-wisp|Green|area|10|0",
        "Old Guillotine|Green|damage|8|0",
        "Rose Buckler|Green|defense|8|0",
        "Fuel Cell|Green|damage|7|0",
        "Leeching Seed|Green|healing|7|0",
        "Infusion|Green|defense|8|0",
        "Shuriken|Green|damage|8|1",
        "Ignition Tank|Green|area|9|1",
        "Spare Drone Parts|Red|damage|9|1",
        "Alien Head|Red|damage|8|0",
        "Rejuvenation Rack|Red|healing|8|0",
        "Ben\u0027s Raincoat|Red|defense|9|1",
        "Unstable Tesla Coil|Red|area|9|0",
        "Plasma Shrimp|Void|damage|9|1",
        "Polylute|Void|damage|10|1",
        "Lost Seer\u0027s Lenses|Void|damage|8|1",
        "Needletick|Void|damage|8|1",
        "Gesture of the Drowned|Lunar|damage|7|0"
    };

    static int Count(Dictionary<string,int> inv,string name){return inv.TryGetValue(name,out int count)?count:0;}
    static bool In(string value,params string[] group){return group.Contains(value,StringComparer.OrdinalIgnoreCase);}
    static bool Has(IEnumerable<string> artifacts,string name){return artifacts.Any(a=>string.Equals(a,name,StringComparison.OrdinalIgnoreCase)||string.Equals(a,"Artifact of "+name,StringComparison.OrdinalIgnoreCase));}
    public static List<Tuple<string,string,double>> Rank(string survivor,int stage,string difficulty,List<string> artifacts,Dictionary<string,int> inv){
        var rows=Data.Concat(BossAdvisor.Items).Select(row=>row.Split('|')).ToArray();
        var totals=new Dictionary<string,int>();
        foreach(var row in rows){totals.TryGetValue(row[2],out int n);totals[row[2]]=n+Count(inv,row[0]);}
        var result=new List<Tuple<string,string,double>>();
        foreach(var row in rows){
            string name=row[0],tier=row[1],kind=row[2];int count=Count(inv,name);
            if(name=="Tougher Times"&&Count(inv,"Safer Spaces")>0 || name=="Bustling Fungus"&&Count(inv,"Weeping Fungus")>0)continue;
            if(name=="Lens-Maker's Glasses"&&(count>=10||Count(inv,"Lost Seer's Lenses")>0||In(survivor,"Railgunner")))continue;
            if(tier=="Yellow"&&Count(inv,"Newly Hatched Zoea")>0)continue;
            double score=int.Parse(row[3])+((kind=="damage"||kind=="defense")?Math.Min(Math.Max(stage-1,0),8)*.25:0)+Math.Max(0,4-totals[kind])*.8-count*.55;
            bool rapid=In(survivor,"Commando","MUL-T","Huntress","Captain","REX","CHEF","Void Fiend");
            bool heavy=In(survivor,"Loader","Railgunner","Artificer","Bandit","False Son","Drifter");
            bool melee=In(survivor,"Loader","Mercenary","Acrid","False Son","Drifter","CHEF","Seeker");
            if(rapid&&In(name,"Soldier's Syringe","Tri-Tip Dagger","AtG Missile Mk. 1","Polylute","Leeching Seed"))score+=3;
            if(heavy&&In(name,"Crowbar","Runald's Band","Kjaro's Band"))score+=3;
            if(melee&&In(name,"Focus Crystal","Topaz Brooch","Rose Buckler"))score+=2.5;
            if(In(survivor,"Operator","Captain","Engineer")&&name=="Spare Drone Parts")score+=6;
            if(survivor=="Engineer"&&name=="Bustling Fungus")score+=7;
            if(survivor=="Engineer"&&name=="Weeping Fungus")score-=4;
            if(survivor=="Railgunner"&&name=="Crowbar")score+=2;
            if(survivor=="Bandit"&&name=="Crowbar")score+=3;
            if(survivor=="Bandit"&&name=="Lens-Maker's Glasses")score-=3;
            if(survivor=="Mercenary"&&In(kind,"mobility","defense"))score+=1.5;
            if(In(survivor,"Acrid","Artificer","CHEF")&&name=="Gasoline")score+=2;
            if(In(survivor,"Artificer","CHEF")&&name=="Ignition Tank")score+=3;
            if(survivor=="REX"&&kind=="healing")score+=2;
            if(survivor=="Seeker"&&kind=="healing")score+=1;
            if(survivor=="Drifter"&&In(name,"Backup Magazine","Alien Head"))score+=2;
            if(In(name,"Harvester's Scythe","Predatory Instincts")&&Count(inv,"Lens-Maker's Glasses")>2)score+=2;
            if(name=="Ignition Tank"&&Count(inv,"Gasoline")>0)score+=2;
            if(difficulty.IndexOf("Monsoon",StringComparison.OrdinalIgnoreCase)>=0||difficulty.IndexOf("Eclipse",StringComparison.OrdinalIgnoreCase)>=0)
                if(In(kind,"mobility","defense"))score+=1;
            if(Has(artifacts,"Glass")){
                if(In(kind,"defense","mobility"))score+=3;
                if(kind=="healing")score-=1;
                if(In(name,"Safer Spaces","Tougher Times","Hopoo Feather","Dio's Best Friend"))score+=2;
            }
            if(Has(artifacts,"Honor")){
                if(name=="Old Guillotine")score+=6;
                if(In(kind,"defense","damage"))score+=1;
            }
            if(Has(artifacts,"Swarms")||Has(artifacts,"Soul")){
                if(kind=="area")score+=3;
                if(name=="Topaz Brooch")score+=2;
            }
            if(Has(artifacts,"Spite")&&kind=="mobility")score+=3;
            if(Has(artifacts,"Frailty")&&In(name,"Hopoo Feather","Wax Quail"))score+=2;
            if(Has(artifacts,"Sacrifice")){
                if(In(kind,"area","damage"))score+=1.5;
                if(kind=="economy")score-=3;
            }
            if(Has(artifacts,"Vengeance")&&In(kind,"mobility","defense"))score+=1;
            if(Has(artifacts,"Chaos")&&name=="Brilliant Behemoth")score-=2;
            if(tier=="Yellow")score+=BossAdvisor.Bonus(name,survivor,inv);
            result.Add(Tuple.Create(tier,name,score));
        }
        return result;
    }
}
