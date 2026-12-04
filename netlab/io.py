"""Lectura de instancias y escritura del reporte .txt."""

from __future__ import annotations

import math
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
    aliases={
        "NODES":"NODES",
        "EDGES":"EDGES",
        "OFFICE":"OFFICE",
        "OFFICES":"OFFICE",
        "NEW":"NEW",
        "NEW NODES":"NEW",
        "NEW OFFICE":"NEW OFFICE",
    }
    sections:dict[str,list[tuple[int,list[str]]]]={}
    section=None
    header=None

    for lineNumber,rawLine in enumerate(text.splitlines(),start=1):
        line=rawLine.strip()
        if not line:
            continue

        if line.startswith("[") and line.endswith("]"):
            label=" ".join(line[1:-1].upper().split())

            if label not in aliases:
                raise ValueError(f"Sección desconocida en línea {lineNumber}: {line}")
            section=aliases[label]

            if section in sections:
                raise ValueError(f"Sección [{label}] repetida")
            sections[section]=[]
            continue

        if section is None:

            if header is not None:
                raise ValueError(f"Contenido fuera de una sección en línea {lineNumber}")
            fields=line.split()

            if len(fields)!=2:
                raise ValueError("El encabezado debe contener el número de nodos y aristas")
            try:
                header=(int(fields[0]),int(fields[1]))
            except ValueError as exc:
                raise ValueError("El encabezado debe contener conteos enteros") from exc
            
            if min(header)<0:
                raise ValueError("El encabezado no puede tener conteos negativos")
            continue

        sections[section].append((lineNumber,line.split()))

    if header is None:
        raise ValueError("Falta el encabezado con el número de nodos y aristas")
    
    for required in ("NODES","EDGES","OFFICE"):
        if required not in sections:
            raise ValueError(f"Falta la sección [{required}]")

    def rowValues(sectionName:str,expected:int)->list[tuple[int,list[str]]]:
        rows=sections[sectionName]
        for lineNumber,fields in rows:
            if len(fields)!=expected:
                raise ValueError(
                    f"La sección [{sectionName}] requiere {expected} valores por fila "
                    f"(línea {lineNumber})"
                )
            
        return rows

    nodeRows=rowValues("NODES",4)
    edgeRows=rowValues("EDGES",3)

    if len(nodeRows)!=header[0] or len(edgeRows)!=header[1]:
        raise ValueError(
            "El encabezado no coincide con las filas de [NODES] y [EDGES] "
            f"({header[0]} nodos, {header[1]} aristas declarados)"
        )
    
    if len(sections["OFFICE"])!=1 or len(sections["OFFICE"][0][1])!=1:
        raise ValueError("[OFFICE] debe contener exactamente un id de nodo")

    graph=nx.Graph(name=name,new_nodes=[],new_office=None)

    for lineNumber,fields in nodeRows:
        try:
            node,x,y,source=int(fields[0]),float(fields[1]),float(fields[2]),int(fields[3])
        except ValueError as exc:
            raise ValueError(f"Datos de nodo inválidos en la línea {lineNumber}") from exc
        
        if node in graph:
            raise ValueError(f"Id de nodo repetido en la línea {lineNumber}: {node}")
        
        if not math.isfinite(x) or not math.isfinite(y) or source not in (0,1):
            raise ValueError(f"Coordenadas o indicador de fuente inválidos en la línea {lineNumber}")
        graph.add_node(node,x=x,y=y,source=bool(source))

    seenDiameters:dict[tuple[int,int],set[float]]={}

    for lineNumber,fields in edgeRows:
        try:
            u,v,diameter=int(fields[0]),int(fields[1]),float(fields[2])
        except ValueError as exc:
            raise ValueError(f"Datos de arista inválidos en la línea {lineNumber}") from exc
        
        if u not in graph or v not in graph:
            missing=u if u not in graph else v
            raise ValueError(f"La arista de la línea {lineNumber} apunta al nodo inexistente {missing}")
        
        if not math.isfinite(diameter) or diameter<0:
            raise ValueError(f"Diámetro inválido en la línea {lineNumber}")
        
        edge=(min(u,v),max(u,v))
        diameters=seenDiameters.setdefault(edge,set())

        if diameter not in diameters:
            diameters.add(diameter)
            graph.add_edge(*edge,diameter=math.fsum(diameters))

    try:
        office=int(sections["OFFICE"][0][1][0])
    except ValueError as exc:
        raise ValueError("El id de [OFFICE] debe ser un entero") from exc
    
    if office not in graph:
        raise ValueError(f"[OFFICE] apunta al nodo inexistente {office}")
    graph.graph["office"]=office

    for lineNumber,fields in rowValues("NEW",3) if "NEW" in sections else []:
        try:
            x,y,diameter=map(float,fields)
        except ValueError as exc:
            raise ValueError(f"Datos de nodo nuevo inválidos en la línea {lineNumber}") from exc
        if not all(math.isfinite(value) for value in (x,y,diameter)) or diameter<0:
            raise ValueError(f"Coordenadas o diámetro inválidos en la línea {lineNumber}")
        graph.graph["new_nodes"].append((x,y,diameter))

    if "NEW OFFICE" in sections:
        if len(sections["NEW OFFICE"])!=1 or len(sections["NEW OFFICE"][0][1])!=1:
            raise ValueError("[NEW OFFICE] debe contener exactamente un id de nodo")
        try:
            newOffice=int(sections["NEW OFFICE"][0][1][0])
        except ValueError as exc:
            raise ValueError("El id de [NEW OFFICE] debe ser un entero") from exc
        
        if newOffice not in graph:
            raise ValueError(f"[NEW OFFICE] apunta al nodo inexistente {newOffice}")
        graph.graph["new_office"]=newOffice

    return graph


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
