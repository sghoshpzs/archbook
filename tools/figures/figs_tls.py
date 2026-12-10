import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# time to first byte by protocol stack, RTT = 200 ms
rows = [("TCP + TLS 1.2 (new)", [("TCP", 1, "blue"), ("TLS 1.2", 2, "orange"), ("HTTP", 1, "green")]),
        ("TCP + TLS 1.3 (new)", [("TCP", 1, "blue"), ("TLS 1.3", 1, "orange"), ("HTTP", 1, "green")]),
        ("TCP + TLS 1.3 0-RTT (resumed)", [("TCP", 1, "blue"), ("TLS+HTTP", 1, "green")]),
        ("QUIC / HTTP/3 (new)", [("QUIC+TLS", 1, "purple"), ("HTTP", 1, "green")]),
        ("QUIC / HTTP/3 0-RTT (resumed)", [("QUIC+TLS+HTTP", 1, "green")]),
        ("Reused connection (keep-alive)", [("HTTP", 1, "green")])]
fig, ax = canvas(10, 4.3, 12.4, len(rows) + 0.6)
for i, (lab, parts) in enumerate(rows):
    y = len(rows) - i - 0.6
    ax.text(3.2, y + 0.33, lab, ha="right", va="center", fontsize=10.5, color=GREY)
    x = 3.4
    for t, n, c in parts:
        box(ax, x, y, 2.0 * n - 0.08, 0.66, t, c, 9.5); x += 2.0 * n
    ax.text(x + 0.15, y + 0.33, f"{sum(n for _, n, _ in parts)} RTT = {200*sum(n for _, n, _ in parts)} ms", va="center", fontsize=10.5, color=RED, weight="bold")
ax.text(3.4, len(rows) + 0.2, "Each block = 1 round trip at 200 ms (Kolkata → Virginia), until the first byte of the response", fontsize=9.5, color=GREY)
save(fig, OUT, "handshake-rtts.svg", PNG)

# chain of trust
fig, ax = canvas(10, 4.2, 14, 6)
box(ax, 0.3, 4.3, 3.8, 1.2, "Root CA\n(self-signed, offline)", "purple", 10, bold=True)
box(ax, 0.3, 2.4, 3.8, 1.2, "Intermediate CA\n(signed by root)", "blue", 10)
box(ax, 0.3, 0.5, 3.8, 1.2, "Leaf: picshare.example\n(signed by intermediate)", "green", 10)
arrow(ax, (2.2, 4.3), (2.2, 3.6), text="signs", toff=(0.45, -0.1)); arrow(ax, (2.2, 2.4), (2.2, 1.7), text="signs", toff=(0.45, -0.1))
box(ax, 9.3, 4.3, 4.4, 1.2, "Client's trust store\n(OS / browser root list)", "purple", 10)
box(ax, 9.3, 1.3, 4.4, 1.6, "Server sends in handshake:\nleaf + intermediate", "orange", 10)
arrow(ax, (9.3, 2.1), (4.1, 1.1), text="① check signatures upwards", tpos=0.5, toff=(0.4, 0.2))
arrow(ax, (4.1, 4.9), (9.3, 4.9), text="② chain must end at a root the client already trusts", toff=(0, 0.3))
ax.text(4.6, 0.25, "③ also check: hostname in SAN, dates, key usage, not revoked", fontsize=9.5, color=GREY)
save(fig, OUT, "chain-of-trust.svg", PNG)

# TLS vs mTLS
fig, ax = canvas(10, 4.4, 14, 6.4)
for (y0, title, mutual) in [(3.4, "TLS: only the server proves who it is", False), (0.2, "mTLS: both sides prove who they are", True)]:
    ax.text(0.2, y0 + 2.45, title, fontsize=11.5, weight="bold", color=GREY)
    box(ax, 0.3, y0 + 0.3, 3.4, 1.6, ("upload-service\n+ client cert" if mutual else "Browser\n(no certificate)"), "purple" if mutual else "blue", 10)
    box(ax, 10.3, y0 + 0.3, 3.4, 1.6, "feed service\n+ server cert", "green", 10)
    arrow(ax, (10.3, y0 + 1.5), (3.7, y0 + 1.5), text="server certificate → client verifies", toff=(0, 0.08))
    if mutual:
        arrow(ax, (3.7, y0 + 0.75), (10.3, y0 + 0.75), color=PURPLE, text="client certificate → server verifies", toff=(0, 0.08))
    else:
        ax.text(7.0, y0 + 0.75, "client identity comes later: password, cookie, token", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "tls-vs-mtls.svg", PNG)
print("ok")
