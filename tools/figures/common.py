import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({"svg.fonttype": "none", "font.family": "sans-serif", "font.size": 11,
                     "text.color": "#7a7a7a", "axes.labelcolor": "#7a7a7a", "xtick.color": "#7a7a7a",
                     "ytick.color": "#7a7a7a", "axes.edgecolor": "#9a9a9a"})
BLUE, LBLUE, ORANGE, LORANGE, GREEN, LGREEN, PURPLE, LPURPLE = "#3c5ac8", "#dfe6fb", "#d9822b", "#fbe8d4", "#2f9e5b", "#d8f1e2", "#7b4fc9", "#ebe2fa"
RED, LRED, GREY = "#c0392b", "#f9dcd9", "#7a7a7a"
DARK = "#1f1f1f"
PALETTE = {"blue": (LBLUE, BLUE), "orange": (LORANGE, ORANGE), "green": (LGREEN, GREEN), "purple": (LPURPLE, PURPLE), "red": (LRED, RED)}

def box(ax, x, y, w, h, text, color="blue", fs=10, solid=False, bold=False, ls="-"):
    lf, ef = PALETTE[color]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=ef if solid else lf, ec=ef, lw=1.4, ls=ls, zorder=2))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs, color="#fff" if solid else DARK, weight="bold" if bold else "normal", zorder=3)

def arrow(ax, a, b, color="#9a9a9a", dashed=False, text=None, tpos=0.5, toff=(0, 0.15), fs=9.5, both=False):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="<->" if both else "->", color=color, lw=1.4, ls="--" if dashed else "-"))
    if text:
        ax.text(a[0] + (b[0]-a[0])*tpos + toff[0], a[1] + (b[1]-a[1])*tpos + toff[1], text, ha="center", va="bottom", fontsize=fs, color=GREY)

def canvas(w, h, xmax, ymax):
    fig, ax = plt.subplots(figsize=(w, h)); ax.set_xlim(0, xmax); ax.set_ylim(0, ymax); ax.axis("off"); return fig, ax

def axes(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    return fig, ax

def save(fig, out, name, png=None):
    fig.savefig(f"{out}/{name}", transparent=True, bbox_inches="tight")
    if png:
        fig.savefig(f"{png}/{name[:-4]}.png", facecolor="white", bbox_inches="tight", dpi=60)
    plt.close(fig)
