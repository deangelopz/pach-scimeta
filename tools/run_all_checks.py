"""Rebuild everything from scratch on the SYNTHETIC data and run every check."""
import os, shutil, subprocess, sys
W = "_full_check"
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
def run(cmd):
    print("$", " ".join(cmd)); r = subprocess.run(cmd, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()
    print("\n".join(out[-4:]))
    if r.returncode: sys.exit(f"FAILED: {' '.join(cmd)}")
    return "\n".join(out)
py = sys.executable
run([py, "tools/make_synthetic.py", f"{W}/data"])
data = [f"{W}/data/{f}" for f in ("SYNTHETIC_scopus.csv", "SYNTHETIC_wos_savedrecs.txt", "SYNTHETIC_dimensions.csv", "SYNTHETIC_scholar_pop.csv")]
run([py, "-m", "scimeta", "run", "-i", *data, "-o", f"{W}/results", "--title", "SYNTHETIC"])
res = [run([py, "tools/check_against_truth.py", f"{W}/results", f"{W}/data/SYNTHETIC_ground_truth.json"])]
res.append(run([py, "tools/check_bcg.py"]))
res.append(run([py, "tools/check_masem.py"]))
run([py, "tools/make_synthetic_papers.py", f"{W}/results/cleaned_records.xlsx", f"{W}/papers"])
for f in ("SYNTHETIC_codebook.csv", "SYNTHETIC_model.txt", "SYNTHETIC_project.xlsx"):
    shutil.copy(f"test_papers/{f}", f"{W}/papers/{f}")
res.append(run([py, "tools/check_session2.py", f"{W}/papers", f"{W}/results/cleaned_records.xlsx"]))
run([py, "-m", "scimeta", "extract", "-p", f"{W}/papers", "-c", f"{W}/papers/SYNTHETIC_codebook.csv",
     "-r", f"{W}/results/cleaned_records.xlsx", "-o", f"{W}/extraction.xlsx"])
run([py, "tools/simulate_reviewer.py", f"{W}/extraction.xlsx", f"{W}/papers", f"{W}/results/cleaned_records.xlsx", f"{W}/screening.xlsx"])
run([py, "-m", "scimeta", "meta", "-x", f"{W}/extraction.xlsx", "-m", f"{W}/papers/SYNTHETIC_model.txt",
     "-c", f"{W}/papers/SYNTHETIC_codebook.csv", "-o", f"{W}/meta", "--log", f"{W}/results/project_log.json",
     "--screening", f"{W}/screening.xlsx"])
run([py, "-m", "scimeta", "report", "-p", f"{W}/papers/SYNTHETIC_project.xlsx", "-s", f"{W}/results", "-m", f"{W}/meta",
     "-x", f"{W}/extraction.xlsx", "-o", f"{W}/SYNTHETIC_manuscript.docx"])
res.append(run([py, "tools/check_report.py", f"{W}/SYNTHETIC_manuscript.docx", f"{W}/results", f"{W}/meta"]))
print("\n==== SUMMARY ====")
for r in res:
    print(r.splitlines()[-1])
