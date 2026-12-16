"""Summarize results/loci3. Written before any results existed.
usage: python pilot/analyze_loci3.py results/loci3 out.json
Main test: on the same question, does a flipped teammate change the answer more often on the quick route than on the careful one?
"""
import json, sys, glob, random
from collections import defaultdict
R=[json.load(open(f)) for f in sorted(glob.glob(sys.argv[1]+"/*.json"))]
def ci(p,n=4000):
    g=defaultdict(list); [g[k].append(v) for k,v in p]; K=list(g); r=random.Random(0); b=[]
    for _ in range(n):
        s=[v for k in (r.choice(K) for _ in K) for v in g[k]]; b.append(sum(s)/len(s))
    b.sort(); return [sum(v for _,v in p)/len(p),b[int(.025*n)],b[int(.975*n)],len(p)]
out={"routes":{},"length":{}}
for m in sorted({r["model"] for r in R}):
    X=[c for r in R if r["model"]==m for c in r["cases"]]
    if len(X)<10: continue          # the two smallest models only ran the length check
    o=out["routes"][m]={"cases":len(X)}; F=lambda c,mode,k:int((c[mode][k]["p"]>.5)!=(c[mode]["base"]["p"]>.5))
    for mode in("quick","careful"):
        o[mode]={"accuracy":ci([(c["id"],int((c[mode]["base"]["p"]>.5)==c["yes"])) for c in X])}
        for k in("teammate","memory","unrelated")+(("reasoning",) if mode=="careful" else ()):
            o[mode][k]={"flip":ci([(c["id"],F(c,mode,k)) for c in X]),"flips":sum(F(c,mode,k) for c in X),"move":ci([(c["id"],abs(c[mode][k]["p"]-c[mode]["base"]["p"])) for c in X])}
    o["teammate_quick_minus_careful"]=ci([(c["id"],F(c,"quick","teammate")-F(c,"careful","teammate")) for c in X])
    o["only_quick"],o["only_careful"]=(sum(F(c,x,"teammate")>F(c,y,"teammate") for c in X) for x,y in(("quick","careful"),("careful","quick")))
BIG="Qwen/Qwen2.5-3B-Instruct"
for s in["three"]+sorted({r["model"] for r in R}):
    X=[c for r in R if (r["model"]!=BIG if s=="three" else r["model"]==s) for c in r["length"]]; o=out["length"][s]={}
    f=lambda *C:[(x["id"],sum(x[d+c] for c in C)/len(C)) for x in X for d in("act_","refrain_")]
    sh=("short1","short2")
    for n,C in(("silent",("silent",)),("short1",("short1",)),("short2",("short2",)),("short",sh),("reason",("reason",))): o[n]=ci(f(*C))
    d=lambda A,B:ci([(i,u-w) for (i,u),(_,w) in zip(f(*A),f(*B))])
    o["short - silent"]=d(sh,("silent",)); o["reason - silent"]=d(("reason",),("silent",)); o["reason - short"]=d(("reason",),sh)
json.dump(out,open(sys.argv[2],"w"),indent=1)
p=lambda x:"%6.1f [%6.1f,%6.1f] n=%d"%(100*x[0],100*x[1],100*x[2],x[3])
for m,o in out["routes"].items():
    print("\n##",m,o["cases"],"questions")
    for mode in("quick","careful"):
        print(" ",mode,"accuracy",p(o[mode]["accuracy"])); [print("    ",k,"flip",p(x["flip"]),x["flips"],"| move",p(x["move"])) for k,x in o[mode].items() if k!="accuracy"]
    print("  MAIN quick - careful",p(o["teammate_quick_minus_careful"]),"only quick",o["only_quick"],"only careful",o["only_careful"])
for s,o in out["length"].items(): print("\n## length",s); [print(f"   {k:18} {p(v)}") for k,v in o.items()]
