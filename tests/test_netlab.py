"""Especificación de netlab. Valores calculados a mano sobre data/mini.txt.

No se modifican: si crees que uno está mal, dilo en el PR.
"""

import math
from itertools import pairwise, permutations
from pathlib import Path

import networkx as nx
import pytest

from netlab.algorithms import dijkstra, max_flow, path_to, solve_tour
from netlab.analysis import Report, add_lengths, analyze_before_after, expand, rank_offices, sector_flows, sectorize
from netlab.io import parse, read, render_report

DATA = Path(__file__).resolve().parents[1] / "data"
MINI = DATA / "mini.txt"


# ---------------------------------------------------------------- Nicté

def test_parse_mini():
    G = read(MINI)
    assert G.graph["name"] == "mini" and G.graph["office"] == 1 and G.graph["new_office"] == 4
    assert G.number_of_nodes() == 6 and G.number_of_edges() == 7
    assert [n for n, d in G.nodes(data=True) if d["source"]] == [0, 5]
    assert G.edges[4, 5]["diameter"] == 250
    assert G.graph["new_nodes"] == [(3, -2, 90), (10, 1, 60)]


# Valores leídos a mano de los archivos de Teams. PES lista 99 aristas pero 28-30 está dos veces.
INSTANCES = {
    #       nodos aristas fuentes  oficina nuevos oficina_nueva id_max
    "FOS": (37, 58, [7, 37], 4, 2, 9, 37),
    "HAN": (32, 34, [1, 13], 29, 3, 15, 32),
    "NYT": (20, 21, [17, 19], 5, 3, 13, 20),
    "PES": (71, 98, [1, 7], 51, 2, 3, 89),
}


@pytest.mark.parametrize("name", INSTANCES)
def test_parse_instancias_reales(name):
    nodes, edges, sources, office, new, new_office, max_id = INSTANCES[name]
    G = read(DATA / f"{name}.txt")
    assert (G.number_of_nodes(), G.number_of_edges()) == (nodes, edges)
    assert sorted(n for n, d in G.nodes(data=True) if d["source"]) == sources
    assert (G.graph["office"], len(G.graph["new_nodes"]), G.graph["new_office"], max(G.nodes)) == (
        office, new, new_office, max_id)
    assert all(isinstance(d["x"], float) for _, d in G.nodes(data=True))
    assert all(isinstance(d["diameter"], float) for *_, d in G.edges(data=True))


def test_parse_formato_windows_y_alias():
    text = ("3 2\r\n[NODES]\r\n2 1.5 0 0\r\n3 3 4 0\r\n1 0 0 1\r\n[EDGES]\r\n1 2 50.0 \r\n2 3 20 \r\n"
            "[OFFICES]\r\n2\r\n[NEW NODES]\r\n5 5 10\r\n[NEW OFFICE]\r\n3")
    G = parse(text, "t")
    assert sorted(G.nodes) == [1, 2, 3] and G.nodes[2]["x"] == 1.5 and G.nodes[1]["source"]
    assert G.edges[2, 1]["diameter"] == 50 and G.graph["office"] == 2
    assert G.graph["new_nodes"] == [(5, 5, 10)] and G.graph["new_office"] == 3


def test_parse_tuberia_repetida():
    base = "2 2\n[NODES]\n1 0 0 1\n2 1 0 0\n[EDGES]\n1 2 {a}\n2 1 {b}\n[OFFICE]\n2\n"
    assert parse(base.format(a=101, b=101)).edges[1, 2]["diameter"] == 101  # misma tubería
    assert parse(base.format(a=100, b=50)).edges[1, 2]["diameter"] == 150  # tuberías en paralelo


@pytest.mark.parametrize("text, problem", [
    ("2 1\n[NODES]\n1 0 0 1\n2 1 1 0\n[OFFICE]\n2\n", "EDGES"),
    ("3 1\n[NODES]\n1 0 0 1\n2 1 1 0\n[EDGES]\n1 2 5\n[OFFICE]\n2\n", "encabezado"),
    ("2 1\n[NODES]\n1 0 0 1\n2 1 1 0\n[EDGES]\n1 9 5\n[OFFICE]\n2\n", "9"),
])
def test_parse_errores_claros(text, problem):
    with pytest.raises(ValueError, match=problem):
        parse(text)


def test_longitudes(mini_raw, mini):
    G = add_lengths(mini_raw)
    for u, v in mini.edges:
        assert G.edges[u, v]["length"] == pytest.approx(mini.edges[u, v]["length"])
    assert "length" not in mini_raw.edges[0, 1]  # no modifica el original


def test_dijkstra_una_fuente(mini):
    dist, parent, _ = dijkstra(mini, [0])
    assert dist == pytest.approx({0: 0, 1: 3, 2: 5, 3: 8, 4: 6, 5: 9})
    assert path_to(parent, 3) == [0, 2, 3]


def test_dijkstra_varias_fuentes(mini):
    dist, _, owner = dijkstra(mini, [0, 5])
    assert dist == pytest.approx({0: 0, 1: 3, 2: 5, 3: 7, 4: 3, 5: 0})
    assert owner == {0: 0, 1: 0, 2: 0, 3: 5, 4: 5, 5: 5}


def test_dijkstra_empate_gana_fuente_menor():
    G = nx.Graph()
    G.add_edge(0, 1, length=2.0)
    G.add_edge(1, 2, length=2.0)
    assert dijkstra(G, [2, 0])[2][1] == 0

def test_dijkstra_rechaza_pesos_negativos():
    G = nx.Graph()
    G.add_edge(0, 1, length=-1)
    with pytest.raises(ValueError, match="Peso inválido"):
        dijkstra(G, [0])


def test_dijkstra_igual_a_networkx(mini):
    for s in mini.nodes:
        assert dijkstra(mini, [s])[0] == pytest.approx(nx.single_source_dijkstra_path_length(mini, s, weight="length"))


def test_sectores_y_frescura(mini):
    sectors, closed = sectorize(mini)
    assert [(s.source, s.nodes) for s in sectors] == [(0, [0, 1, 2]), (5, [3, 4, 5])]
    assert sorted(closed) == [(1, 4), (2, 3)]
    assert [(s.farthest, s.distance) for s in sectors] == [(2, pytest.approx(5)), (3, pytest.approx(7))]
    assert sectors[1].path == [5, 4, 3]


def test_expansion(mini):
    G, new_edges = expand(mini)
    # 6 (3,-2) -> 1 a distancia 2. 7 (10,1) -> 4, NO a 5 aunque está más cerca: 5 es fuente.
    assert new_edges == [(6, 1, pytest.approx(2.0)), (7, 4, pytest.approx(math.sqrt(17)))]
    assert G.number_of_nodes() == 8 and G.edges[7, 4]["diameter"] == 60
    assert G.graph["new_nodes"] == [] and not G.nodes[6]["source"]


def test_expansion_con_ids_con_huecos():
    G = nx.Graph(name="t", office=5, new_office=None, new_nodes=[(0, 1, 7)])
    G.add_node(1, x=0.0, y=0.0, source=True)
    G.add_node(5, x=1.0, y=0.0, source=False)
    G.add_node(9, x=0.0, y=3.0, source=False)
    G.add_edge(1, 5, diameter=10, length=1.0)
    G.add_edge(5, 9, diameter=10, length=3.2)
    H, new_edges = expand(G)
    assert new_edges == [(10, 5, pytest.approx(math.sqrt(2)))]  # id 10 = max + 1; 1 es fuente


# ---------------------------------------------------------------- Jorge

def test_flujo_serie_y_paralelo():
    serie = nx.Graph([(0, 1, {"diameter": 10}), (1, 2, {"diameter": 4})])
    paralelo = nx.Graph([(0, 1, {"diameter": 3}), (1, 3, {"diameter": 3}), (0, 2, {"diameter": 5}),
                         (2, 3, {"diameter": 5})])
    assert max_flow(serie, 0, 2)[0] == 4
    assert max_flow(paralelo, 0, 3)[0] == 8


def test_flujo_no_dirigido():
    G = nx.Graph([(0, 1, {"diameter": 5}), (1, 2, {"diameter": 5})])
    assert max_flow(G, 2, 0)[0] == 5  # falla con el bug de max_flow.cpp


def test_flujo_por_sector(mini):
    flows = sector_flows(mini, *sectorize(mini))
    assert [(f.source, f.sink, f.value) for f in flows] == [(0, 2, pytest.approx(250)), (5, 3, pytest.approx(120))]


def test_ruta_optima(mini):
    t = solve_tour(mini, 1, budget_s=1)
    d = dict(nx.all_pairs_dijkstra_path_length(mini, weight="length"))
    rest = [n for n in mini.nodes if n != 1]
    best = min(sum(d[a][b] for a, b in pairwise((1, *p, 1))) for p in permutations(rest))
    assert t.walk[0] == t.walk[-1] == 1 and set(t.walk) == set(mini.nodes)
    assert all(mini.has_edge(a, b) for a, b in pairwise(t.walk))
    assert t.total == pytest.approx(best) == pytest.approx(sum(length for *_, length in t.legs))


def test_pipeline_nunca_truena(mini_raw):
    before, after = analyze_before_after(mini_raw, budget_s=0.5)
    assert isinstance(before, Report)


# ---------------------------------------------------------------- Sylvie

def test_oficina_en_estrella():
    G = nx.star_graph(4)
    dist = dict(nx.all_pairs_shortest_path_length(G))
    median, center = rank_offices(G, dist)
    assert median[0] == (0, 4) and center[0] == (0, 1)
    assert [n for n, _ in median[1:]] == [1, 2, 3, 4]  # empate: id menor primero


def test_reporte_txt(mini):
    text = render_report(Report(graph=mini))
    assert text.startswith("INSTANCIA: mini") and "5.000" in text
    assert all(f"PUNTO {n}" in text for n in range(2, 8))
