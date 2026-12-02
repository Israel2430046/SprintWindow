import sys, random, os
sys.path.insert(0, os.environ.get("BK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "backend")))
sys.dont_write_bytecode=True
from concurrent.futures import ProcessPoolExecutor
from app.engine.model import *
from app.engine.ga import run_ga
from app.engine.decoder import Decoder
from app.engine.optimizer import build_subproblems, params_from_settings
from app.demo import DEMO_LOTS, DEMO_ORDERS
from app.db import DEFAULT_SETTINGS
from app.despiece import explode
import copy

def demo():
    lots=[{**l,"id":i+1} for i,l in enumerate(DEMO_LOTS)]
    orders=[{**o,"id":i+1,"queue_pos":i,"cut_pieces":{}} for i,o in enumerate(DEMO_ORDERS)]
    subs,_=build_subproblems(orders,lots,DEFAULT_SETTINGS)
    return [("demo "+s.key.color,s) for s in subs]

def rnd(seed,target=200,direc=False,nl=2):
    rng=random.Random(1000+seed); P=[]; o=0
    while len(P)<target:
        bt=rng.choice(["vertical","enrollable","enrollable","panel_japones","horizontal"])
        W=rng.randrange(600,2401,50); H=rng.randrange(800,2301,50); q=rng.randint(1,4)
        if bt=="enrollable": W=min(W,1150)
        if bt=="vertical": q=1
        if bt=="horizontal": W=min(W,1100);H=min(H,1000);q=1
        for pc in explode(bt,W,H,q):
            for _ in range(pc["cantidad"]):
                P.append(Piece(len(P),o,f"O{o}","c",bt,pc["nombre"],pc["ancho"],pc["alto"],not direc,o,1.0,pc["key"]))
        o+=1
    L=[SheetLot(1,"A",1220,2440,3,"b","l",direc,False,60),SheetLot(2,"B",1500,3000,3,"b","l",direc,False,40)][:nl]
    if direc: L[-1:]=[SheetLot(2,"B",1220,3000,3,"b","l",direc,False,40)]
    return Subproblem(MaterialKey.of("b","l",3),P,L,direc)

def cases():
    c=demo()
    for s in range(6):
        c.append((f"real{s} liso n{[60,120,200][s%3]}",rnd(s,[60,120,200][s%3])))
    for s in range(6,9): c.append((f"real{s} veta",rnd(s,120,True)))
    return c

def job(a):
    i,T,seed,mode=a
    name,sub=cases()[i]
    pp,gp=params_from_settings(DEFAULT_SETTINGS)
    import dataclasses
    pp=dataclasses.replace(pp,cut_mode=mode); gp=dataclasses.replace(gp,seed=seed,time_limit_s=T)
    r=run_ga(sub,pp,gp); dec=Decoder(sub,pp)
    ar=lambda d:sum(b.lot.area for b in d.bins)
    u=sum(p.area for p in sub.pieces)
    off=sum(x[2]*x[3] for b in r.decoded.bins for x in dec.bin_offcuts(b))
    return name,len(sub.pieces),len(r.decoded.bins),ar(r.decoded)/1e6,ar(r.baseline)/1e6,u/ar(r.decoded),1-(u+off)/ar(r.decoded),r.decoded.fitness,r.decoded.components["desplazamiento"],r.generations,r.evaluations,r.stop_reason
if __name__=="__main__":
    T=float(sys.argv[1]); mode=sys.argv[2] if len(sys.argv)>2 else "guillotina"
    jobs=[(i,T,s,mode) for i in [0]+list(range(4,13)) for s in (1,2,3)]
    tot=0;f=0;m=0
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(job,jobs):
            print("%-18s n=%d hojas=%d m2=%.2f fifo=%.2f util=%.4f mermaNeta=%.4f F=%.4f despl=%.1f gen=%d ev=%d %s"%r,flush=True); tot+=r[3];f+=r[7];m+=r[6]
    print("TOTAL m2 %.2f  F %.3f merma media %.4f"%(tot,f,m/len(jobs)))
