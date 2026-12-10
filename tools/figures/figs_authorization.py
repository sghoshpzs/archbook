import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# 1. Four OAuth roles
fig, ax = canvas(10.5, 4.4, 15, 6.4)
box(ax, 0.2, 4.2, 3.6, 1.7, "Resource owner\n(Priya, the user)", "purple", 10.5, bold=True)
box(ax, 0.2, 0.6, 3.6, 1.7, "Client\n(PrintPal app)", "orange", 10.5, bold=True)
box(ax, 10.6, 4.2, 4.2, 1.7, "Authorization server\n(login.picshare.example)", "blue", 10.5, bold=True)
box(ax, 10.6, 0.6, 4.2, 1.7, "Resource server\n(Photos API)", "green", 10.5, bold=True)
arrow(ax, (1.0, 4.15), (1.0, 2.35))
ax.text(1.2, 3.15, "1. 'Print my\nGoa album'", fontsize=9.5, color=GREY, va="center")
arrow(ax, (3.85, 2.3), (10.55, 4.75))
ax.text(8.6, 4.25, "2. redirect, scope=photos.read", fontsize=9.5, color=GREY, ha="right")
arrow(ax, (3.85, 5.6), (10.55, 5.6), text="3. Priya logs in at the AS and clicks 'Allow'", tpos=0.5)
arrow(ax, (10.55, 4.3), (3.85, 1.75), dashed=True)
ax.text(6.4, 2.05, "4. access token (read-only, 1 h)", fontsize=9.5, color=GREY, ha="left")
arrow(ax, (3.85, 1.0), (10.55, 1.0), text="5. GET /albums/goa  Authorization: Bearer <token>", tpos=0.5)
ax.text(7.5, 0.05, "The client never sees Priya's password; the token is limited (scope), short-lived (exp) and revocable.", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "oauth-roles.svg", PNG)

# 2. JWT vs opaque validation
fig, ax = canvas(10.5, 3.9, 15, 5.6)
ax.text(0.2, 5.25, "Self-contained JWT", fontsize=11, weight="bold", color=BLUE)
box(ax, 0.2, 3.3, 2.6, 1.4, "Client", "orange", 10)
box(ax, 4.6, 3.3, 4.2, 1.4, "Resource server\nverifies signature locally\n(55 µs, cached JWKS)", "green", 9.5)
box(ax, 11.2, 3.3, 3.6, 1.4, "Authorization server\n(only for JWKS refresh)", "blue", 9.5, ls="--")
arrow(ax, (2.85, 4.0), (4.55, 4.0), text="Bearer eyJ...", tpos=0.5)
arrow(ax, (11.15, 4.0), (8.85, 4.0), dashed=True, text="keys, hourly", tpos=0.5)
ax.text(0.2, 2.5, "Opaque token + introspection", fontsize=11, weight="bold", color=BLUE)
box(ax, 0.2, 0.6, 2.6, 1.4, "Client", "orange", 10)
box(ax, 4.6, 0.6, 4.2, 1.4, "Resource server\nasks the AS on every call\n(or caches briefly)", "green", 9.5)
box(ax, 11.2, 0.6, 3.6, 1.4, "Authorization server\ntoken store: active?", "blue", 9.5)
arrow(ax, (2.85, 1.3), (4.55, 1.3), text="Bearer B4bY...", tpos=0.5)
arrow(ax, (8.85, 1.3), (11.15, 1.3), both=True, text="introspect, ~1 ms", tpos=0.5)
ax.text(7.5, 0.0, "JWT: fast, no shared state, but valid until exp.   Opaque: one lookup per call, but revocation is instant.", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "jwt-vs-opaque.svg", PNG)

# 3. Kubernetes RBAC objects
fig, ax = canvas(10.5, 3.6, 15, 5.2)
box(ax, 0.2, 2.0, 3.0, 2.2, "Subjects\n\nUser priya\nGroup photo-devs\nServiceAccount ci", "purple", 9.5)
box(ax, 4.6, 3.1, 4.0, 1.5, "RoleBinding\n(namespace: photos-dev)", "orange", 10, bold=True)
box(ax, 4.6, 0.9, 4.0, 1.5, "ClusterRoleBinding\n(whole cluster)", "orange", 10, bold=True)
box(ax, 11.2, 3.1, 3.6, 1.5, "Role / ClusterRole\n'edit'", "blue", 10, bold=True)
box(ax, 11.2, 0.9, 3.6, 1.5, "ClusterRole\n'view'", "blue", 10, bold=True)
arrow(ax, (3.25, 3.4), (4.55, 3.85)); arrow(ax, (3.25, 2.6), (4.55, 1.65))
arrow(ax, (8.65, 3.85), (11.15, 3.85), text="roleRef (immutable)", tpos=0.5)
arrow(ax, (8.65, 1.65), (11.15, 1.65), text="roleRef", tpos=0.5)
ax.text(13.0, 0.35, "rules: apiGroups, resources, verbs", ha="center", fontsize=9.5, color=GREY)
ax.text(7.5, 4.85, "Permissions are only additive: no deny rules. Effective access = union of all bindings.", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "k8s-rbac.svg", PNG)

# 4. RBAC vs ABAC vs ReBAC
fig, ax = canvas(10.5, 4.0, 15, 5.8)
cols = [("RBAC", "user → role → permission", "priya ∈ editor\neditor: photo:write", "Is she an editor?", "orange"),
        ("ABAC", "rule over attributes of\nsubject, resource, action, env", "group=moderator AND\nregion=photo.region AND\n08:00–20:00", "Do the attributes match?", "green"),
        ("ReBAC", "graph of relationship tuples", "photo:beach parent album:goa\nalbum:goa viewer family#member\nfamily member priya", "Is there a path?", "purple")]
for i, (t, model, ex, q, c) in enumerate(cols):
    x = 0.2 + i * 4.95
    box(ax, x, 4.3, 4.6, 1.1, t, c, 12, solid=True, bold=True)
    box(ax, x, 2.95, 4.6, 1.1, model, c, 9.5)
    box(ax, x, 0.9, 4.6, 1.8, ex, c, 9.5)
    ax.text(x + 2.3, 0.35, q, ha="center", fontsize=10, color=GREY, weight="bold")
save(fig, OUT, "authz-models.svg", PNG)

# 5. PEP / PDP / PIP / PAP
fig, ax = canvas(10.5, 3.8, 15, 5.4)
box(ax, 0.2, 2.0, 2.6, 1.4, "Request\nDELETE /photos/42", "purple", 9.5)
box(ax, 3.6, 2.0, 4.0, 1.6, "PEP\nenforcement point\n(gateway, sidecar, app)", "orange", 9.5, bold=True)
box(ax, 9.2, 2.0, 3.0, 1.6, "PDP\ndecision point\n(OPA, Cedar engine)", "blue", 9.5, bold=True)
box(ax, 13.0, 3.8, 1.9, 1.3, "PAP\npolicies in Git", "green", 9.5)
box(ax, 13.0, 0.3, 1.9, 1.3, "PIP\nattributes\n(HR, DB)", "green", 9.5)
arrow(ax, (2.85, 2.7), (3.55, 2.7))
arrow(ax, (7.65, 3.1), (9.15, 3.1), text="input JSON", tpos=0.5)
arrow(ax, (9.15, 2.4), (7.65, 2.4))
ax.text(8.4, 1.45, "allow / deny\n+ reason", ha="center", fontsize=9.5, color=GREY)
arrow(ax, (12.95, 4.4), (12.25, 3.2), dashed=True)
arrow(ax, (12.95, 1.0), (12.25, 2.1), dashed=True)
ax.text(6.0, 0.2, "Code asks a question; the policy answers.\nPolicies are versioned, tested and audited like code.", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "pdp-pep.svg", PNG)
print("ok")
