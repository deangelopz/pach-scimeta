"""Write the review as an editable Word manuscript.

Every number in the prose comes from the same objects as the tables and is
recorded in `facts`, so the report can be checked against the tables.
Sections that need the author's own knowledge (background, comparison with
earlier work, implications) are left as highlighted prompts, never invented.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from . import figstyle, gaps as G, plots_meta, project as PJ
from .pipeline import VERSION

# ------------------------------------------------------------- references
REFS = {
    "page2021": ("Page et al., 2021", "Page, M. J., McKenzie, J. E., Bossuyt, P. M., Boutron, I., Hoffmann, T. C., Mulrow, C. D., Shamseer, L., Tetzlaff, J. M., Akl, E. A., Brennan, S. E., Chou, R., Glanville, J., Grimshaw, J. M., Hróbjartsson, A., Lalu, M. M., Li, T., Loder, E. W., Mayo-Wilson, E., McDonald, S., … Moher, D. (2021). The PRISMA 2020 statement: An updated guideline for reporting systematic reviews. |BMJ, 372|, n71. https://doi.org/10.1136/bmj.n71"),
    "cheung2005": ("Cheung & Chan, 2005", "Cheung, M. W.-L., & Chan, W. (2005). Meta-analytic structural equation modeling: A two-stage approach. |Psychological Methods, 10|(1), 40–64. https://doi.org/10.1037/1082-989X.10.1.40"),
    "cheung2015": ("Cheung, 2015", "Cheung, M. W.-L. (2015). metaSEM: An R package for meta-analysis using structural equation modeling. |Frontiers in Psychology, 5|, 1521. https://doi.org/10.3389/fpsyg.2014.01521"),
    "viechtbauer2010": ("Viechtbauer, 2010", "Viechtbauer, W. (2010). Conducting meta-analyses in R with the metafor package. |Journal of Statistical Software, 36|(3), 1–48. https://doi.org/10.18637/jss.v036.i03"),
    "borenstein2009": ("Borenstein et al., 2009", "Borenstein, M., Hedges, L. V., Higgins, J. P. T., & Rothstein, H. R. (2009). |Introduction to meta-analysis|. Wiley. https://doi.org/10.1002/9780470743386"),
    "higgins2002": ("Higgins & Thompson, 2002", "Higgins, J. P. T., & Thompson, S. G. (2002). Quantifying heterogeneity in a meta-analysis. |Statistics in Medicine, 21|(11), 1539–1558. https://doi.org/10.1002/sim.1186"),
    "egger1997": ("Egger et al., 1997", "Egger, M., Davey Smith, G., Schneider, M., & Minder, C. (1997). Bias in meta-analysis detected by a simple, graphical test. |BMJ, 315|(7109), 629–634. https://doi.org/10.1136/bmj.315.7109.629"),
    "duval2000": ("Duval & Tweedie, 2000", "Duval, S., & Tweedie, R. (2000). Trim and fill: A simple funnel-plot-based method of testing and adjusting for publication bias in meta-analysis. |Biometrics, 56|(2), 455–463. https://doi.org/10.1111/j.0006-341X.2000.00455.x"),
    "rosenthal1979": ("Rosenthal, 1979", "Rosenthal, R. (1979). The file drawer problem and tolerance for null results. |Psychological Bulletin, 86|(3), 638–641. https://doi.org/10.1037/0033-2909.86.3.638"),
    "hu1999": ("Hu & Bentler, 1999", "Hu, L., & Bentler, P. M. (1999). Cutoff criteria for fit indexes in covariance structure analysis: Conventional criteria versus new alternatives. |Structural Equation Modeling, 6|(1), 1–55. https://doi.org/10.1080/10705519909540118"),
    "olkin1976": ("Olkin & Siotani, 1976", "Olkin, I., & Siotani, M. (1976). Asymptotic distribution of functions of a correlation matrix. In S. Ikeda (Ed.), |Essays in probability and statistics| (pp. 235–251). Shinko Tsusho."),
    "becker1992": ("Becker, 1992", "Becker, B. J. (1992). Using results from replicated studies to estimate linear models. |Journal of Educational Statistics, 17|(4), 341–362. https://doi.org/10.3102/10769986017004341"),
    "preacher2012": ("Preacher & Selig, 2012", "Preacher, K. J., & Selig, J. P. (2012). Advantages of Monte Carlo confidence intervals for indirect effects. |Communication Methods and Measures, 6|(2), 77–98. https://doi.org/10.1080/19312458.2012.679848"),
    "vaneck2009": ("van Eck & Waltman, 2009", "van Eck, N. J., & Waltman, L. (2009). How to normalize cooccurrence data? An analysis of some well-known similarity measures. |Journal of the American Society for Information Science and Technology, 60|(8), 1635–1651. https://doi.org/10.1002/asi.21075"),
    "vaneck2010": ("van Eck & Waltman, 2010", "van Eck, N. J., & Waltman, L. (2010). Software survey: VOSviewer, a computer program for bibliometric mapping. |Scientometrics, 84|(2), 523–538. https://doi.org/10.1007/s11192-009-0146-3"),
    "blondel2008": ("Blondel et al., 2008", "Blondel, V. D., Guillaume, J.-L., Lambiotte, R., & Lefebvre, E. (2008). Fast unfolding of communities in large networks. |Journal of Statistical Mechanics: Theory and Experiment, 2008|(10), P10008. https://doi.org/10.1088/1742-5468/2008/10/P10008"),
    "callon1991": ("Callon et al., 1991", "Callon, M., Courtial, J. P., & Laville, F. (1991). Co-word analysis as a tool for describing the network of interactions between basic and technological research: The case of polymer chemistry. |Scientometrics, 22|(1), 155–205. https://doi.org/10.1007/BF02019280"),
    "cobo2011": ("Cobo et al., 2011", "Cobo, M. J., López-Herrera, A. G., Herrera-Viedma, E., & Herrera, F. (2011). An approach for detecting, quantifying, and visualizing the evolution of a research field: A practical application to the Fuzzy Sets Theory field. |Journal of Informetrics, 5|(1), 146–166. https://doi.org/10.1016/j.joi.2010.10.002"),
    "aria2017": ("Aria & Cuccurullo, 2017", "Aria, M., & Cuccurullo, C. (2017). bibliometrix: An R-tool for comprehensive science mapping analysis. |Journal of Informetrics, 11|(4), 959–975. https://doi.org/10.1016/j.joi.2017.08.007"),
    "hirsch2005": ("Hirsch, 2005", "Hirsch, J. E. (2005). An index to quantify an individual's scientific research output. |Proceedings of the National Academy of Sciences, 102|(46), 16569–16572. https://doi.org/10.1073/pnas.0507655102"),
    "bradford1934": ("Bradford, 1934", "Bradford, S. C. (1934). Sources of information on specific subjects. |Engineering, 137|, 85–86."),
    "lotka1926": ("Lotka, 1926", "Lotka, A. J. (1926). The frequency distribution of scientific productivity. |Journal of the Washington Academy of Sciences, 16|(12), 317–323."),
    "cohen1960": ("Cohen, 1960", "Cohen, J. (1960). A coefficient of agreement for nominal scales. |Educational and Psychological Measurement, 20|(1), 37–46. https://doi.org/10.1177/001316446002000104"),
    "harzing2007": ("Harzing, 2007", "Harzing, A. W. (2007). |Publish or Perish| [Computer software]. https://harzing.com/resources/publish-or-perish"),
    "denyer2009": ("Denyer & Tranfield, 2009", "Denyer, D., & Tranfield, D. (2009). Producing a systematic review. In D. A. Buchanan & A. Bryman (Eds.), |The Sage handbook of organizational research methods| (pp. 671–689). Sage."),
}
FRAMEWORKS = {"CIMO": ("Context, Intervention, Mechanism and Outcome", "denyer2009"),
              "PICO": ("Population, Intervention, Comparison and Outcome", None),
              "PEO": ("Population, Exposure and Outcome", None),
              "SPIDER": ("Sample, Phenomenon of Interest, Design, Evaluation and Research type", None)}


# ------------------------------------------------------------- formatting
def r2s(x, d=2):
    """APA style: no leading zero for values bounded by 1 (r, beta, p)."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    s = f"{x:.{d}f}"
    return s.replace("0.", ".", 1) if -1 < x < 1 else s


WORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]


def W(n):
    """A number at the start of a sentence, in words where APA style asks for it."""
    n = int(n)
    return WORDS[n] if 0 <= n < len(WORDS) else f"{n:,}"


def cap(x):
    x = str(x)
    return x[:1].upper() + x[1:]


def p2s(p):
    return "< .001" if p < .001 else "= " + r2s(p, 3)


def num(x, d=0):
    return f"{x:,.{d}f}"


class Report:
    def __init__(self, proj, template=None):
        self.doc = Document(template) if template else Document()
        self.proj = proj
        self.t_no = 0
        self.f_no = 0
        self.cited = []
        self.facts = {}
        self.placeholders = 0
        self._setup()

    # ---- document set-up
    def _setup(self):
        d = self.doc
        for s in d.sections:
            s.page_height, s.page_width = Mm(297), Mm(210)
            s.left_margin = s.right_margin = Mm(20)
            s.top_margin = s.bottom_margin = Mm(25)
        st = d.styles["Normal"]
        st.font.name = "Times New Roman"
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        st.font.size = Pt(12)
        st.paragraph_format.line_spacing = 1.5
        st.paragraph_format.space_after = Pt(6)
        for lvl, size in ((1, 14), (2, 12), (3, 12)):
            h = d.styles[f"Heading {lvl}"]
            h.font.name = "Times New Roman"
            h.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.italic = lvl == 3
            h.font.color.rgb = None
            h.paragraph_format.space_before = Pt(12)
            h.paragraph_format.space_after = Pt(6)
        # page numbers in the footer
        p = d.sections[0].footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._field(p, "PAGE")

    def _field(self, paragraph, code):
        r = paragraph.add_run()
        for tag, text in (("begin", None), (None, code), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = text
            r._r.append(el)

    # ---- writing helpers
    def cite(self, *keys):
        out = []
        for k in keys:
            if k not in self.cited:
                self.cited.append(k)
            out.append(REFS[k][0])
        return "(" + "; ".join(out) + ")"

    def fact(self, key, text):
        self.facts[key] = text
        return text

    def h(self, text, level=1):
        return self.doc.add_heading(text, level)

    def p(self, text="", bold_lead=None, align=None, size=None, italic=False):
        para = self.doc.add_paragraph()
        if bold_lead:
            para.add_run(bold_lead).bold = True
        self._runs(para, text, size=size, italic=italic)
        if align == "center":
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align is None:
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        return para

    def _runs(self, para, text, size=None, italic=False):
        """Text with *italic* and [[placeholder]] markup."""
        for part in re.split(r"(\[\[.*?\]\]|\*[^*]+\*)", text):
            if not part:
                continue
            if part.startswith("[[") and part.endswith("]]"):
                r = para.add_run("[Author: " + part[2:-2] + "]")
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
                self.placeholders += 1
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                r = para.add_run(part[1:-1])
                r.italic = True
            else:
                r = para.add_run(part)
                r.italic = italic
            if size:
                r.font.size = Pt(size)

    def todo(self, text):
        return self.p(f"[[{text}]]")

    def items(self, rows, style="List Number"):
        for t in rows:
            para = self.doc.add_paragraph(style=style)
            self._runs(para, t)
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    def table(self, df, title, note=None, fmt=None, widths=None, font=10):
        """'Table N' on its own line, the title directly below, then a three-line table."""
        self.t_no += 1
        n = self.t_no
        a = self.doc.add_paragraph()
        a.add_run(f"Table {n}").bold = True
        a.paragraph_format.space_after = Pt(0)
        a.paragraph_format.keep_with_next = True
        b = self.doc.add_paragraph()
        b.add_run(title).italic = True
        b.paragraph_format.keep_with_next = True
        fmt = fmt or {}
        t = self.doc.add_table(rows=1, cols=len(df.columns))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for j, c in enumerate(df.columns):
            cell = t.rows[0].cells[j]
            cell.text = ""
            run = cell.paragraphs[0].add_run(str(c))
            run.bold = True
            run.font.size = Pt(font)
        for _, row in df.iterrows():
            cells = t.add_row().cells
            for j, c in enumerate(df.columns):
                v = row[c]
                if c in fmt and v is not None and not (isinstance(v, float) and math.isnan(v)) and v != "":
                    s = fmt[c](v)
                elif isinstance(v, float):
                    s = "–" if math.isnan(v) else f"{v:.2f}"
                else:
                    s = str(v)
                    s = s[:1].upper() + s[1:] if s and not s.startswith(("http", "doi")) else s
                cells[j].text = ""
                r = cells[j].paragraphs[0].add_run(s)
                r.font.size = Pt(font)
        for row in t.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.paragraph_format.line_spacing = 1.0
                    para.paragraph_format.space_after = Pt(1)
                    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        self._three_line(t)
        if not widths:  # share 170 mm by how much text each column holds
            wts = []
            for c in df.columns:
                vals = [len(str(fmt[c](v)) if c in fmt and v == v and v != "" else str(v)) for v in df[c].tolist()]
                body = sorted(vals)[int(0.9 * (len(vals) - 1))] if vals else 4
                cells = [str(fmt[c](v)) if c in fmt and v == v and v != "" else str(v) for v in df[c].tolist()]
                longest_word = max([len(w) for w in str(c).split()] +
                                   [len(w) for x in cells for w in x.replace("< ", "<").split()] + [3])
                wts.append(max(min(45, max(5, body)), longest_word + 2))
            widths = [170 * w / sum(wts) for w in wts]
        else:
            widths = [170 * w / sum(widths) for w in widths]
        t.autofit = False
        tblPr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblPr.append(lay)
        for j, w in enumerate(widths):
            t.columns[j].width = Mm(w)
            for row in t.rows:
                row.cells[j].width = Mm(w)
        if note:
            q = self.doc.add_paragraph()
            self._runs(q, "Note. " + note, size=10)
            q.paragraph_format.line_spacing = 1.0
        else:
            self.doc.add_paragraph().paragraph_format.space_after = Pt(2)
        return n

    def _three_line(self, t):
        def border(cell, **edges):
            tcPr = cell._tc.get_or_add_tcPr()
            b = OxmlElement("w:tcBorders")
            for edge, val in edges.items():
                el = OxmlElement(f"w:{edge}")
                el.set(qn("w:val"), "single" if val else "nil")
                el.set(qn("w:sz"), str(val or 0))
                el.set(qn("w:color"), "000000")
                b.append(el)
            tcPr.append(b)
        last = len(t.rows) - 1
        for i, row in enumerate(t.rows):
            for cell in row.cells:
                border(cell, top=12 if i == 0 else 0, bottom=8 if i == 0 else (12 if i == last else 0),
                       left=0, right=0)

    def figure(self, path, caption, width_mm=None):
        self.f_no += 1
        from PIL import Image
        if width_mm is None:
            with Image.open(path) as im:
                width_mm = im.size[0] / 600 * 25.4
        width_mm = min(width_mm, 170)
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.add_run().add_picture(path, width=Mm(width_mm))
        c = self.doc.add_paragraph()
        c.add_run(f"Figure {self.f_no}. ").bold = True
        self._runs(c, caption)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.line_spacing = 1.0
        return self.f_no

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# -------------------------------------------------------------- the report
def _load(folder, name):
    p = os.path.join(folder, name)
    return pd.read_excel(p, sheet_name=None) if os.path.exists(p) else {}


def read_tables(xlsx):
    out = {}
    if not os.path.exists(xlsx):
        return out
    xl = pd.ExcelFile(xlsx)
    for s in xl.sheet_names:
        if s == "Contents":
            continue
        head = pd.read_excel(xl, s, header=None, nrows=2)
        title = str(head.iloc[1, 0])
        out[title] = pd.read_excel(xl, s, header=2)
    return out


def apa_record(rec):
    """APA 7 reference for a cleaned record (authors as 'SURNAME IN')."""
    aus = [a for a in str(rec.get("Authors", "")).split("; ") if a and a != "nan"]

    def one(a):
        parts = a.rsplit(" ", 1)
        if len(parts) == 2 and parts[1].isalpha() and parts[1].isupper() and len(parts[1]) <= 4:
            return f"{parts[0].title()}, {' '.join(ch + '.' for ch in parts[1])}"
        return a.title()
    names = [one(a) for a in aus]
    if len(names) == 0:
        au = "Anonymous"
    elif len(names) == 1:
        au = names[0]
    elif len(names) <= 20:
        au = ", ".join(names[:-1]) + ", & " + names[-1]
    else:
        au = ", ".join(names[:19]) + ", … " + names[-1]
    title = str(rec.get("Title", "")).rstrip(".")
    src = str(rec.get("Source", "") or "")
    doi = rec.get("DOI")
    s = f"{au} ({int(rec['Year']) if not pd.isna(rec.get('Year')) else 'n.d.'}). {title}. |{src}|."
    if isinstance(doi, str) and doi:
        s += f" https://doi.org/{doi}"
    return s


def build(project_xlsx, sciento_dir, meta_dir, out_path, template=None, extraction_xlsx=None):
    proj = PJ.load(project_xlsx)
    R = proj["review"]
    rp = Report(proj, template)
    st = read_tables(os.path.join(sciento_dir, "scientometric_tables.xlsx"))
    mt = read_tables(os.path.join(meta_dir, "meta_analysis_tables.xlsx")) if meta_dir else {}
    plog = json.load(open(os.path.join(sciento_dir, "project_log.json")))
    mlog = json.load(open(os.path.join(meta_dir, "meta_log.json"))) if meta_dir else None
    recs = pd.read_excel(os.path.join(sciento_dir, "cleaned_records.xlsx"))
    names = (mlog or {}).get("names", {})
    nm = lambda c: G.lc(names.get(c, c))
    sfig = lambda n: os.path.join(sciento_dir, "figures", n + ".png")
    mfig = lambda n: os.path.join(meta_dir, "figures", n + ".png")
    gen_dir = os.path.join(os.path.dirname(os.path.abspath(out_path)), "report_figures")
    topic = R.get("Topic") or "the topic"
    s2 = mlog.get("stage2") if mlog else None
    s1 = mlog.get("stage1") if mlog else None
    prisma = mlog.get("prisma") if mlog else None

    # ------------------------------------------- numbers used throughout
    ov = st["Main information"].set_index("Indicator")["Value"]
    n_docs = int(ov["Documents"])
    span = str(ov["Timespan"])
    y0, y1 = span.split("–")
    cagr = float(ov["Annual growth rate (%)"])
    n_src = int(ov["Sources (journals, books, etc.)"])
    tot_cit = int(ov["Total citations"])
    mean_cit = float(ov["Average citations per document"])
    n_auth = int(ov["Authors"])
    coauth = float(ov["Co-authors per document"])
    intl = float(ov["International co-authorship (%)"])
    files = st["Files imported"]
    dbs = list(dict.fromkeys(files["Database"]))
    identified = int(files["Records"].sum())
    log = {s["step"]: s for s in plog["log"]}
    dup = int(log.get("Duplicates removed", {}).get("count", 0))
    rev_pairs = int(log.get("Pairs sent for manual review", {}).get("count", 0))
    excluded_kw = plog["settings"].get("keywords_excluded", [])
    sources = st["Most relevant sources"]
    countries = st["Countries (corresponding author)"]
    authors = st["Most productive authors"]
    brad = st["Bradford's law"]
    core = int((brad["Zone"].astype(str).str.startswith("Zone 1")).sum())
    nets = st.get("Network summary", pd.DataFrame())
    tm = st.get("Thematic map", pd.DataFrame())
    kclusters = st.get("Keyword co-occurrence - clusters", pd.DataFrame())
    objectives = proj["objectives"]
    k_meta = int(mlog["k"]) if mlog else 0
    N_meta = int(s1["N"]) if s1 else 0

    # ------------------------------------------- gaps
    studies_info = mt.get("Studies included")
    gap_df = G.identify(st, mlog, studies_info, recs, names)
    gm = None
    if extraction_xlsx and mlog:
        from . import extraction as X
        entries, info, _ = X.read_extraction(extraction_xlsx, mlog["settings"].get("accept_unchecked", False))
        gm = G.gap_matrix(entries, info, mlog["variables"])

    # ------------------------------------------- generated figures
    os.makedirs(gen_dir, exist_ok=True)
    fw = {
        "planning": [f"Review framework ({R.get('Framework', 'CIMO')}), aim, {len(objectives)} objectives and research questions",
                     "Search strings, eligibility criteria and quality checklist fixed before searching"],
        "searching": [f"{', '.join(dbs)}", f"{identified:,} records identified; {dup:,} duplicates removed; "
                                            f"{n_docs:,} unique records"],
        "screening": ([f"Title and abstract: {prisma['screened']:,} records screened, {prisma['excluded_screening']:,} excluded",
                       f"Full text: {prisma['assessed']:,} reports assessed, {prisma['included']:,} studies included (PRISMA 2020)"]
                      if prisma else ["Title and abstract, then full-text screening (PRISMA 2020)"]),
        "extraction": [f"Sample sizes and correlation matrices from {k_meta} studies, each value checked against the source",
                       "Constructs mapped to a common codebook; quality appraised"],
        "analysis": [f"Scientometric analysis of {n_docs:,} records: performance analysis and science mapping",
                     f"Random-effects meta-analysis and TSSEM (k = {k_meta}, N = {N_meta:,})",
                     "Evidence-based research gaps and future research agenda"],
    }
    figstyle.save_figure(plots_meta.framework(fw), gen_dir, "fig_framework", formats=("png", "pdf"))
    if gm is not None and len(gm):
        figstyle.save_figure(plots_meta.gap_matrix(gm, names), gen_dir, "fig_gap_matrix", formats=("png", "pdf"))
    gfig = lambda n: os.path.join(gen_dir, n + ".png")

    # =============================================== title page
    d = rp.doc
    t = d.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = t.add_run(R.get("Title") or "[Title]")
    tr.bold = True
    tr.font.size = Pt(16)
    au = proj["authors"]
    au = au[au["Name"].astype(str).str.strip() != ""] if len(au) else au
    if len(au):
        affs = list(dict.fromkeys(", ".join(x for x in (r["Department"], r["Institution"], r["City and country"]) if str(x).strip())
                                  for _, r in au.iterrows()))
        line = d.add_paragraph()
        line.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for i, (_, a) in enumerate(au.iterrows()):
            aff = ", ".join(x for x in (a["Department"], a["Institution"], a["City and country"]) if str(x).strip())
            line.add_run(("" if i == 0 else ", ") + str(a["Name"]))
            sup = line.add_run(str(affs.index(aff) + 1) + ("*" if str(a["Corresponding"]).lower() == "yes" else ""))
            sup.font.superscript = True
        for i, aff in enumerate(affs, 1):
            q = d.add_paragraph()
            q.alignment = WD_ALIGN_PARAGRAPH.CENTER
            q.add_run(f"{i} ").font.superscript = True
            q.add_run(aff).italic = True
        corr = au[au["Corresponding"].astype(str).str.lower() == "yes"]
        if len(corr):
            c0 = corr.iloc[0]
            rp.p(f"*Corresponding author: {c0['Name']} ({c0['Email']})", align="center", size=11)
    else:
        rp.todo("authors, affiliations and the corresponding author's email")

    # =============================================== abstract
    rp.h("Abstract", 1)
    top_country = countries.iloc[0]["Country"] if len(countries) else ""
    top_source = sources.iloc[0]["Source"] if len(sources) else ""
    motor = tm[tm["Quadrant"] == "Motor themes"]["Theme"].tolist() if len(tm) else []
    fit_word = ""
    if s2:
        good = s2["rmsea"] <= .06 and s2["cfi"] >= .95 and s2["srmr"] <= .08
        ok = s2["rmsea"] <= .08 and s2["cfi"] >= .90 and s2["srmr"] <= .10
        fit_word = "fitted the pooled data well" if good else "fitted the pooled data acceptably" if ok else "did not fit the pooled data well"
        paths = [e for e in s2["estimates"] if e["Type"] == "Path"]
        sig = [e for e in paths if e["p"] < .05]
        strongest = max(paths, key=lambda e: abs(e["Estimate"]))
        so, sp = [nm(x.strip()) for x in strongest["Parameter"].split("<-")]
    abs_parts = {
        "Purpose": f"This review maps research on {topic} and pools the quantitative evidence on "
                   f"{R.get('Constructs phrase') or 'the relationships among the main constructs'}.",
        "Design/methodology/approach": (
            f"Records were retrieved from {_join(dbs)} ({rp.fact('identified', f'{identified:,}')} records; "
            f"{rp.fact('n_docs', f'{n_docs:,}')} after duplicates were removed). Performance analysis and science "
            f"mapping were applied to the full set. After screening to PRISMA 2020, "
            + (f"{rp.fact('k_meta', str(k_meta))} studies that reported correlation matrices "
               f"(N = {rp.fact('N_meta', f'{N_meta:,}')}) were pooled by random-effects meta-analysis and two-stage "
               f"structural equation modelling (TSSEM)." if mlog else "the eligible studies were reviewed.")),
        "Findings": (
            f"Output grew by {rp.fact('cagr', f'{cagr:.1f}')}% a year between {y0} and {y1}. "
            f"{top_country} led on output and *{top_source}* published the most documents. "
            + (f"Keyword mapping produced {len(tm)} thematic clusters"
               + (f", with {'; '.join(G.theme(m) for m in motor)} as the motor theme{'s' if len(motor) > 1 else ''}. " if motor else ". ")
               if len(tm) else "")
            + (f"The hypothesised model {fit_word} (χ²({s2['df']}) = {s2['chi2']:.2f}, RMSEA = {s2['rmsea']:.3f}, "
               f"CFI = {s2['cfi']:.3f}, SRMR = {s2['srmr']:.3f}). "
               + (f"All {len(paths)} paths were significant" if len(sig) == len(paths) else
                  f"{W(len(sig))} of the {len(paths)} paths were significant")
               + f"; the strongest ran from {sp} to {so} (β = {r2s(strongest['Estimate'])})." if s2 else "")),
        "Originality/value": (
            f"The study joins a map of the field with a meta-analytic test of its central model, and identifies "
            f"{len(gap_df)} research gaps, each tied to evidence in the data, with questions for future work. "
            f"[[check that this statement of originality is accurate for your field]]"),
    }
    if str(R.get("Abstract style", "structured")).lower().startswith("struct"):
        for k_, v in abs_parts.items():
            rp.p(v, bold_lead=k_ + ": ")
    else:
        rp.p(" ".join(v for v in abs_parts.values()))
    kw = R.get("Keywords") or ""
    rp.p(kw.replace(";", ";"), bold_lead="Keywords: ")
    rp.page_break()

    # =============================================== 1 Introduction
    rp.h("1. Introduction", 1)
    if R.get("Background (optional)"):
        rp.p(R["Background (optional)"])
    else:
        rp.todo("two or three paragraphs on the problem, why it matters to construction practice, and what is "
                "already known. Cite the key studies here.")
    rp.todo("one paragraph on earlier reviews of this topic, what they covered and what they left out; "
            "this is the case for the present review.")
    aim = str(R.get("Aim") or "").strip().rstrip(".")
    aim = aim[0].lower() + aim[1:] if aim[:3] in ("To ", "to ") else aim
    rp.p(f"The aim of this study is {aim}." if aim else "[[state the aim in one sentence]]")
    if len(objectives):
        rp.p("The following objectives were set to achieve this aim:")
        rp.items([f"to {str(o['Objective']).strip().rstrip('.')[3:] if str(o['Objective']).lower().startswith('to ') else str(o['Objective']).strip().rstrip('.')}"
                  + (";" if i < len(objectives) - 1 else ".") for i, (_, o) in enumerate(objectives.iterrows())])
        rqs = [q for q in objectives["Research question"] if str(q).strip()]
        if rqs:
            rp.p("These objectives lead to the following research questions:")
            for i, q in enumerate(rqs, 1):
                rp.p(f"RQ{i}: {q}", align="left")
    rp.p("Section 2 describes how the literature was searched, screened and analysed. Section 3 reports the "
         "results, objective by objective, and Section 4 discusses them. Section 5 sets out the research gaps and "
         "an agenda for future work, Section 6 covers the implications and limitations, and Section 7 concludes.")

    # =============================================== 2 Methodology
    rp.h("2. Research methodology", 1)
    rp.h("2.1 Research design", 2)
    rp.p("The study combined three methods: a scientometric analysis of the field, a systematic review of the "
         "empirical studies within it, and meta-analytic structural equation modelling (MASEM) of the correlations "
         f"those studies report. The review was conducted and reported in line with the PRISMA 2020 statement "
         f"{rp.cite('page2021')}. Figure 1 shows the five stages and the number of records carried through each.")
    reg = str(R.get("Protocol registration") or "").strip()
    rp.p(f"The review protocol was registered in advance ({reg})." if reg else
         "[[state whether a protocol was registered in advance, for example on OSF, and give its DOI; if not, say so]]")
    rp.figure(gfig("fig_framework"), "Methodological framework of the review.")

    rp.h("2.2 Review framework and research questions", 2)
    fwk = str(R.get("Framework") or "CIMO").upper()
    expl, fref = FRAMEWORKS.get(fwk, (fwk, None))
    rp.p(f"The review questions were framed with the {fwk} framework ({expl})"
         + (f" {rp.cite(fref)}" if fref else "") + ". Table 1 gives the elements used here; they also defined "
         "the eligibility criteria in Section 2.4.")
    rows = [(k_.split(": ")[1], R.get(k_, "")) for k_ in REVIEW_ELEMENTS if str(R.get(k_, "")).strip()]
    if rows:
        rp.table(pd.DataFrame(rows, columns=["Element", "Description in this review"]),
                 f"Review framework ({fwk})", widths=[45, 125])

    rp.h("2.3 Data sources and search strategy", 2)
    ds = R.get("Date of search") or "[[date of search]]"
    yrs = R.get("Years searched") or f"{y0} to {y1}"
    main = [x for x in dbs if x in ("Scopus", "Web of Science")]
    extra = [x for x in dbs if x not in ("Scopus", "Web of Science")]
    txt = (f"{_join(dbs)} {'were' if len(dbs) > 1 else 'was'} searched on {ds}, covering {yrs}. ")
    if main:
        txt += (f"{_join(main)} {'were' if len(main) > 1 else 'was'} the main source{'s' if len(main) > 1 else ''}, "
                "because full records with cited references can be exported from them. ")
    if "Dimensions" in extra:
        txt += "Dimensions widened the coverage of journals and regions. "
    if "Google Scholar" in extra:
        txt += (f"Google Scholar, searched through Publish or Perish {rp.cite('harzing2007')}, was used to find "
                "documents the indexed databases miss; it supplies no keywords, affiliations or references, so its "
                "records count towards output but not towards the science maps. ")
    txt += "Table 2 gives the search string, fields and filters for each database, with the number of records returned."
    rp.p(txt)
    srch = proj["search"]
    if len(srch):
        recs_by = files.groupby("Database")["Records"].sum().to_dict()
        srch = srch.copy()
        srch["Records"] = [recs_by.get(_dbname(d_), "") for d_ in srch["Database"]]
        srch = srch[srch["Search string"].astype(str).str.strip() != ""]
        if len(srch):
            rp.table(srch[["Database", "Search string", "Fields searched", "Filters", "Records"]],
                     "Search strings and records retrieved", widths=[28, 82, 22, 22, 16], font=9)

    rp.h("2.4 Eligibility criteria", 2)
    el = proj["eligibility"]
    el = el[el["Criterion"].astype(str).str.strip() != ""] if len(el) else el
    if len(el):
        rp.p(f"Studies were included only if they met all the inclusion criteria in Table {rp.t_no + 1} and none of "
             "the exclusion criteria. Each criterion follows from the review framework or from what MASEM needs: "
             "a study can enter the pooled model only if it reports the correlations among the constructs.")
        rp.table(el[["Type", "Criterion", "Reason"]], "Eligibility criteria", widths=[22, 74, 74])
    else:
        rp.todo("list the inclusion and exclusion criteria, with the reason for each")

    rp.h("2.5 Study selection", 2)
    sel = (f"Records from all databases were merged, and duplicates were removed first by DOI and then by matching "
           f"title, year and first author. This removed {rp.fact('dup', f'{dup:,}')} duplicates; "
           f"{rev_pairs} borderline pairs were kept apart and checked by hand. ")
    if prisma:
        sel += (f"The remaining {prisma['screened']:,} records were screened on title and abstract, after which "
                f"{prisma['sought']:,} reports were sought in full and {prisma['assessed']:,} were assessed for "
                f"eligibility. ")
        kta, kft = prisma.get("kappa_title_abstract"), prisma.get("kappa_full_text")
        if kta and kta[0] is not None:
            sel += (f"{W(int(R.get('Reviewers') or 2))} reviewers screened independently; agreement was "
                    f"κ = {r2s(kta[0])} at title and abstract")
            sel += f" and κ = {r2s(kft[0])} at full text" if kft and kft[0] is not None else ""
            sel += f" {rp.cite('cohen1960')}. "
        sel += f"Figure 2 shows the flow of records through the review."
    rp.p(sel)
    rp.todo("describe how disagreements between reviewers were resolved")
    if prisma:
        rp.figure(mfig("fig_prisma_2020"), "PRISMA 2020 flow diagram of the study selection.")

    rp.h("2.6 Data extraction", 2)
    unchecked = mlog and mlog["settings"].get("accept_unchecked")
    rp.p("For each included study, the sample size, the correlation matrix among the measured constructs, the SEM "
         "method, the country and the sector were recorded in a structured extraction workbook. The software first "
         "suggested each value from the PDF or Word file, quoting the page it came from; the reviewers then checked "
         "every value against the source table and corrected any misreading. "
         + ("Only checked values entered the analysis." if not unchecked else
            "[[some values were analysed before they were checked; these results are provisional and the "
            "analysis must be rerun once every value has been checked]]"))
    rp.p("Because studies name the same construct in different ways, each measured variable was mapped to a common "
         "construct through the codebook in Appendix B. Where one study reported more than one measure of a "
         "construct, their correlations with the other constructs were averaged.")

    rp.h("2.7 Quality appraisal", 2)
    ql = proj["quality"]
    if len(ql):
        rp.p(f"The methodological quality of each included study was appraised against the {len(ql)}-item checklist "
             f"in Table {rp.t_no + 1}. Each item was scored from 0 to 2.")
        rp.table(ql, "Quality appraisal checklist", widths=[14, 120, 36])
    rp.todo("state how the quality scores were used, for example as a moderator or in a sensitivity analysis "
            "that leaves out low-quality studies")

    rp.h("2.8 Scientometric analysis", 2)
    th_kw = nets[nets["Network"] == "Keyword co-occurrence"]["Threshold (minimum)"] if len(nets) else []
    th_kw = int(th_kw.iloc[0]) if len(th_kw) else 2
    rp.p(f"Performance analysis described the field's output and impact: annual production and its growth rate, "
         f"the most productive authors, sources, institutions and countries, citation counts and the h-, g- and "
         f"m-indices {rp.cite('hirsch2005')}. Bradford's law was used to find the core journals "
         f"{rp.cite('bradford1934')} and Lotka's law to describe author productivity {rp.cite('lotka1926')}. "
         f"Countries were credited through the corresponding author, and publications were split into single-country "
         f"and multiple-country papers.")
    rp.p(f"Science mapping covered keyword co-occurrence, co-authorship among authors and countries, co-citation of "
         f"references and bibliographic coupling of documents. Items had to occur at least {th_kw} times to enter the "
         f"keyword map. Links were normalised by association strength {rp.cite('vaneck2009')} and clusters were found "
         f"with the Louvain method {rp.cite('blondel2008')}. "
         + (f"The term{'s' if len(excluded_kw) > 1 else ''} {_join([chr(39) + k + chr(39) for k in excluded_kw])} "
            f"{'were' if len(excluded_kw) > 1 else 'was'} left out of the maps, because "
            f"{'they appear' if len(excluded_kw) > 1 else 'it appears'} in most documents and would link to "
            f"everything else. " if excluded_kw else "")
         + f"The keyword clusters were placed on a thematic map by Callon centrality and density "
           f"{rp.cite('callon1991', 'cobo2011')}, which sorts themes into motor, niche, basic and emerging or "
           f"declining themes. The network files were also exported in VOSviewer format {rp.cite('vaneck2010')} so "
           f"that the maps can be inspected and redrawn.")

    if mlog:
        rp.h("2.9 Meta-analysis and MASEM", 2)
        rp.p(f"Correlations were analysed as Fisher's z with sampling variance 1/(n − 3) and transformed back to r for "
             f"reporting {rp.cite('borenstein2009')}. Each correlation was pooled with a random-effects model "
             f"estimated by restricted maximum likelihood {rp.cite('viechtbauer2010')}. Heterogeneity was assessed "
             f"with Q, τ² and I² {rp.cite('higgins2002')}, and a 95% prediction interval shows the range in which the "
             f"correlation of a new study would be expected to fall. Publication bias was examined with funnel plots, "
             f"Egger's regression test {rp.cite('egger1997')}, the trim-and-fill method {rp.cite('duval2000')} and "
             f"the fail-safe N {rp.cite('rosenthal1979')}. A leave-one-out analysis tested whether any single study "
             f"drove a pooled estimate.")
        st1 = mlog["settings"]["stage1"]
        est = mlog["settings"]["estimator"]
        rp.p(f"The structural model was tested by TSSEM {rp.cite('cheung2005', 'cheung2015')}. In the first stage, "
             + ("the correlation matrices were pooled with a random-effects model, with a diagonal between-study "
                f"variance matrix estimated by {'maximum likelihood' if est == 'ML' else 'restricted maximum likelihood'}. "
                if st1 == "REM" else
                f"the correlation matrices were pooled with a fixed-effects generalised least squares model {rp.cite('becker1992')}. ")
             + f"Studies that reported only some of the correlations contributed what they had. Sampling covariances "
               f"of the correlations were computed from the sample-size-weighted mean correlations "
               f"{rp.cite('olkin1976')}. In the second stage, the hypothesised path model was fitted to the pooled "
               f"matrix by weighted least squares, with the inverse of its sampling covariance matrix as the weight. "
               f"Model fit was judged against the usual cut-offs: RMSEA ≤ .06, CFI ≥ .95 and SRMR ≤ .08 "
               f"{rp.cite('hu1999')}. Indirect effects were tested with Monte Carlo 95% confidence intervals "
               f"{rp.cite('preacher2012')}.")

    rp.h(f"2.{10 if mlog else 9} Synthesis and identification of research gaps", 2)
    rp.p("The results were synthesised objective by objective. Research gaps were then identified by explicit rules "
         "applied to the evidence: themes in the emerging or niche quadrants of the thematic map, keywords whose share "
         "of recent documents had at least doubled, regions with less than a tenth of the output, correlations reported "
         "by fewer than three studies, relationships with I² of 75% or more or a prediction interval that crosses "
         "zero, paths not supported by the pooled model, outcomes with little explained variance, and moderators "
         "that the included studies did not report. Each gap is listed with the evidence behind it.")

    rp.h(f"2.{11 if mlog else 10} Software and reproducibility", 2)
    rp.p(f"All analyses were run in PACH SciMeta {VERSION}. "
         + ("Its meta-analytic routines reproduce the results of the metafor package for R, and an R script that "
            "repeats every univariate analysis and the TSSEM with metafor and metaSEM is supplied, with the data, as "
            "supplementary material. " if mlog else "")
         + "The cleaned bibliographic records, the network files and the extraction workbook are also supplied.")

    # =============================================== 3 Results
    rp.h("3. Results", 1)
    sec = 0
    for _, o in objectives.iterrows():
        a = o["Linked analysis"]
        sec += 1
        obj = str(o["Objective"]).strip().rstrip(".")
        rp.h(f"3.{sec} {HEADINGS.get(a, a)}", 2)
        rp.p(f"This section addresses Objective {int(o['No.'])}: {obj[0].lower() + obj[1:]}.")
        if a == "Performance analysis":
            _results_performance(rp, st, sfig, n_docs, y0, y1, cagr, n_src, tot_cit, mean_cit, n_auth, coauth, intl,
                                 sources, countries, authors, core)
        elif a == "Science mapping":
            _results_mapping(rp, st, sfig, nets, tm, kclusters)
        elif a == "Pooled correlations" and mlog:
            _results_pooled(rp, mt, mlog, mfig, nm)
        elif a == "MASEM" and mlog:
            _results_masem(rp, mt, mlog, mfig, nm, proj)
        elif a == "Research gaps":
            _results_gaps(rp, gap_df, gm, gfig)

    # =============================================== 4 Discussion
    rp.h("4. Discussion", 1)
    rp.p(f"The review set out to {aim[3:] if aim.startswith('to ') else aim}. The sections below take the main "
         f"findings in turn and set them against earlier work.")
    dsec = 0
    for _, o in objectives.iterrows():
        a = o["Linked analysis"]
        if a == "Research gaps":
            continue
        dsec += 1
        rp.h(f"4.{dsec} {DISCUSS.get(a, a)}", 2)
        if a == "Performance analysis":
            rp.p(f"Research on {topic} has grown quickly, at {cagr:.1f}% a year, and output is concentrated: "
                 f"{'a single core source' if core == 1 else W(core).lower() + ' core sources'} carried a third of all documents, and "
                 f"{_join(list(countries['Country'].head(3)))} produced most of the work.")
            rp.todo("explain what drives this growth and concentration, and compare with earlier bibliometric "
                    "reviews in construction")
        elif a == "Science mapping":
            if len(tm):
                bits = [f"{G.theme(r['Theme'])} ({r['Quadrant'].lower()[:-1]})" for _, r in tm.iterrows()]
                rp.p(f"The thematic map shows a field organised around {len(tm)} themes: {'; '.join(bits)}.")
            rp.todo("interpret the clusters: what each represents, how the themes relate, and how this structure "
                    "compares with earlier maps of the field")
        elif a == "Pooled correlations" and mlog:
            uni = pd.DataFrame(mlog["univariate"])
            uni = uni[uni["k"] >= 2] if "k" in uni else uni
            if len(uni):
                hi = uni.loc[uni["Pooled r"].abs().idxmax()]
                high_het = uni[uni["I2 (%)"] >= 75]
                rp.p(f"The strongest pooled relationship was between {nm(hi['Variable A'])} and "
                     f"{nm(hi['Variable B'])} (r = {r2s(hi['Pooled r'])}). "
                     + (f"{len(high_het)} of the {len(uni)} relationships showed high heterogeneity (I² ≥ 75%), "
                        "so a single pooled value describes them only loosely." if len(high_het) else
                        "Heterogeneity was moderate or low for every relationship, so the pooled values summarise the "
                        "evidence well."))
            rp.todo("compare these pooled correlations with the individual studies and earlier meta-analyses, and "
                    "explain any surprising values")
        elif a == "MASEM" and s2:
            hyps = _hypotheses(proj, s2, nm)
            for hcode, (stmt, e, ok) in hyps.items():
                rp.p(f"{hcode} ({stmt}) was {'supported' if ok else 'not supported'} "
                     f"(β = {r2s(e['Estimate'])}, 95% CI [{r2s(e['CI lower'])}, {r2s(e['CI upper'])}]).")
            rp.todo("for each hypothesis, explain why the effect has the size it has, drawing on theory and on the "
                    "construction setting, and compare with the primary studies")

    # =============================================== 5 Gaps and agenda
    rp.h("5. Research gaps and future research agenda", 1)
    if len(gap_df):
        hi = gap_df[gap_df["Priority"] == "High"]
        rp.p(f"The evidence points to {len(gap_df)} research gaps, {len(hi)} of them of high priority. Table "
             f"{rp.t_no + 1} lists each gap with the evidence behind it and a question that future studies could take up.")
        rp.table(gap_df[["No.", "Gap type", "Gap", "Future research question", "Priority"]],
                 "Research gaps and future research questions", widths=[10, 22, 60, 60, 16], font=9,
                 note="The evidence for each gap is given in Section 3.")
        rp.todo("turn the high-priority gaps into a short research agenda: which questions come first, which designs "
                "and settings would answer them, and who should do the work")
    else:
        rp.p("No gap met the rules in Section 2.10.")

    # =============================================== 6 Implications and limitations
    rp.h("6. Implications and limitations", 1)
    rp.h("6.1 Theoretical implications", 2)
    rp.todo("state what the pooled model adds to theory: which relationships are now established, which are doubtful, "
            "and what this means for the theories used in the primary studies")
    rp.h("6.2 Practical implications", 2)
    rp.todo("state what clients, contractors, consultants and policy makers should do differently in the light of the "
            "findings, with reference to the construction setting")
    rp.h("6.3 Limitations", 2)
    lim = [f"The search covered {_join(dbs)} and {R.get('Language filter') or 'English'}-language documents only, so "
           "relevant work in other databases or languages may have been missed."]
    if "Google Scholar" in dbs:
        lim.append("Google Scholar records carry no keywords, affiliations or references, so they add to the "
                   "performance analysis but not to the science maps.")
    if mlog:
        thin = [r for r in mlog["univariate"] if r.get("k", 0) < 3]
        lim.append(f"The meta-analysis rests on {k_meta} studies"
                   + (f", and {len(thin)} of the correlations came from fewer than three of them." if thin else ".")
                   + " Studies that reported only path coefficients could not be pooled.")
        si = studies_info if studies_info is not None else pd.DataFrame()
        if "SEM method" in si and len(si):
            lim.append("Most primary studies were cross-sectional surveys, so the pooled model shows associations "
                       "consistent with the hypothesised order rather than proof of cause and effect.")
        lim.append("Random-effects TSSEM with a modest number of studies tends to give confidence intervals that are "
                   "slightly too narrow, so borderline results should be read with care.")
    for x in lim:
        rp.p(x)
    rp.todo("add any further limitations specific to this review")

    # =============================================== 7 Conclusion
    rp.h("7. Conclusion", 1)
    concl = []
    for _, o in objectives.iterrows():
        a = o["Linked analysis"]
        n_ = int(o["No."])
        if a == "Performance analysis":
            concl.append(f"On Objective {n_}, the field has grown at {cagr:.1f}% a year since {y0}, to "
                         f"{n_docs:,} documents in {n_src:,} sources, with {top_country} the leading country.")
        elif a == "Science mapping" and len(tm):
            concl.append(f"On Objective {n_}, the literature forms {len(tm)} thematic clusters"
                         + (f", with {'; '.join(G.theme(m) for m in motor)} at its centre." if motor else "."))
        elif a == "Pooled correlations" and mlog:
            ok_ = [r for r in mlog["univariate"] if r.get("k", 0) >= 2]
            concl.append(f"On Objective {n_}, {len(ok_)} relationships were pooled from {k_meta} studies "
                         f"(N = {N_meta:,}).")
        elif a == "MASEM" and s2:
            concl.append(f"On Objective {n_}, the hypothesised model {fit_word}, and "
                         + (f"all {len(paths)} of its paths were supported." if len(sig) == len(paths) else
                            f"{len(sig)} of its {len(paths)} paths were supported."))
        elif a == "Research gaps":
            concl.append(f"On Objective {n_}, {len(gap_df)} evidence-based gaps were identified.")
    rp.p(" ".join(concl))
    rp.todo("close with one or two sentences on the main message of the review for research and practice")

    # =============================================== declarations
    rp.h("Declarations", 1)
    rp.p(R.get("Funding") or "This research received no external funding.", bold_lead="Funding: ")
    rp.p(R.get("Conflict of interest") or "The authors declare no conflict of interest.",
         bold_lead="Conflict of interest: ")
    rp.p("The data, the R script and the network files are available as supplementary material.",
         bold_lead="Data availability: ")
    rp.p(f"The analyses and the first draft of the methods and results text were produced with PACH SciMeta "
         f"{VERSION}, which writes template text from the computed results. The authors checked every extracted value, "
         f"revised the text and take full responsibility for the content. [[check this statement against the "
         f"journal's policy on disclosing software and AI assistance]]", bold_lead="Use of software: ")

    # =============================================== references
    rp.h("References", 1)
    rp.p("References marked with an asterisk are studies included in the meta-analysis.", size=10, italic=True)
    refs = [REFS[k][1] for k in rp.cited]
    if mlog and studies_info is not None and len(studies_info) and extraction_xlsx:
        exs = pd.read_excel(extraction_xlsx, "Studies")
        ids = set(exs[exs["Study ID"].isin(studies_info["Study ID"])]["Record ID"].dropna())
        for _, rec in recs[recs["ID"].isin(ids)].iterrows():
            refs.append("*" + apa_record(rec))
    for ref in sorted(refs, key=lambda s: s.lstrip("*").lower()):
        para = d.add_paragraph()
        para.paragraph_format.left_indent = Mm(12.7)
        para.paragraph_format.first_line_indent = Mm(-12.7)
        para.paragraph_format.line_spacing = 1.15
        for i, chunk in enumerate(ref.split("|")):
            r = para.add_run(chunk)
            r.italic = i % 2 == 1
            r.font.size = Pt(11)

    # =============================================== appendices
    rp.page_break()
    rp.h("Appendix A. Studies included in the meta-analysis", 1)
    if studies_info is not None and len(studies_info):
        cols = [c for c in ["Citation", "N", "Country", "SEM method", "Correlations used"] if c in studies_info]
        rp.table(studies_info[cols], "Characteristics of the included studies", fmt={"N": lambda v: f"{int(v):,}"},
                 font=9)
    rp.h("Appendix B. Construct codebook", 1)
    if extraction_xlsx:
        cb = pd.read_excel(extraction_xlsx, "Codebook").fillna("")
        rp.table(cb, "Constructs, codes and the names used for them in the primary studies", font=9)
    rp.h("Appendix C. Where the PRISMA 2020 items are reported", 1)
    rp.table(pd.DataFrame(PRISMA_ITEMS, columns=["Item", "Topic", "Section"]),
             "PRISMA 2020 checklist: location of each item", font=9, widths=[14, 110, 46],
             note="Item wording is abbreviated; use the full checklist (Page et al., 2021) when submitting.")
    rp.doc.save(out_path)
    with open(os.path.splitext(out_path)[0] + "_facts.json", "w") as f:
        json.dump({"facts": rp.facts, "tables": rp.t_no, "figures": rp.f_no, "placeholders": rp.placeholders,
                   "references": len(refs)}, f, indent=1)
    gap_df.to_excel(os.path.splitext(out_path)[0] + "_gaps.xlsx", index=False)
    return {"path": out_path, "tables": rp.t_no, "figures": rp.f_no, "placeholders": rp.placeholders,
            "facts": rp.facts, "gaps": gap_df, "references": len(refs)}


REVIEW_ELEMENTS = ["Framework: Context / Population", "Framework: Intervention / Exposure",
                   "Framework: Mechanism / Comparison", "Framework: Outcome"]
HEADINGS = {"Performance analysis": "Publication output and impact", "Science mapping": "Intellectual and thematic structure",
            "Pooled correlations": "Pooled relationships among the constructs", "MASEM": "Test of the structural model (MASEM)",
            "Research gaps": "Research gaps"}
DISCUSS = {"Performance analysis": "Growth and concentration of research", "Science mapping": "Structure of the field",
           "Pooled correlations": "Strength and consistency of the relationships", "MASEM": "The structural model"}
PRISMA_ITEMS = [("1", "Title: identify the report as a systematic review", "Title"),
                ("2", "Abstract", "Abstract"), ("3", "Rationale", "1"), ("4", "Objectives", "1"),
                ("5", "Eligibility criteria", "2.4"), ("6", "Information sources", "2.3"), ("7", "Search strategy", "2.3, Table 2"),
                ("8", "Selection process", "2.5"), ("9", "Data collection process", "2.6"), ("10", "Data items", "2.6"),
                ("11", "Study risk of bias assessment", "2.7"), ("12", "Effect measures", "2.9"),
                ("13", "Synthesis methods", "2.9, 2.10"), ("14", "Reporting bias assessment", "2.9"),
                ("15", "Certainty assessment", "2.9, 6.3"), ("16", "Results of the search and selection", "2.5, Figure 2"),
                ("17", "Study characteristics", "Appendix A"), ("18", "Risk of bias in studies", "3"),
                ("19", "Results of individual studies", "Forest plots (supplementary)"), ("20", "Results of syntheses", "3"),
                ("21", "Reporting biases", "3"), ("22", "Certainty of evidence", "4, 6.3"), ("23", "Discussion", "4"),
                ("24", "Registration and protocol", "2.1"), ("25", "Support", "Declarations"),
                ("26", "Competing interests", "Declarations"), ("27", "Availability of data, code and materials", "Declarations")]


def _join(xs):
    xs = [str(x) for x in xs if str(x)]
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _dbname(s):
    s = str(s)
    return "Google Scholar" if "Scholar" in s else s


def _hypotheses(proj, s2, nm):
    est = {e["Parameter"].replace(" ", ""): e for e in s2["estimates"] if e["Type"] == "Path"}
    hyp = proj.get("hypotheses")
    out = {}
    if hyp is not None and len(hyp):
        for _, h in hyp.iterrows():
            path = str(h["Path"]).replace(" ", "")
            if "~" not in path:
                continue
            o, p = path.split("~")
            e = est.get(f"{o}<-{p}")
            if e:
                stmt = str(h["Statement"]).strip().rstrip(".") or f"{nm(p)} positively affects {nm(o)}"
                ok = e["p"] < .05 and e["Estimate"] > 0
                out[str(h["Code"])] = (stmt[0].lower() + stmt[1:], e, ok)
    if not out:
        for i, (k, e) in enumerate(est.items(), 1):
            o, p = k.split("<-")
            out[f"H{i}"] = (f"{nm(p)} positively affects {nm(o)}", e, e["p"] < .05 and e["Estimate"] > 0)
    return out


# ---------------------------------------------------------- results blocks
def _results_performance(rp, st, sfig, n_docs, y0, y1, cagr, n_src, tot_cit, mean_cit, n_auth, coauth, intl,
                         sources, countries, authors, core):
    ann = st["Annual production"]
    peak = ann.loc[ann["Documents"].idxmax()]
    rp.p(f"The final set held {n_docs:,} documents from {n_src:,} sources, published between {y0} and {y1} "
         f"(Table {rp.t_no + 1}). Output rose at {cagr:.1f}% a year and peaked at {int(peak['Documents'])} documents "
         f"in {int(peak['Year'])} (Figure {rp.f_no + 1}). The documents have been cited {tot_cit:,} times, "
         f"{mean_cit:.2f} times on average. They involve {n_auth:,} authors, with {coauth:.2f} authors per document, "
         f"and {intl:.1f}% of the documents were written across national borders.")
    ov = st["Main information"]
    rp.table(ov, "Main information about the data set", widths=[110, 60])
    rp.figure(sfig("fig_annual_production"), "Annual scientific production.")
    s10 = sources.head(10)
    rp.p(f"{s10.iloc[0]['Source']} published the most documents ({int(s10.iloc[0]['Documents'])}), followed by "
         f"{s10.iloc[1]['Source']} ({int(s10.iloc[1]['Documents'])}) and {s10.iloc[2]['Source']} "
         f"({int(s10.iloc[2]['Documents'])}). Under Bradford's law, {core} core source{'s' if core != 1 else ''} "
         f"published the first third of the literature (Table {rp.t_no + 1}).")
    rp.table(s10[["Source", "Documents", "Citations", "h-index", "First year"]], "The ten most relevant sources",
             fmt={"Documents": lambda v: f"{int(v)}", "Citations": lambda v: f"{int(v):,}",
                  "h-index": lambda v: f"{int(v)}", "First year": lambda v: f"{int(v)}"}, widths=[95, 20, 20, 17, 18])
    a10 = authors.head(10)
    rp.p(f"{a10.iloc[0]['Author']} was the most productive author, with {int(a10.iloc[0]['Documents'])} documents "
         f"(Table {rp.t_no + 1}).")
    rp.table(a10[["Author", "Documents", "Fractionalised documents", "Citations", "h-index"]],
             "The ten most productive authors",
             fmt={"Documents": lambda v: f"{int(v)}", "Citations": lambda v: f"{int(v):,}", "h-index": lambda v: f"{int(v)}"})
    c3 = countries.head(3)
    rp.p(f"By the corresponding author's country, {c3.iloc[0]['Country']} led with {int(c3.iloc[0]['Documents'])} "
         f"documents, ahead of {c3.iloc[1]['Country']} ({int(c3.iloc[1]['Documents'])}) and "
         f"{c3.iloc[2]['Country']} ({int(c3.iloc[2]['Documents'])}). Figure {rp.f_no + 1} separates single-country "
         f"from multiple-country papers.")
    rp.figure(sfig("fig_countries"), "Most productive countries by corresponding author, split into single-country "
                                     "(SCP) and multiple-country (MCP) publications.")
    mc = st["Most cited documents"].head(10)
    rp.table(mc[["Document", "Source", "Global citations", "Citations per year", "Local citations"]],
             "The ten most cited documents", font=9,
             fmt={"Global citations": lambda v: f"{int(v)}", "Local citations": lambda v: f"{int(v)}"})


def _results_mapping(rp, st, sfig, nets, tm, kclusters):
    if len(kclusters):
        kn = nets[nets["Network"] == "Keyword co-occurrence"].iloc[0]
        rp.p(f"Of the keywords that met the threshold, {int(kn['Items mapped'])} were mapped, joined by "
             f"{int(kn['Links']):,} links. They fall into {len(kclusters)} clusters (Figure {rp.f_no + 1} and "
             f"Table {rp.t_no + 1}).")
        rp.figure(sfig("fig_net_keywords"), "Keyword co-occurrence network. Node size shows occurrences; colours "
                                            "show clusters.")
        kc = kclusters.copy()
        rp.table(kc[["Cluster", "Items", "Total occurrences", "Leading items"]], "Keyword clusters",
                 widths=[16, 14, 26, 114], fmt={"Cluster": lambda v: f"{int(v)}", "Items": lambda v: f"{int(v)}",
                                                "Total occurrences": lambda v: f"{int(v)}"})
        for _, c in kc.iterrows():
            rp.todo(f"name and describe Cluster {int(c['Cluster'])} ({c['Leading items']})")
    cc = st.get("Co-citation (references) - nodes")
    if cc is not None and len(cc):
        top = cc.sort_values("Citations", ascending=False).head(3)
        rp.p(f"The co-citation map shows the field's intellectual base (Figure {rp.f_no + 1}). The most cited "
             f"references were {_join([f'{r[0]} ({int(r[1])} citations)' for r in top[['Cited reference', 'Citations']].values])}.")
        rp.figure(sfig("fig_net_cocitation"), "Co-citation network of cited references.")
    if len(tm):
        rp.p(f"Figure {rp.f_no + 1} places the keyword clusters on a thematic map. "
             + " ".join(f"The cluster of {G.theme(r['Theme'])} is a {r['Quadrant'].lower()[:-1]}." for _, r in tm.iterrows()))
        rp.figure(sfig("fig_thematic_map"), "Thematic map. Bubble size shows the number of keyword occurrences.")
    if os.path.exists(sfig("fig_net_countries")):
        rp.p(f"Figure {rp.f_no + 1} shows collaboration between countries.")
        rp.figure(sfig("fig_net_countries"), "Country collaboration network.")


def _results_pooled(rp, mt, mlog, mfig, nm):
    uni = pd.DataFrame(mlog["univariate"])
    uni = uni[uni["k"] >= 2].copy()
    uni["Relationship"] = [f"{cap(nm(a))} – {nm(b)}" for a, b in zip(uni["Variable A"], uni["Variable B"])]
    nsig = int((uni["p"] < .05).sum())
    rp.p(f"Table {rp.t_no + 1} gives the pooled correlation for each pair of constructs. "
         f"Pooled correlations ranged from r = {r2s(uni['Pooled r'].min())} to r = {r2s(uni['Pooled r'].max())}; "
         + (f"all {len(uni)} were significant at p < .05." if nsig == len(uni) else
            f"{nsig} of the {len(uni)} were significant at p < .05."))
    tb = uni[["Relationship", "k", "Total N", "Pooled r", "CI lower", "CI upper", "PI lower", "PI upper", "I2 (%)"]].copy()
    tb.columns = ["Relationship", "k", "N", "r", "95% CI lower", "95% CI upper", "95% PI lower", "95% PI upper", "I² (%)"]
    f2 = lambda v: r2s(v)
    rp.table(tb, "Pooled correlations (random effects, REML)", font=9,
             fmt={"k": lambda v: f"{int(v)}", "N": lambda v: f"{int(v):,}", "r": f2, "95% CI lower": f2,
                  "95% CI upper": f2, "95% PI lower": f2, "95% PI upper": f2, "I² (%)": lambda v: f"{v:.1f}"},
             note="CI = confidence interval; PI = prediction interval. Forest and funnel plots for every relationship "
                  "are supplied as supplementary material.")
    big = uni.loc[uni["k"].idxmax()]
    tag = f"{big['Variable A']}_{big['Variable B']}"
    rp.p(f"Figure {rp.f_no + 1} shows the forest plot for the most widely studied relationship, "
         f"{nm(big['Variable A'])} and {nm(big['Variable B'])} (k = {int(big['k'])}).")
    rp.figure(mfig(f"fig_forest_{tag}"), f"Forest plot of the correlation between {nm(big['Variable A'])} and "
                                         f"{nm(big['Variable B'])}.")
    bias = pd.DataFrame(mlog["bias"])
    if len(bias):
        flagged = bias[bias["Egger p"] < .05]
        rp.p((f"Egger's test was significant for {len(flagged)} relationship{'s' if len(flagged) != 1 else ''}, "
              "which points to possible small-study effects there; " if len(flagged) else
              "Egger's test was not significant for any relationship, and ")
             + f"trim-and-fill added studies for {int((bias['Trim-and-fill: studies added'] > 0).sum())} of the "
               f"{len(bias)} relationships (Table {rp.t_no + 1}).")
        bias = bias.copy()
        bias["Relationship"] = [f"{cap(nm(a))} – {nm(b)}" for a, b in zip(bias["Variable A"], bias["Variable B"])]
        tb = bias[["Relationship", "k", "Egger intercept", "Egger p", "Trim-and-fill: studies added", "Adjusted r",
                   "Fail-safe N (Rosenthal)"]]
        tb.columns = ["Relationship", "k", "Egger intercept", "Egger p", "Studies added", "Adjusted r", "Fail-safe N"]
        rp.table(tb, "Publication bias", font=9,
                 fmt={"k": lambda v: f"{int(v)}", "Egger intercept": lambda v: f"{v:.2f}", "Egger p": lambda v: r2s(v, 3),
                      "Studies added": lambda v: f"{int(v)}", "Adjusted r": f2, "Fail-safe N": lambda v: f"{int(v):,}"})
    loo = mt.get("Leave-one-out")
    if loo is not None and len(loo):
        base = {(a, b): r for a, b, r in zip(uni["Variable A"], uni["Variable B"], uni["Pooled r"])}
        loo = loo.copy()
        loo["shift"] = [abs(r - base.get((a, b), r)) for a, b, r in zip(loo["Variable A"], loo["Variable B"], loo["Pooled r"])]
        m = loo["shift"].max()
        rp.p(f"Leaving out one study at a time changed no pooled correlation by more than {r2s(m, 3)}, so no single "
             f"study drives the results." if m < .05 else
             f"Leaving out one study at a time changed one pooled correlation by up to {r2s(m, 3)}; the leave-one-out "
             f"table in the supplementary material identifies the study.")


def _results_masem(rp, mt, mlog, mfig, nm, proj):
    s1, s2 = mlog["stage1"], mlog["stage2"]
    V = mlog["variables"]
    rp.p(f"In the first stage, {s1['k']} studies (N = {s1['N']:,}) were pooled into one correlation matrix "
         f"(Table {rp.t_no + 1}). The test of homogeneity was "
         + (f"significant (Q({s1['df']}) = {s1['Q']:.2f}, p {p2s(s1['p'])}), which supports the random-effects model."
            if s1["p"] < .05 else f"not significant (Q({s1['df']}) = {s1['Q']:.2f}, p {p2s(s1['p'])})."))
    t1 = pd.DataFrame(s1["table"])
    M = pd.DataFrame("", index=[nm(v) for v in V], columns=[str(i + 1) for i in range(len(V))])
    for _, r in t1.iterrows():
        i, j = V.index(r["Variable A"]), V.index(r["Variable B"])
        lo, hi = max(i, j), min(i, j)
        M.iloc[lo, hi] = r2s(r["Pooled r"])
        M.iloc[hi, lo] = f"{int(r['Studies (k)'])}"
    for i in range(len(V)):
        M.iloc[i, i] = "—"
    M.insert(0, "Construct", [f"{i + 1}. {cap(nm(v))}" for i, v in enumerate(V)])
    rp.table(M, "Pooled correlation matrix from TSSEM stage 1", font=9,
             note="Pooled correlations are below the diagonal; the number of studies reporting each correlation is above it.")
    good = s2["rmsea"] <= .06 and s2["cfi"] >= .95 and s2["srmr"] <= .08
    chi = rp.fact("chi2", f"{s2['chi2']:.2f}")
    rmsea = rp.fact("rmsea", f"{s2['rmsea']:.3f}")
    cfi = rp.fact("cfi", f"{s2['cfi']:.3f}")
    srmr = rp.fact("srmr", f"{s2['srmr']:.3f}")
    lo, hi = s2["rmsea_ci"]
    rp.p(f"In the second stage, the hypothesised model {'fitted the pooled matrix well' if good else 'was fitted to the pooled matrix'}: "
         f"χ²({s2['df']}) = {chi}, p {p2s(s2['p'])}, RMSEA = {rmsea} (90% CI {lo:.3f} to {hi:.3f}), CFI = {cfi}, "
         f"TLI = {s2['tli']:.3f} and SRMR = {srmr}. "
         + ("Every index meets the cut-offs in Section 2.9." if good else "[[comment on the indices that miss the cut-offs]]"))
    hyps = _hypotheses(proj, s2, nm)
    rows = []
    for hcode, (stmt, e, ok) in hyps.items():
        o, p = [x.strip() for x in e["Parameter"].split("<-")]
        rows.append({"Hypothesis": hcode, "Path": f"{cap(nm(p))} → {nm(o)}", "β": e["Estimate"], "SE": e["SE"],
                     "95% CI": f"[{r2s(e['CI lower'])}, {r2s(e['CI upper'])}]", "p": e["p"],
                     "Result": "Supported" if ok else "Not supported"})
        rp.fact(f"beta_{p}_{o}", r2s(e["Estimate"]))
    sup = sum(1 for r in rows if r["Result"] == "Supported")
    rp.p(("All " + str(len(rows)) if sup == len(rows) else f"{W(sup)} of the {len(rows)}") + f" hypotheses were supported (Table {rp.t_no + 1} and Figure {rp.f_no + 1}). "
         + " ".join(f"The model explains {v:.0%} of the variance in {nm(k)} (R² = {r2s(v)})." for k, v in s2["r2"].items()))
    rp.table(pd.DataFrame(rows), "Path coefficients of the structural model (TSSEM stage 2)", font=9,
             fmt={"β": lambda v: r2s(v), "SE": lambda v: r2s(v, 3), "p": lambda v: ("< .001" if v < .001 else r2s(v, 3))})
    rp.figure(mfig("fig_path_model"), "Structural model estimated by TSSEM.")
    if s2.get("indirect"):
        ind = pd.DataFrame(s2["indirect"])
        ind["Effect"] = [_ind_name(x, nm) for x in ind["Effect"]]
        rp.p(f"Table {rp.t_no + 1} gives the indirect effects. "
             + (f"All {W(len(ind)).lower()} were significant; their Monte Carlo confidence intervals exclude zero."
                if (ind["Significant"] == "yes").all() else
                f"{int((ind['Significant'] == 'yes').sum())} of the {len(ind)} were significant."))
        tb = ind[["Effect", "Estimate", "CI lower (Monte Carlo)", "CI upper (Monte Carlo)"]]
        tb.columns = ["Indirect effect", "Estimate", "95% CI lower", "95% CI upper"]
        rp.table(tb, "Indirect effects", font=9, fmt={"Estimate": r2s, "95% CI lower": r2s, "95% CI upper": r2s})


def _ind_name(s, nm):
    a, b = s.replace(" (indirect)", "").split(" -> ")
    return f"{cap(nm(a))} → {nm(b)}"


def _results_gaps(rp, gap_df, gm, gfig):
    if not len(gap_df):
        rp.p("No research gaps met the rules in Section 2.10.")
        return
    counts = gap_df["Gap type"].value_counts()
    rp.p(f"{W(len(gap_df))} gaps met the rules: " + _join([f"{v} {k.lower()}" for k, v in counts.items()])
         + f". Table {rp.t_no + 1} gives the evidence for each one.")
    rp.table(gap_df[["No.", "Gap type", "Evidence", "Priority"]], "Evidence for each research gap", font=9,
             widths=[12, 24, 118, 16])
    if gm is not None and os.path.exists(gfig("fig_gap_matrix")):
        empty = int((gm.values == 0).sum())
        rp.p(f"Figure {rp.f_no + 1} sets the constructs against the countries where they were studied; {empty} of the "
             f"{gm.size} cells are empty.")
        rp.figure(gfig("fig_gap_matrix"), "Gap matrix: number of studies by construct and country.")
