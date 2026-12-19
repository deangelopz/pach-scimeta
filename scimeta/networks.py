"""Science mapping: co-occurrence, co-authorship, co-citation and bibliographic
coupling networks, clustering, centrality, the thematic map and exports."""
from __future__ import annotations

import itertools
import os
from collections import Counter, defaultdict

import networkx as nx
import pandas as pd

from . import normalise as N

KIND_INFO = {
    "keywords": ("Keyword co-occurrence", "Keyword", "Occurrences"),
    "authors": ("Co-authorship (authors)", "Author", "Documents"),
    "countries": ("Co-authorship (countries)", "Country", "Documents"),
    "cocitation": ("Co-citation (references)", "Cited reference", "Citations"),
    "coupling": ("Bibliographic coupling (documents)", "Document", "Cited references"),
}


def _items(records, kind):
    if kind == "keywords":
        return [r.get("keywords", []) for r in records]
    if kind == "authors":
        return [r["authors"] for r in records]
    if kind == "countries":
        return [r["countries"] for r in records]
    if kind == "cocitation":
        return [r.get("ref_keys", []) for r in records]
    raise ValueError(kind)


def build_network(records, kind="keywords", min_occ=2, top_n=100, ref_labels=None,
                  counting="full", exclude=None):
    """Return a networkx Graph with node attrs occ/label and edge attrs weight/assoc."""
    G = nx.Graph()
    if kind == "coupling":
        return _coupling(records, min_occ, top_n)
    exclude = set(exclude or ())
    docs = [[i for i in dict.fromkeys(x) if i not in exclude] for x in _items(records, kind)]
    occ = Counter(i for d in docs for i in d)
    keep = [k for k, v in occ.most_common() if v >= min_occ][:top_n]
    keep_set = set(keep)
    for k in keep:
        label = k
        if kind == "authors":
            label = N.author_display(k)
        elif kind == "cocitation" and ref_labels:
            label = ref_labels.get(k, k)
        G.add_node(k, occ=occ[k], label=label)
    co = Counter()
    for d in docs:
        d = [i for i in d if i in keep_set]
        if len(d) < 2:
            continue
        w = 1.0 / (len(d) - 1) if counting == "fractional" else 1.0
        for a, b in itertools.combinations(sorted(d), 2):
            co[(a, b)] += w
    _add_edges(G, co)
    G.graph.update({"kind": kind, "min_occ": min_occ, "top_n": top_n, "counting": counting,
                    "candidates": sum(1 for v in occ.values() if v >= min_occ)})
    return G


def _coupling(records, min_occ, top_n):
    docs = [r for r in records if r.get("ref_keys")]
    docs.sort(key=lambda r: -(r.get("cited_by") or 0))
    docs = docs[:top_n]
    G = nx.Graph()
    for r in docs:
        fa = N.author_display(r["authors"][0]).split(",")[0] if r["authors"] else "Anon."
        G.add_node(r["id"], occ=len(r["ref_keys"]), label=f"{fa} ({r['year']})", cites=r["cited_by"] or 0)
    co = Counter()
    sets = {r["id"]: set(r["ref_keys"]) for r in docs}
    ids = list(sets)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            s = len(sets[a] & sets[b])
            if s >= min_occ:
                co[(a, b)] = s
    _add_edges(G, co)
    G.graph.update({"kind": "coupling", "min_occ": min_occ, "top_n": top_n, "counting": "full",
                    "candidates": len([r for r in records if r.get("ref_keys")])})
    return G


def _add_edges(G, co):
    if not co:
        return
    total = sum(co.values())
    strength = Counter()
    for (a, b), w in co.items():
        strength[a] += w
        strength[b] += w
    for (a, b), w in co.items():
        # association strength (van Eck and Waltman, 2009), scaled for readability
        assoc = 2 * total * w / (strength[a] * strength[b])
        G.add_edge(a, b, weight=w, assoc=assoc, dist=1.0 / assoc)


def cluster(G, resolution=1.0, seed=42, min_size=2):
    """Louvain clustering on association strength; clusters numbered by size."""
    if G.number_of_edges() == 0:
        for n in G:
            G.nodes[n]["cluster"] = 0
        return []
    comms = nx.community.louvain_communities(G, weight="assoc", resolution=resolution, seed=seed)
    comms = sorted(comms, key=lambda c: -sum(G.nodes[n]["occ"] for n in c))
    big = [c for c in comms if len(c) >= min_size]
    small = [n for c in comms if len(c) < min_size for n in c]
    for i, c in enumerate(big, 1):
        for n in c:
            G.nodes[n]["cluster"] = i
    for n in small:  # isolated or tiny: join the cluster of its strongest neighbour
        nb = max(G[n].items(), key=lambda kv: kv[1]["weight"], default=(None, None))[0]
        G.nodes[n]["cluster"] = G.nodes[nb]["cluster"] if nb is not None and "cluster" in G.nodes[nb] else 0
    return big


def node_table(G) -> pd.DataFrame:
    kind = G.graph.get("kind", "keywords")
    _, item, occ_name = KIND_INFO[kind]
    bet = nx.betweenness_centrality(G, weight="dist") if G.number_of_edges() else {}
    clo = nx.closeness_centrality(G, distance="dist") if G.number_of_edges() else {}
    rows = []
    for n, d in G.nodes(data=True):
        rows.append({item: d["label"], "Cluster": d.get("cluster", 0), occ_name: d["occ"],
                     "Links": G.degree(n), "Total link strength": round(G.degree(n, weight="weight"), 2),
                     "Betweenness": round(bet.get(n, 0), 4), "Closeness": round(clo.get(n, 0), 4)})
    return pd.DataFrame(rows).sort_values(["Cluster", occ_name], ascending=[True, False]).reset_index(drop=True)


def cluster_table(G, top_terms=5) -> pd.DataFrame:
    by = defaultdict(list)
    for n, d in G.nodes(data=True):
        by[d.get("cluster", 0)].append((d["occ"], d["label"]))
    rows = []
    for c in sorted(by):
        items = sorted(by[c], reverse=True)
        rows.append({"Cluster": c, "Items": len(items),
                     "Total occurrences": sum(o for o, _ in items),
                     "Leading items": "; ".join(l for _, l in items[:top_terms])})
    return pd.DataFrame(rows)


def cluster_names(G, k=3):
    t = cluster_table(G, top_terms=k)
    return {int(r.Cluster): r["Leading items"].replace("; ", ", ") for _, r in t.iterrows()}


def layout(G, seed=42):
    if G.number_of_nodes() == 0:
        return {}
    H = G.copy()
    mx = max((d["assoc"] for *_, d in H.edges(data=True)), default=1)
    for a, b, d in H.edges(data=True):
        d["lw"] = d["assoc"] / mx
    k = 1.6 / max(1, G.number_of_nodes()) ** 0.5
    pos = nx.spring_layout(H, weight="lw", k=k, iterations=600, seed=seed)
    return pos


# ------------------------------------------------------------ thematic map
def thematic_map(records, min_occ=3, top_n=250, resolution=1.0, seed=42, exclude=None):
    """Callon centrality and density for keyword clusters (as in bibliometrix)."""
    G = build_network(records, "keywords", min_occ=min_occ, top_n=top_n, exclude=exclude)
    cluster(G, resolution=resolution, seed=seed)
    occ = nx.get_node_attributes(G, "occ")
    rows = []
    by = defaultdict(list)
    for n, d in G.nodes(data=True):
        by[d["cluster"]].append(n)
    for c, nodes in by.items():
        ns = set(nodes)
        internal = external = 0.0
        for a, b, d in G.edges(data=True):
            e = d["weight"] ** 2 / (occ[a] * occ[b])  # equivalence index
            if a in ns and b in ns:
                internal += e
            elif a in ns or b in ns:
                external += e
        top = sorted(nodes, key=lambda n: -occ[n])
        rows.append({"Cluster": c, "Theme": ", ".join(top[:3]), "Keywords": len(nodes),
                     "Occurrences": sum(occ[n] for n in nodes),
                     "Callon centrality": round(10 * external, 3),
                     "Callon density": round(100 * internal / len(nodes), 3),
                     "All keywords": "; ".join(top)})
    df = pd.DataFrame(rows)
    if df.empty:
        return df, G
    mc, md = df["Callon centrality"].median(), df["Callon density"].median()
    q = []
    for _, r in df.iterrows():
        hc, hd = r["Callon centrality"] >= mc, r["Callon density"] >= md
        q.append("Motor themes" if hc and hd else "Niche themes" if hd else
                 "Basic themes" if hc else "Emerging or declining themes")
    df["Quadrant"] = q
    df = df.sort_values("Occurrences", ascending=False).reset_index(drop=True)
    df.attrs["median_centrality"], df.attrs["median_density"] = mc, md
    return df, G


# ------------------------------------------------------------------ export
def export_vosviewer(G, pos, folder, name):
    os.makedirs(folder, exist_ok=True)
    ids = {n: i for i, n in enumerate(G.nodes(), 1)}
    _, _, occ_name = KIND_INFO[G.graph.get("kind", "keywords")]
    with open(os.path.join(folder, f"{name}_vos_map.txt"), "w", encoding="utf-8") as f:
        f.write(f"id\tlabel\tx\ty\tcluster\tweight<Links>\tweight<Total link strength>\tweight<{occ_name}>\n")
        for n, d in G.nodes(data=True):
            x, y = pos.get(n, (0, 0))
            f.write(f"{ids[n]}\t{d['label']}\t{x:.4f}\t{y:.4f}\t{d.get('cluster', 0)}\t"
                    f"{G.degree(n)}\t{G.degree(n, weight='weight'):.2f}\t{d['occ']}\n")
    with open(os.path.join(folder, f"{name}_vos_network.txt"), "w", encoding="utf-8") as f:
        for a, b, d in G.edges(data=True):
            f.write(f"{ids[a]}\t{ids[b]}\t{d['weight']:.3f}\n")
    H = nx.Graph()
    for n, d in G.nodes(data=True):
        H.add_node(str(n), label=str(d["label"]), occurrences=int(d["occ"]), cluster=int(d.get("cluster", 0)))
    for a, b, d in G.edges(data=True):
        H.add_edge(str(a), str(b), weight=float(d["weight"]))
    nx.write_gexf(H, os.path.join(folder, f"{name}.gexf"))
    P = nx.Graph()
    P.add_nodes_from(H.nodes())
    P.add_weighted_edges_from((a, b, d["weight"]) for a, b, d in H.edges(data=True))
    nx.write_pajek(P, os.path.join(folder, f"{name}.net"))


def generic_keywords(records, share=0.6):
    """Keywords in more than `share` of documents act like search terms: they link to
    everything and hide the structure, so they are left out of the maps."""
    n = len(records)
    c = Counter(k for r in records for k in set(r.get("keywords", [])))
    return sorted(k for k, v in c.items() if v / max(1, n) > share)
