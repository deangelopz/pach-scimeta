"""Command line: python -m scimeta run -i FILES... -o OUTPUT_FOLDER"""
import argparse
import sys
import time

from . import pipeline


def main(argv=None):
    ap = argparse.ArgumentParser(prog="scimeta", description="PACH SciMeta v0.1 - scientometric analysis")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="import, clean and analyse database exports")
    r.add_argument("-i", "--input", nargs="+", required=True, help="Scopus/WoS/Dimensions/PoP export files")
    r.add_argument("-o", "--out", required=True, help="output folder")
    r.add_argument("--title", default="Scientometric analysis")
    r.add_argument("--years", nargs=2, type=int, metavar=("FROM", "TO"))
    r.add_argument("--doc-types", nargs="*", help="e.g. Article Review")
    r.add_argument("--languages", nargs="*", help="e.g. English")
    r.add_argument("--thesaurus", help="CSV with two columns: term, preferred term")
    r.add_argument("--min-occ", type=int, help="minimum occurrences for network items (default: automatic)")
    r.add_argument("--top", type=int, default=100, help="maximum items in a network (default 100)")
    r.add_argument("--labels", type=int, default=20, help="labelled nodes per network figure (default 20)")
    r.add_argument("--resolution", type=float, default=1.0, help="clustering resolution (default 1.0)")
    r.add_argument("--exclude", nargs="*", default=[], help="keywords to leave out of maps (e.g. your search terms)")
    r.add_argument("--fractional", action="store_true", help="fractional instead of full counting")
    sc = sub.add_parser("screen-sheet", help="make a screening workbook from cleaned_records.xlsx")
    sc.add_argument("-r", "--records", required=True)
    sc.add_argument("-o", "--out", default="screening.xlsx")
    ex = sub.add_parser("extract", help="read PDF/Word papers and build the extraction workbook")
    ex.add_argument("-p", "--papers", required=True, help="folder holding the included papers")
    ex.add_argument("-c", "--codebook", required=True, help="CSV/Excel: Code, Construct, Aliases, Definition")
    ex.add_argument("-r", "--records", help="cleaned_records.xlsx, to link papers to records")
    ex.add_argument("-o", "--out", default="extraction.xlsx")
    me = sub.add_parser("meta", help="meta-analysis and MASEM from a checked extraction workbook")
    me.add_argument("-x", "--extraction", required=True)
    me.add_argument("-m", "--model", required=True, help="model file in lavaan syntax, e.g. 'INT ~ PU + TR'")
    me.add_argument("-o", "--out", required=True)
    me.add_argument("-c", "--codebook")
    me.add_argument("--fixed", action="store_true", help="fixed-effects stage 1 (default: random effects)")
    me.add_argument("--reml", action="store_true", help="REML for stage-1 heterogeneity (default ML, as metaSEM)")
    me.add_argument("--accept-unchecked", action="store_true",
                    help="use values not yet checked (results are marked provisional)")
    me.add_argument("--log", help="project_log.json from 'run', for the PRISMA diagram")
    me.add_argument("--screening", help="screening workbook, for the PRISMA diagram")
    me.add_argument("--title", default="Meta-analysis")
    pt = sub.add_parser("project-template", help="make the project workbook (aim, objectives, search, criteria)")
    pt.add_argument("-o", "--out", default="project.xlsx")
    rp = sub.add_parser("report", help="write the Word manuscript")
    rp.add_argument("-p", "--project", required=True, help="project workbook")
    rp.add_argument("-s", "--sciento", required=True, help="output folder of 'run'")
    rp.add_argument("-m", "--meta", help="output folder of 'meta'")
    rp.add_argument("-x", "--extraction", help="checked extraction workbook")
    rp.add_argument("-t", "--template", help="journal Word template (.docx) whose styles to use")
    rp.add_argument("-o", "--out", default="manuscript.docx")
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.cmd == "project-template":
        from . import project
        print("Project workbook:", project.make_template(a.out))
        return
    if a.cmd == "report":
        from . import report
        r = report.build(a.project, a.sciento, a.meta, a.out, a.template, a.extraction)
        print(f"Manuscript: {r['path']} ({r['tables']} tables, {r['figures']} figures, {r['references']} references).")
        print(f"{r['placeholders']} places are highlighted in yellow for your own text. "
              f"{len(r['gaps'])} research gaps identified.")
        return
    if a.cmd == "screen-sheet":
        from . import screening
        print("Screening workbook:", screening.make_screening_sheet(a.records, a.out))
        return
    if a.cmd == "extract":
        from . import extraction
        res = extraction.build_extraction(a.papers, extraction.load_codebook(a.codebook), a.records, a.out)
        print(f"{len(res['studies'])} papers read; {len(res['correlations'])} correlations suggested. "
              f"Check every value in {a.out} before running 'meta'.")
        for p in res["problems"]:
            print("  !", p["File"], "-", p["Problem"])
        return
    if a.cmd == "meta":
        from . import pipeline_meta
        res = pipeline_meta.run_meta(a.extraction, a.model, a.out, a.codebook, "FEM" if a.fixed else "REM",
                                     "REML" if a.reml else "ML", a.accept_unchecked, a.log, a.screening, a.title)
        for w in res["warnings"]:
            print("  !", w)
        s2 = res["stage2"]
        if s2:
            print(f"  MASEM: chi2({s2.df}) = {s2.chi2:.2f}, RMSEA = {s2.rmsea:.3f}, CFI = {s2.cfi:.3f}, SRMR = {s2.srmr:.3f}")
        print(f"Done in {time.time() - t0:.0f} s. Tables: {a.out}/meta_analysis_tables.xlsx")
        return
    res = pipeline.run(a.input, a.out, a.title, a.years, a.doc_types, a.languages, a.thesaurus,
                       a.min_occ, a.top, a.labels, a.resolution, "fractional" if a.fractional else "full",
                       exclude_keywords=[k.lower() for k in a.exclude])
    for row in res["log"]:
        print(f"  {row['step']}: {row['count']}  {row['detail']}")
    print(f"Done in {time.time() - t0:.0f} s. Tables: {res['xlsx']}")


if __name__ == "__main__":
    sys.exit(main())
