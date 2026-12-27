---
title: "Authorization: OAuth 2.0, JWT, RBAC & ABAC"
status: deep
description: "How authorization works: OAuth 2.0 grants and scopes, JWT vs opaque tokens, RBAC, ABAC and ReBAC, and policy engines such as OPA, with worked examples."
---

The [previous post](identity-authentication.md) answered "who are you?". This one answers "what may you do?", which is really two questions. **Delegated authorization** asks what an *app* may do on a user's behalf: OAuth 2.0, scopes and access tokens. **Access control models** ask what a *user or workload* may do to a given resource: RBAC, ABAC, ReBAC and policy engines. Interviews mix the two up all the time, so this post keeps them apart and then joins them at the end.

!!! tip "TL;DR: remember these five things"
    1. **OAuth 2.0 = delegated, limited, revocable access.** The user approves at the authorization server, and the app gets an **access token** with **scopes** instead of the user's password. Use **authorization code + PKCE** for user apps, **client credentials** for machines and **device code** for TVs. Implicit and password grants are out (RFC 9700).
    2. **An access token is for the API, an ID token is for the app.** The API checks signature, `iss`, `aud`, `exp` and the scope on every request. Never accept an ID token as an access token.
    3. **JWT vs opaque is a trade-off:** a JWT is verified locally in microseconds but stays valid until it expires. An opaque token needs a lookup (introspection) but can be revoked instantly. Keep JWT lifetimes short.
    4. **RBAC → ABAC → ReBAC:** roles are simple and auditable but explode in number. Attributes add context (owner, region, time). Relationships model sharing ("viewer of the album that contains this photo"). Kubernetes and OpenShift use RBAC, which is additive only, with no deny rules.
    5. **Decouple the decision from the code:** a **PEP** (gateway, sidecar or app) asks a **PDP** (OPA, Cedar, a Zanzibar-style service) and enforces the answer. Default deny, least privilege, and log every decision.

    **Memory hook: "Scopes limit the app, roles limit the person, attributes add context, relationships add sharing, policies add one place to decide."**

!!! abstract "Where this fits"
    **Path › Chapter:** Add-on Layers › Security & Identity (post 2 of 4).

    **Prerequisites:** [Identity & Authentication](identity-authentication.md) (OIDC, ID tokens, JWT validation) and [HTTP, TLS & mTLS](../../network/networking/http-tls.md).

## The problem: why is this needed?

PicShare's login works. Now four new requests land in the same week:

- **PrintPal**, a third-party printing service, wants to read a user's albums so it can print them. It must not delete anything, and the user must be able to cut it off.
- The **smart TV app** needs to log in on a device with no keyboard.
- **Moderators** in India may hide reported photos from Indian users, but only during their shift.
- **Family albums:** anyone in Priya's "family" group can view every photo in the Goa album, including photos added later.

And inside the company, **40 teams** share one OpenShift cluster. Developers must be able to deploy to their own namespace, read production, and never read production Secrets.

No single mechanism does all of this. The ideas below evolved one after another, each fixing the previous one's gap.

```mermaid
flowchart TD
    A["1. Give the app your password"] -- "Full power, forever; can't revoke one app" --> B["2. OAuth 2.0 grants and scopes"]
    B -- "How does the API check a token on every call, fast?" --> C["3. Access tokens: JWT vs opaque"]
    C -- "Scopes limit the app, not what the user may touch" --> D["4. RBAC"]
    D -- "Role explosion; no context such as owner, region, time" --> E["5. ABAC"]
    E -- "Sharing graphs are hard to express; who-can-see-this is hard to answer" --> F["6. ReBAC"]
    F -- "Checks still scattered across services and languages" --> G["7. Policy engines: PDP / PEP, OPA"]
    G -- "Data in transit and at rest still exposed" --> H["<span style='color:#fff'>Next post: Encryption & Secrets</span>"]
    style H fill:#3c5ac8
```

## 1. Give the app your password

!!! question "Why needed?"
    Before 2007 or so, if a website wanted your contacts from webmail, it asked for your webmail password and logged in as you. This was called the **password anti-pattern**.

How it works: PrintPal stores Priya's PicShare password and calls the API as Priya.

!!! example "Worked example: what PrintPal could do"
    With the password, PrintPal can read photos, but it can also delete all 3,200 of them, change the email address and lock Priya out. If PrintPal is breached, attackers get every user's PicShare password. If Priya wants to cut PrintPal off, her only option is to change her password, which also breaks the TV app and every other app she has connected.

!!! failure "Drawback"
    **All or nothing, forever, for everyone.** No way to limit what the app does, for how long, or to revoke just that one app. And it trains users to type passwords into third-party sites, which is exactly what phishing relies on.

!!! success "What came next"
    **OAuth 2.0**: the user approves a *limited* grant at the service itself, and the app gets a token, not a password.

## 2. OAuth 2.0: grants and scopes

!!! question "Why needed?"
    We want **delegated** access: PrintPal may *read albums*, for a limited time, until Priya says stop, and without ever seeing her password.

**OAuth 2.0** (RFC 6749 [1]) defines four roles:

- **Resource owner:** the user (Priya).
- **Client:** the app that wants access (PrintPal).
- **Authorization server (AS):** issues tokens after the user approves (PicShare's login service, Keycloak, Entra ID, Okta).
- **Resource server (RS):** the API that holds the data (the Photos API).

<figure markdown="span">
  ![Four boxes: resource owner, client, authorization server and resource server, with numbered arrows for the request, redirect with scope, user login and consent, access token, and API call with bearer token](img/oauth-roles.svg){ width="740" }
  <figcaption>The four OAuth roles. The client gets a limited token, never the password.</figcaption>
</figure>

A **scope** is a named permission the client asks for, such as `photos.read`. The user sees "PrintPal wants to view your photos" and clicks Allow. The AS then issues:

- an **access token**: short-lived (minutes to an hour), sent as `Authorization: Bearer <token>` on every API call (RFC 6750 [2]);
- optionally a **refresh token**: long-lived, used only at the AS to get new access tokens, and revocable.

### 2.1 Which grant (flow) to use

A **grant** is the way the client obtains the token. Pick it by **who is present** and **whether the client can keep a secret**. A server-side app is a **confidential client**. A mobile app or SPA is a **public client**: anything shipped to a device can be extracted.

| Situation | Grant | Notes |
|---|---|---|
| User present, web/mobile/SPA | **Authorization code + PKCE** [3] | The default. Shown step by step in the [identity post](identity-authentication.md#51-the-flow-authorization-code-with-pkce). |
| No user: service-to-service, cron, CI | **Client credentials** | Client authenticates with a secret, private-key JWT or mTLS; token represents the client itself. |
| Device with no browser/keyboard (TV, CLI) | **Device authorization grant** (RFC 8628 [4]) | TV shows a short code; user approves on a phone. |
| Keep a session going | **Refresh token** | Rotate on every use for public clients. |
| Service calls another service *as the user* | **Token exchange** (RFC 8693 [5]) | Swap a token for a narrower one aimed at the next API. |
| ~~Implicit~~ | Don't use | Token in the URL fragment leaks via history and referrers. RFC 9700: clients **SHOULD NOT** use it [6]. |
| ~~Resource owner password~~ | Don't use | The app collects the password: section 1 again. RFC 9700: **MUST NOT** be used [6]. |

!!! example "Worked example: PKCE in numbers"
    The mobile app generates a random **code_verifier** of 43 to 128 characters [3], hashes it with SHA-256 and sends the hash (**code_challenge**, method `S256`) with the authorization request. When it exchanges the code for tokens, it sends the original verifier. An attacker who steals the code from a redirect can't redeem it, because they'd need a 43+ character random string whose hash matches. With 32 random bytes (256 bits) that's 2²⁵⁶ guesses. RFC 9700 makes PKCE mandatory for public clients and recommended for confidential ones [6].

??? note "Device grant: how the TV logs in"
    1. The TV calls `POST /device_authorization` and receives a `device_code` (secret, kept on the TV), a `user_code` such as `WDJB-MJHT` and a `verification_uri`.
    2. The TV shows "Go to picshare.example/device and enter WDJB-MJHT" (or a QR code).
    3. The TV polls the token endpoint with the `device_code`. The answer is `authorization_pending` until the user approves on the phone. The default polling interval is **5 seconds**, and `slow_down` tells the client to add 5 more [4].
    4. After approval, the next poll returns the tokens. Same pattern as `az login --use-device-code` and `gh auth login`.

??? note "Sender-constrained tokens: when a stolen bearer token is too dangerous"
    A **bearer** token works for whoever holds it, like cash. RFC 9700 recommends **sender-constraining** where possible [6]: **mTLS-bound tokens** (RFC 8705) tie the token to the client's certificate, and **DPoP** (RFC 9449) ties it to a key the client proves it holds on each request. A token stolen from a log file is then useless without the private key. Open banking (FAPI) profiles require this.

!!! failure "Drawback"
    The resource server now receives a token on every request. **How does it check it?** Calling the AS for each of PicShare's 20,000 API requests per second adds latency and makes the AS a single point of failure. And what does the token even contain?

!!! success "What came next"
    Two token formats with opposite trade-offs: **self-contained JWTs** and **opaque tokens with introspection**.

## 3. Access tokens: JWT vs opaque

!!! question "Why needed?"
    The API must decide, in well under a millisecond, whether a token is genuine, unexpired, meant for this API, and carries the right scope.

**Self-contained (JWT) access tokens.** The AS signs a JWT with its private key. RFC 9068 [7] standardises this profile: header `typ: at+jwt`, and required claims `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`, usually with `scope`. The API verifies the signature with the AS's public keys (JWKS, cached) and checks the claims. No network call.

**Opaque access tokens.** The token is a random string, a pointer to a record held by the AS. The API asks the AS's **introspection endpoint** (RFC 7662 [8]), which returns `{"active": true, "scope": ..., "sub": ...}` or just `{"active": false}`.

<figure markdown="span">
  ![Two rows: a JWT verified locally by the resource server with only periodic key refresh from the authorization server, and an opaque token that the resource server introspects at the authorization server on each call](img/jwt-vs-opaque.svg){ width="740" }
  <figcaption>JWT: verify locally. Opaque: ask the issuer.</figcaption>
</figure>

### 3.1 Lab: a resource server's checks, and why revocation differs

I wrote a small resource server in Python (PyJWT), issued an RS256 access token, and sent it some good and bad requests. The token header was `{"alg": "RS256", "kid": "k1", "typ": "at+jwt"}`, the payload carried `aud: https://api.picshare.example/photos` and `scope: photos.read photos.write`, and the whole token was **705 bytes**. Output:

```text
GET  /photos  (photos.read)        -> 200 OK for sub=248289761001 via client=picshare-mobile
DELETE /account (account.delete)   -> 403 insufficient_scope (has 'photos.read photos.write', needs 'account.delete')
ID token sent as access token      -> 401 not an access token (typ=JWT)
Token replayed at billing API      -> 401 InvalidAudienceError: Audience doesn't match
```

The status codes follow RFC 6750 [2]: a bad or expired token is **401 `invalid_token`**, and a valid token without the needed scope is **403 `insufficient_scope`**. The third line is the RFC 9068 `typ` check: an ID token proves login to the *app* and must never open the *API*. The fourth line is the audience check that stops one API replaying a token at another.

Then I revoked both kinds of token (the user clicked "log out of all devices"):

```text
introspect before revoke: {'active': True, 'sub': '248289761001', 'scope': 'photos.read photos.write', ...}
introspect after revoke:  {'active': False}
JWT after the same revoke: 200 OK for sub=248289761001 (still valid until exp, 600 s)

RS256 JWT local verify: 55 us per request
Introspection dict lookup (no network): 0.4 us; add ~1 ms same-AZ round trip in real life
```

!!! example "Worked example: cost of each choice at PicShare scale"
    At **20,000 requests/s**, JWT verification costs 20,000 × 55 µs = **1.1 CPU-seconds per second**, about one core spread over the API fleet, with zero calls to the AS. Introspection instead means **20,000 calls/s** to the AS, each adding roughly 1 ms. A 30-second introspection cache per token cuts that sharply, but then revocation is no longer instant either. With 10-minute JWTs, a revoked or stolen token works for **at most 10 minutes**. With 60-minute JWTs, up to an hour.

??? note "Real systems: who uses which"
    - **Kubernetes service-account tokens** are JWTs (bound, time-limited, audience-scoped), validated by the API server (see [identity post §5.3](identity-authentication.md#53-oidc-for-machines-kubernetes-service-accounts)).
    - **OpenShift's built-in OAuth server** issues **opaque** tokens, not JWTs. They start with `sha256~`. The server stores only a SHA-256 hash of each token as an `OAuthAccessToken` object, and since OpenShift 4.8 tokens without the prefix are rejected [9]. `oc whoami -t` prints yours. Validation is therefore a lookup, so `oc delete oauthaccesstoken` revokes immediately.
    - **Hybrid ("phantom token") pattern:** clients get opaque tokens, and the API gateway introspects once and forwards a short-lived JWT to internal services. Outsiders can't read the claims, and insiders verify locally.

!!! failure "Drawback"
    A scope says what the **app** may do on the user's behalf (`photos.read`). It says nothing about **which** photos this **user** may read, or whether Arjun may hide Priya's photo. Scopes are coarse by design. The API still needs a real access-control model.

!!! success "What came next"
    Access control models, starting with the most widely deployed: **roles**.

## 4. RBAC: role-based access control

!!! question "Why needed?"
    Granting permissions user by user (an **access control list**, or ACL, on every resource) doesn't scale: 1,200 employees × 30 tools is 36,000 grants to keep correct. Most people in the same job need the same access.

**RBAC** puts a level of indirection in between: **users → roles → permissions**. Grant permissions to a role once, and then assign people to roles, ideally via directory groups. When someone changes team, you change one group membership.

```python
roles    = {"viewer": {"photo:read"}, "editor": {"photo:read", "photo:write"},
            "moderator": {"photo:read", "photo:hide"}}
bindings = {"priya": ["editor"], "arjun": ["viewer"], "mod-bot": ["moderator"]}
# rbac(priya, photo:write) = True; rbac(arjun, photo:write) = False   (lab output)
```

### 4.1 Kubernetes and OpenShift RBAC

Kubernetes RBAC [10] has four object kinds:

- **Role** (namespaced) and **ClusterRole** (cluster-wide) hold **rules**: API groups, resources and verbs (`get`, `list`, `watch`, `create`, `update`, `patch`, `delete`).
- **RoleBinding** grants a role in one namespace. **ClusterRoleBinding** grants it everywhere.
- **Subjects** are users and groups (from the authenticator: OIDC claims, certificates, the OpenShift OAuth server) and ServiceAccounts.

<figure markdown="span">
  ![Subjects connected to a RoleBinding in namespace photos-dev pointing to role edit, and to a ClusterRoleBinding pointing to ClusterRole view](img/k8s-rbac.svg){ width="740" }
  <figcaption>Bindings connect subjects to roles. A RoleBinding may reference a ClusterRole to reuse it in one namespace.</figcaption>
</figure>

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: {name: photo-devs-edit, namespace: photos-dev}
subjects:
- {kind: Group, name: photo-devs, apiGroup: rbac.authorization.k8s.io}
roleRef: {kind: ClusterRole, name: edit, apiGroup: rbac.authorization.k8s.io}
```

The OpenShift equivalent is `oc adm policy add-role-to-group edit photo-devs -n photos-dev`. Check the result with `kubectl auth can-i delete deployments -n photos-prod --as priya` (or `oc auth can-i`). Facts worth knowing for interviews, all from the Kubernetes docs [10]:

- **Permissions are purely additive. There are no deny rules.** Effective access is the union of every binding.
- The built-in **`view`** role can't read Secrets, "since reading the contents of Secrets enables access to ServiceAccount credentials". **`edit`** *can* read Secrets and run pods as any ServiceAccount in the namespace, so in effect it holds every ServiceAccount's permissions there. **`admin`** can also create Roles and RoleBindings in the namespace. **`cluster-admin`** is everything.
- **Escalation prevention:** you can only create a role containing permissions you already hold, unless you have the `escalate` verb. You can only bind roles you hold, unless you have `bind`.
- A binding's **`roleRef` is immutable**. To change it, delete the binding and create it again.
- The default roles are **aggregated ClusterRoles**: label your CRD's ClusterRole with `rbac.authorization.k8s.io/aggregate-to-edit: "true"` and every `edit` holder gets it.

!!! example "Worked example: the 40-team cluster"
    Each team gets `admin` in its dev namespace, `edit` in staging (granted to the CI ServiceAccount, not to humans) and `view` in prod. That's 40 × 3 = **120 RoleBindings**, all to 3 built-in ClusterRoles, generated from Git by GitOps. Production deploys go through the pipeline's ServiceAccount, so no human needs `edit` in prod, and `view` keeps prod Secrets out of reach.

!!! failure "Drawback"
    **Role explosion and no context.** PicShare wants "moderators may hide photos *in their own region* *during their shift*". In pure RBAC that means a role per combination: 5 regions × 8 departments × 3 levels = **120 roles**, and "during their shift" can't be expressed at all. RBAC also can't say "a user may edit **their own** photos", because ownership belongs to the resource, not the role.

!!! success "What came next"
    Decide on **attributes** of the user, the resource and the environment, not only on role names.

## 5. ABAC: attribute-based access control

!!! question "Why needed?"
    Real rules mention properties: owner, region, classification, time, device posture. NIST defines **ABAC** as access determined by evaluating attributes of the subject, the object, the requested operation and sometimes the environment against policy [11].

A rule is a boolean expression over four kinds of attributes:

| Attribute kind | PicShare examples |
|---|---|
| **Subject** | `id`, `groups`, `region`, `employment_type`, MFA used |
| **Resource** | `owner`, `visibility`, `region`, `classification` |
| **Action** | `photo:read`, `photo:hide` |
| **Environment** | time of day, source network, device compliance |

The moderator rule from my lab, with default deny:

```python
if (action == "photo:hide" and "moderator" in subject["groups"]
        and subject["region"] == resource["region"] and 8 <= env["hour"] < 20):
    allow
```

```text
hide IN photo at 10:00 -> (True,  'moderator, same region, working hours')
hide IN photo at 23:00 -> (False, 'no rule matched (default deny)')
hide EU photo at 10:00 -> (False, 'no rule matched (default deny)')
```

One rule replaced all 120 roles, and the time condition, which RBAC couldn't express, is now one clause. Real examples are **AWS IAM** policy `Condition` blocks and tag-based access control (`aws:PrincipalTag/team` equals `aws:ResourceTag/team`). IAM's evaluation is a good model to memorise: default deny, an explicit allow grants, and **an explicit deny overrides any allow** [12].

!!! example "Worked example: owner-only editing"
    "Users may edit their own photos" is `subject.id == resource.owner`, one line. In RBAC it would need a role per photo, which across PicShare's 500 million photos is plainly absurd.

!!! failure "Drawback"
    ABAC is powerful but hard to **review**: answering "who can see photo 42?" means evaluating every rule against every user. Rules depend on attributes being present and fresh (a stale `region` silently grants or denies). And **sharing** is awkward: "anyone Priya shared the album with, plus members of groups the album was shared with, inherited by every photo inside" is a graph, not an attribute.

!!! success "What came next"
    Model the relationships directly as a graph: **ReBAC**.

## 6. ReBAC: relationship-based access control

!!! question "Why needed?"
    Google Drive, GitHub and PicShare's family albums all grant access through **relationships**: owner of, member of, parent folder of, shared with. You need to answer "can user U do X to object O?" by following those edges, at very large scale.

Google's **Zanzibar** paper (USENIX ATC 2019) [13] describes the model. Store **relation tuples** of the form `object#relation@subject`, plus a per-namespace config that says how relations imply each other (an owner is also an editor, an editor is also a viewer, a viewer of a folder is a viewer of its files). A `check` request walks the graph. The paper reports **trillions of access control lists**, **millions of authorization requests per second**, **95th-percentile latency under 10 ms** and **over 99.999% availability** across 3 years in production.

<figure markdown="span">
  ![Three columns comparing RBAC (user to role to permission), ABAC (rule over attributes) and ReBAC (graph of relationship tuples), each with a PicShare example and the question it asks](img/authz-models.svg){ width="740" }
  <figcaption>Three models, three questions.</figcaption>
</figure>

My lab's tuple set, and the checks:

```text
album:goa     owner   user:arjun
album:goa     viewer  group:family#member     <- a "userset": every member of family
group:family  member  user:priya
group:family  member  user:ravi
photo:beach   parent  album:goa               <- photos inherit from their album

check(photo:beach, viewer, user:arjun) = True    (owner implies viewer, inherited)
check(photo:beach, viewer, user:priya) = True    (family member -> album viewer -> photo)
check(photo:beach, viewer, user:sam)   = False
before: check(photo:beach, viewer, user:ravi) = True
after removing ravi from family: check(photo:beach, viewer, user:ravi) = False
```

Removing **one tuple** revoked Ravi's access to every photo in the album, including ones uploaded tomorrow.

??? note "The 'new enemy' problem and zookies"
    Zanzibar must avoid a subtle bug. Alice removes Bob from a folder, *then* adds a secret file. If a stale replica evaluates the check on the new file against the old ACL, Bob sees it. Zanzibar fixes this by returning a consistency token (a **zookie**) on content writes. Later checks are evaluated at a snapshot at least as fresh as that token, which relies on Spanner's TrueTime ordering [13]. This ties back to the [CAP, PACELC & Consistency Models](../../fundamentals/index.md#distributed-basics) topic.

Open-source and SaaS implementations include **SpiceDB**, **OpenFGA** (CNCF) and **Ory Keto**.

!!! failure "Drawback"
    Every service still contains its own `if allowed(...)` code, in Go, Java and Python, calling different systems with different logic. Auditors ask "show me every rule that grants access to customer data", and the honest answer is "grep 60 repositories". Admission-time rules for the cluster (no privileged pods, images only from our registry) need yet another mechanism.

!!! success "What came next"
    Pull the decision out of the code into a **policy engine** that every service calls the same way.

## 7. Policy engines: PDP, PEP and OPA

!!! question "Why needed?"
    One place to write, test, version and audit decisions, used by APIs, gateways, Kubernetes admission and CI alike.

The vocabulary comes from XACML and NIST [11]:

- **PEP (policy enforcement point):** intercepts the request and enforces the decision. Examples: the API gateway, an Envoy sidecar, a middleware, the Kubernetes admission webhook.
- **PDP (policy decision point):** evaluates policy and returns allow or deny (and why).
- **PIP (policy information point):** supplies attributes (HR system, database, ReBAC graph).
- **PAP (policy administration point):** where policies are authored. Today that's usually Git with code review.

<figure markdown="span">
  ![A request reaches the PEP, which sends input JSON to the PDP and receives allow or deny with a reason; the PDP reads policies from the PAP and attributes from the PIP](img/pdp-pep.svg){ width="740" }
  <figcaption>Separate who enforces from who decides.</figcaption>
</figure>

**Open Policy Agent (OPA)** is a general-purpose PDP, a CNCF graduated project since February 2021 [14]. Policies are written in **Rego** and evaluated against JSON input. The moderator rule:

```rego
package picshare.authz
import rego.v1

default allow := false

allow if {
    input.action == "photo:hide"
    "moderator" in input.subject.groups
    input.subject.region == input.resource.region
    hour := time.clock(time.now_ns())[0]
    hour >= 8
    hour < 20
}
```

OPA runs as a sidecar or library next to the PEP, so a decision is a local call (typically well under a millisecond for simple policies), and policy bundles are pulled from a server. On Kubernetes, **Gatekeeper** runs OPA as a validating admission webhook ("deny pods that run as root", "images must come from registry.picshare.example"). OpenShift also ships **Security Context Constraints (SCCs)** for pod-level privileges. **AWS Cedar** (behind Amazon Verified Permissions) is another policy language, designed to be analysable.

!!! example "Worked example: policy tests in CI"
    The policy repo holds 40 Rego rules and 300 unit tests (`opa test`). A pull request that lets moderators hide photos outside their region fails the test `test_eu_moderator_cannot_hide_in_photo` before it ever reaches production, and the PR itself is the audit trail of who changed access and when.

!!! failure "Drawback"
    The PDP is now on the critical path: it must be **fast** (run it locally, not across the network), **available** (decide on fail-closed vs fail-open per endpoint), and **fed fresh data**. Authorization is also only one layer: tokens, data and secrets still travel and sit on disks, readable by anyone who intercepts or steals them.

!!! success "What came next"
    **Encryption and secrets management**: TLS everywhere, encryption at rest, KMS and Vault. That's the next post in this chapter.

## Putting it together: one PicShare request

| Step | Where | Question answered |
|---|---|---|
| 1 | Edge / gateway (PEP) | Is the **access token** valid? (`typ`, signature, `iss`, `aud`, `exp`) |
| 2 | Gateway | Does the token's **scope** allow this endpoint? (`photos.read`) |
| 3 | Photos service → PDP | May **this user** do **this action** to **this photo**? (ReBAC check for sharing + ABAC rule for moderators) |
| 4 | Data layer | Row-level filters as defence in depth (`WHERE owner_id = ?` or a sharing join) |
| 5 | Audit | Log subject, action, resource, decision and policy version |

On the platform side: OIDC login to OpenShift → groups → RBAC bindings decide what each team can do with the API, Gatekeeper or SCCs decide what pods may run, and ServiceAccount tokens carry workload identity.

## Trade-offs at a glance

| Choice | Strength | Weakness | Use when |
|---|---|---|---|
| **JWT access token** | Local verification (55 µs), no AS dependency | Valid until `exp`; claims readable | High-QPS internal APIs; keep `exp` at 5–15 min |
| **Opaque + introspection** | Instant revocation; claims hidden | A lookup per call (~1 ms) or a cache | Public clients, high-risk APIs, OpenShift-style platforms |
| **Auth code + PKCE** | User-approved, no password in app | Redirects, browser needed | Any app with a user |
| **Client credentials** | Simple machine auth | No user context | Service-to-service, jobs |
| **RBAC** | Simple, auditable, fast | Role explosion, no context | Platforms (Kubernetes), internal tools, coarse grants |
| **ABAC** | Context-aware, few rules | Harder to audit; needs fresh attributes | Ownership, region, time, data classification |
| **ReBAC** | Models sharing and inheritance | Needs a graph service and consistency care | Documents, albums, orgs/teams, multi-tenant SaaS |
| **Policy engine (OPA, Cedar)** | One language, tested and versioned | Extra component on the hot path | Many services, compliance requirements, Kubernetes admission |

## Interview questions

??? question "Q1. What's the difference between an ID token and an access token? What goes wrong if an API accepts an ID token?"
    An **ID token** (OIDC) tells the **client app** who logged in: `aud` is the client ID. An **access token** (OAuth) lets the client call an **API**: `aud` is the API, and it carries scopes. If an API accepts ID tokens, any app that received a user's ID token (any site where the user logged in with the same IdP) can replay it at the API and act as the user. That's a confused deputy attack. Defences: check `aud` equals this API, and with RFC 9068 tokens check `typ: at+jwt`.

??? question "Q2. Which OAuth grant would you use for a SPA, a mobile app, a nightly batch job, a smart TV and a CLI tool?"
    SPA and mobile: **authorization code + PKCE** (public clients, so no client secret). Batch job: **client credentials** (no user), ideally with private-key JWT or mTLS client authentication. Smart TV: **device authorization grant**. CLI: device grant, or auth code + PKCE with a loopback redirect (`http://127.0.0.1:port`). Not implicit (RFC 9700: should not), never resource owner password (must not).

??? question "Q3. JWT or opaque access tokens? Quantify the revocation problem."
    A JWT can't be revoked before `exp` without adding state (a denylist of `jti`s, which brings back the lookup). With 15-minute tokens, a stolen token works for up to 15 minutes. An opaque token is revoked instantly but costs an introspection call (~1 ms plus AS load: 20,000 requests/s means 20,000 introspections/s, unless cached, which reintroduces a revocation delay equal to the cache TTL). A common answer: short JWTs (5–15 min) plus rotating refresh tokens, revoking at the refresh step, or opaque tokens at the edge exchanged for internal JWTs (phantom token).

??? question "Q4. Why is PKCE needed, and why does RFC 9700 recommend it even for confidential clients?"
    An authorization code travels through the browser and can be intercepted (a malicious app registered for the same custom URL scheme, logs, referrers) or injected into another session. With PKCE, the client sends `S256(code_verifier)` up front and the verifier at redemption, so a stolen code is useless without the verifier. For confidential clients the client secret already blocks redemption by outsiders, but PKCE also prevents **code injection** (an attacker swapping in their own code), so RFC 9700 recommends it for everyone.

??? question "Q5. Design authorization for a multi-tenant Kubernetes cluster with 40 teams."
    Authenticate humans via OIDC (groups claim from the IdP). Per team: `admin` in dev, `edit` for the CI ServiceAccount in staging/prod, `view` for humans in prod, which matters because `view` excludes Secrets and `edit` includes them. Generate the RoleBindings from Git via GitOps. Restrict `cluster-admin` to a break-glass group and audit its use. Add admission policy (Gatekeeper/Kyverno, or SCCs on OpenShift) for pod security, registries and resource limits. NetworkPolicies isolate traffic. Review with `kubectl auth can-i --list --as`. Remember RBAC is additive: you remove access by removing bindings, not by adding a deny.

??? question "Q6. RBAC vs ABAC vs ReBAC: give a PicShare example where each is the right tool."
    **RBAC**: internal admin console, where "support agents can view accounts, support leads can also refund". **ABAC**: "moderators may hide photos in their own region during their shift" or "users may edit photos they own". **ReBAC**: "family group members can view every photo in albums shared with the group, including future photos". Real systems combine them: roles for staff, relationships for sharing, attribute conditions on top.

??? question "Q7. How did Zanzibar reach < 10 ms p95 at millions of checks per second, and what is the 'new enemy' problem?"
    Tuples are stored in Spanner, replicated globally. Checks are served from distributed caches with request hedging and de-duplication of concurrent identical checks, and the "Leopard" index flattens deeply nested group memberships so they don't need recursive walks. The **new enemy problem**: removing a user and then adding new content must never let the removed user see the new content because a replica was stale. Zanzibar returns a **zookie** (snapshot token) with content changes and evaluates later checks at a snapshot at least that fresh, using Spanner's TrueTime ordering.

??? question "Q8. Where should authorization be enforced: gateway, service or database?"
    In layers. The **gateway** checks token validity and coarse scopes, so junk is rejected cheaply. The **service** checks fine-grained, resource-level rules (only it knows which photo and who owns it), ideally via a shared PDP. The **database** adds row-level filters or row-level security as defence in depth, because a bug in one layer shouldn't expose everything. Default deny everywhere, and log decisions with the policy version for audits.

??? question "Q9. Your PDP (OPA service) is down. Fail open or fail closed?"
    Depends on the action's risk. Writes, admin actions and data exports **fail closed** (deny). Some low-risk reads may fail open with a cached last-known decision, which is a business decision to document. Better: avoid the dilemma by running OPA as a **sidecar or library** with policy bundles cached locally, so a central outage only delays policy updates and doesn't stop decisions. Monitor bundle age and alert if policies go stale.

## Further learning

Hands-on references for this topic:

- **OAuth.net**, "OAuth 2.0" grant-type pages, maintained by an author of the OAuth 2.1 draft. A short page per grant, matching section 2.1. [oauth.net](https://oauth.net/2/)
- **Kubernetes documentation**, "Using RBAC Authorization": the default roles table and the escalation rules from section 4.1. [kubernetes.io](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- **Open Policy Agent documentation**, the Rego playground and the Kubernetes admission tutorial for section 7. [openpolicyagent.org](https://www.openpolicyagent.org/docs/latest/)

## References

1. D. Hardt (ed.), RFC 6749, "The OAuth 2.0 Authorization Framework", 2012. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc6749)
2. M. Jones and D. Hardt, RFC 6750, "The OAuth 2.0 Authorization Framework: Bearer Token Usage", 2012. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc6750)
3. N. Sakimura et al., RFC 7636, "Proof Key for Code Exchange by OAuth Public Clients", 2015. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7636)
4. W. Denniss et al., RFC 8628, "OAuth 2.0 Device Authorization Grant", 2019. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc8628)
5. M. Jones et al., RFC 8693, "OAuth 2.0 Token Exchange", 2020. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc8693)
6. T. Lodderstedt et al., RFC 9700, "Best Current Practice for OAuth 2.0 Security", January 2025. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9700)
7. V. Bertocci, RFC 9068, "JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens", 2021. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9068)
8. J. Richer (ed.), RFC 7662, "OAuth 2.0 Token Introspection", 2015. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7662)
9. Red Hat, OpenShift Container Platform "OAuthAccessToken [oauth.openshift.io/v1]" API reference, and Red Hat Bugzilla 1986504 (`sha256~` token naming). [docs.redhat.com](https://docs.redhat.com/en/documentation/openshift_container_platform/4.15/html/oauth_apis/oauthaccesstoken-oauth-openshift-io-v1)
10. Kubernetes documentation, "Using RBAC Authorization". [kubernetes.io](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
11. V. Hu et al., NIST SP 800-162, "Guide to Attribute Based Access Control (ABAC) Definition and Considerations", 2014 (updated 2019). [csrc.nist.gov](https://csrc.nist.gov/pubs/sp/800/162/upd2/final)
12. AWS, "Policy evaluation logic", IAM User Guide. [docs.aws.amazon.com](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
13. R. Pang et al., "Zanzibar: Google's Consistent, Global Authorization System", USENIX ATC 2019. [usenix.org](https://www.usenix.org/conference/atc19/presentation/pang)
14. CNCF, "Cloud Native Computing Foundation Announces Open Policy Agent Graduation", 4 February 2021. [cncf.io](https://www.cncf.io/announcements/2021/02/04/cloud-native-computing-foundation-announces-open-policy-agent-graduation/)
