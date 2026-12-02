"""Algoritmos de diseño propio. networkx se usa como estructura de datos (G.adj,
atributos), no para resolver: el diseño del algoritmo es nuestro.
"""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx


def dijkstra(G: nx.Graph, sources, weight: str = "length") -> tuple[dict, dict, dict]:
    """Dijkstra desde una o varias fuentes.  DUEÑA: Nicté.

    Regresa (dist, parent, owner):
        dist[n]   distancia mínima a la fuente más cercana
        parent[n] nodo anterior en ese camino (None en las fuentes)
        owner[n]  fuente que alcanzó a n
    Reglas: usar heapq; si dos fuentes empatan en distancia, gana la de id menor.
    Referencia: AlgoritmosAvanzadosValentina/Dijkstra.cpp. O((V + E) log V).
    """
    raise NotImplementedError("dijkstra: pendiente (Nicté)")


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
    Referencia: MaxFlow/max_flow.cpp, corrigiendo que una tubería no dirigida
    tiene capacidad en ambos sentidos (el .cpp pone graph[v][u] = 0). O(V E^2).
    """
    raise NotImplementedError("max_flow: pendiente (Jorge)")


@dataclass
class Tour:
    walk: list            # recorrido real por tuberías, empieza y termina en la oficina
    legs: list            # [(u, v, longitud)] por cada tubería recorrida
    total: float


def solve_tour(G: nx.Graph, start, dist: dict | None = None, budget_s: float = 5, seed: int = 7) -> Tour:
    """Ruta que visita todos los nodos desde start y regresa.  DUEÑO: Jorge.

    TSP sobre all_pairs: vecino más cercano -> 2-opt -> Or-opt -> búsqueda local
    iterada con tiempo límite y semilla. Cada salto se expande a tuberías reales.
    """
    raise NotImplementedError("solve_tour: pendiente (Jorge)")
