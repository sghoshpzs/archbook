---
title: "HTTP/1.1, HTTP/2, HTTP/3, TLS & mTLS"
status: deep
description: "HTTP/1.1 vs HTTP/2 vs HTTP/3 and QUIC, how the TLS handshake and certificates work, and when to use mTLS. With diagrams and interview questions."
---

**HTTP** is the language almost every API and web page speaks. **TLS** wraps it in encryption and proves the server's identity, and **mTLS** goes one step further, proving the *client's* identity too, which is how services inside a data centre trust each other. This post follows how HTTP evolved from one request per connection to multiplexed streams over QUIC, and how TLS and mTLS secure each step.

!!! tip "TL;DR: remember these five things"
    1. **HTTP/1.1 sends one request at a time per connection,** so browsers open about 6 connections per host, and slow responses block the ones behind them.
    2. **TLS gives three guarantees:** confidentiality (encryption), integrity (tamper detection) and authentication (the server's certificate chains up to a CA the client trusts). TLS 1.3 needs **1 RTT** to set up; TLS 1.2 needed 2.
    3. **HTTP/2 multiplexes** many requests over one TCP connection, but one lost packet still stalls all of them (TCP head-of-line blocking).
    4. **HTTP/3 runs over QUIC (UDP),** with TLS 1.3 built in: one combined handshake, independent streams, and connections that survive a change of network.
    5. **mTLS = both sides present certificates.** It's the standard way to authenticate service-to-service calls (service meshes, Kubernetes components, zero trust). Its real cost is certificate issuance and rotation, not CPU.

    **Memory hook: "One lane, locked lane, many lanes, own lanes, ID check both ways."** HTTP/1.1, TLS, HTTP/2, HTTP/3, mTLS.

!!! abstract "Where this fits"
    **Path › Chapter:** Network & Communication › Networking Basics (post 2 of 5).

    **Prerequisites:** [From URL to Response](url-to-response.md) (TCP handshake, RTT, slow start, UDP).

## The problem: why is this needed?

The [previous post](url-to-response.md) ended with PicShare's bytes crossing the internet **in plain text**. Anyone on the café Wi-Fi, the ISP, or a compromised router could:

- **read** the session cookie and log in as the user,
- **change** the response, for example inject ads or malware into the feed, or
- **pretend** to be `picshare.example` after poisoning DNS.

Meanwhile, the feed page needs **60 small images**, and the user is 200 ms away from the Virginia region. Every extra round trip is visible. So we need two things at once: **security** and **fewer round trips**. The history of HTTP and TLS is the story of delivering both.

```mermaid
flowchart TD
    A["HTTP/1.1: text requests over TCP"] -- "Plain text: anyone on the path can read or change it" --> B["2. TLS: encryption + server identity"]
    B -- "Extra handshake RTTs; still one request at a time per connection" --> C["3. HTTP/2: many streams on one connection"]
    C -- "One lost TCP packet stalls every stream; TCP and TLS handshakes are separate" --> D["4. HTTP/3 over QUIC"]
    D -- "Only the server proves who it is; services need to know who's calling" --> E["5. mTLS: both sides authenticate"]
    E -- "These are protocols; packets still cross physical and virtual boxes" --> F["<span style='color:#fff'>Next post: Network Devices</span>"]
    style F fill:#3c5ac8
```

## 1. HTTP/1.1: request and response

!!! question "Why needed?"
    HTTP's semantics (methods, status codes, headers, caching rules) are shared by every version. HTTP/2 and HTTP/3 change only how the bytes travel. Learn the semantics once, here.

**HTTP** is a request/response protocol. Its semantics are defined in RFC 9110 [1], and the HTTP/1.1 wire format in RFC 9112 [2]. The request we captured in the last post was plain text:

```http
GET /feed HTTP/1.1
Host: 10.0.0.2
User-Agent: curl/8.5.0
Accept: */*
```

| Element | Purpose | Examples |
|---|---|---|
| **Method** | What to do | `GET` (read), `POST` (create), `PUT` (replace), `PATCH` (modify), `DELETE` |
| **Path** | Which resource | `/feed`, `/photos/42` |
| **Headers** | Metadata | `Host`, `Authorization`, `Content-Type`, `Cache-Control`, `Cookie` |
| **Status code** | Result class | `2xx` success, `3xx` redirect, `4xx` client error, `5xx` server error |

Two properties matter a lot for system design:

- **Safe** methods (`GET`, `HEAD`) don't change state, so caches and CDNs can store their responses.
- **Idempotent** methods (`GET`, `PUT`, `DELETE`) can be repeated with the same effect. That makes them safe to **retry** after a timeout. `POST` isn't idempotent, which is why payment APIs add idempotency keys (see [API Design](../index.md#apis)).

### 1.1 Keep-alive and the six-connection workaround

HTTP/1.1 keeps connections open by default (**persistent connections**), so later requests skip the TCP handshake. But on one connection, requests are answered **one at a time, in order**. A slow response blocks the ones queued behind it. **Pipelining** (sending several requests without waiting) was specified, but browsers never enabled it widely because buggy proxies broke it.

Browsers work around this by opening **about six parallel connections per host**. That's a browser convention, not a protocol rule.

!!! example "Worked example: 60 thumbnails over HTTP/1.1"
    PicShare's feed loads 60 small thumbnails from Virginia (RTT 200 ms). Assume each thumbnail is small enough that one round trip fetches it once the connection is warm.

    - Six connections, each fetching 60 ÷ 6 = 10 images one after another, gives 10 rounds × 200 ms = **2.0 s**,
    - plus opening the six connections (TCP + TLS 1.3 = 2 RTT, done in parallel) = 400 ms,
    - total ≈ **2.4 s**, nearly all of it spent waiting on distance.

    Teams used to fight this with **domain sharding** (spreading images over `img1.`, `img2.` … to get more connections) and **sprites** (packing many images into one). Both are hacks around a protocol limit.

!!! failure "Drawback"
    Everything travels in **plain text**: cookies, tokens, photos, passwords. And the client has no proof that the server at `203.0.113.10` really is PicShare.

!!! success "What came next"
    **TLS** encrypts the connection and proves the server's identity with a certificate.

## 2. TLS: encryption, integrity and identity

!!! question "Why needed?"
    Without TLS, any network hop can read or modify traffic, and DNS spoofing lets an attacker pose as your server. Browsers now mark plain-HTTP pages "Not secure", and HTTP/2 and HTTP/3 are, in practice, only ever used over TLS.

**TLS** (Transport Layer Security; version 1.3 is RFC 8446 [3]) sits between TCP and HTTP. HTTPS is simply "HTTP over TLS" on port 443. It provides:

| Guarantee | Meaning | Mechanism |
|---|---|---|
| **Confidentiality** | Eavesdroppers see only ciphertext | Symmetric encryption (AES-GCM, ChaCha20-Poly1305) with session keys |
| **Integrity** | Any modification is detected | Authenticated encryption (AEAD) |
| **Authentication** | The server is who it claims to be | **X.509 certificate** signed by a trusted CA, plus a signature proving the server holds the private key |

### 2.1 The TLS 1.3 handshake

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (versions, cipher suites, key share)
    S-->>C: ServerHello (key share) + {Certificate, CertificateVerify, Finished}
    Note over C,S: Both derive session keys from the two key shares (ECDHE)
    C->>S: {Finished} + {GET /feed}
    S-->>C: {200 OK ...}
```

Braces `{}` mean "encrypted". The client sends its **key share** in the very first message, so after **one round trip** both sides can derive the same secret keys with **ephemeral Diffie–Hellman (ECDHE)**. Because these keys are thrown away after the session, a stolen server key later can't decrypt recorded traffic. This property is called **forward secrecy**. TLS 1.3 removed the old RSA key exchange that lacked it.

| | TLS 1.2 (RFC 5246) | TLS 1.3 (RFC 8446) |
|---|---|---|
| Handshake round trips | 2 | **1** |
| Resumption | 1 RTT | **0-RTT** possible (early data) |
| Key exchange | RSA or (EC)DHE | (EC)DHE only, so always forward secret |
| Certificate sent | In clear text | **Encrypted** |
| Cipher suites | Dozens, some weak | 5, all AEAD |

!!! warning "0-RTT data can be replayed"
    With TLS 1.3 0-RTT, a returning client sends its request in the first flight, before the handshake completes. An attacker can **replay** that flight. RFC 8446 warns about this, so servers should accept 0-RTT only for **idempotent** requests such as `GET /feed`, never for `POST /payments`.

### 2.2 Certificates and the chain of trust

How does the browser know the certificate is genuine? The server's **leaf certificate** is signed by an **intermediate CA**, which is signed by a **root CA** that is already in the client's **trust store** (shipped with the OS or browser). The client checks every signature up the chain, plus:

- the **hostname** is in the certificate's Subject Alternative Name (SAN),
- the current date is within the validity period,
- the **key usage** allows server authentication, and
- (optionally) the certificate isn't revoked.

<figure markdown="span">
  ![Chain of trust: root CA signs intermediate, which signs the leaf; the client verifies upwards to a root in its trust store](img/chain-of-trust.svg){ width="720" }
  <figcaption>The server sends its leaf and intermediate certificates. The client verifies the chain up to a root it already trusts. The root's private key stays offline.</figcaption>
</figure>

Certificate lifetimes are getting much shorter. Under CA/Browser Forum ballot SC-081 [4], the maximum lifetime of public TLS certificates drops to **200 days from March 2026**, **100 days from March 2027** and **47 days from March 2029**. Manual renewal stops being an option, so **automate issuance** (ACME/Let's Encrypt, cert-manager in Kubernetes).

!!! example "Worked example: TLS in our lab, real output"
    We created a private CA and a server certificate for `feed.picshare.internal` with `openssl`, ran `openssl s_server`, and connected with `openssl s_client -brief`:

    ```text
    Protocol version: TLSv1.3
    Ciphersuite: TLS_AES_256_GCM_SHA384
    Peer certificate: CN = feed.picshare.internal
    Signature type: ECDSA
    Verification: OK
    Verified peername: feed.picshare.internal
    Server Temp Key: X25519, 253 bits
    ```

    Reading it: TLS 1.3, AES-256-GCM for the data, an ECDSA certificate that chains to our CA, and an **X25519 ephemeral key** (that's the ECDHE forward-secrecy part). Asking for the wrong hostname fails exactly as a browser would:

    ```text
    $ openssl s_client ... -verify_hostname evil.example
    Verification error: hostname mismatch
    ```

### 2.3 Where TLS ends: termination

In a real system, TLS is often **terminated** before the app server: at the CDN, the load balancer or an ingress controller. These decrypt the traffic, so they can route on HTTP paths and cache responses.

| Pattern | How | Trade-off |
|---|---|---|
| **Terminate at the edge** | LB decrypts and sends plain HTTP inside | Simple and fast, but internal traffic is unencrypted |
| **Re-encrypt** | LB decrypts, then opens a new TLS connection to the backend | Encrypted end to end, more CPU and certificates |
| **Passthrough** | L4 LB forwards encrypted bytes untouched | Backend holds the key, but the LB can't route on HTTP |

!!! failure "Drawback"
    TLS adds a round trip on top of TCP's, and with HTTP/1.1 each of the six connections pays it. The feed still fetches images six at a time, waiting on distance.

!!! success "What came next"
    **HTTP/2** sends all requests over **one** connection at the same time, so the handshake is paid once and nothing waits in line at the HTTP level.

## 3. HTTP/2: many streams on one connection

!!! question "Why needed?"
    It removes the need for six connections, domain sharding and sprites. One warm connection carries everything, which saves handshakes, slow-start ramps and server memory.

**HTTP/2** (RFC 9113 [5]) keeps HTTP's semantics but changes the wire format:

- **Binary framing.** Messages are split into frames, each tagged with a **stream ID**.
- **Multiplexing.** Many requests and responses (streams) interleave on one TCP connection.
- **Header compression (HPACK, RFC 7541).** Headers repeated on every request (cookies, user agent) shrink to a few bytes after the first time.
- **Stream prioritisation and flow control** per stream.

!!! example "Worked example: 60 thumbnails over HTTP/2"
    Same page, same 200 ms RTT:

    - One connection: TCP + TLS 1.3 = 2 RTT = 400 ms,
    - all 60 requests sent at once; responses interleave, so about 1 RTT = 200 ms (assuming bandwidth isn't the limit),
    - total ≈ **0.6 s**, versus ≈ 2.4 s over HTTP/1.1.

    Same server, same network, four times faster, just by removing the queue.

<figure markdown="span">
  ![Rows comparing round trips to first byte: TLS 1.2 needs 4, TLS 1.3 needs 3, 0-RTT and QUIC need 2, QUIC 0-RTT needs 1](img/handshake-rtts.svg){ width="740" }
  <figcaption>Round trips before the first response byte on a new connection, at 200 ms per round trip. Each protocol generation removed handshake round trips. Reusing a connection beats all of them.</figcaption>
</figure>

!!! failure "Drawback"
    All 60 streams share **one TCP connection**, and TCP delivers bytes strictly in order. If one packet is lost, **every stream** waits for its retransmission. This is TCP **head-of-line blocking**. On a lossy mobile network, HTTP/2 can be *slower* than six HTTP/1.1 connections. Also, TCP's handshake and TLS's handshake still happen one after the other, and the connection dies when the phone switches from Wi-Fi to 4G (the source IP changes).

!!! success "What came next"
    **HTTP/3** moves to **QUIC**, a transport built on UDP that has independent streams and TLS 1.3 built in.

## 4. HTTP/3 and QUIC

!!! question "Why needed?"
    Mobile users on lossy networks that change IP addresses are now the majority of traffic. QUIC fixes TCP's two biggest problems for them, head-of-line blocking and connection setup, without needing new kernel or middlebox support.

**QUIC** (RFC 9000 [6]) runs over **UDP** and implements its own reliability, congestion control and streams in user space. **HTTP/3** (RFC 9114 [7]) maps HTTP onto QUIC.

| Feature | How it helps PicShare |
|---|---|
| **Streams are independent** | A lost packet for thumbnail 7 delays only thumbnail 7 |
| **TLS 1.3 built into the handshake** | Transport and crypto set up in **1 RTT** combined; 0-RTT on resumption |
| **Connection IDs** instead of the IP/port 4-tuple | A phone moving from Wi-Fi to 4G keeps its connection |
| **Always encrypted**, including most transport headers | Middleboxes can't meddle with or "ossify" the protocol |
| **Runs in user space** | New congestion control algorithms ship with an app update, not a kernel upgrade |

Clients discover HTTP/3 through an `Alt-Svc` response header or a DNS HTTPS record, then try QUIC on UDP 443 and fall back to TCP if UDP is blocked.

| | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport | TCP | TCP | QUIC over UDP |
| Requests per connection | One at a time | Many, multiplexed | Many, multiplexed |
| Head-of-line blocking | HTTP level and TCP level | TCP level | **None across streams** |
| Header format | Text | Binary, HPACK | Binary, QPACK |
| Handshake to first byte (new) | TCP + TLS 1.3 = 3 RTT | 3 RTT | **2 RTT** (1 with 0-RTT) |
| Survives IP change | No | No | **Yes** |

!!! failure "Drawback"
    Everything so far authenticates **only the server**. The client proves who it is later, with a password, cookie or token inside HTTP. Inside a data centre, where `upload-service` calls `feed-service`, there's no human to type a password, and a compromised pod could call any service. We need **machine identity at the connection level**.

!!! success "What came next"
    **Mutual TLS** makes the client present a certificate as well, so both ends know who they're talking to before a single HTTP byte is sent.

## 5. mTLS: both sides authenticate

!!! question "Why needed?"
    In a microservice system, a call is only safe if the callee knows **which workload** is calling. Network location (an IP address inside the VPC) is a weak identity: pods get new IPs all the time, and an attacker inside the network has an IP too. mTLS gives each workload a cryptographic identity.

In **mutual TLS**, the server sends a `CertificateRequest` during the handshake, and the client answers with its own certificate plus a signature proving it holds the private key. The server verifies the client's chain against the CA it trusts **for clients**. That's usually a private, internal CA, not a public one.

<figure markdown="span">
  ![Two panels: in TLS only the server sends a certificate; in mTLS both client and server send and verify certificates](img/tls-vs-mtls.svg){ width="720" }
  <figcaption>TLS authenticates the server only. The client usually proves itself later with a cookie or token. mTLS authenticates both ends during the handshake.</figcaption>
</figure>

### 5.1 mTLS in our lab: three outcomes

We issued a **client** certificate for `upload-service` from the same internal CA. Its identity is a **SPIFFE ID** in the SAN, the format service meshes use:

```console
$ openssl x509 -in cli.crt -noout -subject -issuer -ext subjectAltName,extendedKeyUsage
subject=CN = upload-service
issuer=CN = PicShare Internal CA
X509v3 Subject Alternative Name:
    URI:spiffe://picshare.internal/ns/prod/sa/upload-service
X509v3 Extended Key Usage:
    TLS Web Client Authentication
```

Then we required client certificates on the server (`openssl s_server -Verify 1 -verify_return_error`) and tried three clients:

| Client presents | Result (real output) |
|---|---|
| No certificate | Rejected: `tlsv13 alert certificate required (SSL alert number 116)` |
| Self-signed cert claiming `CN = upload-service` | Rejected by server: `verify error:num=18:self-signed certificate` … `certificate verify failed` |
| Cert signed by the internal CA | Accepted; server log shows `depth=0 CN = upload-service`, `verify return:1` |

The second row is the important one: **anyone can type any name into a certificate**. What makes the identity trustworthy is the **signature of a CA you trust**.

### 5.2 Where mTLS is used

| Where | How it works |
|---|---|
| **Service mesh** (Istio, Linkerd) | A sidecar or node proxy terminates mTLS for every pod. The mesh CA issues short-lived certificates whose SAN is `spiffe://<trust-domain>/ns/<namespace>/sa/<service-account>`. Policies then allow or deny calls by that identity. |
| **Kubernetes control plane** | The kubelet and other components authenticate to the API server with client certificates; etcd peers use mTLS. |
| **Partner and banking APIs** | The API gateway requires a client certificate issued to each partner. |
| **Zero trust** | "Never trust the network": every hop authenticates both ends. See [Security & Identity](../../layers/index.md#security). |

!!! example "Worked example: certificate rotation load"
    PicShare runs 2,000 pods. Certificates are rotated every 24 hours, a typical mesh default, chosen so a stolen key is useful for at most a day.

    2,000 certificates ÷ 86,400 s ≈ **0.023 signatures per second** on average. Even with a 100× spike when every pod restarts after a deploy, that's 2,000 signing requests in a few minutes. Signing is cheap for an internal CA. The hard part is **distribution and reload**: every workload must fetch its new certificate and reload it without dropping connections. That's why teams adopt a mesh, SPIRE or cert-manager rather than scripts.

!!! failure "Drawback"
    mTLS proves **who** is calling, not **what they may do**. `upload-service` being authenticated doesn't mean it may delete users. That's authorization (covered in [Authorization](../../layers/security/authorization.md)). Running a private CA, rotating certificates and debugging handshake failures is real operational work. And all these protocols still need packets to cross physical and virtual network devices.

!!! success "What came next"
    The [next post](network-devices.md) goes one layer down: the **switches, bridges, routers and VLANs** that carry these packets, and how Linux builds each of them in software.

## Trade-offs at a glance

| Decision | Options | Choose by |
|---|---|---|
| HTTP version for browsers | HTTP/2 everywhere, HTTP/3 where supported | HTTP/3 helps most on lossy mobile networks and far-away users. Keep HTTP/2 as fallback when UDP is blocked. |
| Service-to-service protocol | HTTP/1.1 + keep-alive, HTTP/2 / gRPC | gRPC (HTTP/2) for many small calls between services. HTTP/1.1 is fine for low call rates. |
| TLS version | TLS 1.3 (1.2 for legacy clients) | Disable TLS 1.0/1.1. Prefer 1.3 for 1-RTT handshakes and forward secrecy. |
| 0-RTT | On for idempotent requests / off | Saves 1 RTT for returning users, but early data can be replayed. |
| TLS termination | Edge / re-encrypt / passthrough | Compliance and zero trust favour re-encrypt or mTLS inside. Simplicity favours edge. |
| Internal authentication | Network allowlists / mTLS / tokens | mTLS for workload identity at the connection level, tokens (JWT) for user context and fine-grained permissions. Often both. |
| Certificate lifetime | Long (months) / short (hours to days) | Short lifetimes limit stolen-key damage but require full automation. |

## Interview questions

??? question "Q1. What does TLS protect against, and what doesn't it protect against?"
    It protects data **in transit**: confidentiality (eavesdroppers see ciphertext), integrity (tampering is detected) and server authentication (the certificate proves the hostname). It does **not** protect data at rest on the server, a compromised endpoint (malware on the phone, a breached server), metadata such as which IP you connect to, the timing and size of traffic, or (without other measures) the domain name in the ClientHello (SNI). It also doesn't authenticate the client unless you use mTLS.

??? question "Q2. Why is TLS 1.3 faster than TLS 1.2? Quantify it for a user 200 ms away."
    TLS 1.3 sends the client's key share in the first message, so keys are agreed in **1 RTT** instead of 2. For a new HTTPS connection: TCP (1 RTT) + TLS 1.2 (2) + request (1) = 4 RTT = 800 ms, versus TCP (1) + TLS 1.3 (1) + request (1) = 3 RTT = 600 ms. On resumption, TLS 1.3 0-RTT sends the request in the first flight: 2 RTT = 400 ms. HTTP/3 merges transport and TLS: 2 RTT new, 1 RTT with 0-RTT.

??? question "Q3. Explain HTTP head-of-line blocking in HTTP/1.1, HTTP/2 and HTTP/3."
    **HTTP/1.1:** requests on one connection are answered in order, so a slow response blocks those queued behind it (browsers open ~6 connections to compensate). **HTTP/2:** multiplexing removes HTTP-level blocking, but all streams share one TCP byte stream, so a single lost packet stalls all streams until it's retransmitted. **HTTP/3:** QUIC handles loss per stream, so a lost packet only delays its own stream.

??? question "Q4. How does a client know a certificate is valid?"
    It builds a chain from the leaf certificate through intermediates (sent by the server) to a root CA in its trust store, and verifies each signature. Then it checks that the hostname matches a SAN entry, that the current time is within notBefore/notAfter, that the key usage allows TLS server authentication, and optionally revocation (OCSP/CRL). Finally, the server proves it holds the private key by signing the handshake transcript (CertificateVerify). A certificate without that signature, or one that doesn't chain to a trusted root, is rejected.

??? question "Q5. What is mTLS and when would you use it instead of an API key or JWT?"
    In mutual TLS, both sides present certificates and verify each other during the handshake. Use it for **workload-to-workload** identity: service meshes, Kubernetes control-plane components, partner APIs and zero-trust networks. It's stronger than an API key because the private key never crosses the wire, and identity is checked before any HTTP is processed. Tokens (JWTs) are still needed for **end-user context** and fine-grained claims ("Sourav, with read scope"). Many systems use both: mTLS between services, plus a JWT forwarded for the user.

??? question "Q6. Your company wants every internal call encrypted and authenticated across 3,000 microservices. How do you roll it out?"
    Use a **service mesh** (Istio/Linkerd) or SPIFFE/SPIRE to issue each workload a short-lived certificate tied to its service account, and let sidecars or node proxies handle mTLS transparently. Roll out in **permissive mode** first (accept both plain text and mTLS), watch metrics for plain-text traffic, migrate stragglers, then switch to **strict**. Add authorization policies keyed on SPIFFE IDs. Plan for CA key protection, rotation (hours to days), certificate expiry alerts, and a debugging playbook for handshake failures.

??? question "Q7. Where should TLS terminate in front of a web application?"
    It depends on the requirements. **At the edge (CDN/LB)** gives HTTP routing, caching and WAF inspection, with backends receiving plain text (simple, but internal traffic is exposed). **Re-encrypt** means the LB decrypts, inspects, then opens TLS to the backend (encrypted everywhere, more certificates and CPU). **Passthrough** means an L4 LB forwards ciphertext, so the backend holds the key (no HTTP routing at the LB). Regulated environments and zero-trust designs usually require re-encryption or mTLS inside.

??? question "Q8. A page loads 60 images from a server 200 ms away. Estimate load time over HTTP/1.1 and HTTP/2."
    HTTP/1.1 with 6 connections: 60 ÷ 6 = 10 sequential rounds × 200 ms = 2.0 s, plus 2 RTT (400 ms) to open connections ≈ **2.4 s**. HTTP/2 on one connection: 400 ms handshake + about 1 RTT for all requests ≈ **0.6 s** (if bandwidth and slow start allow). A CDN 20 ms away would cut both by about 10×. Distance usually matters more than protocol version.

??? question "Q9. Why is TLS 1.3 0-RTT data restricted to idempotent requests?"
    0-RTT data is sent before the handshake completes, protected by keys from a previous session. An attacker who records it can **replay** it to the server, and the server can't always tell. Replaying `GET /feed` is harmless. Replaying `POST /transfer` could move money twice. So servers accept 0-RTT only for safe, idempotent requests (or use anti-replay mechanisms), and everything else waits for the full handshake.

## Further learning

<a class="video-card" href="https://www.youtube.com/watch?v=UMwQjFzTQXw">
  <img src="https://img.youtube.com/vi/UMwQjFzTQXw/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">HTTP 1 Vs HTTP 2 Vs HTTP 3!</span>
    <span class="video-card__meta">ByteByteGo · YouTube</span>
    <span class="video-card__text">A short visual comparison of the three versions: keep-alive, multiplexing and QUIC, matching sections 1, 3 and 4.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=WvSVSbGo0wI">
  <img src="https://img.youtube.com/vi/WvSVSbGo0wI/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">HTTP vs HTTPS Explained</span>
    <span class="video-card__meta">ByteByteGo · YouTube</span>
    <span class="video-card__text">What TLS adds on top of HTTP: certificates, key exchange and session keys, as in section 2.</span>
  </span>
</a>

## References

1. R. Fielding, M. Nottingham and J. Reschke (eds.), RFC 9110, "HTTP Semantics", 2022. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9110)
2. R. Fielding, M. Nottingham and J. Reschke (eds.), RFC 9112, "HTTP/1.1", 2022. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9112)
3. E. Rescorla, RFC 8446, "The Transport Layer Security (TLS) Protocol Version 1.3", 2018. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc8446)
4. CA/Browser Forum, Ballot SC-081v3, "Introduce Schedule of Reducing Validity and Data Reuse Periods", 2025. [cabforum.org](https://cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/)
5. M. Thomson and C. Benfield (eds.), RFC 9113, "HTTP/2", 2022. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9113)
6. J. Iyengar and M. Thomson (eds.), RFC 9000, "QUIC: A UDP-Based Multiplexed and Secure Transport", 2021. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9000)
7. M. Bishop (ed.), RFC 9114, "HTTP/3", 2022. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9114)
8. D. Cooper et al., RFC 5280, "Internet X.509 Public Key Infrastructure Certificate and CRL Profile", 2008. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc5280)
9. SPIFFE project, "SPIFFE Concepts" (SPIFFE IDs and SVIDs). [spiffe.io](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
10. Istio documentation, "Security: Mutual TLS". [istio.io](https://istio.io/latest/docs/concepts/security/)
