"""Las preguntas del problema (puntos 2 a 7) y el punto de entrada analyze().

La app, run.py y el notebook llaman SOLO analyze() / analyze_before_after().
Si una función todavía lanza NotImplementedError, su resultado queda en None y
su nombre en Report.pending: nada truena y cada pieza aparece al mergearse.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import networkx as nx

from netlab.algorithms import Tour, all_pairs, dijkstra, max_flow, path_to, solve_tour


@dataclass
class Sector:
    source: int
    nodes: list[int]
    farthest: int          # punto 4: nodo que recibe el agua con más tardanza
    distance: float
    path: list[int]        # camino fuente -> farthest


@dataclass
class Flow:
    source: int
    sink: int
    value: float
    usage: list[tuple[int, int, float, float]]  # (u, v, flujo, capacidad) -> "50 de 200"


@dataclass
class Report:
    graph: nx.Graph
    sectors: list[Sector] | None = None
    closed: list[tuple[int, int]] | None = None
    flows: list[Flow] | None = None
    tour: Tour | None = None
    office: tuple[list, list] | None = None      # (por mediana, por centro): [(nodo, puntaje)]
    tour_new_office: Tour | None = None
    new_edges: list[tuple[int, int, float]] | None = None  # (nuevo, conectado_a, longitud)
    pending: list[str] = field(default_factory=list)


def add_lengths(G: nx.Graph) -> nx.Graph:
    """Punto 2. Copia de G con G.edges[u,v]['length'] euclidiana.  DUEÑA: Nicté."""
    measured=G.copy()

    for u,v in measured.edges:
        start,end=measured.nodes[u],measured.nodes[v]
        measured.edges[u,v]["length"]=math.hypot(end["x"]-start["x"],end["y"]-start["y"])

    return measured


def sectorize(G: nx.Graph) -> tuple[list[Sector], list[tuple[int, int]]]:
    """Puntos 3 y 4.  DUEÑA: Nicté.

    Dijkstra multi-fuente: un sector por fuente; tuberías cerradas = aristas con
    extremos en sectores distintos, como (menor, mayor). Sectores ordenados por
    fuente y nodos ordenados por id.
    """
    sources=sorted(node for node,data in G.nodes(data=True) if data.get("source",False))

    if not sources:
        raise ValueError("No se puede sectorizar una red sin fuentes")
    
    distances,parents,owners=dijkstra(G,sources)
    unreachable=sorted(set(G.nodes)-set(distances))

    if unreachable:
        raise ValueError(f"Nodos sin conexión a una fuente: {unreachable}")

    sectors=[]

    for source in sources:
        nodes=sorted(node for node,owner in owners.items() if owner==source)
        if not nodes:
            continue
        farthest=min(nodes,key=lambda node:(-distances[node],node))
        sectors.append(Sector(source,nodes,farthest,distances[farthest],path_to(parents,farthest)))

    closed=sorted(
        (min(u,v),max(u,v))
        for u,v in G.edges
        if owners[u]!=owners[v]
    )

    return sectors,closed


def sector_flows(G: nx.Graph, sectors: list[Sector], closed: list) -> list[Flow]:
    """Punto 5: flujo fuente -> nodo más lejano usando solo tuberías del sector."""
    closed = {tuple(sorted(e)) for e in closed}
    flows = []
    for s in sectors:
        sub = G.subgraph(s.nodes).edge_subgraph(
            [e for e in G.subgraph(s.nodes).edges if tuple(sorted(e)) not in closed])
        value, flow = max_flow(sub, s.source, s.farthest)
        usage = [(u, v, abs(flow.get((u, v), 0) - flow.get((v, u), 0)), d["diameter"])
                 for u, v, d in sub.edges(data=True)]
        flows.append(Flow(s.source, s.farthest, value, usage))
    return flows


def expand(G: nx.Graph) -> tuple[nx.Graph, list[tuple[int, int, float]]]:
    """Punto 7.  DUEÑA: Nicté.

    Cada nodo de G.graph['new_nodes'] recibe id = max(ids) + 1, + 2... en el orden del
    archivo (los ids pueden tener huecos: en PES los nuevos son 90 y 91) y se une
    al nodo existente más cercano que NO sea fuente, con su diámetro y longitud.
    Regresa (copia expandida con new_nodes vacío, [(nuevo, conectado_a, longitud)]).
    """
    expanded=G.copy()
    newEdges=[]
    pendingNodes=list(G.graph.get("new_nodes",[]))

    for x,y,diameter in pendingNodes:
        x,y,diameter=float(x),float(y),float(diameter)

        if not all(math.isfinite(value) for value in (x,y,diameter)) or diameter<0:
            raise ValueError(f"Datos inválidos para el nodo nuevo {(x,y,diameter)}")
        candidates=[node for node,data in expanded.nodes(data=True) if not data.get("source",False)]
        
        if not candidates:
            raise ValueError("No hay nodos no fuente a los que conectar la expansión")
        
        newNode=max(expanded.nodes,default=0)+1

        connectedTo=min(
            candidates,
            key=lambda node:(math.hypot(expanded.nodes[node]["x"]-x,expanded.nodes[node]["y"]-y),node),
        )

        length=math.hypot(expanded.nodes[connectedTo]["x"]-x,expanded.nodes[connectedTo]["y"]-y)
        expanded.add_node(newNode,x=x,y=y,source=False)
        expanded.add_edge(newNode,connectedTo,diameter=diameter,length=length)
        newEdges.append((newNode,connectedTo,length))

    expanded.graph["new_nodes"]=[]

    return expanded,newEdges


def rank_offices(G: nx.Graph, dist: dict) -> tuple[list, list]:
    """Punto 7: ¿mejor lugar para la oficina?  DUEÑA: Sylvie.

    Un recorrido cerrado mide lo mismo empiece donde empiece, así que se compara con:
    mediana (menor SUMA de distancias) y centro (menor distancia MÁXIMA).
    Regresa dos listas [(nodo, puntaje)] de mejor a peor; empates: id menor primero.
    """
    median = sorted([(n, sum(dist[n].values())) for n in dist], key=lambda x: (x[1], x[0]))
    center = sorted([(n, max(dist[n].values())) for n in dist], key=lambda x: (x[1], x[0]))
    return median, center


def _step(report: Report, name: str, fn, *args):
    try:
        return fn(*args)
    except NotImplementedError:
        report.pending.append(name)
        return None


def analyze(G: nx.Graph, budget_s: float = 5, seed: int = 7) -> Report:
    r = Report(graph=G)
    if not all("length" in d for *_, d in G.edges(data=True)):
        measured = _step(r, "longitudes", add_lengths, G)
        if measured is None:
            r.pending += ["sectores", "flujo", "ruta", "oficina"]
            return r
        r.graph = G = measured

    found = _step(r, "sectores", sectorize, G)
    if found:
        r.sectors, r.closed = found
        r.flows = _step(r, "flujo", sector_flows, G, r.sectors, r.closed)

    dist = _step(r, "distancias", all_pairs, G)
    if dist:
        r.tour = _step(r, "ruta", solve_tour, G, G.graph["office"], dist, budget_s, seed)
        r.office = _step(r, "oficina", rank_offices, G, dist)
        if G.graph.get("new_office") is not None:
            r.tour_new_office = _step(r, "ruta oficina nueva", solve_tour,
                                      G, G.graph["new_office"], dist, budget_s, seed)
    return r


def analyze_before_after(G: nx.Graph, budget_s: float = 5, seed: int = 7) -> tuple[Report, Report | None]:
    """Punto 7: mismo análisis antes y después de agregar los nodos nuevos."""
    before = analyze(G, budget_s, seed)
    try:
        expanded, new_edges = expand(before.graph)
    except NotImplementedError:
        return before, None
    after = analyze(expanded, budget_s, seed)
    after.new_edges = new_edges
    return before, after
