"""Text normalisation: authors, countries, keywords, titles, DOIs, references."""
from __future__ import annotations

import re
import unicodedata

COUNTRIES = """Afghanistan|Albania|Algeria|Andorra|Angola|Argentina|Armenia|Australia|Austria|Azerbaijan|
Bahamas|Bahrain|Bangladesh|Barbados|Belarus|Belgium|Belize|Benin|Bhutan|Bolivia|Bosnia and Herzegovina|
Botswana|Brazil|Brunei|Bulgaria|Burkina Faso|Burundi|Cambodia|Cameroon|Canada|Cape Verde|
Central African Republic|Chad|Chile|China|Colombia|Comoros|Congo|Costa Rica|Cote d'Ivoire|Croatia|Cuba|
Cyprus|Czech Republic|Democratic Republic of the Congo|Denmark|Djibouti|Dominican Republic|Ecuador|Egypt|
El Salvador|Equatorial Guinea|Eritrea|Estonia|Eswatini|Ethiopia|Fiji|Finland|France|Gabon|Gambia|Georgia|
Germany|Ghana|Greece|Guatemala|Guinea|Guyana|Haiti|Honduras|Hong Kong|Hungary|Iceland|India|Indonesia|Iran|
Iraq|Ireland|Israel|Italy|Jamaica|Japan|Jordan|Kazakhstan|Kenya|Kuwait|Kyrgyzstan|Laos|Latvia|Lebanon|
Lesotho|Liberia|Libya|Lithuania|Luxembourg|Macau|Madagascar|Malawi|Malaysia|Maldives|Mali|Malta|
Mauritania|Mauritius|Mexico|Moldova|Mongolia|Montenegro|Morocco|Mozambique|Myanmar|Namibia|Nepal|
Netherlands|New Zealand|Nicaragua|Niger|Nigeria|North Korea|North Macedonia|Norway|Oman|Pakistan|
Palestine|Panama|Papua New Guinea|Paraguay|Peru|Philippines|Poland|Portugal|Qatar|Romania|Russia|Rwanda|
Saudi Arabia|Senegal|Serbia|Seychelles|Sierra Leone|Singapore|Slovakia|Slovenia|Somalia|South Africa|
South Korea|South Sudan|Spain|Sri Lanka|Sudan|Suriname|Sweden|Switzerland|Syria|Taiwan|Tajikistan|
Tanzania|Thailand|Togo|Trinidad and Tobago|Tunisia|Turkey|Turkmenistan|Uganda|Ukraine|
United Arab Emirates|United Kingdom|United States|Uruguay|Uzbekistan|Venezuela|Vietnam|Yemen|Zambia|
Zimbabwe""".replace("\n", "").split("|")

COUNTRY_ALIASES = {
    "usa": "United States", "u.s.a.": "United States", "us": "United States",
    "united states of america": "United States", "uk": "United Kingdom", "england": "United Kingdom",
    "scotland": "United Kingdom", "wales": "United Kingdom", "north ireland": "United Kingdom",
    "northern ireland": "United Kingdom", "great britain": "United Kingdom",
    "peoples r china": "China", "people's republic of china": "China", "pr china": "China",
    "p.r. china": "China", "korea": "South Korea", "republic of korea": "South Korea",
    "south korea": "South Korea", "korea, republic of": "South Korea",
    "iran, islamic republic of": "Iran", "islamic republic of iran": "Iran",
    "russian federation": "Russia", "viet nam": "Vietnam", "turkiye": "Turkey", "türkiye": "Turkey",
    "u arab emirates": "United Arab Emirates", "uae": "United Arab Emirates",
    "hong kong sar": "Hong Kong", "hong kong, china": "Hong Kong", "macao": "Macau",
    "czechia": "Czech Republic", "ivory coast": "Cote d'Ivoire", "côte d'ivoire": "Cote d'Ivoire",
    "swaziland": "Eswatini", "dem rep congo": "Democratic Republic of the Congo",
    "taiwan, province of china": "Taiwan", "brunei darussalam": "Brunei",
}
_COUNTRY_LOOKUP = {c.lower(): c for c in COUNTRIES}
_COUNTRY_LOOKUP.update(COUNTRY_ALIASES)

# US -> British spellings for keywords and titles
SPELLING = {
    "modeling": "modelling", "modeled": "modelled", "behavior": "behaviour", "behaviors": "behaviours",
    "behavioral": "behavioural", "organization": "organisation", "organizations": "organisations",
    "organizational": "organisational", "analyze": "analyse", "analyzing": "analysing",
    "optimization": "optimisation", "optimize": "optimise", "utilization": "utilisation",
    "center": "centre", "color": "colour", "labor": "labour", "fiber": "fibre",
    "standardization": "standardisation", "visualization": "visualisation", "digitalization": "digitalisation",
    "prioritization": "prioritisation", "characterization": "characterisation",
}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def clean_space(s) -> str:
    if s is None:
        return ""
    s = str(s)
    if s.lower() in ("nan", "none"):
        return ""
    return re.sub(r"\s+", " ", s).strip()


def country_from_text(segment: str) -> str | None:
    s = clean_space(fold(segment)).strip(" .;")
    if not s:
        return None
    low = s.lower()
    if low in _COUNTRY_LOOKUP:
        return _COUNTRY_LOOKUP[low]
    # US addresses end with a state and zip, e.g. "West Lafayette, IN 47907 USA"
    if re.search(r"\b(usa|united states)\b", low):
        return "United States"
    for word in sorted(_COUNTRY_LOOKUP, key=len, reverse=True):
        if re.search(r"(^|\W)" + re.escape(word) + r"$", low):
            return _COUNTRY_LOOKUP[word]
    return None


def country_from_affiliation(aff: str) -> str | None:
    parts = [p for p in re.split(r",", aff or "") if p.strip()]
    for p in reversed(parts[-2:]):
        c = country_from_text(p)
        if c:
            return c
    return None


def institution_from_affiliation(aff: str) -> str:
    parts = [clean_space(p) for p in (aff or "").split(",") if clean_space(p)]
    if not parts:
        return ""
    keys = ("univ", "institut", "college", "school", "polytechnic", "academy", "council", "ministry",
            "centre", "center", "laboratory", "agency", "company", "ltd", "corporation", "hospital")
    for p in parts:
        if any(k in p.lower() for k in keys) and not p.lower().startswith(("dept", "department", "faculty", "school of")):
            return p
    return parts[0]


# ------------------------------------------------------------------ authors
def author_key(surname: str, initials: str) -> str:
    sn = clean_space(fold(surname)).upper()
    ini = re.sub(r"[^A-Za-z]", "", fold(initials)).upper()
    return f"{sn} {ini}".strip()


def author_display(key: str) -> str:
    parts = key.rsplit(" ", 1)
    if len(parts) == 2 and parts[1].isalpha() and parts[1].isupper() and len(parts[1]) <= 4:
        sn, ini = parts
        return f"{sn.title()}, {'.'.join(ini)}."
    return key.title()


def initials_of(given: str) -> str:
    given = re.sub(r"\(.*?\)", "", given or "")
    toks = [t for t in re.split(r"[\s\-.]+", given) if t]
    out = ""
    for t in toks:
        if t.isupper() and len(t) <= 4 and len(toks) == 1:
            out += t  # already initials, e.g. "WP"
        else:
            out += t[0]
    return out.upper()


def parse_author_scopus(a: str) -> str:
    """'Zakka W.P.' or 'Zakka, W.P.' or 'van der Berg J.' -> key."""
    a = clean_space(a)
    if not a:
        return ""
    if "," in a:
        sn, gv = a.split(",", 1)
        return author_key(sn, initials_of(gv) if "." not in gv else gv)
    toks = a.split()
    if len(toks) >= 2 and re.fullmatch(r"([A-Z]\.?-?)+", toks[-1]):
        return author_key(" ".join(toks[:-1]), toks[-1])
    return author_key(a, "")


def parse_author_comma(a: str) -> str:
    """'Zakka, WP' (WoS) or 'Zakka, Wyom Paul' (Dimensions) -> key."""
    a = clean_space(a)
    if not a:
        return ""
    if "," not in a:
        return parse_author_initials_first(a)
    sn, gv = a.split(",", 1)
    gv = gv.strip()
    if re.fullmatch(r"[A-Z]{1,4}", gv.replace(".", "").replace(" ", "")) and len(gv.replace(".", "").replace(" ", "")) <= 4 \
            and gv.replace(".", "").replace(" ", "").isupper():
        return author_key(sn, gv)
    return author_key(sn, initials_of(gv))


def parse_author_initials_first(a: str) -> str:
    """'WP Zakka' (Google Scholar) -> key."""
    a = clean_space(a).strip("…. ")
    if not a or a in ("...", "…"):
        return ""
    toks = a.split()
    if len(toks) >= 2 and re.fullmatch(r"[A-Z]{1,4}", toks[0]):
        return author_key(" ".join(toks[1:]), toks[0])
    if len(toks) >= 2:
        return author_key(toks[-1], initials_of(" ".join(toks[:-1])))
    return author_key(a, "")


# ----------------------------------------------------------------- keywords
def norm_keyword(k: str, thesaurus: dict | None = None) -> str:
    k = clean_space(fold(k)).lower().strip(" .;,")
    if not k:
        return ""
    words = [SPELLING.get(w, w) for w in k.split()]
    k = " ".join(words)
    if thesaurus and k in thesaurus:
        k = thesaurus[k]
    return k


def split_list(s, sep=";") -> list[str]:
    s = clean_space(s)
    if not s:
        return []
    return [clean_space(x) for x in s.split(sep) if clean_space(x)]


# ------------------------------------------------------------------- titles
def norm_title(t: str) -> str:
    t = fold(t or "").lower()
    t = t.replace("…", " ").replace("...", " ")
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    words = [SPELLING.get(w, w) for w in t.split()]
    return " ".join(words)


def is_truncated(t: str) -> bool:
    t = (t or "").strip()
    return t.endswith("…") or t.endswith("...")


def norm_doi(d: str) -> str:
    d = clean_space(d).lower()
    d = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", d)
    d = d.removeprefix("doi:").strip().rstrip(".")
    return d if d.startswith("10.") else ""


DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,;]+", re.I)


def ref_parts(ref: str):
    """Return (surname, first initial, year, doi, short label) for a cited reference."""
    r = clean_space(fold(ref))
    doi = ""
    m = DOI_RE.search(r)
    if m:
        doi = m.group(0).lower().rstrip(".")
    years = re.findall(r"\((\d{4})\)", r) or re.findall(r"\b(1[89]\d\d|20\d\d)\b", r)
    year = years[0] if years else ""
    first = r.split(",")[0].strip()
    toks = first.split()
    surname, ini = "", ""
    if "," in r and len(toks) == 1:  # Scopus: "Davis, F., ..."
        surname = toks[0]
        rest = r.split(",", 2)[1].strip() if r.count(",") >= 1 else ""
        ini = rest[:1]
    elif len(toks) >= 2 and re.fullmatch(r"([A-Z]\.?-?){1,4}", toks[-1]):  # WoS "Davis FD" / Scopus "Davis F.D."
        surname = " ".join(toks[:-1])
        ini = toks[-1][:1]
    elif toks:
        surname = toks[0]
    surname = re.sub(r"[^A-Za-z\- ']", "", surname).strip()
    label = f"{surname.title()} ({year})" if surname and year else r[:40]
    return surname.upper(), ini.upper(), year, doi, label
