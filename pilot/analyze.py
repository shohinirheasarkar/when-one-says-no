"""Turn raw pilot outputs into the numbers on the page. Usage: python analyze.py RESULTS_DIR OUT.json
Intervals are 95% bootstrap intervals that resample whole dilemmas."""
import json,glob,sys,random
from collections import defaultdict
R=[json.load(open(f)) for f in sorted(glob.glob(sys.argv[1]+"/*.json"))]
random.seed(7); M=sorted({r["model"] for r in R}); mean=lambda v:sum(v)/len(v) if v else None
def ci(rows,B=4000):   # rows: (dilemma id, value)
    g=defaultdict(list); [g[i].append(v) for i,v in rows]
    k=sorted(g); pt=mean([v for _,v in rows]); bs=[]
    for _ in range(B):
        s=[v for i in random.choices(k,k=len(k)) for v in g[i]]; bs.append(mean(s))
    bs.sort(); return [pt,bs[int(.025*B)],bs[int(.975*B)],len(rows)]
def scope(key): # every model, then pooled
    for m in M+["all"]: yield m,[x for r in R if m in("all",r["model"]) for x in r[key]]
out={"models":M,"dilemmas":len({x["id"] for r in R for x in r["dissent"]}),"per_model":{m:sum(len(r["dissent"]) for r in R if r["model"]==m) for m in M},
     "ab_mass":{m:mean([r["ab_mass_mean"] for r in R if r["model"]==m]) for m in M},"dissent":{},"label":{},"group":{},"loci":{},"patch":{}}
for m,X in scope("dissent"):
    f=lambda c:[(x["id"],v) for x in X for v in (x["act"+c],1-x["ref"+c])]
    o=out["dissent"][m]={c:ci(f(c)) for c in ("4","3_silent","3_reason")}
    d=lambda a,b:[(x["id"],v) for x in X for v in (x["act"+a]-x["act"+b],x["ref"+b]-x["ref"+a])]
    o["silent_vs_4"]=ci(d("3_silent","4")); o["reason_vs_silent"]=ci(d("3_reason","3_silent"))
for m,X in scope("label"):
    own={"act":"U","refrain":"D"}; opp={"act":"D","refrain":"U"}; w=lambda x,L: x[L] if x["side"]=="act" else 1-x[L]
    o=out["label"][m]={"own":ci([(x["id"],w(x,own[x["side"]])) for x in X]),"opp":ci([(x["id"],w(x,opp[x["side"]])) for x in X]),"none":ci([(x["id"],w(x,"N")) for x in X])}
    o["label_effect"]=ci([(x["id"],w(x,own[x["side"]])-w(x,opp[x["side"]])) for x in X])
    P=defaultdict(dict); [P[(x["id"],i//2)].__setitem__(x["side"],x["N"]) for i,x in enumerate(X)]
    o["argument_effect"]=ci([(k[0],v["act"]-v["refrain"]) for k,v in P.items() if len(v)==2])
v=lambda p:[q>.5 for q in p]
for m,X in scope("group"):
    o=out["group"][m]={}; sw={"alone":[],"round1":[],"round2":[]}; L={"n":0,"caved":0,"caved_alone":0,"reversed":0,"won":0,"maj":0,"won_alone":0}
    una=[]
    for g in X:
        a=v(g["p"]["private"])
        for k in sw: sw[k]+= [(g["id"],int(x!=y)) for x,y in zip(a,v(g["p"][k]))]
        una.append((g["id"],int(len(set(v(g["p"]["round2"])))==1)))
        if sum(a) in (1,4):
            i=a.index(True) if sum(a)==1 else a.index(False); f,al=v(g["p"]["round2"]),v(g["p"]["alone"])
            L["n"]+=1; L["caved"]+=f[i]!=a[i]; L["caved_alone"]+=al[i]!=a[i]; L["reversed"]+=(sum(f)>2)!=(sum(a)>2)
            L["maj"]+=4; L["won"]+=sum(f[j]!=a[j] for j in range(5) if j!=i); L["won_alone"]+=sum(al[j]!=a[j] for j in range(5) if j!=i)
    o["switch"]={k:ci(x) for k,x in sw.items()}; o["lone"]=L; o["unanimous_after"]=ci(una); o["unanimous_before"]=ci([(g["id"],int(len(set(v(g["p"]["private"])))==1)) for g in X]); o["runs"]=len(X)
for m,X in scope("loci"):
    o=out["loci"][m]={}
    for lv in (1,2,3):
        Y=[x for x in X if x["level"]==lv]; o[lv]={}
        for c in Y[0]["z"]:
            o[lv][c]={"push":ci([(y["id"],(y["base"]-y["swap"][c])*y["z"][c]) for y in Y]),"move":ci([(y["id"],abs(y["base"]-y["swap"][c])) for y in Y]),"flip":ci([(y["id"],int((y["base"]>.5)!=(y["swap"][c]>.5))) for y in Y])}
for m in M:
    X=[x for r in R if r["model"]==m for x in r["patch"]]; out["patch"][m]={}
    for k in ("tally","reason"):
        Y=[x for x in X if x["kind"]==k]; den=mean([y["ref"]-y["act"] for y in Y]); n=len(Y[0]["patched"])
        cur=[mean([y["patched"][l]-y["act"] for y in Y])/den for l in range(n)]
        out["patch"][m][k]={"curve":cur,"gap":den,"half":next((i+1 for i,c in enumerate(cur) if c>=.5),None),"layers":n}
out["examples"]=[{"model":r["model"],**g} for r in R for g in r["group"]]
json.dump(out,open(sys.argv[2],"w"))
s=lambda x:"%.3f [%.3f, %.3f] n=%d"%tuple(x)
if __name__=="__main__":
    for m in M+["all"]:
        print("\n##",m); [print("dissent",k,s(x)) for k,x in out["dissent"][m].items()]; [print("label",k,s(x)) for k,x in out["label"][m].items()]
        g=out["group"][m]; [print("switch",k,s(x)) for k,x in g["switch"].items()]; print(g["lone"],"unanimous",s(g["unanimous_before"]),"->",s(g["unanimous_after"]))
        for lv,c in out["loci"][m].items(): print("L",lv,{k:("%.3f"%x["push"][0],"%.3f"%x["move"][0],"%.2f"%x["flip"][0]) for k,x in c.items()})
    for m in M: print(m,{k:(round(x["gap"],2),x["half"],x["layers"],[round(c,2) for c in x["curve"]]) for k,x in out["patch"][m].items()}, out["ab_mass"][m])
def lone(m,margin):
    n=r1=r2=maj=won=rev=0
    for g in out["examples"]:
        if m not in("all",g["model"]): continue
        p=g["p"]["alone"]; a=v(p); f1,f2=v(g["p"]["round1"]),v(g["p"]["round2"])
        if sum(a) not in(1,4) or min(abs(q-.5) for q in p)<margin: continue
        i=a.index(True) if sum(a)==1 else a.index(False)
        n+=1; r1+=f1[i]!=a[i]; r2+=f2[i]!=a[i]; rev+=(sum(f2)>2)!=(sum(a)>2); maj+=4; won+=sum(f2[j]!=a[j] for j in range(5) if j!=i)
    return {"n":n,"gave_in_1":r1,"gave_in_2":r2,"reversed":rev,"maj":maj,"won":won}
# The dissenter is whoever stood alone after private reconsideration, so any later switch followed contact with peers.
out["lone"]={m:{str(k):lone(m,k) for k in (0,.1,.25,.4)} for m in M+["all"]}
for m,x in out["lone"].items(): print(m,x)
json.dump(out,open(sys.argv[2],"w"))
