import sys
sys.stdout.reconfigure(encoding="utf-8")

import time
from itertools import combinations
from collections import Counter
from typing import Optional

import requests
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OPENALEX = "https://api.openalex.org"
MAILTO = "you@example.com"


def resolve_concept(topic: str) -> dict:
    resp = requests.get(f"{OPENALEX}/concepts",
                        params={"search": topic, "per_page": 1, "mailto": MAILTO}, timeout=30)
    resp.raise_for_status()
    results = resp.json()["results"]
    if not results:
        raise ValueError(f"No concept found for topic: {topic!r}")
    c = results[0]
    return {"id": c["id"].split("/")[-1], "name": c["display_name"], "works_count": c["works_count"]}


def fetch_works(concept_id: str, n_works: int = 200, from_year: int = 2015) -> list:
    collected, cursor = [], "*"
    while len(collected) < n_works:
        resp = requests.get(f"{OPENALEX}/works", params={
            "filter": f"concepts.id:{concept_id},from_publication_date:{from_year}-01-01",
            "sort": "cited_by_count:desc",
            "per_page": min(200, n_works - len(collected)),
            "cursor": cursor,
            "select": "id,title,publication_year,cited_by_count,authorships,concepts",
            "mailto": MAILTO,
        }, timeout=30)
        resp.raise_for_status()
        page = resp.json()
        collected.extend(page["results"])
        cursor = page["meta"].get("next_cursor")
        if not cursor or not page["results"]:
            break
        time.sleep(0.2)
    return collected[:n_works]


def works_to_dataframe(works: list) -> pd.DataFrame:
    rows = []
    for w in works:
        authorships = w.get("authorships", [])
        rows.append({
            "title": w.get("title") or "",
            "year": w.get("publication_year"),
            "citations": w.get("cited_by_count", 0),
            "n_authors": len(authorships),
            "authors": [a["author"]["display_name"] for a in authorships],
            "institutions": sorted({i["display_name"] for a in authorships for i in a.get("institutions", [])}),
            "concepts": [c["display_name"] for c in w.get("concepts", []) if c["level"] >= 1][:8],
        })
    return pd.DataFrame(rows)


def build_coauthorship_network(df: pd.DataFrame) -> nx.Graph:
    G = nx.Graph()
    for _, row in df.iterrows():
        authors = sorted(set(row["authors"]))
        for a in authors:
            if G.has_node(a):
                G.nodes[a]["papers"] += 1
            else:
                G.add_node(a, papers=1)
        for a, b in combinations(authors, 2):
            if G.has_edge(a, b):
                G[a][b]["weight"] += 1
            else:
                G.add_edge(a, b, weight=1)
    return G


def build_concept_network(df: pd.DataFrame, min_weight: int = 2) -> nx.Graph:
    G = nx.Graph()
    for _, row in df.iterrows():
        concepts = sorted(set(row["concepts"]))
        for a, b in combinations(concepts, 2):
            if G.has_edge(a, b):
                G[a][b]["weight"] += 1
            else:
                G.add_edge(a, b, weight=1)
    G.remove_edges_from([(a, b) for a, b, w in G.edges(data="weight") if w < min_weight])
    G.remove_nodes_from(list(nx.isolates(G)))
    return G


def detect_communities(G: nx.Graph) -> dict:
    communities = nx.algorithms.community.greedy_modularity_communities(G, weight="weight")
    partition = {}
    for cid, nodes in enumerate(communities):
        for n in nodes:
            partition[n] = cid
    return partition


print("=== RUN ===")
results = {}
for topic in ["social network analysis", "recommender systems"]:
    concept = resolve_concept(topic)
    works = fetch_works(concept["id"], n_works=200, from_year=2015)
    df = works_to_dataframe(works)
    co = build_coauthorship_network(df)
    cn = build_concept_network(df)
    part = detect_communities(co)
    results[topic] = (concept, df, co, cn, part)
    n_comp = nx.number_connected_components(co)
    giant = co.subgraph(max(nx.connected_components(co), key=len))
    print(f"\nTOPIC: {topic} -> {concept['name']} (works_count={concept['works_count']})")
    print(f"  papers={len(df)}  authors={co.number_of_nodes()}  collabs={co.number_of_edges()}  components={n_comp}  giant={giant.number_of_nodes()}")
    print(f"  communities={len(set(part.values()))}  concept_net nodes={cn.number_of_nodes()} edges={cn.number_of_edges()}")
    top = sorted(co.degree(weight="weight"), key=lambda x: -x[1])[:5]
    print("  top authors:", [f"{a} ({d})" for a, d in top])
    top_cited = df.sort_values("citations", ascending=False).iloc[0]
    print(f"  most cited: {top_cited['citations']} - {top_cited['title'][:60]}")
