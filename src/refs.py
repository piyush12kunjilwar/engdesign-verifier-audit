"""Run each task's shipped reference solution (solution.txt) through its original evaluator."""
import os, re, sys, ast
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay

T = os.path.join(replay.ROOT, "vendor", "EngDesign", "tasks")

def nums(name, s):
    m = re.search(name + r"\s*=\s*(\[[^\]]*\]|[-\d.eE+]+)", s, re.S)
    return ast.literal_eval(m.group(1).replace("\n", " ")) if m else None

REFS = {}
s = open(os.path.join(T, "AV_02", "solution.txt")).read()
REFS["AV_02"] = dict(order=nums("order", s), coeffs_numerator=nums("coeffs_numerator", s), coeffs_denominator=nums("coeffs_denominator", s))
s = open(os.path.join(T, "AV_03", "solution.txt")).read()
REFS["AV_03"] = dict(order=nums("order", s), coeffs=nums("coeffs", s), stpbnd=3900, decim=6)  # stpbnd/decim from evaluate.py's commented example
REFS["XG_13"] = dict(Kp=350.0, Ki=300.0, Kd=50.0)  # solution.txt: K(s) = 350 + 300/s + 50 (read as Kd=50, per the CTMS tutorial it cites)

if __name__ == "__main__":
    for t, cfg in REFS.items():
        out = replay.run(replay.load_eval(t), cfg)
        det = {k: v for k, v in out[1].items() if "coeff" not in k} if isinstance(out[1], dict) else out[1]
        print(t, "pass" if out[0] else "FAIL", "score", out[2], det)
