# PACH SciMeta v0.1

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25428848.svg)](https://doi.org/10.5281/zenodo.25428848)

PACH Enterprise · version 0.1.0 · MIT licence

**How to cite:** see `CITATION.cff` (GitHub shows a "Cite this repository" button). Version 0.1.0 is archived on Zenodo: https://doi.org/10.5281/zenodo.25428848

**Development note:** the code was written and tested with the help of Claude (Anthropic) to the author's specification; the author designed the software, checked its results and is responsible for it.

SciMeta takes a review from database exports and a folder of papers to an
editable Word manuscript. It covers all six modules of the plan:

1. Import and clean Scopus, Web of Science, Dimensions and Google Scholar
   exports.
2. Scientometric analysis: performance analysis and science mapping.
3. Screening, reading PDF and Word papers, and the extraction workbook.
4. Meta-analysis and MASEM (TSSEM).
5. Evidence-based research gaps.
6. The Word manuscript, with aim, objectives, methodology, results,
   discussion, gaps, conclusion and references.

## The whole workflow

| Step | Command (or option in `run_scimeta.bat`) | What you do |
| --- | --- | --- |
| 1 | `python -m scimeta run -i <exports> -o results` | export from each database (see below) |
| 2 | `python -m scimeta screen-sheet -r results/cleaned_records.xlsx` | screen titles, abstracts, then full texts |
| 3 | `python -m scimeta extract -p <papers folder> -c codebook.csv -r results/cleaned_records.xlsx` | check every suggested value; mark it *yes* |
| 4 | `python -m scimeta meta -x extraction.xlsx -m model.txt -c codebook.csv -o meta_results --log results/project_log.json --screening screening.xlsx` | read the results and warnings |
| 5 | `python -m scimeta project-template` | fill in title, authors, aim, objectives, questions, search strings, criteria, hypotheses |
| 6 | `python -m scimeta report -p project.xlsx -s results -m meta_results -x extraction.xlsx -o manuscript.docx` | write the yellow-highlighted parts; edit freely |

## The Word manuscript (step 6)

The manuscript is an ordinary, fully editable Word file: A4, Times New Roman
12 pt, 1.5 spacing, numbered headings, page numbers. Its contents are:

- **Title page and abstract.** The abstract is structured (Purpose,
  Design/methodology/approach, Findings, Originality/value) or a single
  paragraph, and is written from the results.
- **1 Introduction.** The aim, the numbered objectives and the research
  questions, taken from the project workbook.
- **2 Research methodology,** in eleven parts: design (with a framework
  figure), review framework (CIMO, PICO, PEO or SPIDER), databases and search
  strings, eligibility, study selection (with kappa and the PRISMA 2020
  diagram), extraction, quality appraisal, scientometric methods,
  meta-analysis and MASEM methods, gap identification, and software and
  reproducibility. Every count is read from the project log.
- **3 Results,** in the order of your objectives. Each objective is linked to
  one analysis: Performance analysis, Science mapping, Pooled correlations,
  MASEM or Research gaps.
- **4 Discussion,** objective by objective, with each hypothesis marked as
  supported or not.
- **5 Research gaps and future research agenda.**
- **6 Implications and limitations.**
- **7 Conclusion.**
- **Declarations, references and appendices.** References are APA 7; included
  studies are marked with an asterisk. The appendices are the included
  studies, the codebook and the PRISMA 2020 item locations.
- **Tables** are real Word tables in three-line style. Each is labelled "Table N"
  on one line, with its title directly below.
- **Figures** are inserted at their print width (85 mm or 170 mm) at 600 dpi.

**What the software does not write.** The background, the comparison with
earlier studies, the meaning of each cluster, the explanation of each
hypothesis, and the implications all need your knowledge of the field. These
places are highlighted in yellow with a prompt, for example
*[Author: compare these pooled correlations with …]*. The software never
invents literature, results or claims.

Use your journal's own template with `-t journal_template.docx`, and the
manuscript takes on its styles.

**Disclosure.** The Declarations section has a draft statement saying the
software produced the analyses and the first draft of the methods and results
text. Check it against your journal's policy.

### Research gaps

The software flags a gap only when there is evidence for it:

- a theme in the emerging or niche quadrant of the thematic map;
- a keyword whose share of recent documents has at least doubled;
- a region with less than 10% of the output;
- a correlation reported by fewer than three studies;
- a relationship with I² of 75% or more, or a prediction interval that
  crosses zero;
- a path that is not significant;
- an outcome with R² below .30;
- a moderator the included studies did not report;
- reliance on PLS-SEM or on cross-sectional designs.

Each gap comes with its evidence, a priority and a future research question.
A gap matrix shows which constructs have been studied in which countries.

## What it does

- Reads exports from **Scopus** (CSV), **Web of Science** (plain text
  `savedrecs.txt`, tab-delimited or Excel), **Dimensions** (CSV or Excel) and
  **Google Scholar** through **Publish or Perish** (CSV). The format is
  recognised from the file itself.
- Merges all files and removes duplicates, first by DOI and then by title, year
  and first author. A close title that is not certain is never merged silently.
  It goes on the *Duplicates to review* sheet instead.
- Normalises author names, countries (for example "Peoples R China", "England"
  and "USA"), keyword spelling (British forms) and simple plurals. An optional
  thesaurus merges synonyms.
- Produces the performance tables: main information, annual production and
  growth rate, authors (h, g and m-index, fractional counts), sources, Bradford's
  law, Lotka's law, countries (SCP/MCP), institutions, most cited documents
  (global and local) and keywords.
- Builds the science maps: keyword co-occurrence, co-authorship (authors and
  countries), co-citation and bibliographic coupling. Clusters use the Louvain
  method on association strength. The tables give links, total link strength,
  betweenness and closeness. A thematic map uses Callon centrality and density.
- Exports each network for **VOSviewer** (map and network files), **Gephi**
  (`.gexf`) and **Pajek** (`.net`).

## Figures

Every figure meets the figure quality standard in the plan, and the software
checks each one before saving it.

- PNG and TIFF at **600 dpi**, plus vector **PDF** and **SVG**.
- Drawn at print width: 90, 140 or 190 mm.
- Black text, never smaller than 9 pt, and lines at a contrast ratio of at
  least 7:1.
- Colour-blind-safe colours, no transparency, no overlapping labels.
- A figure that fails the check is not saved. The error names the problem.
- Each network also comes as an A3 version (`figures/large_format`) for
  supplementary material.
- Greyscale copies (`figures/greyscale`) let you check how a figure prints in
  black and white.

Terms found in more than 60% of documents are usually your search terms. They
link to everything and hide the structure, so they are left out of the maps
(but not the tables). The cleaning log lists them.

## The systematic review and MASEM steps (session 2)

The order of work is: run the scientometric analysis, screen, extract and
check, then analyse.

```
python -m scimeta screen-sheet -r results/cleaned_records.xlsx -o screening.xlsx
python -m scimeta extract -p papers_folder -c codebook.csv -r results/cleaned_records.xlsx -o extraction.xlsx
python -m scimeta meta -x extraction.xlsx -m model.txt -c codebook.csv -o meta_results --log results/project_log.json --screening screening.xlsx
```

1. **Screening workbook.** Every record gets title/abstract and full-text
   decisions from drop-down lists, with reasons. Optional "Reviewer 2" columns
   give Cohen's kappa.
2. **Codebook** (CSV or Excel). Columns are Code, Construct, Aliases (separated
   by `;`) and Definition. Codes are short names used in the model, such as
   `PU`. Aliases are the other names papers use for the same construct.
3. **Extraction.** SciMeta reads each PDF or Word file and suggests the sample
   size, quoting the page and the sentence it came from. It also suggests the
   correlation matrix and the construct each variable maps to. It recognises
   lower-triangle tables (with or without mean and SD columns), Fornell–Larcker
   tables with √AVE on the diagonal, and upper-triangle tables. Tables printed
   without ruling lines are read from the page text instead. Papers with no
   matrix are listed under *Problems*.
4. **Check every value.** In the extraction workbook, correct anything misread
   and set *Checked* to yes. **Values that are not checked are not used.**
   (`--accept-unchecked` lets you try the analysis early, but every output is
   then marked provisional.)
5. **Model file**, in lavaan syntax, one line per outcome:
   ```
   PU ~ TMS
   TR ~ TMS
   INT ~ PU + TR
   ADO ~ INT
   ```
   Exogenous variables correlate freely. `A ~~ B` adds a correlation.

The `meta` command produces:

| Output | Contents |
| --- | --- |
| `meta_analysis_tables.xlsx` | included studies; pooled r for every pair (REML, with 95% CI and prediction interval, Q, I²); publication bias (Egger, trim-and-fill, fail-safe N); leave-one-out; subgroups by SEM method; TSSEM stage 1 (pooled matrix, k and N per cell, τ², I², homogeneity test); stage 2 (paths with 95% CIs, fit indices, R², indirect effects with Monte Carlo CIs); PRISMA counts and kappa; warnings |
| `figures/` | forest and funnel plot for each correlation, PRISMA 2020 flow diagram, path diagram, all to the figure standard |
| `check_in_R_metafor_metaSEM.R` and `masem_data_long.csv` | reproduce every result in R (metafor and metaSEM), for checking and as supplementary material |
| `meta_log.json` | everything the Word report in session 3 needs |

### Statistical methods

- Effect size: Pearson r, analysed as Fisher's z with variance 1/(n − 3),
  then back-transformed for reporting. There are conversions from d, t, F, χ²
  and log odds ratios. Betas convert only by Peterson and Brown's
  approximation, which is marked as such.
- Univariate: random effects with REML (DerSimonian–Laird and fixed effect
  are available); Knapp–Hartung is optional. I² and H² follow metafor.
- TSSEM stage 1: multivariate pooling of correlation matrices, including
  studies that report only some of the correlations. Random effects use a
  diagonal between-study variance matrix fitted by ML (as in metaSEM;
  `--reml` is an option). Sampling covariances use the Olkin–Siotani formula
  with the weighted mean correlations (metaSEM's `acov = "weighted"`).
  Fixed-effects stage 1 uses GLS (Becker), which gives estimates close to, but
  not identical to, metaSEM's ML fixed-effects method.
- TSSEM stage 2: weighted least squares with the inverse sampling covariance
  of the pooled matrix as the weight. It reports χ², RMSEA with 90% CI, CFI,
  TLI and SRMR. Indirect effects use Monte Carlo 95% CIs (metaSEM uses
  likelihood-based CIs, so the limits may differ slightly).

## Install (Windows)

1. Install Python 3.11 or later from python.org. Tick "Add Python to PATH".
2. Download this repository (Code → Download ZIP) and unzip it, or `git clone https://github.com/deangelopz/pach-scimeta`.
3. Open a Command Prompt in this folder and run:
   `pip install -r requirements.txt`

## Run

Double-click `run_scimeta.bat` and follow the prompts, or type:

```
python -m scimeta run -i scopus.csv savedrecs.txt dimensions.csv pop.csv -o results --title "My review"
```

Useful options:

| Option | Meaning |
| --- | --- |
| `--years 2010 2025` | keep only these publication years |
| `--doc-types Article Review` | keep only these document types |
| `--languages English` | keep only these languages |
| `--thesaurus thesaurus.csv` | merge synonyms (two columns: term, preferred term) |
| `--exclude "bim" "construction"` | leave your search terms out of the maps |
| `--min-occ 3` | minimum occurrences for a map item (automatic by default) |
| `--labels 25` | number of labelled nodes per map (default 20) |
| `--resolution 1.2` | higher values give more, smaller clusters |
| `--fractional` | fractional instead of full counting |

## Output folder

| File | Contents |
| --- | --- |
| `scientometric_tables.xlsx` | every table, one per sheet, labelled "Table N" with its title on the line below |
| `cleaned_records.xlsx` | the merged, de-duplicated records |
| `figures/` | all figures (PNG, TIFF, PDF, SVG), plus A3 and greyscale versions |
| `networks/` | VOSviewer, Gephi and Pajek files |
| `project_log.json` | settings and counts, used later to write the methodology |

## Exporting from each database

- **Scopus**: Export → CSV → tick *all* information, including *References*.
- **Web of Science**: Export → Plain text file → *Full record and cited references*.
- **Dimensions**: Export → *Export for bibliometric mapping* if you need
  references; the standard export has none.
- **Google Scholar**: search in Publish or Perish → Save as CSV. Google Scholar
  gives no keywords, affiliations or references, so use it to widen coverage
  and not as the main source.

## Testing

| Check | Result on this build |
| --- | --- |
| `tools/check_bcg.py` | reproduces metafor's published BCG vaccine example (REML and DL estimate, SE, τ², I², H², Q) to 4 decimals |
| `tools/check_masem.py` | exact identities (single study, identical studies, population matrix, saturated regression = R_xx⁻¹r_xy); 100 simulated meta-analyses: 95% CI coverage of 94–97% for every path, correct model rejected about 5% of the time, a model missing a true path rejected 100/100 |
| `tools/check_session2.py` | on 19 synthetic papers (15 PDF, 4 Word): sample sizes 19/19, construct mappings 82/82, correlations 148/148 read exactly; unchecked values refused; the workbook route gives the same MASEM as the true values |
| `tools/check_against_truth.py` | the scientometric checks from session 1 (34/34) |
| `tools/check_report.py` | every key number in the manuscript's text equals the tables (records, duplicates, growth rate, k, N, χ², RMSEA, CFI, SRMR, every β); the path, pooled-correlation and main-information tables match cell by cell; tables and figures numbered in order; every in-text citation in the reference list |
| `tools/run_all_checks.py` | rebuilds everything from nothing and runs all of the above (about 90 seconds) |

The papers in `test_papers/` are invented (marked SYNTHETIC) and are for testing
only.

`tools/make_synthetic.py` builds an invented test corpus (260 papers in all four
formats, with known duplicates). `tools/check_against_truth.py` compares the
output with the known answers. All 34 checks pass on this build. The
synthetic files are marked SYNTHETIC and must never be used in a real review.

```
python tools/make_synthetic.py test_data
python -m scimeta run -i test_data/SYNTHETIC_* -o out_test
python tools/check_against_truth.py out_test test_data/SYNTHETIC_ground_truth.json
```

## Known limits in v0.1

- Cited references in different database formats are matched on first author,
  initial and year (or DOI). Two works by one author in the same year without
  DOIs may be merged.
- For Dimensions-only records, the first listed country stands in for the
  corresponding author's country.
- There is no window interface yet. It runs from the command line or the `.bat`
  launcher.
- The results have not yet been compared with bibliometrix or metaSEM on your
  own data, because R is not available in the build environment. Running the
  generated R script on one real dataset is the most useful next check.
- Scanned (image-only) PDFs have no text layer and are not read yet. OCR comes
  in a later release. Such files appear under *Problems*.
- Extraction is tuned to the common table layouts. Unusual layouts will be
  missed or misread, which is why every value must be checked.
