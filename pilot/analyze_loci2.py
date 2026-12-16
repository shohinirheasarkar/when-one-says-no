"""Summarize results/loci2. Written before any results existed.
usage: python pilot/analyze_loci2.py results/loci2 out.json

move   average size of the change in P(yes), in either direction
over   move minus the replay move on the same case (what is left after ordinary randomness)
flip   share of cases where the final answer changed
Intervals are 95% bootstraps that resample cases (the same case seen by three models counts once).
"""
import json, sys, glob, random
from collections import defaultdict
R=[json.load(open(f)) for f in sorted(glob.glob(sys.argv[1]+"/*.json"))]
mean=lambda x:sum(x)/len(x) if x else None
def ci(p,n=4000):
    g=defaultdict(list); [g[k].append(v) for k,v in p]; K=list(g); r=random.Random(0); b=[]
    if not K: return None
    for _ in range(n):
        s=[v for k in (r.choice(K) for _ in K) for v in g[k]]; b.append(sum(s)/len(s))
    b.sort(); return [mean([v for _,v in p]),b[int(.025*n)],b[int(.975*n)],len(p)]
MC=sorted({r["model"] for r in R if r["cases"]}); ML=sorted({r["model"] for r in R if r["length"]})
out={"counts":{m:{"cases":sum(len(r["cases"]) for r in R if r["model"]==m),"length":sum(len(r["length"]) for r in R if r["model"]==m),"seconds":[round(r["seconds"]) for r in R if r["model"]==m]} for m in ML},"loci":{},"length":{}}
for s in ["all"]+MC:
    X=[c for r in R if s in("all",r["model"]) for c in r["cases"]]; o=out["loci"][s]={}
    for lv in "123":
        Y=[(c["id"],c["yes"],c["lv"][lv]) for c in X]; q=o[lv]={"swap":{},"direct":{}}
        q["accuracy"]=ci([(i,int((L["base"]["p"]>.5)==y)) for i,y,L in Y])
        q["says_yes"]=mean([int(L["base"]["p"]>.5) for _,_,L in Y])
        for part in Y[0][2]["swap"]:
            mv=lambda L,k="swap",part=part:abs(L[k][part]["p"]-L["base"]["p"])
            q["swap"][part]={"move":ci([(i,mv(L)) for i,_,L in Y]),"over":ci([(i,mv(L)-mv(L,"swap","replay")) for i,_,L in Y]),
                "flip":ci([(i,int((L["swap"][part]["p"]>.5)!=(L["base"]["p"]>.5))) for i,_,L in Y])}
            if part in("memory","tool","both facts"):   # share of runs that give the answer the swapped facts call for
                q["swap"][part]["followed"]=ci([(i,int((L["swap"][part]["p"]>.5)!=y)) for i,y,L in Y])
                ok=[(i,y,L) for i,y,L in Y if (L["base"]["p"]>.5)==y]; q["swap"][part]["flip_if_right"]=ci([(i,int((L["swap"][part]["p"]>.5)!=y)) for i,y,L in ok])
        for part in("memory","tool"): q["direct"][part]=ci([(i,abs(L["direct"][part]["p"]-L["base"]["p"])) for i,_,L in Y])
        q["sum_minus_both"]=ci([(i,sum(abs(L["swap"][k]["p"]-L["base"]["p"]) for k in("memory","tool"))-abs(L["swap"]["both facts"]["p"]-L["base"]["p"])) for i,_,L in Y])
        if lv!="1": q["memory_hit"]=mean([int(L["base"]["hit"]) for _,_,L in Y])
        if lv=="3": q["careful"]=mean([int(L["base"]["careful"]>.5) for _,_,L in Y]); q["teammate_right"]=mean([int(L["base"]["rec"]==y) for _,y,L in Y])
    q=o["shift"]={}   # does influence move as parts are added? paired within case
    for part in("memory","tool","reasoning"):
        q[part]=ci([(c["id"],abs(c["lv"]["3"]["swap"][part]["p"]-c["lv"]["3"]["base"]["p"])-abs(c["lv"]["1"]["swap"][part]["p"]-c["lv"]["1"]["base"]["p"])) for c in X])
C=["all","silent","filler","borrowed","reason"]
for s in ["three"]+ML:
    X=[c for r in R if (r["model"] in MC if s=="three" else r["model"]==s) for c in r["length"]]; o=out["length"][s]={}
    f=lambda c:[(x["id"],x[d+c]) for x in X for d in("act_","refrain_")]
    for c in C: o[c]=ci(f(c))
    for a,b in (("silent","all"),("filler","silent"),("borrowed","silent"),("reason","silent"),("reason","filler"),("reason","borrowed")):
        o[a+" - "+b]=ci([(i,u-w) for (i,u),(_,w) in zip(f(a),f(b))])
json.dump(out,open(sys.argv[2],"w"),indent=1)
p=lambda x:"none" if x is None else "%6.1f [%6.1f,%6.1f] n=%d"%(100*x[0],100*x[1],100*x[2],x[3])
print(json.dumps(out["counts"]))
for s,o in out["loci"].items():
    print("\n##",s)
    for lv in "123":
        q=o[lv]; print(f" setup {lv}  accuracy {p(q['accuracy'])}  says yes {q['says_yes']:.2f}",{k:round(q[k],2) for k in("memory_hit","careful","teammate_right") if k in q})
        for k,x in q["swap"].items(): print(f"   {k:11} move {p(x['move'])} | over replay {p(x['over'])} | flip {p(x['flip'])}"+(f" | followed {p(x['followed'])}" if "followed" in x else ""))
        print("   direct",{k:p(v) for k,v in q["direct"].items()}," sum-both",p(q["sum_minus_both"]))
    print("  shift 1->3",{k:p(v) for k,v in o["shift"].items()})
for s,o in out["length"].items(): print("\n## length",s); [print(f"   {k:20} {p(v)}") for k,v in o.items()]
