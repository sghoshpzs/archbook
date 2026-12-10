import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# docker-style bridge
fig, ax = canvas(10.5, 5.0, 15, 7.2)
ax.add_patch(FancyBboxPatch((0.2, 0.2), 11.4, 6.7, boxstyle="round,pad=0.02,rounding_size=0.2", fc="none", ec="#9a9a9a", lw=1.2, ls="--"))
ax.text(0.45, 6.5, "Host (root network namespace)", fontsize=10.5, weight="bold", color=GREY)
for i, (c, ip) in enumerate([("c1", "172.17.0.2"), ("c2", "172.17.0.3")]):
    x = 0.6 + i * 4.6
    box(ax, x, 4.5, 4.0, 1.5, f"container {c} (netns)\neth0 {ip}/16\ndefault via 172.17.0.1", "green", 9.5)
    arrow(ax, (x + 2.0, 4.5), (x + 2.0 + (4.4 - x - 2.0) * 0.4, 3.3), both=True)
    ax.text(x + 2.0 + (0.3 if i == 0 else -0.3), 3.75, f"veth-{c}", fontsize=9, color=GREY, ha="left" if i == 0 else "right")
box(ax, 1.0, 2.3, 6.8, 1.0, "cbr0 bridge  172.17.0.1/16  (like docker0)", "blue", 10, bold=True)
box(ax, 0.6, 0.5, 7.6, 1.3, "iptables NAT\nPOSTROUTING: MASQUERADE 172.17.0.0/16 → host IP\nPREROUTING: DNAT host:8080 → 172.17.0.2:5000", "orange", 9)
arrow(ax, (4.4, 2.3), (4.4, 1.8))
box(ax, 8.8, 0.5, 2.5, 1.3, "host-eth0\n198.51.100.2", "purple", 9.5)
arrow(ax, (8.2, 1.15), (8.8, 1.15), both=True)
box(ax, 12.2, 0.5, 2.6, 1.3, "internet client\n198.51.100.1\ncurl :8080", "purple", 9.5)
arrow(ax, (11.3, 1.15), (12.2, 1.15), both=True)
save(fig, OUT, "docker-bridge.svg", PNG)

# vxlan overlay
fig, ax = canvas(10, 5.4, 14, 7.8)
for i, (n, ul, pod, pip) in enumerate([("nodeA", "192.168.50.10", "p1", "10.244.0.2"), ("nodeB", "192.168.50.20", "p2", "10.244.0.3")]):
    x = 0.2 + i * 7.2
    ax.add_patch(FancyBboxPatch((x, 2.4), 6.4, 5.1, boxstyle="round,pad=0.02,rounding_size=0.2", fc="none", ec="#9a9a9a", lw=1.2, ls="--"))
    ax.text(x + 0.2, 7.1, f"{n}  (underlay IP {ul})", fontsize=10, weight="bold", color=GREY)
    box(ax, x + 0.4, 5.4, 2.8, 1.2, f"pod {pod}\n{pip}/16", "green", 9.5)
    box(ax, x + 0.4, 3.6, 2.8, 1.0, "br0", "blue", 10)
    box(ax, x + 3.5, 3.6, 2.6, 1.0, "vxlan101\n(VTEP, MTU 1450)", "orange", 9)
    arrow(ax, (x + 1.8, 5.4), (x + 1.8, 4.6), both=True); arrow(ax, (x + 3.2, 4.1), (x + 3.5, 4.1), both=True)
    box(ax, x + 3.5, 2.6, 2.6, 0.7, f"ul-{n[-1].lower()}", "purple", 9)
    arrow(ax, (x + 4.8, 3.6), (x + 4.8, 3.3), both=True)
arrow(ax, (6.3, 2.95), (10.7, 2.95), both=True, text="UDP 4789, VNI 101", toff=(0, 0.1))
pk = [("outer Eth 14", 1.7, "purple"), ("outer IP 20", 1.6, "purple"), ("UDP 8", 1.1, "purple"), ("VXLAN 8", 1.3, "orange"), ("inner Eth 14", 1.7, "green"), ("inner IP packet ≤ 1,450 (pod MTU)", 5.6, "green")]
x = 0.2
for t, w, c in pk:
    box(ax, x, 0.6, w - 0.08, 0.9, t, c, 9); x += w
ax.text(0.2, 1.75, "On the underlay wire: 50 B of extra headers (14 + 20 + 8 + 8). 1,500 − 50 = 1,450.", fontsize=10, color=RED, weight="bold")
save(fig, OUT, "vxlan-overlay.svg", PNG)
print("ok")
