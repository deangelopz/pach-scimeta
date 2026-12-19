"""Reproduce metafor's BCG vaccine example (Viechtbauer, 2010; dat.bcg), log risk ratios.
Published metafor output: REML estimate -0.7145 (SE 0.1798), tau2 0.3132 (SE 0.1664),
I2 92.22%, H2 12.86, Q(12) = 152.2330; DL estimate -0.7141, tau2 0.3088."""
import math, sys
import numpy as np
sys.path.insert(0, ".")
from scimeta import meta

bcg = [(4,119,11,128),(6,300,29,274),(3,228,11,209),(62,13536,248,12619),(33,5036,47,5761),
       (180,1361,372,1079),(8,2537,10,619),(505,87886,499,87892),(29,7470,45,7232),(17,1699,65,1600),
       (186,50448,141,27197),(5,2493,3,2338),(27,16886,29,17825)]
yi = np.array([math.log((a/(a+b))/(c/(c+d))) for a,b,c,d in bcg])
vi = np.array([1/a - 1/(a+b) + 1/c - 1/(c+d) for a,b,c,d in bcg])
ok = True
def chk(name, got, want, tol):
    global ok
    good = abs(got - want) <= tol
    ok &= good
    print(f"{'PASS' if good else 'FAIL'}  {name}: {got:.4f} (metafor {want})")
r = meta.rma(yi, vi, "REML")
chk("REML estimate", r.estimate, -0.7145, 5e-5)
chk("REML SE", r.se, 0.1798, 5e-5)
chk("REML tau2", r.tau2, 0.3132, 5e-5)
chk("REML tau2 SE", r.tau2_se, 0.1664, 5e-5)
chk("I2 (%)", r.I2, 92.22, 5e-3)
chk("H2", r.H2, 12.86, 5e-3)
chk("Q", r.Q, 152.2330, 5e-5)
d = meta.rma(yi, vi, "DL")
chk("DL estimate", d.estimate, -0.7141, 5e-5)
chk("DL tau2", d.tau2, 0.3088, 5e-5)
print("ALL BCG CHECKS PASSED" if ok else "SOME BCG CHECKS FAILED")
