"""Fixtures y regla de especificación.

Si la función bajo prueba aún lanza NotImplementedError, el test sale SKIPPED
("pendiente"). En cuanto se implementa, se activa solo y tiene que pasar.
"""

import networkx as nx
import pytest


@pytest.hookimpl(wrapper=True)
def pytest_pyfunc_call(pyfuncitem):
    try:
        return (yield)
    except NotImplementedError as exc:
        pytest.skip(f"pendiente: {exc}")


#            2 (3,4) ---3--- 3 (6,4)
#          /  |               |
#         5   4               4
#        /    |               |
#   0 (0,0)-3-1 (3,0) ---3--- 4 (6,0) -3- 5 (9,0)
#
#   Fuentes: 0 y 5 · Oficina: 1 · Oficina nueva: 4 · Es data/mini.txt
EDGES = [(0, 1, 200, 3), (1, 2, 100, 4), (0, 2, 150, 5), (2, 3, 100, 3), (3, 4, 120, 4), (1, 4, 80, 3), (4, 5, 250, 3)]


def _mini(with_lengths: bool) -> nx.Graph:
    G = nx.Graph(name="mini", office=1, new_office=4, new_nodes=[(3, -2, 90), (10, 1, 60)])
    for n, x, y, src in [(0, 0, 0, 1), (1, 3, 0, 0), (2, 3, 4, 0), (3, 6, 4, 0), (4, 6, 0, 0), (5, 9, 0, 1)]:
        G.add_node(n, x=x, y=y, source=bool(src))
    for u, v, d, length in EDGES:
        G.add_edge(u, v, diameter=d, **({"length": float(length)} if with_lengths else {}))
    return G


@pytest.fixture
def mini_raw() -> nx.Graph:
    """Como sale del parser: sin longitudes."""
    return _mini(False)


@pytest.fixture
def mini() -> nx.Graph:
    """Con longitudes calculadas a mano, para no depender de add_lengths."""
    return _mini(True)
