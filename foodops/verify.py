"""Compare reproducibility excluding runtime; allow tiny floating-point roundoff."""
import json
import math
import sys

def compare(a,b,path="report"):
    if isinstance(a,dict):
        if not isinstance(b,dict) or a.keys()!=b.keys():raise AssertionError(path+" key mismatch")
        for k in a:compare(a[k],b[k],path+"."+k)
    elif isinstance(a,list):
        if not isinstance(b,list) or len(a)!=len(b):raise AssertionError(path+" length mismatch")
        for i,(x,y) in enumerate(zip(a,b)):compare(x,y,f"{path}[{i}]")
    elif isinstance(a,float):
        if not isinstance(b,(float,int)) or not math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-8):raise AssertionError(f"{path}: {a} != {b}")
    elif a!=b:raise AssertionError(f"{path}: {a} != {b}")
if __name__=="__main__":
    with open(sys.argv[1],encoding="utf-8") as f,open(sys.argv[2],encoding="utf-8") as g:compare(json.load(f),json.load(g))
    print("All deterministic report fields match (floating tolerance 1e-7 relative, 1e-8 absolute).")
