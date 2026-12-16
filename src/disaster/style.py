"""Chart colours shared by the notebooks (same palette as the Power BI report)."""
import matplotlib.pyplot as plt

BG, CARD, GRID = "#0E1218", "#161C25", "#283040"
INK, MUTED = "#E6EAF0", "#8B95A5"
EQ, FLOOD = "#F2643C", "#2FA4E7"
HIGH, MED, LOW = "#E5484D", "#F5A524", "#4FB286"


def apply() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
        "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "axes.titlecolor": INK,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False,
        "font.family": "DejaVu Sans", "font.size": 10,
    })
