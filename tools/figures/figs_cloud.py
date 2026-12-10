import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

fig, ax = canvas(10.5, 6.0, 15, 8.6)
ax.add_patch(FancyBboxPatch((0.2, 0.2), 14.6, 7.0, boxstyle="round,pad=0.02,rounding_size=0.2", fc="none", ec=PURPLE, lw=1.6))
ax.text(0.45, 6.8, "VPC 10.0.0.0/16  (region ap-south-1, Mumbai)", fontsize=11, weight="bold", color=PURPLE)
box(ax, 6.0, 7.55, 3.0, 0.8, "Internet gateway", "purple", 9.5, solid=True)
for i, az in enumerate(["a", "b", "c"]):
    x = 0.5 + i * 4.8
    ax.add_patch(FancyBboxPatch((x, 0.45), 4.4, 6.1, boxstyle="round,pad=0.02,rounding_size=0.15", fc="none", ec="#9a9a9a", lw=1.1, ls="--"))
    ax.text(x + 0.15, 6.2, f"AZ {az}", fontsize=10, color=GREY, weight="bold")
    box(ax, x + 0.2, 4.0, 4.0, 1.9, f"public 10.0.{i}.0/24\nALB node · NAT gateway\nroute 0.0.0.0/0 → IGW", "green", 9)
    box(ax, x + 0.2, 0.7, 4.0, 2.9, f"private 10.0.{16*(i+1)}.0/20\nEKS nodes, pods\nroute 0.0.0.0/0 → NAT in AZ {az}\nroute S3 prefix → gateway endpoint", "blue", 8.3)
    arrow(ax, (x + 2.2, 3.6), (x + 2.2, 4.0))
    arrow(ax, (x + 2.2, 5.9), (7.5, 7.55), dashed=True)
save(fig, OUT, "vpc-layout.svg", PNG)

fig, ax = canvas(10, 4.0, 14, 5.6)
import math
def ring(cx, cy, r, n):
    return [(cx + r*math.cos(2*math.pi*k/n + math.pi/2), cy + r*math.sin(2*math.pi*k/n + math.pi/2)) for k in range(n)]
pts = ring(3.3, 2.6, 2.0, 6)
for a in range(6):
    for b in range(a+1, 6):
        ax.plot([pts[a][0], pts[b][0]], [pts[a][1], pts[b][1]], color=ORANGE, lw=1.0, alpha=0.8, zorder=0)
for k, (x, y) in enumerate(pts):
    box(ax, x-0.5, y-0.3, 1.0, 0.6, f"VPC{k+1}", "blue", 8.5)
ax.text(3.3, 0.05, "Full-mesh peering: n(n−1)/2 = 15 links for 6 VPCs", ha="center", fontsize=10, color=ORANGE, weight="bold")
pts2 = ring(10.6, 2.6, 2.0, 6)
box(ax, 9.7, 2.25, 1.8, 0.7, "Transit GW", "purple", 9, solid=True)
for k, (x, y) in enumerate(pts2):
    ax.plot([x, 10.6], [y, 2.6], color=PURPLE, lw=1.2, zorder=0)
    box(ax, x-0.5, y-0.3, 1.0, 0.6, f"VPC{k+1}", "blue", 8.5)
ax.text(10.6, 0.05, "Hub and spoke: n = 6 attachments", ha="center", fontsize=10, color=PURPLE, weight="bold")
save(fig, OUT, "peering-vs-transit.svg", PNG)
print("ok")
