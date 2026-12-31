"""Headless, in-memory PNG output. Matplotlib rendering must be serialized."""
from io import BytesIO
import os
from pathlib import Path
from threading import Lock
from textwrap import fill

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".venv" / "mplconfig"))
import matplotlib as mpl
mpl.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
import numpy as np
import seaborn as sns

_LOCK = Lock()


def render(data):
    with _LOCK, mpl.rc_context({"text.parse_math": False, "font.size": 10}):
        fig = Figure(figsize=(max(9, 3.5+1.65*len(data.columns)), 3.8+len(data.rows)*.64), dpi=125)
        canvas = FigureCanvasAgg(fig)
        try:
            page = f"Rows {data.row_page}/{data.row_pages} · Columns {data.column_page}/{data.column_pages}"
            scope = " · ".join(f"{k.removesuffix('_id')} {v}" for k,v in data.scope.items())
            fig.text(.04,.94,data.title,fontsize=16,weight="bold",color="#102542")
            fig.text(.04,.88,scope + " · " + page,fontsize=9)
            fig.text(.04,.79,fill(data.description,104),fontsize=10)
            if data.cells:
                draw_grid(fig, data)
            fig.text(.04,.04,"Gray (—) = unavailable   ·   n = valid observations per cell   ·   "
                     f"{data.observations} selected records",fontsize=9)
            stream = BytesIO()
            canvas.print_png(stream)
            return stream.getvalue()
        finally:
            fig.clear()


def label(text):
    clean = " ".join(text.split())
    return clean if len(clean)<=27 else clean[:19]+"…"+clean[-7:]


def draw_grid(fig, data):
    corr = data.unit == "pearson"
    bottom = 1.05 / fig.get_figheight()
    ax = fig.add_axes([.26,bottom,.71,.735-bottom])
    values = np.array([[cell.value for cell in line] for line in data.cells], dtype=float)
    cmap = LinearSegmentedColormap.from_list("academic",data.palette).with_extremes(bad="#e1e5ec")
    sns.heatmap(values, mask=np.isnan(values), cmap=cmap, vmin=-1 if corr else 0,
                vmax=1 if corr else 100, ax=ax, linewidths=1, linecolor="white",
                xticklabels=[fill(label(x),14) for x in data.columns],
                yticklabels=[label(y) for y in data.rows],
                cbar_kws={"label":"Pearson r" if corr else "Normalized marks (%)",
                           "ticks":[-1,-.5,0,.5,1] if corr else [0,25,50,75,100]})
    ax.tick_params(axis="both",length=0,labelrotation=0,labelsize=9)
    for i,line in enumerate(data.cells):
        for j,cell in enumerate(line):
            value = cell.value
            score = "—" if value is None else (f"{value:.3f}" if corr else f"{value:.2f}%")
            dark = value is not None and (abs(value)>.65 if corr else value>=72)
            ax.text(j+.5,i+.5,f"{score}\nn={cell.count}",ha="center",va="center",
                    fontsize=9,color="white" if dark else "#102542")
