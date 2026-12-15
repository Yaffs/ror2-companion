using System;
using System.Collections.Generic;

public static class BossAdvisor {
    // Name, rarity, build category, base heuristic, required expansion flag.
    // Objective items and scrap are deliberately excluded.
    public static readonly string[] Items = {
        "Charged Perforator|Yellow|damage|11|0",
        "Molten Perforator|Yellow|area|10|0",
        "Shatterspleen|Yellow|area|10|0",
        "Empathy Cores|Yellow|damage|9|0",
        "Faulty Conductor|Yellow|damage|8|AC",
        "Functional Coupler|Yellow|damage|6|AC",
        "Defense Nucleus|Yellow|area|7|1",
        "Little Disciple|Yellow|damage|9|0",
        "Mired Urn|Yellow|healing|8|0",
        "Planula|Yellow|healing|8|0",
        "Titanic Knurl|Yellow|defense|7|0",
        "Genesis Loop|Yellow|area|5|0",
        "Queen's Gland|Yellow|damage|6|0",
        "Pearl|Yellow|defense|7|0",
        "Irradiant Pearl|Yellow|damage|12|0",
        "Halcyon Seed|Yellow|damage|6|0"
    };
    static bool In(string name,params string[] group) { return Array.IndexOf(group,name)>=0; }
    static int Count(Dictionary<string,int> inv,string name) {int n;return inv.TryGetValue(name,out n)?n:0;}
    public static double Bonus(string name,string survivor,Dictionary<string,int> inv) {
        double score=0;
        bool drones=In(survivor,"Operator","Engineer","Captain");
        bool frequent=In(survivor,"Commando","Captain","MUL-T","Huntress","Operator","Engineer","REX");
        bool close=In(survivor,"Loader","Mercenary","Acrid","False Son","CHEF","Drifter","Enforcer");
        if(drones && name=="Empathy Cores")score+=5;
        if(drones && name=="Faulty Conductor")score+=5;
        if(survivor=="Operator" && name=="Empathy Cores")score+=2;
        if(survivor=="Operator" && name=="Faulty Conductor")score+=2;
        if(Count(inv,"Spare Drone Parts")>0 && name=="Empathy Cores")score+=4;
        if(frequent && In(name,"Charged Perforator","Molten Perforator"))score+=3;
        if(In(survivor,"Railgunner","Loader","Artificer","Bandit") && name=="Charged Perforator")score+=2;
        if(name=="Shatterspleen") {
            score+=Math.Min(5,Count(inv,"Lens-Maker's Glasses")*.65);
            if(In(survivor,"Bandit","Railgunner"))score+=4;
        }
        if(close && In(name,"Mired Urn","Planula"))score+=4;
        if(survivor=="REX" && name=="Planula")score+=4;
        if(In(survivor,"Huntress","Mercenary","Loader") && name=="Little Disciple")score+=3;
        if(survivor=="Engineer" && name=="Little Disciple")score-=3;
        if(name=="Functional Coupler" && (Count(inv,"Fuel Cell")>0 || Count(inv,"Gesture of the Drowned")>0))score+=3;
        if(name=="Genesis Loop" && survivor=="REX")score+=2;
        if(name=="Queen's Gland" && Count(inv,"Queen's Gland")>0)score-=3;
        return score;
    }
}
