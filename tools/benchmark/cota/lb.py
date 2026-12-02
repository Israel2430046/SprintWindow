import sys, math, itertools, time
import numpy as np
from numba import njit
from scipy.optimize import linprog
from concurrent.futures import ProcessPoolExecutor
from real import cases
@njit(fastmath=True)
def dp(W,H,iw,ih,v):
    F=np.zeros((W+1,H+1),np.float32); B=np.zeros((W+1,H+1),np.int32)
    n=len(iw)
    for w in range(1,W+1):
        R=F[w]
        # base
        R[:]=F[w-1]; 
        for h in range(H+1): B[w,h]=-1000000-(w-1)
        for i in range(n):
            if iw[i]<=w:
                for h in range(ih[i],H+1):
                    if v[i]>R[h]+1e-7: R[h]=v[i]; B[w,h]=i+1
        for x in range(1,w//2+1):
            a=F[x]; b=F[w-x]
            if a[H]==0: continue
            for h in range(H+1):
                s=a[h]+b[h]
                if s>R[h]+1e-7: R[h]=s; B[w,h]=-x
        for h in range(1,H+1):
            m=R[h]; bb=B[w,h]
            if R[h-1]>m+1e-7: m=R[h-1]; bb=2000000
            for y in range(1,h//2+1):
                s=R[y]+R[h-y]
                if s>m+1e-7: m=s; bb=1000000+y
            R[h]=m; B[w,h]=bb
    return F,B
def trace(B,iw,ih,typ,W,H,nt):
    a=np.zeros(nt); st=[(W,H)]
    while st:
        w,h=st.pop()
        if w<=0 or h<=0: continue
        b=B[w,h]
        if b==0: continue
        if b==2000000: st.append((w,h-1))
        elif b>1000000: y=b-1000000; st+= [(w,y),(w,h-y)]
        elif b>0: a[typ[b-1]]+=1
        elif b<=-1000000: st.append((-b-1000000,h))
        else: st+=[(-b,h),(w+b,h)]
    return a
def bound(sub,k=3,t=10,tol=0.004,tmax=900):
    d={}
    from app.engine.decoder import piece_fits_lot
    from app.engine.model import ProcessParams
    pp=ProcessParams()
    for p in sub.pieces:
        if not any(piece_fits_lot(p.w,p.h,l,pp) or (p.rotatable and piece_fits_lot(p.h,p.w,l,pp)) for l in sub.lots): continue
        d[(p.w,p.h)]=d.get((p.w,p.h),0)+1
    T=list(d); nt=len(T); dem=np.array([d[x] for x in T])
    iw=[];ih=[];typ=[]
    for i,(w,h) in enumerate(T):
        for a,b in ({(w,h),(h,w)} if sub.pieces[0].rotatable else {(w,h)}):
            iw.append(int(a+k));ih.append(int(b+k));typ.append(i)
    iw=np.array(iw);ih=np.array(ih);typ=np.array(typ)
    lots=sorted({(l.w,l.h) for l in sub.lots})
    cols=[];cost=[]
    for i in range(nt):
        for (W,H) in lots:
            w,h=T[i]
            fits=lambda w,h:w+k<=W-2*t-k and h+k<=H-2*t-k
            if fits(w,h) or (sub.pieces[0].rotatable and fits(h,w)):
                c=np.zeros(nt);c[i]=1;cols.append(c);cost.append(W*H);
    t0=time.time();best=0
    while True:
        r=linprog(cost,A_ub=-np.array(cols).T,b_ub=-dem,method="highs"); y=-r.ineqlin.marginals; mr=1;new=0
        for (W,H) in lots:
            IW,IH=int(W-2*t-k),int(H-2*t-k)
            sc=W*H
            F,B=dp(IW,IH,iw,ih,(y[typ]/sc).astype(np.float32))
            ratio=float(F[IW,IH]); mr=max(mr,ratio)
            if ratio>1+1e-5: cols.append(trace(B,iw,ih,typ,IW,IH,nt));cost.append(sc);new+=1
        best=max(best,r.fun/mr)
        if not new or best>=r.fun*(1-tol) or time.time()-t0>tmax: break
    # redondeo: combinacion entera minima de hojas >= cota
    L=best/1e6; areas=[W*H/1e6 for W,H in lots if W*H>2e6]
    ar=sorted(areas); m=1e9
    smalls=[W*H/1e6 for W,H in lots if W*H<=2e6]
    for combo in range(2**len(smalls)):
        off=sum(s for j,s in enumerate(smalls) if combo>>j&1)
        for n in itertools.product(*[range(int(L/a)+2) for a in ar]):
            s=off+sum(x*a for x,a in zip(n,ar))
            if s>=L-1e-6: m=min(m,s)
    return best/1e6,r.fun/1e6,m,time.time()-t0
def job(i):
    n,s=cases()[i]; return (n,)+bound(s)
if __name__=="__main__":
    with ProcessPoolExecutor(9) as ex:
        for r in ex.map(job,range(len(cases()))): print("%-18s LB=%.2f (LP %.2f) entero>=%.2f  %.0fs"%r,flush=True)
