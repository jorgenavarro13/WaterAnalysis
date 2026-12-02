"""Genera las salidas de la entrega:  python run.py data/*.txt --out outputs

Por instancia: <nombre>_antes.txt, <nombre>_despues.txt y sus png.
"""

import argparse
from pathlib import Path

from netlab.analysis import analyze_before_after
from netlab.io import read, render_report
from netlab.plots import save_pngs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("outputs"))
    ap.add_argument("--budget", type=float, default=60, help="segundos para la ruta")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    for path in args.files:
        try:
            before, after = analyze_before_after(read(path), args.budget)
        except NotImplementedError as exc:
            print(f"{path.name}: {exc}")
            continue
        for label, report in [("antes", before), ("despues", after)]:
            if report is None:
                continue
            name = report.graph.graph["name"]
            (args.out / f"{name}_{label}.txt").write_text(render_report(report), encoding="utf-8")
            save_pngs(report, args.out, label)
        print(f"{path.name}: listo · pendiente: {', '.join(before.pending) or 'nada'}")


if __name__ == "__main__":
    main()
