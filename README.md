# Water Analysis

Análisis de una red de distribución de agua: longitudes, sectores, frescura,
flujo máximo, ruta de muestreo y expansión.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py                  # la app
python run.py data/*.txt --out outputs # los .txt y png de la entrega
pytest                                 # los tests
```

## Estructura

```
app.py              interfaz Streamlit: solo muestra, nunca calcula
run.py              genera <instancia>_antes.txt, _despues.txt y png
style.css           estilo heredado de GenomicAnalysis
netlab/
  io.py             leer instancias (parse) y escribir el reporte .txt
  algorithms.py     Dijkstra, flujo máximo y TSP (diseño propio)
  analysis.py       puntos 2 a 7 y analyze(): el único punto de entrada
  plots.py          paleta, figura Plotly (app) y png con nx.draw (reporte)
tests/test_netlab.py  especificación con valores calculados a mano
data/mini.txt       red chica de los tests
```

La red es un `nx.Graph`: `G.nodes[n]` tiene `x`, `y`, `source`; `G.edges[u, v]` tiene
`diameter` y `length`; `G.graph` tiene `name`, `office`, `new_nodes`, `new_office`.
networkx es la estructura de datos; los algoritmos los diseñamos nosotros.

### Formato de las instancias (data/FOS, HAN, NYT, PES)

- Secciones `[NODES]`, `[EDGES]`, `[OFFICE]` (FOS usa `[OFFICES]`), `[NEW]` (FOS usa
  `[NEW NODES]`) y `[NEW OFFICE]`; fin de línea Windows y espacios al final.
- Los ids empiezan en 1, no vienen ordenados y pueden tener huecos (PES: 71 nodos, ids
  hasta 89). Un id es una etiqueta, nunca un índice de lista.
- PES lista la tubería 28–30 dos veces con el mismo diámetro: es una sola tubería.
- `parse` está especificado en su docstring y en los tests `test_parse_*`.

## Quién hace qué

| Función | Archivo | Dueño |
| --- | --- | --- |
| `parse` | `netlab/io.py` | Nicté |
| `add_lengths`, `sectorize`, `expand` | `netlab/analysis.py` | Nicté |
| `dijkstra` | `netlab/algorithms.py` | Nicté |
| `edit_graph` | `app.py` | Nicté |
| `max_flow`, `solve_tour` | `netlab/algorithms.py` | Jorge |
| `analyze`, `run.py`, estructura de `app.py` | | Jorge |
| `rank_offices` | `netlab/analysis.py` | Sylvie |
| `render_report` | `netlab/io.py` | Sylvie |
| `save_pngs`, `network_figure` | `netlab/plots.py` | Sylvie |
| secciones de `app.py`, `style.css` | | Sylvie |

Mientras una función lance `NotImplementedError`, la app muestra "Pendiente" en su
sección y su test aparece como *skipped*. Al implementarla aparece sola en la app y su
test se activa.

## Reglas para subir cambios

2. CI en verde: ruff, pytest y `run.py` sin errores.
