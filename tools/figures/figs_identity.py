import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# AAA pipeline
fig, ax = canvas(10.5, 3.2, 15, 4.4)
steps = [("1. Identity", "Who are you?", "claims: priya@corp", "purple"),
         ("2. Authentication", "Prove it", "password + OTP at the IdP", "blue"),
         ("3. Authorization", "What may you do?", "RBAC: view prod, edit dev", "orange"),
         ("4. Audit", "What did you do?", "API audit log entry", "green")]
for i, (t, q, ex, c) in enumerate(steps):
    x = 0.2 + i * 3.75
    box(ax, x, 1.6, 3.3, 2.0, f"{t}\n{q}", c, 10.5, bold=True)
    ax.text(x + 1.65, 1.15, ex, ha="center", fontsize=9.5, color=GREY)
    if i < 3: arrow(ax, (x + 3.3, 2.6), (x + 3.75, 2.6))
ax.text(7.5, 0.3, "Authentication ≠ authorization: being recognised doesn't mean being allowed.", ha="center", fontsize=10.5, color=RED, weight="bold")
save(fig, OUT, "aaa.svg", PNG)

# six categories map
fig, ax = canvas(10.5, 4.6, 15, 6.6)
cats = [("Identity directories", "LDAP, Active Directory", "Where identities live", "purple"),
        ("Authentication protocols", "Kerberos, SAML, OIDC", "How identity is proven / federated", "blue"),
        ("Delegated authorization", "OAuth 2.0", "How an app gets limited access", "orange"),
        ("Token formats", "JWT, opaque tokens", "How claims are carried", "green"),
        ("Authorization models", "RBAC, ABAC, ReBAC", "How access is decided", "red"),
        ("Transport identity", "TLS, mTLS, X.509", "How connections are authenticated", "blue")]
for i, (t, tech, purpose, c) in enumerate(cats):
    col, row = i % 3, i // 3
    x, y = 0.2 + col * 4.95, 3.5 - row * 3.2
    box(ax, x, y, 4.6, 2.7, f"{t}\n\n{tech}\n\n{purpose}", c, 10)
save(fig, OUT, "identity-categories.svg", PNG)

# hashing cost
fig, ax = axes(9, 3.4)
names = ["SHA-256\n(fast hash)", "bcrypt\ncost 10", "argon2id\n(default)", "bcrypt\ncost 12", "bcrypt\ncost 14"]
ms = [0.000261, 58, 55, 241, 923]
gps = [1000/m for m in ms]
cols = [RED, ORANGE, GREEN, GREEN, BLUE]
ax.barh(range(len(names)), gps, color=[LRED, LORANGE, LGREEN, LGREEN, LBLUE], edgecolor=cols, lw=1.2)
ax.set_xscale("log"); ax.set_yticks(range(len(names))); ax.set_yticklabels(names); ax.invert_yaxis()
for i, g in enumerate(gps):
    ax.text(g * 1.3, i, f"{g:,.0f} guesses/s per core" if g > 10 else f"{g:.1f} guesses/s per core", va="center", fontsize=10, color=GREY)
ax.set_xlabel("password guesses per second on one CPU core (log scale, measured)"); ax.set_xlim(0.5, 1e8)
save(fig, OUT, "password-hashing.svg", PNG)
print("ok")
