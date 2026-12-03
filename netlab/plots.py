"""Paleta, figura interactiva (Plotly, para la app) y png (matplotlib, para el reporte).

DUEÑA: Sylvie. Paleta de GenomicAnalysis: los 4 colores de nucleótidos = sectores.
"""

from __future__ import annotations

from pathlib import Path

import networkx as nx
import plotly.graph_objects as go

INK, MUTED, LINE = "#111111", "#666666", "#e5e5e5"
SECTOR_COLORS = ["#6a3d7c", "#ee7a62", "#f4d36a", "#a9c4a1"]


def sector_colors(report) -> dict:
    """{nodo: color}. Gris si todavía no hay sectores."""
    colors = {n: MUTED for n in report.graph.nodes}
    for i, s in enumerate(report.sectors or []):
        for n in s.nodes:
            colors[n] = SECTOR_COLORS[i % len(SECTOR_COLORS)]
    return colors


def network_figure(report, show: str = "network") -> go.Figure:
    """Grafo interactivo. show = "network" | "sectors" | "tour"."""
    G = report.graph
    pos = {n: (d["x"], d["y"]) for n, d in G.nodes(data=True)}
    closed = {tuple(sorted(e)) for e in (report.closed or [])}
    fig = go.Figure()

    for u, v, d in G.edges(data=True):
        cut = show == "sectors" and tuple(sorted((u, v))) in closed
        fig.add_trace(go.Scatter(
            x=[pos[u][0], pos[v][0]], y=[pos[u][1], pos[v][1]], mode="lines", hoverinfo="text",
            text=f"{u}–{v} · diámetro {d['diameter']:g} · longitud {d.get('length', 0):.2f}",
            line=dict(color=LINE if cut else MUTED, width=1 + d["diameter"] / 100, dash="dash" if cut else "solid"),
        ))

    if show == "tour" and report.tour:
        fig.add_trace(go.Scatter(x=[pos[n][0] for n in report.tour.walk], y=[pos[n][1] for n in report.tour.walk],
                                 mode="lines", line=dict(color=INK, width=3), hoverinfo="skip"))

    colors = sector_colors(report) if show == "sectors" else {n: MUTED for n in G.nodes}
    farthest = {s.farthest for s in report.sectors or []} if show == "sectors" else set()
    office = G.graph["office"]
    nodes = list(G.nodes(data=True))
    fig.add_trace(go.Scatter(
        x=[d["x"] for _, d in nodes], y=[d["y"] for _, d in nodes], mode="markers+text",
        text=[str(n) for n, _ in nodes], textposition="top center", hoverinfo="text",
        hovertext=[f"Nodo {n}{' · fuente' if d['source'] else ''}" for n, d in nodes],
        marker=dict(
            size=[16 if d["source"] else 11 for _, d in nodes],
            symbol=["diamond" if n == office else "square" if d["source"] else "circle" for n, d in nodes],
            color=[colors[n] for n, _ in nodes],
            line=dict(color=[INK if n in farthest else "white" for n, _ in nodes],
                      width=[3 if n in farthest else 1 for n, _ in nodes]),
        ),
    ))
    fig.update_layout(showlegend=False, height=420, margin=dict(l=10, r=10, t=10, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      xaxis=dict(visible=False), yaxis=dict(visible=False, scaleanchor="x"))
    return fig


def save_pngs(report, out: Path, suffix: str) -> None:
    """Gráficas del punto 8 para el reporte PDF. (a) hecha como ejemplo."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    G = report.graph
    name = G.graph["name"]
    pos = {n: (d["x"], d["y"]) for n, d in G.nodes(data=True)}

    # a) Nodos, conexiones, longitudes y capacidades
    fig, ax = plt.subplots(figsize=(10, 7))
    nx.draw_networkx(G, pos, ax=ax, node_color=MUTED, node_size=180, font_size=8, font_color="white",
                     width=[1 + d["diameter"] / 100 for *_, d in G.edges(data=True)], edge_color=MUTED)
    nx.draw_networkx_edge_labels(G, pos, ax=ax, font_size=7, edge_labels={
        (u, v): f"{d.get('length', 0):.1f} · ⌀{d['diameter']:g}" for u, v, d in G.edges(data=True)})
    ax.set_title(f"{name} · red, longitudes y capacidades", loc="left")
    ax.axis("off")
    fig.savefig(out / f"{name}_{suffix}_a_red.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # b) Sectores, fuentes y nodos más lejanos
    if report.sectors is not None:
        fig, ax = plt.subplots(figsize=(10, 7))
        colors = sector_colors(report)
        node_colors = [colors[n] for n in G.nodes]
        closed = {tuple(sorted(e)) for e in report.closed}
        edge_styles = ["dashed" if tuple(sorted(e)) in closed else "solid" for e in G.edges]
        nx.draw_networkx(G, pos, ax=ax, node_color=node_colors, node_size=180, font_size=8,
                         font_color="white", style=edge_styles, edge_color=MUTED,
                         width=[1 + d["diameter"] / 100 for *_, d in G.edges(data=True)])
        farthest = {s.farthest for s in report.sectors}
        sources = {s.source for s in report.sectors}
        nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=list(farthest), node_size=250,
                               node_color=[colors[n] for n in farthest], edgecolors=INK, linewidths=2)
        nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=list(sources), node_size=250,
                               node_color=[colors[n] for n in sources], node_shape="s")
        ax.set_title(f"{name} · sectores", loc="left")
        ax.axis("off")
        fig.savefig(out / f"{name}_{suffix}_b_sectores.png", dpi=200, bbox_inches="tight")
        plt.close(fig)

        # c) Ruta de muestreo
        if report.tour is not None:
            fig, ax = plt.subplots(figsize=(10, 7))
            nx.draw_networkx(G, pos, ax=ax, node_color=MUTED, node_size=180, font_size=8,
                         font_color="white", edge_color=LINE,
                         width=[1 + d["diameter"] / 100 for *_, d in G.edges(data=True)])
            tour_edges = list(zip(report.tour.walk, report.tour.walk[1:], strict=False))
            nx.draw_networkx_edges(G, pos, ax=ax, edgelist=tour_edges, edge_color=INK, width=3)
            ax.set_title(f"{name} · ruta ({report.tour.total:.1f})", loc="left")
            ax.axis("off")
            fig.savefig(out / f"{name}_{suffix}_c_ruta.png", dpi=200, bbox_inches="tight")
            plt.close(fig)

            # e) Red expandida
        if report.new_edges is not None:
            fig, ax = plt.subplots(figsize=(10, 7))
            nx.draw_networkx(G, pos, ax=ax, node_color=MUTED, node_size=180, font_size=8,
                         font_color="white", edge_color=MUTED,
                         width=[1 + d["diameter"] / 100 for *_, d in G.edges(data=True)])
            new_nodes = [n for n, _, _ in report.new_edges]
            new_edge_list = [(n, c) for n, c, _ in report.new_edges]
            nx.draw_networkx_nodes(G, pos, ax=ax, nodelist=new_nodes, node_size=250,
                               node_color=SECTOR_COLORS[1], edgecolors=INK, linewidths=2)
            nx.draw_networkx_edges(G, pos, ax=ax, edgelist=new_edge_list, edge_color=SECTOR_COLORS[1], width=3)
            ax.set_title(f"{name} · expansión ({len(new_nodes)} nodos nuevos)", loc="left")
            ax.axis("off")
            fig.savefig(out / f"{name}_{suffix}_e_expansion.png", dpi=200, bbox_inches="tight")
            plt.close(fig)



    

    
