"""Interfaz.  streamlit run app.py

Solo muestra: todo cálculo sale de netlab.analysis.analyze_before_after().
Cada sección es una función; cada quien trabaja en la suya.
"""

from html import escape
from pathlib import Path

import networkx as nx
import pandas as pd
import streamlit as st

from netlab.analysis import Report, analyze_before_after
from netlab.io import parse
from netlab.plots import network_figure

st.set_page_config(page_title="Water Analysis", page_icon="💧", layout="wide")
st.markdown(f"<style>{Path('style.css').read_text()}</style>", unsafe_allow_html=True)
DATA = Path("data")


# ------------------------------------------------------------- piezas visuales (Sylvie)

def html(text: str) -> None:
    st.markdown(text, unsafe_allow_html=True)


def header(index: int, title: str, lead: str) -> None:
    html(f'<div class="section-header"><span class="section-index">{index:02d}</span><div>'
         f'<h2 class="section-title">{escape(title)}</h2><p class="section-lead">{escape(lead)}</p></div></div>')


def stats(items: dict) -> None:
    html('<div class="stats">' + "".join(
        f'<div class="stat"><span class="stat-label">{escape(k)}</span>'
        f'<span class="stat-value">{escape(str(v))}</span></div>' for k, v in items.items()) + "</div>")


def pending(what: str) -> None:
    html(f'<p class="pending">Pendiente: {escape(what)}</p>')


def table(rows: list, columns: list) -> None:
    st.dataframe(pd.DataFrame(rows, columns=columns), hide_index=True, use_container_width=True)


# ------------------------------------------------------------- entrada y edición

def load_graph() -> nx.Graph | None:
    with st.sidebar:
        html("<h3>Water Analysis</h3>")
        uploaded = st.file_uploader("Cargar instancia (.txt)", type=["txt"])
        choice = st.selectbox("…o elegir de data/", sorted(p.name for p in DATA.glob("*.txt")))
    try:
        if uploaded:
            return parse(uploaded.getvalue().decode("utf-8"), Path(uploaded.name).stem)
        return parse((DATA / choice).read_text(), Path(choice).stem) if choice else None
    except NotImplementedError:
        st.sidebar.warning("El parser aún no existe: se usa la red de ejemplo.")
        return demo_graph()
    except ValueError as exc:
        st.sidebar.error(str(exc))
        return None


def demo_graph() -> nx.Graph:
    """La red de data/mini.txt construida a mano, para trabajar sin parser."""
    G = nx.Graph(name="ejemplo", office=1, new_office=4, new_nodes=[(3, -2, 90), (10, 1, 60)])
    for n, x, y, src in [(0, 0, 0, 1), (1, 3, 0, 0), (2, 3, 4, 0), (3, 6, 4, 0), (4, 6, 0, 0), (5, 9, 0, 1)]:
        G.add_node(n, x=x, y=y, source=bool(src))
    for u, v, d in [(0, 1, 200), (1, 2, 100), (0, 2, 150), (2, 3, 100), (3, 4, 120), (1, 4, 80), (4, 5, 250)]:
        G.add_edge(u, v, diameter=d)
    return G


def edit_graph(G: nx.Graph) -> nx.Graph:
    """Punto 9: agregar/quitar nodos y tuberías, capacidades, fuentes.  DUEÑA: Nicté."""
    with st.expander("Editar red"):
        left, right = st.columns(2)
        nodes = left.data_editor(pd.DataFrame(
            [(n, d["x"], d["y"], d["source"]) for n, d in G.nodes(data=True)],
            columns=["id", "x", "y", "fuente"]), num_rows="dynamic", hide_index=True, key="nodes")
        edges = right.data_editor(pd.DataFrame(
            [(u, v, d["diameter"]) for u, v, d in G.edges(data=True)],
            columns=["u", "v", "diametro"]), num_rows="dynamic", hide_index=True, key="edges")

    H = nx.Graph(**G.graph)
    for n, x, y, src in nodes.dropna().itertuples(index=False):
        H.add_node(int(n), x=float(x), y=float(y), source=bool(src))
    for u, v, d in edges.dropna().itertuples(index=False):
        if int(u) in H and int(v) in H:
            H.add_edge(int(u), int(v), diameter=float(d))
    return H


@st.cache_data(show_spinner="Analizando…")
def run(key: str, _G: nx.Graph, budget: float):
    """Streamlit no sabe hashear un nx.Graph: `_G` no se hashea y `key` describe la red."""
    return analyze_before_after(_G, budget)


def graph_key(G: nx.Graph) -> str:
    return repr((sorted(G.graph.items()), sorted(G.nodes(data=True)), sorted(G.edges(data=True))))


# ------------------------------------------------------------- secciones (Sylvie)

def lengths(r: Report) -> None:
    header(1, "Longitudes", "Cada tubería con su diámetro y su longitud euclidiana.")
    st.plotly_chart(network_figure(r), use_container_width=True)
    if "longitudes" in r.pending:
        return pending("longitudes")
    table([(u, v, d["diameter"], round(d["length"], 3)) for u, v, d in r.graph.edges(data=True)],
          ["Desde", "Hasta", "Diámetro", "Longitud"])


def sectors(r: Report) -> None:
    header(2, "Sectores y frescura", "Cada nodo recibe agua de la fuente más cercana por la red.")
    if r.sectors is None:
        return pending("sectores")
    stats({"Sectores": len(r.sectors), "Tuberías cerradas": len(r.closed)})
    st.plotly_chart(network_figure(r, "sectors"), use_container_width=True)
    table([(s.source, ", ".join(map(str, s.nodes)), s.farthest, round(s.distance, 3)) for s in r.sectors],
          ["Fuente", "Nodos", "Más lejano", "Distancia"])


def flows(r: Report) -> None:
    header(3, "Flujo máximo", "De la fuente al nodo más lejano de cada sector.")
    if r.flows is None:
        return pending("flujo")
    for f in r.flows:
        stats({"Origen": f.source, "Destino": f.sink, "Flujo máximo": f"{f.value:g}"})
        table([(u, v, f"{x:g} de {c:g}") for u, v, x, c in f.usage], ["Desde", "Hasta", "Uso"])


def tour(r: Report) -> None:
    header(4, "Ruta de muestreo", "Desde la oficina, visita toda la red y regresa.")
    if r.tour is None:
        return pending("ruta")
    stats({"Longitud total": f"{r.tour.total:,.2f}", "Tramos": len(r.tour.legs)})
    st.plotly_chart(network_figure(r, "tour"), use_container_width=True)
    html(f'<pre class="raw-box">{" → ".join(map(str, r.tour.walk))}</pre>')


def expansion_and_office(before: Report, after: Report | None) -> None:
    header(5, "Expansión y oficina", "Nodos nuevos al vecino más cercano que no es fuente; mejor ubicación.")
    if after is None:
        return pending("expansión")
    table(after.new_edges, ["Nodo nuevo", "Conectado a", "Longitud"])
    if after.office:
        median, center = after.office
        stats({"Mejor por mediana": median[0][0], "Mejor por centro": center[0][0],
               "Propuesta": after.graph.graph.get("new_office")})
    if before.tour and after.tour_new_office:
        stats({"Ruta oficina actual": f"{before.tour.total:,.2f}",
               "Ruta oficina nueva": f"{after.tour_new_office.total:,.2f}"})


# ------------------------------------------------------------- página

G = load_graph()
if G is None:
    st.stop()
G = edit_graph(G)
scenario = st.sidebar.radio("Escenario", ["Antes", "Después"], horizontal=True)
budget = st.sidebar.slider("Tiempo para la ruta (s)", 1, 30, 5)
before, after = run(graph_key(G), G, budget)
report = after if scenario == "Después" and after else before

html(f'<div class="hero"><h1 class="hero-title">Water<br>Analysis</h1><div class="credits">'
     f'<div class="credits-badge"></div><p>Análisis y diseño de algoritmos avanzados<br>'
     f'{escape(G.graph["name"])} · {scenario}</p></div></div>')
lengths(report)
sectors(report)
flows(report)
tour(report)
expansion_and_office(before, after)
