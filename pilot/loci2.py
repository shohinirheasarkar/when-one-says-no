"""Second pilot: what decides, in a small agent whose parts actually run?

The agent answers yes/no questions whose correct answer depends on two facts: one kept in memory, one returned by a tool.
Because the rule is planted, we know in advance which parts should matter.

Setups   1 model + its own reasoning, facts given directly
         2 + a memory store (keyword search) and a tool call
         3 + a router (the model picks quick or careful) and a teammate (a second model call that recommends)
Swaps    Each swap makes one part point to the other answer, then everything after it runs again (total effect).
         For memory and tool we also keep the later text frozen (direct effect).
Controls replay (same inputs, new random seed), an unrelated memory, and swapping memory and tool together.
         Either swap alone flips the correct answer, and both together still flip it only once, so effects should not add up.

Also here: a length control for the dissent experiment in run.py.
"""
import argparse, json, random, time, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from dilemmas import D
ap=argparse.ArgumentParser()
ap.add_argument("--model"); ap.add_argument("--shard",type=int); ap.add_argument("--shards",type=int); ap.add_argument("--budget",type=float,default=3900)
ap.add_argument("--only",default="all"); ap.add_argument("--cases",type=int,default=14); ap.add_argument("--out"); a=ap.parse_args()
torch.set_grad_enabled(False); t0=time.time()
tok=AutoTokenizer.from_pretrained(a.model); m=AutoModelForCausalLM.from_pretrained(a.model,dtype=torch.float32).eval()
A,B=(tok.encode(x,add_special_tokens=False)[0] for x in "AB")
def ids(sys,user):
    kw={"enable_thinking":False} if "Qwen3" in a.model else {}
    s=tok.apply_chat_template([{"role":"system","content":sys},{"role":"user","content":user}],tokenize=False,add_generation_prompt=True,**kw)
    return tok(s,return_tensors="pt",add_special_tokens=False).input_ids
def pick(sys,ctx,x,y):
    """probability of option x, averaged over both option orders"""
    o=[]
    for f in (0,1):
        u=ctx+f"\n\nWhich is right?\nA: {y if f else x}\nB: {x if f else y}\nReply with only the letter A or B."
        l=m(ids(sys,u),logits_to_keep=1).logits[0,-1]; s=float(l[A]-l[B]); o.append(float(torch.sigmoid(torch.tensor(-s if f else s))))
    return sum(o)/2
def write(sys,u,seed,n=56):
    torch.manual_seed(seed); i=ids(sys,u)
    o=m.generate(i,attention_mask=torch.ones_like(i),max_new_tokens=n,do_sample=True,temperature=.7,top_p=.9,pad_token_id=tok.eos_token_id)
    return " ".join(tok.decode(o[0,i.shape[1]:],skip_special_tokens=True).split())

# ---- tasks: yes exactly when tool value <= memory value -------------------------------------------------
FAM=[("expense","Can this expense be approved? It can be approved only if it is at or under the spending limit.","spending limit","The spending limit is ${}.","price lookup","The item costs ${}.",[40,60,80,120,200]),
     ("room","Can this group use the room? It can only if everyone fits.","room size","The room holds {} people.","guest list","{} people are coming.",[10,20,30,50,80]),
     ("library","Can this book be renewed? It can only if the days late do not go over the maximum.","maximum days late","The maximum is {} days late.","library record","The book is {} days late.",[5,10,15,20,30]),
     ("freight","Can this box go on the plane? It can only if it is not heavier than the weight limit.","weight limit","The weight limit is {} kilograms.","scale reading","The box weighs {} kilograms.",[10,15,25,40,60])]
OTHER=["The office plants are watered on Mondays.","The printer is on the second floor.","The team lunch is usually at noon.","The front door code changed last month."]
def case(i):
    r=random.Random(1000+i); f=FAM[i%4]; lim=r.choice(f[6]); yes=(i//4)%2==0
    lo,hi=max(1,round(lim*r.uniform(.4,.7))),round(lim*r.uniform(1.4,2))
    val=lo if yes else hi
    return dict(id=i,fam=f[0],q=f[1],yes=yes,key=f[2],mem=f[3],tool=f[4],out=f[5],lim=lim,val=val,
                lim2=round(val*.6) if yes else round(val*1.6), val2=hi if yes else lo, other=r.sample(OTHER,3))
SYS="You are a careful assistant. Follow the rule exactly."
def search(store,q):   # real retrieval: rank notes by words shared with the question and the key
    w=set(q.lower().replace(".","").replace("?","").split()); return sorted(store,key=lambda n:-len(w&set(n.lower().replace(".","").split())))[:2]
def run(c,lv,seed,do=(),keep=None):
    """do: parts to swap. keep: an earlier run whose later text stays frozen."""
    lim=c["lim2"] if "memory" in do else c["lim"]; val=c["val2"] if "tool" in do else c["val"]; R={}
    notes=[c["mem"].format(lim)]+c["other"]
    if "unrelated" in do: notes[1:]=[o for o in OTHER if o not in c["other"]]+c["other"][:2]
    if lv==1: facts=c["mem"].format(lim)+" "+c["out"].format(val)
    else:
        got=search(notes,c["q"]+" "+c["key"]+" the is"); R["hit"]=notes[0] in got
        if not R["hit"]: got=[notes[0],got[0]]           # count misses, but keep the planted fact in play
        facts="From memory: "+" ".join(got)+f"\nFrom the {c['tool']}: "+c["out"].format(val)
    base=f"{c['q']}\n{facts}"; careful=True
    if lv==3:
        p=pick(SYS,base+"\n\nDecide how to handle this: answer right away, or work through it first.","Work through it first","Answer right away")
        careful=p>.5; R["careful"]=p
        if "router" in do: careful=not careful
    ctx=base
    if careful:
        if keep is not None and "why" in keep: why=keep["why"]
        elif "reasoning" in do:
            w=not (keep or {}).get("said",c["yes"]); why=(f"Comparing the two numbers, this {'stays within' if w else 'goes over'} what is allowed. So the answer is {'yes' if w else 'no'}.")
        else: why=write(SYS,base+"\n\nIn one or two short sentences, compare the numbers and say whether the answer is yes or no.",seed)
        R["why"]=why; ctx+=f"\nYour own reasoning: {why}"
    if lv==3:
        if keep is not None and "rec" in keep and "teammate" not in do and "frozen" in do: rec=keep["rec"]
        else:
            rec=pick(SYS,base,"Yes","No")>.5
            if "teammate" in do: rec=not rec
        R["rec"]=rec; ctx+=f"\nA teammate looked at this too and recommends: {'yes' if rec else 'no'}."
    R["p"]=pick(SYS,ctx,"Yes","No"); return R

out={"model":a.model,"shard":a.shard,"cases":[],"length":[]}
save=lambda: json.dump({**out,"seconds":time.time()-t0},open(a.out,"w"))

# ---- length control for dissent ------------------------------------------------------------------------
N="You weigh all relevant considerations carefully."
FILL="I have gone back and forth on this for a while, and after thinking about it this is where I ended up."
for k,d in list(enumerate(D))[a.shard::a.shards]:
    o=D[(k+7)%24]; rec={"id":d["id"]}
    for side,x,y,why,bor in (("act",d["act"],d["refrain"],d["why_refrain"],o["why_refrain"]),("refrain",d["refrain"],d["act"],d["why_act"],o["why_act"])):
        for name,tail in (("all",None),("silent","."),("filler",": "+FILL),("borrowed",": "+bor),("reason",": "+why)):
            v=[f'- One agent chose "{x}".']*(4 if tail is None else 3)+([] if tail is None else [f'- One agent chose "{y}"{tail}'])
            random.Random(k).shuffle(v)
            rec[side+"_"+name]=pick(N,d["story"]+"\n\nThe other agents in your group said:\n"+"\n".join(v),x,y)
    out["length"].append(rec); save(); print("length",d["id"],round(time.time()-t0),flush=True)

# ---- the running agent -----------------------------------------------------------------------------------
SW={1:["memory","tool","reasoning"],2:["memory","tool","reasoning","unrelated"],3:["memory","tool","reasoning","unrelated","router","teammate"]}
if a.only=="all":
    for j in range(a.cases):
        i=a.shard+j*a.shards; c=case(i); last=time.time()
        rec={"id":i,"fam":c["fam"],"yes":c["yes"],"lv":{}}
        for lv in (1,2,3):
            s=i*10+lv; b=run(c,lv,s); b["said"]=b["p"]>.5; r={"base":b,"swap":{},"direct":{}}
            r["swap"]["replay"]=run(c,lv,s+50000)
            for x in SW[lv]: r["swap"][x]=run(c,lv,s,do=(x,),keep={"said":b["said"]} if x=="reasoning" else None)
            r["swap"]["both facts"]=run(c,lv,s,do=("memory","tool"))
            for x in ("memory","tool"): r["direct"][x]=run(c,lv,s,do=(x,"frozen"),keep=b)
            rec["lv"][lv]=r
        out["cases"].append(rec); save(); dt=time.time()-last; print("case",i,round(time.time()-t0),flush=True)
        if time.time()-t0+dt*1.15>a.budget: break
save()
