---
title: "From URL to Response: Layers, IP, TCP, UDP & DNS"
status: deep
description: "What happens when you open a URL: DNS lookup, IP routing, TCP handshake and reliable delivery, and when UDP is the better choice. With diagrams."
---

When you open `https://picshare.example/feed`, your device first turns a name into an address (**DNS**), then sends packets towards that address hop by hop (**IP**), and finally gets a reliable, ordered byte stream over those unreliable packets (**TCP**), or skips that guarantee when speed matters more (**UDP**). This post walks through that journey one layer at a time. Every later networking post (TLS, load balancers, container networks, VPCs) builds on it.

!!! tip "TL;DR: remember these five things"
    1. **Networks are layered.** Each layer adds its own header and trusts the layer below. A full-size Ethernet frame carries 1,448 bytes of your data inside 70 bytes of headers.
    2. **DNS turns names into IP addresses** through a chain of resolver → root → TLD → authoritative server, and caches each answer for its TTL.
    3. **IP is best effort.** It routes each packet independently. Packets may be lost, duplicated or arrive out of order.
    4. **TCP buys reliability with round trips.** That means a handshake before any data, then sequence numbers, acknowledgements and slow start. Distance (RTT) dominates how fast it feels.
    5. **UDP is just "IP plus ports".** It has no handshake and no retries, which suits DNS, voice, games and QUIC.

    **Memory hook: "Name, Route, Reliable, or Raw."** DNS finds the name, IP routes it, TCP makes it reliable, UDP sends it raw.

!!! abstract "Where this fits"
    **Path › Chapter:** Network & Communication › Networking Basics (post 1 of 5).

    **Prerequisites:** [What is System Design?](../../fundamentals/thinking/what-is-system-design.md), especially latency percentiles.

## The problem: why is this needed?

PicShare (our running photo-sharing app) has users in Kolkata, and its servers run in one of two places: **Mumbai** or **Virginia, USA**. The product team asks a simple question: *"Why does the feed take one second to load in Kolkata when the server answers in 20 ms?"*

The answer lives entirely in the network. Before the server even sees the request, the phone must:

1. find out which IP address `picshare.example` means,
2. get packets across a dozen routers it doesn't control,
3. set up a connection that survives lost packets, and
4. (next post) set up encryption.

Each step costs **round trips**, and a round trip to Virginia costs about 10 times more than one to Mumbai. To design anything that talks over a network, and that's everything, you need to know which steps exist and what each one costs.

```mermaid
flowchart TD
    A["One giant protocol for everything"] -- "Impossible to change one part without breaking the rest" --> B["1. Layers & encapsulation"]
    B -- "Layers can carry data, but humans use names, not numbers" --> C["2. DNS: names to addresses"]
    C -- "An address alone doesn't get a packet there" --> D["3. IP: addressing & routing"]
    D -- "Best effort: packets get lost, duplicated, reordered" --> E["4. TCP: reliable byte stream"]
    E -- "Handshakes and strict ordering cost latency" --> F["5. UDP: fire and forget"]
    F -- "Nothing is encrypted; anyone on the path can read it" --> G["<span style='color:#fff'>Next post: HTTP, TLS & mTLS</span>"]
    style G fill:#3c5ac8
```

## 1. Layers and encapsulation

!!! question "Why needed?"
    Sending a photo involves voltages on copper, radio waves, routing across continents, retransmitting lost data and the HTTP format. One protocol handling all of that would be impossible to build or change. Layers let each problem be solved once, by its own protocol.

The internet is built as a **stack of layers**. Each layer offers a service to the layer above and uses the service of the layer below. Two models describe the stack:

| OSI model (ISO/IEC 7498-1) [1] | TCP/IP model (RFC 1122) [2] | Unit of data | Example protocols | Address used |
|---|---|---|---|---|
| 7 Application, 6 Presentation, 5 Session | Application | message | HTTP, DNS, TLS*, SSH | names, URLs |
| 4 Transport | Transport | segment (TCP) / datagram (UDP) | TCP, UDP, QUIC | **port** |
| 3 Network | Internet | packet | IPv4, IPv6, ICMP | **IP address** |
| 2 Data link, 1 Physical | Link | frame / bits | Ethernet, Wi-Fi | **MAC address** |

\*TLS sits between transport and application. People argue about whether to call it layer 5, 6 or 7. In practice, "L4" means TCP/UDP and "L7" means HTTP. That's the vocabulary load balancers use (L4 vs L7 load balancing).

??? note "OSI or TCP/IP: which one should I use?"
    The internet actually runs on the 4-layer **TCP/IP** model. The 7-layer **OSI** model is a reference model from the ISO that never won as a protocol suite, but its *numbering* won as vocabulary: "L2 switch", "L3 router", "L4 load balancer", "L7 firewall". Learn the TCP/IP layers to understand how things work, and the OSI numbers to understand what people say.

### 1.1 Encapsulation: every layer adds a header

As data goes down the stack, each layer wraps it in its own **header** (and sometimes a trailer). This is **encapsulation**. On the receiving side, each layer strips its header and hands the rest up.

<figure markdown="span">
  ![Four rows showing HTTP data wrapped by a TCP header, then an IP header, then an Ethernet header and trailer](img/encapsulation.svg){ width="720" }
  <figcaption>Encapsulation of one full-size TCP segment. Each layer reads only its own header, so routers look at the IP header and switches look at the Ethernet header.</figcaption>
</figure>

!!! example "Worked example: how much of the wire is your data?"
    Ethernet's standard **MTU** (maximum transmission unit) is 1,500 bytes for the IP packet. Our capture later in this post shows Linux using TCP timestamps, which add 12 bytes of options:

    | Piece | Bytes |
    |---|---|
    | IP header | 20 |
    | TCP header + timestamp options | 20 + 12 = 32 |
    | **Payload** (MTU − IP − TCP = 1,500 − 20 − 32) | **1,448** |
    | Ethernet header + FCS trailer | 14 + 4 = 18 |
    | Total frame | 1,518 |

    Efficiency = 1,448 ÷ 1,518 = **95.4%**. Now consider a tiny message, a 20-byte "like" event: 20 ÷ (20 + 70) = **22%**. This is why chatty protocols with many tiny messages waste bandwidth, and why systems **batch** small writes.

!!! failure "Drawback"
    Layers move bytes between machines that know each other's **numeric addresses**. But people (and config files) use names like `picshare.example`, and the server's address may change when it moves or scales.

!!! success "What came next"
    The **Domain Name System** gives the internet a distributed phone book that maps names to addresses.

## 2. DNS: turning names into addresses

!!! question "Why needed?"
    Names are stable and human-friendly. IP addresses change when servers move, scale or fail over. DNS lets you change the address behind a name without changing any client, and it's also the first tool for steering users to the nearest region.

The **Domain Name System** (RFC 1034 and RFC 1035 [3][4]) is a hierarchical, distributed database. No single server knows every name. Instead, each level knows who is responsible for the level below:

- **Root servers** (`.`) know who runs each top-level domain. There are 13 root server identities (a to m), each served by many machines worldwide through anycast.
- **TLD servers** (`.com`, `.in`, `.example`) know who is authoritative for each domain under them.
- **Authoritative servers** for `picshare.example` hold its actual records.
- A **recursive resolver** (your ISP's, or a public one such as 1.1.1.1 or 8.8.8.8) does the walking on your behalf and **caches** answers.

```mermaid
sequenceDiagram
    participant B as Browser / OS
    participant R as Recursive resolver
    participant Root as Root server (.)
    participant T as TLD server (.example)
    participant A as Authoritative (picshare.example)
    B->>R: A record for picshare.example?
    R->>Root: picshare.example?
    Root-->>R: Ask the .example TLD servers
    R->>T: picshare.example?
    T-->>R: Ask ns1.picshare.example
    R->>A: picshare.example?
    A-->>R: A 203.0.113.10, TTL 300
    R-->>B: A 203.0.113.10 (cached for 300 s)
```

### 2.1 Records you'll use in designs

| Record | Maps | Design use |
|---|---|---|
| `A` / `AAAA` | name → IPv4 / IPv6 address | Point `picshare.example` at a load balancer |
| `CNAME` | name → another name | `cdn.picshare.example` → the CDN provider's hostname |
| `MX` | domain → mail server | Email delivery |
| `TXT` | name → free text | Domain ownership proofs, SPF/DKIM |
| `NS` | domain → its name servers | Delegation (how the hierarchy is walked) |
| `SRV` | service → host + port | Service discovery (used inside Kubernetes) |

### 2.2 TTL: the caching trade-off

Every record has a **TTL** (time to live) in seconds. Resolvers and clients cache the answer for that long.

!!! example "Worked example: choosing a TTL for a failover"
    PicShare's load balancer IP must change if the Mumbai region fails. The resolver sees 50,000 lookups a minute for `picshare.example`.

    | TTL | Queries reaching the authoritative server | Worst-case time until all clients see the new IP |
    |---|---|---|
    | 86,400 s (1 day) | about 1 per resolver per day | **up to 24 hours** |
    | 300 s (5 min) | about 1 per resolver per 5 min | **up to 5 minutes** (plus clients that ignore TTLs) |
    | 30 s | about 1 per resolver per 30 s | up to 30 s, but 10× more DNS load than 300 s |

    A short TTL gives faster failover, while a long TTL gives fewer lookups and faster page loads. Many teams use **60–300 s** for records they may need to move, and long TTLs for records that never change.

DNS normally uses **UDP port 53** because one small question and one small answer fit in one datagram each. It falls back to **TCP** for large responses and zone transfers (RFC 7766 [5]). Modern clients can also send DNS over HTTPS (DoH, RFC 8484) for privacy.

!!! failure "Drawback"
    DNS hands you `203.0.113.10`. But your phone isn't directly connected to that machine. There are a dozen networks in between, owned by different companies. An address doesn't tell you **how to get there**.

!!! success "What came next"
    The **Internet Protocol** gives every packet a destination address and lets each router forward it one hop closer.

## 3. IP: addressing and routing

!!! question "Why needed?"
    IP is the one protocol every device on the internet agrees on. Subnets, NAT and routing tables, all defined at this layer, are also what you configure when you design a VPC or a Kubernetes cluster network.

The **Internet Protocol** (IPv4: RFC 791 [6]; IPv6: RFC 8200) does two jobs:

1. **Addressing.** Every interface has an IP address. IPv4 addresses are 32 bits (about 4.3 billion), written as `203.0.113.10`. IPv6 addresses are 128 bits.
2. **Routing.** Each router looks only at the destination address, picks the best next hop from its **routing table**, and forwards the packet. No router knows the whole path.

### 3.1 Subnets and CIDR

Addresses are grouped into **subnets** written in **CIDR notation**: `10.0.0.0/24` means "the first 24 bits are the network, the last 8 bits are hosts".

!!! example "Worked example: subnet sizes"
    | CIDR | Host bits | Addresses | Typical use |
    |---|---|---|---|
    | `/32` | 0 | 1 | A single host (firewall rule) |
    | `/24` | 8 | 2⁸ = 256 | One small subnet (254 usable after network + broadcast) |
    | `/20` | 12 | 2¹² = 4,096 | A cloud subnet for a node group |
    | `/16` | 16 | 2¹⁶ = 65,536 | A whole VPC or Kubernetes pod range |

    A Kubernetes cluster that gives each node a `/24` for pods (up to 254 pods per node) and has 200 nodes needs 200 × 256 = 51,200 addresses, so a `/16` (65,536) fits, with room for about 56 more nodes.

**Private ranges** (RFC 1918 [7]) such as `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16` aren't routed on the public internet. Your home network, your VPC and your pods use them. **NAT** (network address translation) rewrites private source addresses to a public one on the way out. That's how a whole office, or a whole Docker host, shares one public IP. We'll see Docker's NAT rules in the [container networking](container-networking.md) post.

### 3.2 Talking to a neighbour: ARP

IP addresses route between networks, but on the final hop the frame must be sent to a **MAC address**. **ARP** (RFC 826 [8]) asks on the local network: "who has 10.0.0.2? Tell 10.0.0.1." The answer is cached in the neighbour table. In our lab (section 4), after one request the client's table showed:

```console
$ ip netns exec client ip neigh
10.0.0.2 dev veth-c lladdr 82:dd:f3:35:55:a9 REACHABLE
```

??? note "How a packet crosses the internet: one hop at a time"
    For a packet from Kolkata to Virginia:

    1. Your phone sees the destination isn't on its subnet, so it sends the frame to its **default gateway** (the Wi-Fi router), found via ARP.
    2. Each router decrements the packet's **TTL** (hop limit) field, looks up the destination in its routing table, and forwards it out of the matching interface. Only the outer Ethernet header changes at each hop. The IP header's addresses stay the same (unless NAT rewrites them).
    3. Between organisations, routes are exchanged with **BGP** (Border Gateway Protocol). If BGP withdraws your routes, your servers become unreachable even if they're perfectly healthy. That's what happened in Facebook's 2021 outage (see the video below).
    4. `traceroute` shows each hop by sending packets with TTL = 1, 2, 3, … and listening for the "time exceeded" replies.

!!! failure "Drawback"
    IP is **best effort**. Routers drop packets when queues overflow, packets can take different paths and arrive out of order, and nothing tells the sender. A photo split into 340 packets would arrive with holes and in a scrambled order.

!!! success "What came next"
    **TCP** builds a reliable, ordered byte stream on top of unreliable packets, using sequence numbers, acknowledgements and retransmission.

## 4. TCP: a reliable byte stream

!!! question "Why needed?"
    HTTP, database protocols, SSH and most APIs need every byte delivered once, in order. TCP is also where most of the network latency you can feel comes from, so you need to understand it to explain why far-away servers feel slow and how CDNs and connection reuse help.

**TCP** (RFC 9293 [9]) gives applications a **connection**: a two-way stream of bytes identified by a **4-tuple** (source IP, source port, destination IP, destination port). It provides:

- **Reliability.** Every byte has a sequence number. The receiver acknowledges what it got, and the sender retransmits what isn't acknowledged in time.
- **Ordering.** The receiver reassembles bytes in sequence order before handing them to the application.
- **Flow control.** The receiver advertises a **window** (how much it can buffer), so a fast sender can't overwhelm a slow receiver.
- **Congestion control.** The sender limits how much is unacknowledged in flight, so it doesn't overwhelm the network. It starts small and grows (**slow start**).

### 4.1 The three-way handshake, captured for real

To show this on a real system, we built two Linux network namespaces joined by a virtual cable (a veth pair, explained fully in the [network devices](network-devices.md) post), ran a web server in one, and captured a `curl` request with `tcpdump`:

```bash
ip netns add client; ip netns add server
ip link add veth-c type veth peer name veth-s
ip link set veth-c netns client; ip link set veth-s netns server
ip netns exec client ip addr add 10.0.0.1/24 dev veth-c
ip netns exec server ip addr add 10.0.0.2/24 dev veth-s
ip netns exec client ip link set veth-c up; ip netns exec server ip link set veth-s up
ip netns exec server python3 -m http.server 80 &
ip netns exec client tcpdump -i veth-c -nn -S 'tcp port 80' &
ip netns exec client curl http://10.0.0.2/feed
```

The capture (timestamps and some options trimmed):

```text
10.0.0.1.46564 > 10.0.0.2.80: Flags [S],  seq 3590031434, win 64240, options [mss 1460,...]
10.0.0.2.80 > 10.0.0.1.46564: Flags [S.], seq 2143261941, ack 3590031435, win 65160
10.0.0.1.46564 > 10.0.0.2.80: Flags [.],  ack 2143261942
10.0.0.1.46564 > 10.0.0.2.80: Flags [P.], seq 3590031435:3590031510, length 75: GET /feed HTTP/1.1
10.0.0.2.80 > 10.0.0.1.46564: Flags [.],  ack 3590031510
10.0.0.2.80 > 10.0.0.1.46564: Flags [P.], seq 2143261942:2143262143, length 201: HTTP/1.0 200 OK
10.0.0.1.46564 > 10.0.0.2.80: Flags [.],  ack 2143262143
10.0.0.2.80 > 10.0.0.1.46564: Flags [P.], seq 2143262143:2143262166, length 23
10.0.0.1.46564 > 10.0.0.2.80: Flags [.],  ack 2143262166
10.0.0.2.80 > 10.0.0.1.46564: Flags [F.], seq 2143262166
10.0.0.1.46564 > 10.0.0.2.80: Flags [F.], seq 3590031510, ack 2143262167
10.0.0.2.80 > 10.0.0.1.46564: Flags [.],  ack 3590031511
```

Reading it line by line:

| Lines | What happens | Note |
|---|---|---|
| 1–3 | **SYN → SYN-ACK → ACK**: the handshake | Each side picks a random starting sequence number. Each ACK is "the next byte I expect" (3590031434 + 1). |
| 4 | Client sends 75 bytes: the HTTP request | Bytes 3590031435 to 3590031510 |
| 5 | Server acknowledges 3590031510 | "Got everything up to here" |
| 6–9 | Server sends the response headers (201 B) and body (23 B); client acks each | The 23-byte body is our `{"photos":["p1","p2"]}` file |
| 10–12 | **FIN** from each side, then a final ACK | Connection closed |

The client's port **46564** was picked from Linux's **ephemeral port range** (32768 to 60999 by default). Notice that **no data moves until the handshake finishes**: that's one full round trip of pure waiting.

```mermaid
sequenceDiagram
    participant C as Client (Kolkata)
    participant S as Server
    C->>S: SYN
    S-->>C: SYN-ACK
    Note over C,S: 1 RTT spent before any data
    C->>S: ACK + GET /feed
    S-->>C: 200 OK + data
    Note over C,S: 2nd RTT: first byte of the response arrives
```

### 4.2 Why distance dominates: RTT and slow start

Light in optical fibre travels at about 200,000 km/s, roughly two-thirds of its speed in a vacuum. That sets a hard floor on the **round-trip time (RTT)**.

!!! example "Worked example: Kolkata to Mumbai vs Kolkata to Virginia"
    | Server in | Distance (great circle) | Minimum RTT = 2 × distance ÷ 200,000 km/s | Typical real RTT* |
    |---|---|---|---|
    | Mumbai | ≈ 1,650 km | 2 × 1,650 ÷ 200,000 = **16.5 ms** | ≈ 20–30 ms |
    | Virginia | ≈ 13,000 km | 2 × 13,000 ÷ 200,000 = **130 ms** | ≈ 200 ms |

    \*Real cables don't follow great circles, and every router adds queueing delay. We'll use 17 ms and 200 ms below.

    Time to first byte for a new connection = TCP handshake (1 RTT) + request and response (1 RTT) = **2 RTTs**, before counting TLS (next post) and DNS:

    - Mumbai: 2 × 17 = **34 ms**
    - Virginia: 2 × 200 = **400 ms**

    No server optimisation can remove those 400 ms. Only **moving the server closer** (more regions, a CDN) or **reusing connections** (keep-alive, HTTP/2) can.

**Slow start** makes distance hurt even more for bigger responses. A new connection may send only an **initial congestion window** of 10 segments (about 14.6 KB, RFC 6928 [10]) before waiting for acknowledgements. Each round trip, the window roughly doubles.

!!! example "Worked example: downloading a 500 KB photo on a fresh connection"
    500 KB ÷ 1,460 B per segment ≈ 343 segments.

    | RTT round | Window (segments) | Delivered so far |
    |---|---|---|
    | 1 | 10 | 10 seg ≈ 15 KB |
    | 2 | 20 | 30 seg ≈ 44 KB |
    | 3 | 40 | 70 seg ≈ 102 KB |
    | 4 | 80 | 150 seg ≈ 219 KB |
    | 5 | 160 | 310 seg ≈ 453 KB |
    | 6 | 320 | 630 seg, done (needs 343) |

    **6 RTTs** of data transfer (ignoring loss): 6 × 17 ms ≈ **0.1 s** from Mumbai, but 6 × 200 ms ≈ **1.2 s** from Virginia. Same bandwidth, same server, 12× slower. This is the main reason **CDNs** exist: they put the photo a few milliseconds away from the user.

<figure markdown="span">
  ![Bar chart: data delivered after each round trip under TCP slow start, crossing 500 KB in round 6](img/tcp-slow-start.svg){ width="700" }
  <figcaption>Slow start doubles the congestion window every round trip, so a 500 KB photo needs 6 RTTs on a new connection. The RTT, not the bandwidth, decides how long that takes.</figcaption>
</figure>

??? note "TIME_WAIT and ephemeral port exhaustion: a classic production incident"
    After closing, the side that sent the first FIN keeps the connection in **TIME_WAIT** (60 seconds on Linux) so that delayed packets can't confuse a new connection with the same 4-tuple.

    A service that opens a **new** connection for every call to the same backend (same destination IP and port) can only use each source port once per 60 s:

    \[
    \frac{60{,}999 - 32{,}768 + 1}{60\text{ s}} = \frac{28{,}232}{60} \approx 470 \text{ new connections per second}
    \]

    Above that, `connect()` fails with "cannot assign requested address". The fixes are design fixes: **connection pooling / keep-alive** (reuse connections), more destination IPs, or a wider port range. That's why every database driver and HTTP client has a connection pool.

### 4.3 Head-of-line blocking

TCP delivers bytes **strictly in order**. If segment 5 of 100 is lost, segments 6 to 100 wait in the receiver's buffer until 5 is retransmitted, even if they belong to a different image. This **head-of-line blocking** matters when one connection carries many independent streams (HTTP/2), and it's a key motivation for QUIC.

!!! failure "Drawback"
    TCP's guarantees cost time: **1 RTT** of handshake before any data, slow start on every new connection, and head-of-line blocking when one packet is lost. For a DNS lookup (one question, one answer), a voice call (late audio is useless, so retransmitting it is pointless) or a game (only the latest position matters), these guarantees are pure overhead.

!!! success "What came next"
    **UDP** drops the guarantees and sends each message as one independent datagram.

## 5. UDP: fire and forget

!!! question "Why needed?"
    Some traffic values **freshness over completeness**, or does its own reliability more cleverly than TCP. UDP gives such applications direct access to IP, plus port numbers.

**UDP** (RFC 768 [11]) adds just 8 bytes to IP: source port, destination port, length and checksum. There's no connection, no handshake, no acknowledgement, no ordering and no congestion control. Our lab sent one question and got one answer: two packets in total, versus twelve for the TCP request above:

```text
10.0.0.1.48522 > 10.0.0.2.9999: UDP, length 19
10.0.0.2.9999 > 10.0.0.1.48522: UDP, length 10
```

| | TCP | UDP |
|---|---|---|
| Connection setup | 3-way handshake (1 RTT) | None |
| Delivery | Reliable, ordered, no duplicates | Best effort: may be lost, reordered, duplicated |
| Unit | Byte stream (no message boundaries) | Datagrams (boundaries kept) |
| Congestion control | Built in | None (the application must be polite) |
| Header | 20–60 B | 8 B |
| Packets for one tiny request/response | ~10 (setup, data, acks, close) | 2 |
| Used by | HTTP/1.1, HTTP/2, databases, SSH, Kafka | DNS, VoIP, video calls, games, DHCP, **QUIC (HTTP/3)** |

!!! example "Worked example: why a video call uses UDP"
    A video call sends a frame every 33 ms (30 frames per second). With a 200 ms RTT, a lost packet retransmitted by TCP would arrive at least 200 ms late, which is six frames after it was needed, and TCP would hold back every frame behind it until then. With UDP, the app simply skips the lost piece and shows the next frame. A glitch is better than a freeze.

**QUIC** (RFC 9000 [12]) shows the modern twist: it runs over UDP but re-implements reliability, congestion control and encryption **per stream** in user space. That removes TCP's head-of-line blocking and combines the transport and TLS handshakes. HTTP/3 runs on QUIC. We'll cover it in the next post.

!!! failure "Drawback"
    Neither TCP nor UDP protects the data. Every router, Wi-Fi hotspot and ISP on the path can **read and modify** the bytes, including passwords and session cookies. They also can't prove that `203.0.113.10` is really PicShare and not an attacker who poisoned DNS.

!!! success "What came next"
    **TLS** adds encryption, integrity and server identity on top of TCP, and **mTLS** adds client identity too. HTTP versions 1.1, 2 and 3 change how requests share connections. Both are covered in the [next post](http-tls.md).

## Trade-offs at a glance

| Decision | Option A | Option B | Choose A when | Choose B when |
|---|---|---|---|---|
| Transport | TCP | UDP (or QUIC over UDP) | Every byte must arrive, in order | Freshness beats completeness, or you need custom reliability |
| DNS TTL | Short (30–300 s) | Long (hours to days) | You need fast failover or traffic steering | Records rarely change; you want fewer lookups |
| Connections | New per request | Pooled / keep-alive | Rare, one-off calls | Frequent calls to the same backend (avoids handshakes and port exhaustion) |
| Server location | One region | Many regions / CDN | Users are concentrated near it | Users are far away: RTT dominates latency |
| Message size | Many tiny messages | Batched messages | Low latency per event matters most | Throughput and header overhead matter most |

## Interview questions

??? question "Q1. Walk me through what happens when you type a URL into the browser and press Enter."
    1) The browser parses the URL and checks its caches. 2) **DNS:** the OS stub resolver asks a recursive resolver, which (if not cached) walks root → TLD → authoritative servers and returns an IP with a TTL. 3) **TCP:** the browser opens a connection to that IP on port 443 with a SYN, SYN-ACK, ACK handshake (1 RTT). 4) **TLS:** it negotiates encryption and verifies the server certificate (1 RTT with TLS 1.3). 5) **HTTP:** it sends `GET /…`. The request may pass through a CDN, load balancer and reverse proxy before reaching an app server, which may call caches and databases. 6) The response streams back, and TCP slow start limits how fast large responses arrive. 7) The browser parses the HTML and repeats this for every sub-resource, reusing connections where it can. Mention the RTT cost of each step for bonus points.

??? question "Q2. Why does a request to a server 12,000 km away take at least ~120 ms, no matter how fast the server is?"
    Light in fibre travels at about 200,000 km/s, so one round trip over 12,000 km takes at least 2 × 12,000 ÷ 200,000 = 120 ms. A new HTTPS connection needs several round trips (TCP handshake, TLS handshake, request/response), so the floor is several hundred milliseconds. You can only reduce the number of round trips (connection reuse, TLS 1.3, QUIC, 0-RTT) or the distance (CDNs, edge regions).

??? question "Q3. When would you choose UDP over TCP? Give two examples."
    When late data is worthless or the application wants its own reliability scheme. **Voice and video calls:** a retransmitted audio packet arrives too late to play, and TCP's in-order delivery would freeze everything behind it. **DNS:** one small question and one small answer. A TCP handshake would triple the round trips, and the client can simply retry on timeout. Also **QUIC/HTTP3**, which builds its own per-stream reliability over UDP to avoid head-of-line blocking.

??? question "Q4. Your service suddenly fails with 'cannot assign requested address' when calling a backend at 1,000 requests per second. What's happening?"
    Ephemeral port exhaustion. Each new outbound TCP connection to the same destination IP and port uses a source port, and after closing, the port sits in TIME_WAIT for 60 s. Linux's default range (32768 to 60999) gives 28,232 ports, so at most about 470 new connections per second to one destination. At 1,000 requests per second with a new connection each, ports run out. Fix: **reuse connections** (HTTP keep-alive, connection pooling). Secondary fixes: widen `ip_local_port_range` or add destination IPs.

??? question "Q5. You need to move PicShare's API to a new IP address with less than 5 minutes of impact. How does DNS affect your plan?"
    Days before the move, **lower the TTL** of the record (for example from 86,400 s to 60 s) and wait at least one old TTL so caches pick up the short value. Then switch the record. Most clients follow within about 60 s. Keep the old IP serving (or redirecting) for a while, because some clients and resolvers ignore TTLs. After the move, raise the TTL again. Better still, put a load balancer or anycast address in front so the public IP never has to change.

??? question "Q6. What's the difference between an L4 and an L7 load balancer, in terms of the layers?"
    An **L4** load balancer works with TCP/UDP: it sees IPs and ports and forwards whole connections without reading their contents. It's fast and protocol-agnostic, but can't route by URL or header. An **L7** load balancer terminates the connection and reads HTTP: it can route `/api` and `/images` differently, add headers, retry, and terminate TLS, at the cost of more CPU and of seeing (decrypting) the traffic. This is covered fully in the Traffic Management chapter.

??? question "Q7. A 1,500-byte MTU path carries a stream of 100-byte messages over TCP. Estimate the header overhead and suggest a fix."
    Per packet: 20 B IP + 32 B TCP (with timestamps) = 52 B of IP/TCP headers, plus 18 B of Ethernet = 70 B. Efficiency = 100 ÷ (100 + 70) ≈ **59%**, so 41% of the bandwidth is headers, and each packet also costs CPU. Fix: **batch** messages (Kafka producers batch records; Nagle's algorithm coalesces small writes) or compress them. That trades a little latency for much higher throughput.

??? question "Q8. What is head-of-line blocking, and how does HTTP/3 avoid it?"
    TCP delivers bytes strictly in order, so one lost segment stalls every byte behind it, even bytes belonging to unrelated requests multiplexed on the same connection (HTTP/2). HTTP/3 runs on **QUIC** over UDP, where each stream has its own ordering and loss recovery. A lost packet only delays the stream it belongs to.

## Further learning

<a class="video-card" href="https://www.youtube.com/watch?v=rPoalUa4m8E">
  <img src="https://img.youtube.com/vi/rPoalUa4m8E/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">The Internet Protocol</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">Walks through the IP header byte by byte using real captured packets, as in section 3.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=F27PLin3TV0">
  <img src="https://img.youtube.com/vi/F27PLin3TV0/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">TCP connection walkthrough</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">A packet-by-packet walk through a real TCP connection, the same handshake, data and close we captured in section 4.1.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=mpQZVYPuDGU">
  <img src="https://img.youtube.com/vi/mpQZVYPuDGU/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">How a DNS Server (Domain Name System) works</span>
    <span class="video-card__meta">PowerCert Animated Videos · YouTube</span>
    <span class="video-card__text">An animated tour of the resolver → root → TLD → authoritative walk from section 2.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=-wMU8vmfaYo">
  <img src="https://img.youtube.com/vi/-wMU8vmfaYo/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">Why was Facebook down for five hours?</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">How a BGP change made Facebook's DNS servers unreachable: routing and DNS failing together at global scale.</span>
  </span>
</a>

## References

1. ISO/IEC 7498-1:1994, *Information technology: Open Systems Interconnection: Basic Reference Model*.
2. R. Braden (ed.), RFC 1122, "Requirements for Internet Hosts: Communication Layers", 1989. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc1122)
3. P. Mockapetris, RFC 1034, "Domain Names: Concepts and Facilities", 1987. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc1034)
4. P. Mockapetris, RFC 1035, "Domain Names: Implementation and Specification", 1987. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc1035)
5. J. Dickinson et al., RFC 7766, "DNS Transport over TCP: Implementation Requirements", 2016. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7766)
6. J. Postel, RFC 791, "Internet Protocol", 1981. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc791)
7. Y. Rekhter et al., RFC 1918, "Address Allocation for Private Internets", 1996. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc1918)
8. D. Plummer, RFC 826, "An Ethernet Address Resolution Protocol", 1982. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc826)
9. W. Eddy (ed.), RFC 9293, "Transmission Control Protocol (TCP)", 2022. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9293)
10. J. Chu et al., RFC 6928, "Increasing TCP's Initial Window", 2013. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc6928)
11. J. Postel, RFC 768, "User Datagram Protocol", 1980. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc768)
12. J. Iyengar and M. Thomson (eds.), RFC 9000, "QUIC: A UDP-Based Multiplexed and Secure Transport", 2021. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc9000)
