import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# switch learning, lab topology
fig, ax = canvas(10, 4.4, 14, 6.4)
box(ax, 3.8, 2.6, 6.4, 1.4, "br0  (Linux bridge = software switch)", "blue", 10.5, bold=True)
for i, (h, ip, mac) in enumerate([("h1", ".1", "8a:8b:…:50"), ("h2", ".2", "aa:f2:…:fc"), ("h3", ".3", "6a:6e:…:d9")]):
    x = 0.6 + i * 4.6
    box(ax, x, 0.2, 3.6, 1.2, f"netns {h}\n192.168.10{ip}", "green", 10)
    arrow(ax, (x + 1.8, 1.4), (5.3 + i * 1.7, 2.6), both=True, text=f"{h}-port", tpos=0.5, toff=(0.55, -0.1))
box(ax, 0.3, 4.6, 6.2, 1.5, "MAC table (bridge fdb), learned from source MACs:\n8a:8b:…:50 → h1-port\naa:f2:…:fc → h2-port", "orange", 9.5)
box(ax, 7.3, 4.6, 6.4, 1.5, "h1 pings h2 three times:\nlearning switch → h3 sees 1 frame\nageing_time 0 (acts as hub) → h3 sees 6 frames", "red", 9.5)
save(fig, OUT, "bridge-lab.svg", PNG)

# VLAN
fig, ax = canvas(10, 4.6, 14, 6.6)
box(ax, 0.6, 3.0, 4.0, 1.2, "Switch A", "blue", 10.5, bold=True)
box(ax, 9.4, 3.0, 4.0, 1.2, "Switch B", "blue", 10.5, bold=True)
arrow(ax, (4.6, 3.6), (9.4, 3.6), both=True, text="trunk: frames carry 802.1Q tags (VLAN 10 and 20)", toff=(0, 0.3))
for x, c, lab in [(0.2, "green", "PC  VLAN 10\n(access, untagged)"), (2.7, "purple", "PC  VLAN 20\n(access, untagged)")]:
    box(ax, x, 0.8, 2.3, 1.2, lab, c, 9); arrow(ax, (x + 1.15, 2.0), (x + 1.15 + (1.6 - x) * 0.3, 3.0), both=True)
for x, c, lab in [(9.0, "green", "Server  VLAN 10"), (11.5, "purple", "Server  VLAN 20")]:
    box(ax, x, 0.8, 2.3, 1.2, lab, c, 9); arrow(ax, (x + 1.15, 2.0), (x + 1.15 + (11.4 - x) * 0.2, 3.0), both=True)
fr = [("Dst MAC 6", 2.0, "orange"), ("Src MAC 6", 2.0, "orange"), ("802.1Q tag 4\nTPID 0x8100 + 12-bit VID", 3.4, "red"), ("Type 2", 1.4, "orange"), ("Payload", 2.6, "green"), ("FCS 4", 1.2, "orange")]
x = 0.6
for t, w, c in fr:
    box(ax, x, 5.0, w - 0.08, 1.0, t, c, 9); x += w
ax.text(0.6, 6.25, "Tagged Ethernet frame (bytes): VID = 12 bits → 4,094 usable VLANs", fontsize=10, color=GREY, weight="bold")
save(fig, OUT, "vlan-trunk.svg", PNG)

# router + NAT lab
fig, ax = canvas(10, 3.4, 14, 4.6)
box(ax, 0.3, 1.4, 3.2, 1.4, "netns a\n10.1.0.10/24\ngw 10.1.0.1", "green", 10)
box(ax, 5.4, 1.2, 3.2, 1.8, "netns r (router)\nr-eth0 10.1.0.1\nr-eth1 10.2.0.1\nip_forward = 1", "blue", 10)
box(ax, 10.5, 1.4, 3.2, 1.4, "netns b\n10.2.0.20/24\ngw 10.2.0.1", "purple", 10)
arrow(ax, (3.5, 2.1), (5.4, 2.1), both=True, text="10.1.0.0/24", toff=(0, 0.1))
arrow(ax, (8.6, 2.1), (10.5, 2.1), both=True, text="10.2.0.0/24", toff=(0, 0.1))
ax.text(7.0, 0.45, "ping from a arrives with TTL 63 (one hop). With MASQUERADE on r-eth1, b sees the source as 10.2.0.1, not 10.1.0.10.", ha="center", fontsize=9.5, color=RED)
ax.text(7.0, 3.6, "Two subnets = two broadcast domains. Only the router connects them.", ha="center", fontsize=10, color=GREY, weight="bold")
save(fig, OUT, "router-lab.svg", PNG)
print("ok")
