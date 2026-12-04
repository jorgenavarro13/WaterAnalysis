"""Algoritmos de diseño propio. networkx se usa como estructura de datos (G.adj,
atributos), no para resolver: el diseño del algoritmo es nuestro.
"""

from __future__ import annotations

import math
import random
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from queue import PriorityQueue

import networkx as nx


def dijkstra(G: nx.Graph, sources, weight: str = "length") -> tuple[dict, dict, dict]:
    """Dijkstra desde una o varias fuentes.  DUEÑA: Nicté.

    Regresa (dist, parent, owner):
        dist[n]   distancia mínima a la fuente más cercana
        parent[n] nodo anterior en ese camino (None en las fuentes)
        owner[n]  fuente que alcanzó a n
    Reglas: usar PriorityQueue; si dos fuentes empatan en distancia, gana la de id menor.
    Referencia: AlgoritmosAvanzadosValentina/Dijkstra.cpp. O((V + E) log V).
    """
    sourceNodes=sorted(set(sources))

    if not sourceNodes:
        raise ValueError("Dijkstra requiere al menos una fuente")
    missingSources=[source for source in sourceNodes if source not in G]

    if missingSources:
        raise ValueError(f"Fuentes que no existen en el grafo: {missingSources}")

    weights={}

    for u,v,data in G.edges(data=True):
        
        if weight not in data:
            raise ValueError(f"La arista ({u}, {v}) no tiene el atributo {weight!r}")
        edgeWeight=float(data[weight])

        if not math.isfinite(edgeWeight) or edgeWeight<0:
            raise ValueError(f"Peso inválido en la arista ({u}, {v}): {edgeWeight}")
        
        weights[(u,v)]=edgeWeight
        weights[(v,u)]=edgeWeight

    distances={source:0.0 for source in sourceNodes}
    parents={source:None for source in sourceNodes}
    owners={source:source for source in sourceNodes}
    priority_queue=PriorityQueue()
    for source in sourceNodes:
        priority_queue.put((0.0,source,source))

    while not priority_queue.empty():
        distance,owner,node=priority_queue.get()

        if distance!=distances.get(node) or owner!=owners.get(node):
            continue
        
        for neighbor in G.adj[node]:
            candidate=distance+weights[(node,neighbor)]
            current=distances.get(neighbor,math.inf)
            currentOwner=owners.get(neighbor)
            if candidate<current or (candidate==current and owner<currentOwner):
                distances[neighbor]=candidate
                parents[neighbor]=node
                owners[neighbor]=owner
                priority_queue.put((candidate,owner,neighbor))

    return distances,parents,owners


def path_to(parent: dict, node) -> list:
    """Reconstruye el camino fuente -> node a partir de parent."""
    path = [node]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    return path[::-1]


def all_pairs(G: nx.Graph) -> dict:
    """Distancias entre todos los pares: un Dijkstra por nodo."""
    return {n: dijkstra(G, [n])[0] for n in G.nodes}


def max_flow(G: nx.Graph, source, sink, capacity: str = "diameter") -> tuple[float, dict]:
    """Edmonds-Karp sobre tuberías NO dirigidas.  DUEÑO: Jorge.

    Regresa (valor, flujo) con flujo[(u, v)] = cantidad que va de u a v (> 0).
    Cada tubería arranca con capacidad residual completa en los dos sentidos, así que
    un camino puede usarla de regreso aunque otro ya la haya usado de ida. O(V E^2).
    """
    residual: dict[tuple, float] = defaultdict(float)
    adj: dict = defaultdict(set)
    for u, v, data in G.edges(data=True):
        c = float(data[capacity])
        residual[(u, v)] += c
        residual[(v, u)] += c
        adj[u].add(v)
        adj[v].add(u)
    original = dict(residual)

    def augmenting_path() -> list | None:
        parent = {source: None}
        queue = deque([source])
        while queue:
            u = queue.popleft()
            if u == sink:
                break
            for v in adj[u]:
                if v not in parent and residual[(u, v)] > 0:
                    parent[v] = u
                    queue.append(v)
        if sink not in parent:
            return None
        return path_to(parent, sink)

    total = 0.0
    while (path := augmenting_path()) is not None:
        hops = list(zip(path, path[1:], strict=False))
        bottleneck = min(residual[(a, b)] for a, b in hops)
        for a, b in hops:
            residual[(a, b)] -= bottleneck
            residual[(b, a)] += bottleneck
        total += bottleneck

    flow: dict[tuple, float] = {}
    seen = set()
    for (u, v) in original:
        if (u, v) in seen or (v, u) in seen:
            continue
        seen.add((u, v))
        net = original[(u, v)] - residual[(u, v)]
        if net > 1e-9:
            flow[(u, v)] = net
        elif net < -1e-9:
            flow[(v, u)] = -net
    return total, flow


@dataclass
class Tour:
    walk: list            # recorrido real por tuberías, empieza y termina en la oficina
    legs: list            # [(u, v, longitud)] por cada tubería recorrida
    total: float


def solve_tour(G: nx.Graph, start, dist: dict | None = None, budget_s: float = 5, seed: int = 7) -> Tour:
    """Ruta que visita todos los nodos desde start y regresa.  DUEÑO: Jorge.

    Recocido simulado (simulated annealing) sobre el orden de visita:

        S = solución inicial aleatoria; SBest = S; temp = temperatura
        mientras quede presupuesto:
            S' = vecino aleatorio de S                  
            aceptar S' si es mejor, o con prob. exp(-delta/temp) si no
            enfriar temp
            si S' es mejor que SBest, SBest = S'
        regresar SBest

    El vecino aleatorio invierte un tramo del orden
    entre dos paradas elegidas al azar. `temp` arranca en la longitud promedio
    de un tramo de la solución inicial y se enfría linealmente hasta agotar
    `budget_s`. Al final, cada salto entre dos paradas de SBest se expande a
    las tuberías reales del camino más corto entre ellas (puede repetir
    tuberías: no es un recorrido simple).
    """
    nodes = list(G.nodes)
    if len(nodes) == 1:
        return Tour(walk=[start], legs=[], total=0.0)

    parents = {}
    computed_dist = {}
    for n in nodes:
        d, parent, _ = dijkstra(G, [n])
        computed_dist[n] = d
        parents[n] = parent
    if dist is None:
        dist = computed_dist

    rng = random.Random(seed)
    others = [n for n in nodes if n != start]

    def tour_length(order: list) -> float:
        return sum(dist[order[i]][order[i + 1]] for i in range(len(order) - 1))

    def random_neighbor(order: list) -> list:
        """Vecino aleatorio: invierte un tramo interior elegido al azar."""
        n = len(order)
        if n < 4:
            return order[:]
        i, j = sorted(rng.sample(range(1, n - 1), 2))
        neighbor = order[:]
        neighbor[i:j + 1] = reversed(neighbor[i:j + 1])
        return neighbor

    S = [start, *rng.sample(others, len(others)), start]
    s_len = tour_length(S)
    best, best_len = S, s_len

    start_time = time.monotonic()
    deadline = start_time + budget_s
    temp0 = max(s_len / max(len(S) - 1, 1), 1e-9)  # longitud promedio de un tramo

    while time.monotonic() < deadline:
        elapsed_fraction = (time.monotonic() - start_time) / budget_s
        temp = temp0 * max(1.0 - elapsed_fraction, 1e-6)  # enfriamiento lineal

        candidate = random_neighbor(S)
        candidate_len = tour_length(candidate)
        delta = candidate_len - s_len
        accept_prob = math.exp(-delta / temp)
        if delta < 0 or rng.random() <= accept_prob:
            S, s_len = candidate, candidate_len

        if candidate_len < best_len:
            best, best_len = candidate, candidate_len

    walk = [start]
    legs = []
    for a, b in zip(best, best[1:], strict=False):
        path = path_to(parents[a], b)
        for u, v in zip(path, path[1:], strict=False):
            legs.append((u, v, G.edges[u, v]["length"]))
            walk.append(v)
    return Tour(walk=walk, legs=legs, total=sum(length for *_, length in legs))
