---
title: "Identity & Authentication: LDAP, SAML, OIDC & Kerberos"
status: deep
description: "LDAP, Active Directory, Kerberos, SAML and OpenID Connect compared: the problem each one solves, how its login flow works and when to use it."
---

LDAP, Active Directory, Kerberos, SAML, OAuth, OIDC and JWT are usually listed together as if they competed with each other. They don't. **Each one answers a different question** in the same architecture. This post sorts them by the problem they solve, then follows how authentication evolved: from a password in every app, to central directories, to tickets, to browser federation, to OIDC tokens that work for web, mobile and Kubernetes. Authorization (OAuth scopes, JWT access tokens, RBAC and ABAC) is the [next post](authorization.md).

!!! tip "TL;DR: remember these five things"
    1. **Four questions, four steps:** *identity* (who are you?), *authentication* (prove it), *authorization* (what may you do?), *audit* (what did you do?). Authenticated doesn't mean authorized.
    2. **Directories store identities; protocols prove them.** LDAP/Active Directory hold users and groups. Kerberos, SAML and OIDC prove who someone is to an application.
    3. **Kerberos = tickets inside a corporate network.** The password never travels to services. It's the engine of Windows domain single sign-on.
    4. **SAML and OIDC = federation across the web.** An **identity provider (IdP)** authenticates the user once and sends the app a **signed statement**: an XML *assertion* (SAML) or a JWT *ID token* (OIDC). OIDC is a thin identity layer on top of OAuth 2.0.
    5. **Never store passwords; store slow hashes** (Argon2id or bcrypt), and prefer passing users to an IdP with MFA or passkeys so your app never sees a password at all.

    **Memory hook: "Directory stores, Kerberos tickets, SAML asserts, OIDC tokens."**

!!! abstract "Where this fits"
    **Path › Chapter:** Add-on Layers › Security & Identity (post 1 of 4).

    **Prerequisites:** [HTTP, TLS & mTLS](../../network/networking/http-tls.md) (certificates, signatures, redirects).

## The problem: why is this needed?

PicShare has grown. It now has **1,200 employees** using 30 internal tools (Jenkins, Grafana, the OpenShift console, the AWS console, HR and finance apps), **10 million customers** logging in on web and mobile, and **2,000 pods** calling each other and AWS.

Without a plan, every tool keeps its own user table: 30 passwords per employee, 30 places to remove a leaver, 30 different password-storage implementations waiting to be breached. The security team asks for:

- **one identity per person**, disabled in one place when they leave,
- **one login** (single sign-on, SSO) with multi-factor authentication (MFA),
- apps that **never see passwords**, and
- the same model for **machines** (pods, CI jobs) as for people.

```mermaid
flowchart TD
    A["1. Passwords stored in every app"] -- "N apps = N password tables to breach and N accounts to disable" --> B["2. Central directory: LDAP / Active Directory"]
    B -- "Apps still receive the raw password on every login" --> C["3. Kerberos tickets"]
    C -- "Only inside one domain's network; not for browsers across the internet" --> D["4. SAML federation"]
    D -- "XML, browser-only; awkward for mobile apps and APIs" --> E["5. OpenID Connect"]
    E -- "Proves who you are, not what you may do" --> F["<span style='color:#fff'>Next post: Authorization</span>"]
    style F fill:#3c5ac8
```

### First, the four questions

<figure markdown="span">
  ![Four steps in a row: identity, authentication, authorization, audit, with an OpenShift console example under each](img/aaa.svg){ width="740" }
  <figcaption>Every access decision walks through these four steps. Opening the OpenShift console: you claim an identity, the IdP authenticates it, OpenShift RBAC authorizes each action, and the API server writes an audit log.</figcaption>
</figure>

| Term | Question | Example |
|---|---|---|
| **Identity** | Who are you? | User `priya`, service account `prod/upload-service`, a CI job |
| **Authentication (AuthN)** | Can you prove it? | Password + one-time code, a certificate, a signed token |
| **Authorization (AuthZ)** | What may you do? | May *view* production namespaces but not *edit* them |
| **Audit / accounting** | What did you do? | "priya deleted deployment `feed` at 14:02" |
| **Federation** | Can another system's proof be trusted here? | The AWS console trusts the corporate IdP's login |
| **SSO** | Log in once, use many apps | One login in the morning covers Jenkins, Grafana and AWS |

Authentication factors come in three kinds: something you **know** (password), something you **have** (phone, security key) and something you **are** (fingerprint). **MFA** combines two or more different kinds.

### The six categories (the key to not getting confused)

<figure markdown="span">
  ![Six boxes: identity directories, authentication protocols, delegated authorization, token formats, authorization models and transport identity, each with technologies and purpose](img/identity-categories.svg){ width="740" }
  <figcaption>The technologies grouped by the problem they solve. They're layers of one design, not alternatives: an IdP can store users in Active Directory, log them into apps with OIDC, and issue JWTs that RBAC rules then evaluate.</figcaption>
</figure>

This post covers the top-left two boxes. The [next post](authorization.md) covers delegated authorization, token formats and authorization models, and [HTTP, TLS & mTLS](../../network/networking/http-tls.md) covered transport identity.

## 1. Passwords in every app

!!! question "Why needed?"
    It's where everyone starts, and every later step exists to fix its problems. You also still need to store passwords correctly in the cases where you can't avoid them.

The simplest design: each app has a `users` table with a password column. The minimum safe version stores **a slow, salted hash**, never the password:

- **Salt.** A random value per user, so identical passwords hash differently and precomputed tables are useless.
- **Slow hash.** A deliberately expensive function (**Argon2id**, **bcrypt**, scrypt), so an attacker with a stolen database can test only a few guesses per second. OWASP recommends Argon2id with at least 19 MiB of memory and 2 iterations, or bcrypt with a work factor of at least 10 [9].

!!! example "Worked example: why a fast hash is a disaster (measured)"
    We timed hashing one password on one CPU core in our sandbox:

    | Function | Time per hash | Guesses per second per core |
    |---|---|---|
    | SHA-256 (fast, **wrong** for passwords) | 0.26 µs | ≈ **3,800,000** |
    | bcrypt, cost 10 | 58 ms | ≈ 17 |
    | Argon2id (library defaults: 64 MiB, t=3, p=4) | 55 ms | ≈ 18 |
    | bcrypt, cost 12 | 241 ms | ≈ 4 |
    | bcrypt, cost 14 | 923 ms | ≈ 1 |

    A list of 10 million leaked passwords tried against one SHA-256 hash takes 10,000,000 ÷ 3,800,000 ≈ **3 seconds**. Against bcrypt cost 12, it takes 10,000,000 ÷ 4 = 2.5 million seconds ≈ **29 days per core, per user**. Each bcrypt cost step doubles the work (58 → 241 → 923 ms is about ×2 per step, ×4 per two steps). Attackers use GPUs, which helps them far more against fast hashes, and Argon2id's memory cost blunts that advantage too.

<figure markdown="span">
  ![Bar chart on a log scale: SHA-256 allows millions of guesses per second, bcrypt and Argon2id allow only a handful](img/password-hashing.svg){ width="700" }
  <figcaption>Measured guesses per second on one core. Slow password hashes cut an attacker's speed by about six orders of magnitude.</figcaption>
</figure>

Current password policy guidance (NIST SP 800-63B-4, 2025 [8]) is worth knowing because it overturned old habits: at least **15 characters** for a password used alone (8 if it's one factor of MFA), **no composition rules** ("must contain a symbol"), **no forced periodic changes**, and **checking new passwords against a blocklist** of breached and common ones.

!!! failure "Drawback"
    Even done perfectly, 30 apps mean 30 password tables to protect, 30 login pages to attack, 30 MFA implementations, and 30 accounts to disable when someone leaves. Users reuse passwords across all of them.

!!! success "What came next"
    Keep identities in **one central directory** and have every app check against it.

## 2. Directories: LDAP and Active Directory

!!! question "Why needed?"
    A single source of truth for people and groups is the foundation of every enterprise identity design. Group membership in the directory ends up driving permissions everywhere: OpenShift RBAC groups, AWS roles, Jenkins folders.

A **directory** is a database optimised for reading identity information: users, groups, computers and their attributes, arranged in a tree.

- **LDAP** (Lightweight Directory Access Protocol, RFC 4511 [1]) is the **protocol** for querying and updating a directory. Entries are named by **distinguished names** (DNs) such as `uid=priya,ou=engineering,dc=picshare,dc=example`.
- **Active Directory (AD)** is Microsoft's directory **service**. It speaks LDAP for queries and **Kerberos** for authentication, and adds domains, group policy and DNS integration.
- **OpenLDAP** and **FreeIPA / Red Hat IdM** are open-source directory servers.

```text
dc=picshare,dc=example
├── ou=people
│   ├── uid=priya      (mail, employeeID, memberOf: cn=platform-admins)
│   └── uid=rahul      (memberOf: cn=developers)
└── ou=groups
    ├── cn=platform-admins
    └── cn=developers
```

Applications use LDAP in two ways:

1. **Look up** attributes and groups: "which groups is priya in?"
2. **Authenticate** with an LDAP **bind**: the app sends the user's DN and password to the directory, and success means the password is right.

!!! warning "The LDAP bind sends the password through the application"
    With a bind, the user types the password into **your app**, and your app forwards it to the directory. Every app becomes a place where passwords can be logged, leaked or phished. Always use **LDAPS or StartTLS**, because a plain LDAP bind sends the password in clear text on port 389.

!!! example "Worked example: offboarding with and without a directory"
    A leaver had accounts in 30 apps.

    | | Per-app accounts | Central directory (+ apps reading groups) |
    |---|---|---|
    | Actions to remove access | 30 (one per app, often different teams) | **1** (disable in AD) |
    | Typical time to full removal | Days; some apps forgotten | Minutes |
    | Risk window if one app is missed | Indefinite | None for directory-backed apps |

    Auditors call this **joiner-mover-leaver** control. A central directory is usually the first thing they check.

??? note "Microsoft Entra ID is not Active Directory"
    **Active Directory Domain Services** is the on-premises directory (LDAP + Kerberos, domain controllers). **Microsoft Entra ID** (formerly Azure AD) is a cloud **identity provider** that speaks **SAML, OIDC and OAuth**. It doesn't offer LDAP or Kerberos to applications by itself (a separate managed service, Entra Domain Services, does). Many companies run both, synchronised: AD for Windows logins and file servers, Entra ID for SaaS and cloud apps. This distinction is often blurred in casual explanations.

!!! failure "Drawback"
    The password still travels to every application on every login, and each app must be trusted with it. Users still type it again for each app: there's one identity, but no single sign-on.

!!! success "What came next"
    **Kerberos** lets users prove their identity to services with **tickets**, so the password never leaves the user's machine after the first login.

## 3. Kerberos: tickets instead of passwords

!!! question "Why needed?"
    Inside corporate networks, Kerberos is what makes "log in to your Windows laptop once, then open file shares, SQL Server and intranet sites without typing a password" work. It's also behind SMB file shares and NFSv4 with `sec=krb5`, which matter in the storage chapter.

**Kerberos V5** (RFC 4120 [2]) uses a trusted third party, the **Key Distribution Center (KDC)**, which has two parts: the **Authentication Service (AS)** and the **Ticket-Granting Service (TGS)**. In Active Directory, every domain controller is a KDC.

```mermaid
sequenceDiagram
    participant U as User's laptop
    participant AS as KDC: Authentication Service
    participant TGS as KDC: Ticket-Granting Service
    participant S as File server (service)
    U->>AS: AS-REQ: I am priya (+ timestamp encrypted with key from her password)
    AS-->>U: AS-REP: TGT (sealed with KDC's own key) + session key
    Note over U: Password no longer needed: the TGT is reused (often valid ~10 h)
    U->>TGS: TGS-REQ: TGT + "I want cifs/files.picshare.example"
    TGS-->>U: Service ticket (sealed with the file server's key)
    U->>S: AP-REQ: service ticket + authenticator (timestamp)
    S-->>U: Access granted (optionally proves itself back: mutual auth)
```

Key ideas:

- The **password never crosses the network**. It's used locally to derive a key that decrypts the AS reply.
- The **TGT** (ticket-granting ticket) is like a day pass. It's used to get **service tickets** without re-entering the password.
- Each service ticket is encrypted with a key that only the **target service** and the KDC know, so the service can verify it **without contacting the KDC**.
- **Authenticators include timestamps** to stop replays, which is why Kerberos needs synchronised clocks.

!!! example "Worked example: the 5-minute clock-skew outage"
    Kerberos rejects authenticators outside an allowed **clock skew**, commonly 5 minutes (the Active Directory default). A Linux file server's NTP daemon dies, and its clock drifts by 2 seconds an hour:

    5 min = 300 s ÷ 2 s per hour = **150 hours ≈ 6 days** until every Kerberos login to that server suddenly fails with "clock skew too great". It's a classic surprise outage, and why time sync is a hard dependency of Kerberos.

!!! failure "Drawback"
    Kerberos assumes one administrative realm where clients can **reach the KDC directly** (usually a corporate LAN or VPN) and machines are domain-joined. A customer on a phone, or a SaaS app on the internet, can't use your domain controllers. Kerberos also wasn't designed around browsers and HTTP redirects.

!!! success "What came next"
    **SAML** brought single sign-on to the **browser**, across organisations, using signed messages carried through HTTP redirects.

## 4. SAML: federated single sign-on for the browser

!!! question "Why needed?"
    Most enterprise SaaS (Salesforce, Workday, the AWS console, GitHub Enterprise) still offers SAML SSO, and many legacy internal apps only support SAML. You'll integrate with it for years.

**SAML 2.0** (Security Assertion Markup Language, OASIS standard, 2005 [3]) defines two roles:

- **Identity Provider (IdP):** authenticates the user (Entra ID, Okta, Keycloak, AD FS).
- **Service Provider (SP):** the application that trusts the IdP.

They exchange metadata in advance (URLs and signing certificates). At login, the browser carries messages between them:

```mermaid
sequenceDiagram
    participant B as Browser
    participant SP as App (Service Provider)
    participant IdP as Identity Provider
    B->>SP: GET /dashboard (no session)
    SP-->>B: 302 redirect to IdP with AuthnRequest
    B->>IdP: AuthnRequest
    IdP-->>B: Login page (password + MFA), or existing IdP session
    B->>IdP: Credentials
    IdP-->>B: HTML form auto-POSTing a signed SAML Response
    B->>SP: POST /saml/acs (Response with Assertion)
    SP->>SP: Verify signature, audience, time window, InResponseTo
    SP-->>B: Session cookie, show /dashboard
```

The **assertion** is an XML document signed with the IdP's private key. It contains the **subject** (who), **conditions** (audience = this SP, valid only for a few minutes) and **attributes** (email, groups). The SP checks the signature against the IdP's certificate from metadata, so it never needs the user's password. **Single sign-on** happens because the user's session lives at the IdP: the next app redirects there and gets an assertion **without** a new login.

??? note "Why XML signatures are a security hot spot"
    SAML signs parts of an XML document. Bugs in how an SP finds and verifies the signed element have produced a long line of **signature-wrapping** and parser vulnerabilities, where an attacker injects an unsigned assertion next to a signed one. Use a mature SAML library, never hand-roll validation, and keep it patched.

!!! failure "Drawback"
    SAML is built around **browsers, redirects and XML**. A native mobile app has no natural place to receive an HTML form POST, single-page apps and APIs want compact JSON tokens, and XML signature handling is complex and bug-prone.

!!! success "What came next"
    **OpenID Connect** delivers the same federated login using **JSON and JWTs** on top of OAuth 2.0, working for web, mobile, single-page apps and machines alike.

## 5. OpenID Connect: identity on top of OAuth 2.0

!!! question "Why needed?"
    OIDC is the default for new applications, "Sign in with Google/Microsoft", Kubernetes and OpenShift console logins, and cloud workload identity (pods assuming AWS roles). If you learn one federation protocol deeply, make it this one.

**OAuth 2.0** (RFC 6749 [4]) was designed for **delegated authorization**: letting an app call an API on a user's behalf, without the user's password. It issues **access tokens** but deliberately says nothing about **who** the user is. **OpenID Connect** (OIDC Core 1.0 [5]) adds exactly that:

- an **ID token**, always a **JWT**, signed by the IdP (called the *OpenID Provider*), stating who logged in, for which app, when and how,
- a **UserInfo** endpoint for more profile claims, and
- **discovery** (`/.well-known/openid-configuration`) and **published signing keys** (JWKS), so any app can configure itself and verify tokens.

| | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Question answered | "Can this app access that API?" | "**Who** is the user who just logged in?" |
| Main token | Access token (format unspecified) | **ID token (JWT)** + access token |
| Audience of the token | The API (resource server) | The client app itself |
| Typical scope | `photos.read` | `openid profile email` |

### 5.1 The flow: authorization code with PKCE

```mermaid
sequenceDiagram
    participant B as Browser / mobile app
    participant App as PicShare app (client)
    participant OP as OpenID Provider (IdP)
    App->>App: create code_verifier (random), code_challenge = SHA-256(verifier)
    App-->>B: redirect to OP /authorize?scope=openid email&code_challenge=…&nonce=…
    B->>OP: user logs in (password + MFA / passkey)
    OP-->>B: redirect back to app with ?code=abc
    B->>App: code=abc
    App->>OP: POST /token (code + code_verifier)
    OP-->>App: id_token (JWT) + access_token (+ refresh_token)
    App->>App: validate id_token signature (JWKS), iss, aud, exp, nonce
```

**PKCE** (RFC 7636 [6]) binds the code to the app instance that started the login: a stolen `code` is useless without the `code_verifier`. Current OAuth security guidance (RFC 9700 [7]) requires PKCE for public clients like mobile and single-page apps, recommends it for everyone, and **retires the implicit and password grants**.

### 5.2 Lab: validating an ID token, and five ways it should fail

We generated an RSA key pair for a pretend IdP, signed an ID token with Python's PyJWT, and validated it the way an app must. The decoded parts (real output):

```text
HEADER  {"alg":"RS256","kid":"idp-key-2026-12","typ":"JWT"}
PAYLOAD {"iss":"https://login.picshare.example","sub":"248289761001","aud":"picshare-web",
         "exp":1796000300,"iat":1796000000,"nonce":"n-0S6_WzA2Mj","email":"priya@example.com",
         "email_verified":true,"name":"Priya","amr":["pwd","otp"]}
```

`sub` is the stable user ID (use it as the key, not the email, which can change). `aud` names the app the token is **for**. `exp` is 300 s after `iat`. `amr` records how the user authenticated (password + one-time code). Then the checks:

| Check | Result (real output) |
|---|---|
| Correct key, `aud`, `iss`, within `exp` | `VALID sub= 248289761001` |
| App expects `aud=billing-api` | `InvalidAudienceError: Audience doesn't match` |
| App expects a different issuer | `InvalidIssuerError: Invalid issuer` |
| Token issued 1 h ago (expired after 5 min) | `ExpiredSignatureError: Signature has expired` |
| Attacker changes `sub` in the payload | `InvalidSignatureError: Signature verification failed` |
| Attacker re-signs with `alg: none` | `InvalidAlgorithmError: The specified alg value is not allowed` |

!!! example "Worked example: what the audience check prevents"
    PicShare runs two apps on the same IdP: `picshare-web` and a small internal `photo-contest` app built by an intern. If `photo-contest` is compromised, the attacker holds valid, correctly signed ID tokens **for photo-contest**. Without an `aud` check, `picshare-web` would accept them and log the attacker in as those users. **Signature + issuer + audience + expiry + nonce** are all required. Missing any one is a real vulnerability.

### 5.3 OIDC for machines: Kubernetes service accounts

The same idea works for workloads. Kubernetes issues each pod a **projected service-account token**: a short-lived JWT signed by the cluster, with `iss` = the cluster's issuer URL, `sub` = `system:serviceaccount:<namespace>:<name>`, and an `aud` chosen by the pod. Because the cluster publishes its OIDC discovery document and keys, **external systems can trust it as an IdP**:

- **AWS IAM Roles for Service Accounts / Pod Identity:** AWS STS validates the pod's token and returns temporary AWS credentials for a mapped IAM role, with no long-lived access keys in the pod.
- **Vault, GCP and Azure workload identity federation** work the same way.

And for people, Kubernetes and OpenShift API servers can be configured to trust an OIDC IdP (Entra ID, Keycloak, Okta), so `kubectl` logins carry the corporate identity and groups that RBAC then evaluates, which is where the next post starts.

??? note "Passkeys: removing the password altogether"
    **Passkeys** (FIDO2/WebAuthn) replace the password at the IdP with a key pair: the private key stays on the user's device (unlocked by fingerprint or PIN), and the site stores only the public key. Login is a signed challenge tied to the site's domain, so it **can't be phished** and there's no password database to steal. With OIDC, only the IdP needs to support passkeys, and every federated app benefits automatically.

!!! failure "Drawback"
    After all this, PicShare knows **who** the user or workload is, very reliably. It still doesn't know **what they may do**: may Priya delete production deployments? May the photo-printing partner read private albums? May `upload-service` write to the billing database?

!!! success "What came next"
    **Authorization**: OAuth 2.0 scopes and grant types, JWT vs opaque access tokens, and the models that decide access (RBAC, ABAC, ReBAC), including Kubernetes and OpenShift RBAC. That's the [next post](authorization.md).

## Putting it together: one enterprise login, end to end

| Step | Technology | Responsibility |
|---|---|---|
| 1 | **Active Directory / LDAP** | Stores Priya's account and groups (`platform-admins`) |
| 2 | **IdP** (Entra ID / Keycloak), synchronised from AD | Authenticates with password + MFA or passkey; holds the SSO session |
| 3 | **OIDC** (modern apps, OpenShift, Kubernetes) or **SAML** (legacy and SaaS) | Tells each app who Priya is, with her groups as claims |
| 4 | **Kerberos** | Windows logon, file shares and intranet apps on the corporate network |
| 5 | **mTLS / service-account tokens** | Identity for workloads |
| 6 | **Authorization** (next post) | Decides what each identity may do |
| 7 | **Audit logs** | IdP sign-in logs, Kubernetes API audit logs, cloud audit trails |

## Trade-offs at a glance

| Need | Prefer | Why / when not |
|---|---|---|
| Store employee identities and groups | Active Directory / LDAP (synced to a cloud IdP) | Directory = source of truth. Don't let apps bind with passwords if they can federate instead. |
| SSO for modern web, mobile, SPA, Kubernetes | **OIDC** (auth code + PKCE) | JSON/JWT, works everywhere. Use a certified library. |
| SSO for legacy or enterprise SaaS | **SAML** | Often the only option offered. Use a mature library (XML signature pitfalls). |
| Windows desktops, file shares, intranet | **Kerberos** (via AD) | Seamless SSO on the corporate network. Needs KDC reachability and time sync. |
| Machine-to-cloud credentials | Workload identity federation (OIDC tokens → short-lived cloud credentials) | Removes long-lived keys. Needs an OIDC issuer (Kubernetes provides one). |
| User authentication factor | Passkeys / MFA at the IdP | Phishing-resistant. Passwords alone fail most threat models. |
| Unavoidable local passwords | Argon2id (or bcrypt ≥ 10) + breached-password blocklist | Slow hashes make stolen databases far less useful. |

## Interview questions

??? question "Q1. What's the difference between authentication and authorization? Give an example where one succeeds and the other fails."
    Authentication verifies **who** you are, and authorization decides **what** you may do. Example: Priya logs in to OpenShift with valid SSO and MFA (authentication succeeds), then runs `oc delete deployment feed -n prod` and gets `Forbidden` because her group only has `view` in production (authorization fails). Being recognised doesn't grant permissions.

??? question "Q2. Explain LDAP vs Active Directory vs Entra ID."
    **LDAP** is a protocol for reading and writing directory data (users, groups, attributes in a tree). **Active Directory** is Microsoft's on-prem directory service: it speaks LDAP for lookups and Kerberos for authentication, plus domains and group policy. **Entra ID** is Microsoft's cloud identity provider: it speaks SAML, OIDC and OAuth for web and cloud apps, not LDAP/Kerberos by default. Many enterprises sync AD to Entra ID, so one identity works on-prem and in the cloud.

??? question "Q3. Walk through Kerberos authentication. Why does it need synchronised clocks?"
    The client proves its identity to the KDC's Authentication Service, using a key derived from the password, and receives a **TGT** plus a session key. It presents the TGT to the Ticket-Granting Service to get a **service ticket** for a specific service, encrypted with that service's key. It sends the service ticket plus a fresh **authenticator** to the service, which decrypts and verifies it without calling the KDC. Authenticators carry timestamps to prevent replay, so clocks must agree within the allowed skew (commonly 5 minutes). Otherwise valid tickets are rejected.

??? question "Q4. SAML vs OIDC: when would you pick each?"
    Both federate login from an IdP to apps. **OIDC** uses JSON/JWT over OAuth 2.0 flows and works well for SPAs, mobile apps, APIs, Kubernetes and new systems. **SAML** uses signed XML assertions via browser redirects and POSTs, and is entrenched in enterprise SaaS and legacy apps. Choose OIDC by default, and SAML when the application or partner only supports it. Many IdPs offer both for the same users.

??? question "Q5. What must an application validate in an OIDC ID token?"
    The **signature** using the IdP's published key (JWKS, chosen by `kid`) and an **expected algorithm** (never accept `none`), plus `iss` = the expected issuer, `aud` contains this client ID, `exp` in the future (and `iat`/`nbf` sensible), and `nonce` matching the one the app sent (prevents replay). Use `sub` (with `iss`) as the stable user key, not email. Our lab showed each missing check corresponding to a concrete attack.

??? question "Q6. Why is OAuth 2.0 alone not an authentication protocol?"
    OAuth issues **access tokens** meant for an API (the resource server), whose format and contents aren't standardised for the client to interpret. A client that treats "I got an access token" as "this user logged in to me" can be fooled by a token issued to a different app (the confused deputy problem). OIDC fixes this with an **ID token** addressed to the client (`aud`), with standard identity claims and validation rules.

??? question "Q7. A company stores passwords as SHA-256 with a salt. Is that OK? Quantify the risk."
    No. SHA-256 is designed to be fast. We measured about 3.8 million hashes per second on one CPU core, so a 10-million-word leaked-password list is tested against each user in about 3 seconds, and GPUs are far faster. A slow, memory-hard function like Argon2id (OWASP minimum: 19 MiB, t=2) or bcrypt cost 12 (about 4 guesses per second per core in our test) makes the same attack take weeks per user. Migrate by rehashing on next login, and enforce breached-password checks and MFA.

??? question "Q8. How can a pod in EKS access S3 without storing AWS access keys?"
    Use workload identity federation: the pod's projected service-account token is an OIDC JWT signed by the cluster's issuer. AWS IAM trusts that issuer (IRSA) or the EKS Pod Identity agent, and STS exchanges the token for **temporary credentials** of an IAM role mapped to that service account. Credentials expire and rotate automatically, and nothing long-lived lives in the image, environment or a Secret.

??? question "Q9. What does SSO actually mean in a federated setup, and where is the 'single' session kept?"
    The user authenticates once at the **IdP**, which keeps a session (a cookie on the IdP's domain). When another app redirects the user to the IdP, the IdP sees the session and immediately issues a new assertion or ID token for that app, with no new password prompt. Each app also keeps its own local session. Logging out of everything therefore needs **single logout**, or short app sessions, because killing one app's cookie doesn't end the IdP session.

## Further learning

Hands-on references for this topic:

- **OpenID Foundation**, "How OpenID Connect Works". It's the official overview of section 5. [openid.net](https://openid.net/developers/how-connect-works/)
- **Kubernetes documentation**, "Authenticating" (X.509, OIDC, service-account tokens), for section 5.3. [kubernetes.io](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)

## References

1. J. Sermersheim (ed.), RFC 4511, "Lightweight Directory Access Protocol (LDAP): The Protocol", 2006. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc4511)
2. C. Neuman et al., RFC 4120, "The Kerberos Network Authentication Service (V5)", 2005. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc4120)
3. OASIS, "Security Assertion Markup Language (SAML) V2.0 Technical Overview" and core specification, 2005/2008. [oasis-open.org](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html)
4. D. Hardt (ed.), RFC 6749, "The OAuth 2.0 Authorization Framework", 2012. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc6749)
5. N. Sakimura et al., "OpenID Connect Core 1.0", OpenID Foundation. [openid.net](https://openid.net/specs/openid-connect-core-1_0.html)
6. N. Sakimura et al., RFC 7636, "Proof Key for Code Exchange by OAuth Public Clients", 2015. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7636)
7. T. Lodderstedt et al., RFC 9700, "Best Current Practice for OAuth 2.0 Security", 2025. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9700)
8. NIST SP 800-63B-4, "Digital Identity Guidelines: Authentication and Authenticator Management", 2025. [pages.nist.gov](https://pages.nist.gov/800-63-4/sp800-63b/authenticators)
9. OWASP, "Password Storage Cheat Sheet". [cheatsheetseries.owasp.org](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
10. M. Jones, J. Bradley and N. Sakimura, RFC 7519, "JSON Web Token (JWT)", 2015. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7519)
