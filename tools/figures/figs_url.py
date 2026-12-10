import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], sys.argv[2]

# encapsulation
fig, ax = canvas(10, 4.6, 14, 6.4)
rows = [("Application (HTTP)", [("GET /feed  …  data: 1,448 B", 6.8, "green")], 5.2),
        ("Transport (TCP)", [("TCP hdr\n20 B + 12 B opts", 2.2, "orange"), ("data: 1,448 B", 6.8, "green")], 3.9),
        ("Internet (IP)", [("IP hdr\n20 B", 1.5, "purple"), ("TCP\n32 B", 1.3, "orange"), ("data: 1,448 B", 6.8, "green")], 2.6),
        ("Link (Ethernet)", [("Eth hdr\n14 B", 1.5, "blue"), ("IP\n20 B", 1.1, "purple"), ("TCP\n32 B", 1.1, "orange"), ("data: 1,448 B", 6.8, "green"), ("FCS\n4 B", 1.0, "blue")], 1.3)]
for label, parts, y in rows:
    ax.text(0.0, y + 0.42, label, fontsize=10.5, weight="bold", color=GREY, va="center")
    total = sum(w for _, w, _ in parts); x = 14 - total - 0.1
    for t, w, c in parts:
        box(ax, x, y, w - 0.08, 0.85, t, c, 9.5); x += w
ax.text(14, 0.55, "Frame on the wire = 14 + 20 + 32 + 1,448 + 4 = 1,518 B   →   1,448 ÷ 1,518 = 95.4% useful", ha="right", fontsize=10.5, color=RED, weight="bold")
save(fig, OUT, "encapsulation.svg", PNG)

# slow start
segs = [10, 20, 40, 80, 160, 320]; cum = [sum(segs[:i+1]) for i in range(len(segs))]
mss = 1460
fig, ax = axes(9, 3.8)
ax.bar(range(1, 7), [c*mss/1000 for c in cum], color=LBLUE, edgecolor=BLUE, lw=1.2)
for i, (s, c) in enumerate(zip(segs, cum), 1):
    ax.text(i, c*mss/1000 + 12, f"+{s} seg\n{c*mss/1000:.0f} KB", ha="center", fontsize=9.5, color=GREY)
ax.axhline(500, ls="--", color=RED, lw=1.3); ax.text(0.55, 515, "500 KB photo", color=RED, fontsize=10.5, weight="bold")
ax.set_xlabel("round trip number (congestion window doubles each round)"); ax.set_ylabel("KB delivered so far")
ax.set_ylim(0, 1050); ax.set_xticks(range(1, 7))
ax.text(0.6, 700, "6 RTTs to finish:\n6 × 17 ms ≈ 0.1 s (Mumbai)\n6 × 200 ms ≈ 1.2 s (Virginia)", ha="left", fontsize=10.5, color=ORANGE, weight="bold")
save(fig, OUT, "tcp-slow-start.svg", PNG)
print("ok")
