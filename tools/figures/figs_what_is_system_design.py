import sys, matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({"svg.fonttype": "none", "font.family": "sans-serif", "font.size": 11,
                     "text.color": "#7a7a7a", "axes.labelcolor": "#7a7a7a", "xtick.color": "#7a7a7a",
                     "ytick.color": "#7a7a7a", "axes.edgecolor": "#9a9a9a"})
OUT = sys.argv[1]
BLUE, LBLUE, ORANGE, LORANGE, GREEN, LGREEN, PURPLE, LPURPLE = "#3c5ac8", "#dfe6fb", "#d9822b", "#fbe8d4", "#2f9e5b", "#d8f1e2", "#7b4fc9", "#ebe2fa"
DARK = "#1f1f1f"

def box(ax, x, y, w, h, text, fill, edge, fs=10, color=DARK, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fill, ec=edge, lw=1.4))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs, color=color, weight="bold" if bold else "normal", wrap=True)

def save(fig, name):
    fig.savefig(f"{OUT}/{name}", transparent=True, bbox_inches="tight")
    plt.close(fig)

# 1. requirements map --------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 4.6)); ax.set_xlim(0, 12); ax.set_ylim(0, 6.2); ax.axis("off")
box(ax, 4.3, 5.1, 3.4, 0.9, "PicShare\n(photo-sharing app)", BLUE, BLUE, 11, "#fff", True)
cols = [(0.2, "Functional\nwhat it does", LBLUE, BLUE, ["Upload a photo", "Follow a user", "See a home feed", "Like & comment"]),
        (4.2, "Non-functional\nhow well it does it", LORANGE, ORANGE, ["Feed p99 < 300 ms", "99.9% available", "Photos never lost", "Scales to 10M DAU"]),
        (8.2, "Constraints\nwhat you can't change", LGREEN, GREEN, ["Budget $40k/month", "Team of 6 engineers", "Launch in 4 months", "EU data stays in EU"])]
for x, head, lf, ef, items in cols:
    box(ax, x, 3.8, 3.6, 0.9, head, ef, ef, 10.5, "#fff", True)
    ax.annotate("", xy=(x + 1.8, 4.7), xytext=(6.0, 5.1), arrowprops=dict(arrowstyle="->", color="#9a9a9a", lw=1.2))
    for i, it in enumerate(items):
        box(ax, x, 2.95 - i*0.85, 3.6, 0.65, it, lf, ef, 10)
save(fig, "requirements-map.svg")

# 2. latency percentiles -----------------------------------------------------
lat = sorted([80,85,90,90,95,100,100,105,110,110,115,120,120,125,130,140,150,180,1500,3000])
fig, ax = plt.subplots(figsize=(9, 3.8))
cols_ = [LBLUE if v < 1000 else LORANGE for v in lat]
ax.bar(range(1, 21), lat, color=cols_, edgecolor=[BLUE if v < 1000 else ORANGE for v in lat], lw=1.2)
for y, lab, c in [(110, "median (p50) = 110 ms", BLUE), (327, "mean = 327 ms", "#c0392b"), (1500, "p95 = 1,500 ms", ORANGE)]:
    ax.axhline(y, ls="--", color=c, lw=1.3); ax.text(0.6, y + 45, lab, color=c, fontsize=10.5, weight="bold")
ax.set_xlabel("20 requests, sorted from fastest to slowest"); ax.set_ylabel("latency (ms)")
ax.set_xticks(range(1, 21)); ax.set_xlim(0.3, 20.7); ax.set_ylim(0, 3200)
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "latency-percentiles.svg")

# 3. fan-out tail --------------------------------------------------------------
import numpy as np
n = np.arange(1, 201)
fig, ax = plt.subplots(figsize=(9, 3.8))
for p, c, lab in [(0.01, ORANGE, "each server slow on 1% of calls (p99)"), (0.001, BLUE, "each server slow on 0.1% of calls (p99.9)")]:
    ax.plot(n, 100*(1-(1-p)**n), color=c, lw=2.2, label=lab)
ax.scatter([100], [63.4], color=ORANGE, zorder=5); ax.annotate("100 servers → 63% of\nuser requests are slow", (100, 63.4), (115, 40), color=ORANGE, fontsize=10.5, weight="bold", arrowprops=dict(arrowstyle="->", color=ORANGE))
ax.set_xlabel("servers one user request must wait for (fan-out)"); ax.set_ylabel("% of user requests that are slow")
ax.set_ylim(0, 100); ax.set_xlim(0, 200); ax.legend(frameon=False, loc="upper left", labelcolor="#7a7a7a")
for s in ("top", "right"): ax.spines[s].set_visible(False)
save(fig, "fan-out-tail.svg")

# 4. availability: series vs parallel -------------------------------------------
fig, ax = plt.subplots(figsize=(9, 4.4)); ax.set_xlim(0, 12); ax.set_ylim(0, 6); ax.axis("off")
ax.text(0.1, 5.55, "In series: every part must work", fontsize=11.5, weight="bold", color="#7a7a7a")
for i, t in enumerate(["Load balancer\n99.9%", "App server\n99.9%", "Database\n99.9%"]):
    box(ax, 0.2 + i*3.0, 4.0, 2.4, 1.1, t, LBLUE, BLUE, 10.5)
    if i: ax.annotate("", xy=(0.2 + i*3.0, 4.55), xytext=(i*3.0 - 0.4, 4.55), arrowprops=dict(arrowstyle="->", color="#9a9a9a", lw=1.3))
ax.text(9.3, 4.55, "0.999³ = 99.7%\n≈ 26 h down / year", fontsize=11, color="#c0392b", weight="bold", va="center")
ax.text(0.1, 2.9, "In parallel: any one copy is enough", fontsize=11.5, weight="bold", color="#7a7a7a")
box(ax, 0.2, 1.0, 2.4, 1.1, "Request", LGREEN, GREEN, 10.5)
for j, y in enumerate([1.7, 0.2]):
    box(ax, 3.6, y, 2.4, 1.0, f"Replica {'AB'[j]}\n99%", LGREEN, GREEN, 10.5)
    ax.annotate("", xy=(3.6, y + 0.5), xytext=(2.6, 1.55), arrowprops=dict(arrowstyle="->", color="#9a9a9a", lw=1.3))
ax.text(6.6, 1.2, "1 − 0.01² = 99.99%\n≈ 53 min down / year\n(if failures are independent)", fontsize=11, color=GREEN, weight="bold", va="center")
save(fig, "availability-series-parallel.svg")

# 5. reference architecture --------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 5.6)); ax.set_xlim(0, 14); ax.set_ylim(0, 8); ax.axis("off")
def arrow(a, b, dashed=False):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", color="#9a9a9a", lw=1.3, ls="--" if dashed else "-"))
box(ax, 0.2, 3.5, 1.8, 1.0, "Users\n(web, mobile)", LPURPLE, PURPLE)
box(ax, 2.7, 6.3, 1.8, 0.9, "DNS", LPURPLE, PURPLE)
box(ax, 2.7, 0.8, 1.8, 0.9, "CDN\n(images)", LPURPLE, PURPLE)
box(ax, 2.7, 3.5, 1.8, 1.0, "Load\nbalancer", LBLUE, BLUE)
for k, y in enumerate([5.0, 3.5, 2.0]):
    box(ax, 5.3, y, 2.0, 1.0, f"App server {k+1}\n(stateless)", LBLUE, BLUE)
    arrow((4.5, 4.0), (5.3, y + 0.5))
box(ax, 8.3, 6.2, 2.0, 1.0, "Cache\n(Redis)", LORANGE, ORANGE)
box(ax, 8.3, 3.5, 2.0, 1.0, "Database\nprimary", LORANGE, ORANGE)
box(ax, 11.4, 3.5, 2.3, 1.0, "Read\nreplicas", LORANGE, ORANGE)
box(ax, 8.3, 0.8, 2.0, 1.0, "Message\nqueue", LGREEN, GREEN)
box(ax, 11.4, 0.8, 2.3, 1.0, "Workers\n(thumbnails)", LGREEN, GREEN)
box(ax, 11.4, 6.2, 2.3, 1.0, "Object storage\n(photos)", LGREEN, GREEN)
arrow((2.0, 4.0), (2.7, 4.0)); arrow((1.1, 4.5), (2.7, 6.75)); arrow((1.1, 3.5), (2.7, 1.25))
arrow((7.3, 5.5), (8.3, 6.6)); arrow((7.3, 4.0), (8.3, 4.0)); arrow((7.3, 2.5), (8.3, 1.4))
arrow((10.3, 4.0), (11.4, 4.0), True); arrow((10.3, 1.3), (11.4, 1.3)); arrow((12.55, 1.8), (12.55, 6.2))
arrow((11.4, 6.5), (4.5, 1.6), True)
ax.text(5.6, 7.45, "solid = request path   dashed = data copied in the background", fontsize=9.5, color="#7a7a7a")
save(fig, "reference-architecture.svg")
print("ok")
