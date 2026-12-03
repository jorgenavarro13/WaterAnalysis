"""Lectura de instancias y escritura del reporte .txt."""

from __future__ import annotations

from pathlib import Path

import networkx as nx


def parse(text: str, name: str = "red") -> nx.Graph:
    """Convierte el texto de una instancia en un nx.Graph.  DUEÑA: Nicté.

    Formato real de los archivos de Teams (FOS, HAN, NYT, PES):

        <num_nodos> <num_aristas>
        [NODES]                  id x y es_fuente(0|1)
        [EDGES]                  u v diametro
        [OFFICE]   o [OFFICES]   id
        [NEW]      o [NEW NODES] x y diametro        (opcional)
        [NEW OFFICE]             id                  (opcional)

    Detalles que el parser debe soportar (todos aparecen en los archivos reales):
    - Fin de línea Windows (\r\n), espacios al final de línea, sin salto al final.
    - Ids arbitrarios: empiezan en 1, no vienen ordenados y pueden tener huecos
      (PES tiene 71 nodos con ids hasta 89). Nunca usar el id como índice de lista.
    - Una tubería repetida (u v y v u): con el mismo diámetro es la misma tubería
      (se guarda una); con diámetros distintos son tuberías en paralelo (se suman).
    - El encabezado debe coincidir con el número de líneas de [NODES] y [EDGES].

    El grafo resultante guarda:
        G.nodes[n]   -> x (float), y (float), source (bool)
        G.edges[u,v] -> diameter (float)
        G.graph      -> name, office, new_nodes [(x, y, diametro)], new_office (o None)

    ValueError (con un mensaje que nombre el problema) si: falta [NODES], [EDGES] u
    [OFFICE]; el encabezado no coincide; una arista o la oficina apunta a un nodo
    que no existe.
    """
    raise NotImplementedError("parse: pendiente (Nicté)")


def read(path: str | Path) -> nx.Graph:
    path = Path(path)
    return parse(path.read_text(encoding="utf-8"), path.stem)


def render_report(report) -> str:
    """Texto del archivo <instancia>_antes.txt / _despues.txt.  DUEÑA: Sylvie.

    El punto 2 ya está hecho como ejemplo del formato; seguir el mismo patrón.
    """
    G = report.graph
    rule = "=" * 72
    lines = [f"INSTANCIA: {G.graph['name']}",
             f"Nodos: {G.number_of_nodes()}  Tuberías: {G.number_of_edges()}  Oficina: {G.graph['office']}", ""]

    lines += [rule, "PUNTO 2 · LONGITUD DE LAS TUBERÍAS", "Cada tubería con su diámetro y longitud.", rule,
              f"{'Desde':>6} {'Hasta':>6} {'Diámetro':>10} {'Longitud':>12}"]
    for u, v, d in sorted(G.edges(data=True), key=lambda e: (min(e[:2]), max(e[:2]))):
        length = f"{d['length']:12.3f}" if "length" in d else f"{'pendiente':>12}"
        lines.append(f"{min(u, v):>6} {max(u, v):>6} {d['diameter']:>10g} {length}")
    lines.append("")

    # Punto 3 sectorizacion
    lines += [rule, "PUNTO 3 · SECTORIZACIÓN", rule]
    if report.sectors is not None:
        for s in report.sectors:
            lines.append(f"  Fuente {s.source}: nodos {s.nodes}")
        lines.append(f"  Tuberías cerradas: {report.closed}")
    else:
        lines.append("Pendiente")
    lines.append("")

    # Punto 4 frescura del agua
    lines += [rule, "PUNTO 4 · FRESCURA DEL AGUA", rule]
    if report.sectors is not None:
        for s in report.sectors:
            lines.append(f"  Sector {s.source}: más lejano = nodo {s.farthest}, "
                         f"distancia = {s.distance:.3f}, camino = {s.path}")
    else:
        lines.append("Pendiente")
    lines.append("")

    # Punto 5 flujo máximo por sector
    lines += [rule, "PUNTO 5 · FLUJO MÁXIMO POR SECTOR", rule]
    if report.flows is not None:
        for f in report.flows:
            lines.append(f"  {f.source} → {f.sink}: flujo = {f.value:.3f}")
            for u, v, used, cap in f.usage:
                lines.append(f"    {u:>4} → {v:<4}  {used:8.3f} de {cap:g}")
    else:
        lines.append("Pendiente")
    lines.append("")

    # Punto 6 ruta de muestreo
    lines += [rule, "PUNTO 6 · RUTA DE MUESTREO", rule]
    if report.tour is not None:
        lines.append(f"  Recorrido: {' → '.join(str(n) for n in report.tour.walk)}")
        lines.append(f"  Distancia total: {report.tour.total:.3f}")
    else:
        lines.append("Pendiente")
    lines.append("")

    # Punto 7 expansión y oficina
    lines += [rule, "PUNTO 7 · EXPANSIÓN Y OFICINA", rule]
    if report.office is not None:
        median, center = report.office
        lines.append(f"  {'Nodo':>6} {'Mediana':>10} {'Centro':>10}")
        for (nm, sm), (_nc, sc) in zip(median, center, strict=False):
            lines.append(f"  {nm:>6} {sm:>10.3f} {sc:>10.3f}")
    if report.new_edges is not None:
        lines.append("  Nodos nuevos:")
        for new, connected, length in report.new_edges:
            lines.append(f"    {new} → {connected} (longitud {length:.3f})")
    if report.office is None and report.new_edges is None:
        lines.append("Pendiente")
    lines.append("")

    return "\n".join(lines)
