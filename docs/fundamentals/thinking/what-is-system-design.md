---
title: "What is System Design? Requirements, Quality Attributes & Trade-offs"
status: deep
description: "System design explained from first principles: functional and non-functional requirements, quality attributes, trade-offs and the building blocks you combine."
---

**System design** is deciding which parts a software system has, what each part does, and how the parts talk to each other, so that the system does what users need *and* does it well enough: fast enough, available enough, secure enough and cheap enough. This first post sets up the vocabulary the rest of Archbook uses: requirements, quality attributes, trade-offs and the standard building blocks.

!!! tip "TL;DR: remember these five things"
    1. **Requirements come in three kinds.** *Functional* (what it does), *non-functional* (how well it does it) and *constraints* (what you can't change: budget, team, deadline, law).
    2. **Non-functional requirements are the real design drivers.** Two systems with the same features can need completely different designs at 1k users and at 10M users.
    3. **Make every quality measurable.** "Fast" is not a requirement. "p99 feed latency under 300 ms at 17k requests per second" is.
    4. **Every design decision is a trade-off.** You can't max out latency, consistency, availability and cost at once. Name what you gave up and why.
    5. **Systems are assembled from standard building blocks.** Load balancers, caches, databases, queues and CDNs. Learn each one's strengths and failure modes, then compose them.

    **Memory hook: "What, How well, What not, What gives."** Functional, non-functional, constraints, trade-offs, asked in that order.

!!! abstract "Where this fits"
    **Path › Chapter:** Fundamentals › Thinking in Systems (post 1 of 4).

    **Prerequisites:** none. You should know roughly what a web server and a database are.

## The problem: why is this needed?

Imagine you're asked to build **PicShare**, a photo-sharing app. Users upload photos, follow friends, and scroll a home feed of their friends' photos. We'll use PicShare as the running example through this whole post.

On day one, one developer builds it in a weekend: a single server runs the web app and a database, and photos are saved on that server's disk. It works. Then PicShare grows:

| Users per day | What happens to the weekend version |
|---|---|
| 1,000 | Fine. The server is mostly idle. |
| 100,000 | Feed pages take 3 seconds at 8 pm. The disk is 80% full. |
| 1,000,000 | The database CPU sits at 100%. A disk failure loses three days of photos. |
| 10,000,000 | Any restart is a full outage. Users in Europe wait 400 ms on every image. A data protection audit asks where EU users' data is stored. |

None of these failures is a bug in a feature. Every feature still "works". What broke is **how well** the system works: its speed, capacity, durability, availability and compliance. System design is the discipline of seeing these problems coming and choosing a structure that handles them, at a cost the business can afford.

The ideas in this post build on each other like this:

```mermaid
flowchart TD
    A["Code that works on one machine"] -- "Says nothing about who needs what" --> B["1. Functional requirements"]
    B -- "Says what, but not how well" --> C["2. Non-functional requirements & quality attributes"]
    C -- "Qualities conflict; you can't max them all" --> D["3. Trade-offs"]
    D -- "Same problems recur; don't reinvent each time" --> E["4. Architecture patterns & building blocks"]
    E -- "Need numbers to choose between options" --> F["<span style='color:#fff'>Next post: estimation</span>"]
    style F fill:#3c5ac8
```

??? note "System design, software architecture, enterprise architecture: what's the difference?"
    These terms overlap, and people use them loosely. A useful way to separate them is by **scope**:

    | Term | Scope | Typical question | Where in Archbook |
    |---|---|---|---|
    | **Low-level design (LLD)** | Classes and modules inside one service | "Which classes and interfaces does the booking module need?" | Not covered (object-oriented design) |
    | **System design / high-level design (HLD)** | One product made of several services and data stores | "How do we serve a feed to 10M users?" | Fundamentals, the three pillars, Case Studies |
    | **Software architecture** | The structure of a system and the decisions that are expensive to change | "Monolith or microservices? Which quality attributes matter most?" | Compute pillar and Add-on Layers |
    | **Enterprise architecture** | Many systems across a whole organisation, tied to business strategy | "How do our 200 applications support the business, and which do we retire?" | Add-on Layers, ending with TOGAF |

    In interviews, "system design" almost always means the HLD level: boxes, arrows, data stores and numbers.

## 1. Functional requirements

!!! question "Why needed?"
    You can't design anything until you know what it must do. In an interview, jumping straight to boxes and arrows without agreeing on features is the most common way to fail.

A **functional requirement** describes a behaviour the system must offer: an input, an action or an output. Kleppmann and Riccomini describe them as what the application must do, such as which screens and buttons exist and what each operation does [1].

Good functional requirements are:

- **User-centred.** Written as "a user can …", not "the system uses Kafka to …".
- **Scoped.** You list the few that matter for this design and say explicitly which ones are out of scope.
- **Testable.** Someone could write a test that passes or fails.

For PicShare:

| # | Functional requirement | In scope? |
|---|---|---|
| F1 | A user can upload a photo with a caption | Yes |
| F2 | A user can follow and unfollow other users | Yes |
| F3 | A user sees a home feed of recent photos from people they follow | Yes |
| F4 | A user can like and comment on a photo | Yes |
| F5 | Direct messages | No (separate system) |
| F6 | Photo filters and editing | No (done on the phone) |

!!! example "Worked example: from features to APIs"
    Each in-scope requirement becomes one or two operations. Writing them as API calls early forces precision:

    | Requirement | Operation |
    |---|---|
    | F1 | `POST /photos` (body: image, caption) → `photo_id` |
    | F2 | `POST /users/{id}/follow`, `DELETE /users/{id}/follow` |
    | F3 | `GET /feed?cursor=…&limit=20` → 20 photos plus the next cursor |
    | F4 | `POST /photos/{id}/likes`, `POST /photos/{id}/comments` |

    Four requirements gave six endpoints. The feed endpoint already raises a design question, *pagination*, which the [API Design](../../network/index.md#apis) chapter covers.

<figure markdown="span">
  ![Three columns of requirements for PicShare: functional, non-functional and constraints](img/requirements-map.svg){ width="700" }
  <figcaption>The three kinds of requirements for PicShare. Functional requirements say what it does, non-functional requirements say how well, and constraints say what you can't change.</figcaption>
</figure>

!!! failure "Drawback"
    The table above is exactly the same for a hobby app with 50 users and for Instagram. Functional requirements say **what** the system does, but nothing about **how well**, so they can't tell you whether one server is enough or whether you need fifty.

!!! success "What came next"
    Non-functional requirements add the "how well": speed, scale, availability, durability and security, each written as a number.

## 2. Non-functional requirements and quality attributes

!!! question "Why needed?"
    Non-functional requirements decide the architecture. Supporting 50 users needs one server. Supporting 10M users with 99.9% availability needs replication, caching, load balancing and more. Same features, very different systems.

A **non-functional requirement (NFR)** describes a quality of the system rather than a behaviour. In software architecture these qualities are called **quality attributes**. Bass, Clements and Kazman define a quality attribute as a measurable or testable property of a system that shows how well it satisfies its stakeholders' needs [2].

### 2.1 The standard list: ISO/IEC 25010

You don't have to invent a list of qualities. The international standard **ISO/IEC 25010:2023** defines a product quality model with nine characteristics [3]:

| Characteristic | Plain-English question | PicShare example |
|---|---|---|
| Functional suitability | Does it do the right things, correctly? | The feed shows only people I follow |
| **Performance efficiency** | Is it fast, and does it use resources well? | Feed loads in under 300 ms |
| Compatibility | Does it work alongside other systems? | Share to other apps |
| Interaction capability | Is it easy and pleasant to use, for everyone? | Works with screen readers |
| **Reliability** | Does it keep working, and recover from faults? | 99.9% available; photos never lost |
| **Security** | Is data protected from people who shouldn't see it? | Private accounts stay private |
| Maintainability | Can engineers change it safely? | A new feature ships in days |
| **Flexibility** | Can it adapt to new environments and scale? | Handles a 10× traffic spike |
| Safety | Does it avoid causing harm? | Matters for cars, medical devices |

The 2023 edition renamed two characteristics from the 2011 edition (usability became **interaction capability**, portability became **flexibility**), added **safety**, and moved **scalability** in as a sub-characteristic of flexibility [3].

In system design interviews, the four in bold come up again and again, usually under these everyday names:

- **Latency** (how long one request takes) and **throughput** (how many requests per second). Both are part of performance efficiency.
- **Availability** (fraction of time or requests that succeed) and **durability** (data, once stored, is never lost). Both are part of reliability.
- **Scalability**: the system can handle more load by adding resources, without a redesign.
- **Consistency**: after a write, do all readers see it? This is not a separate ISO characteristic. It is a correctness property, and it gets its own chapter in [Distributed Systems Basics](../index.md#distributed-basics).

??? note "Other lists you'll meet: DDIA and AWS Well-Architected"
    *Designing Data-Intensive Applications* [1] groups nonfunctional requirements under **performance, reliability, scalability and maintainability**. The **AWS Well-Architected Framework** [4] uses six "pillars": operational excellence, security, reliability, performance efficiency, cost optimisation and sustainability.

    The lists differ in grouping, not in substance. Notice that AWS treats **cost** and **sustainability** as first-class qualities. ISO 25010 doesn't, because it describes the product, not the bill. In real design work, cost is almost always on the list.

### 2.2 Make every quality measurable

"The feed should be fast" can't be tested, so it can't guide a design. Bass, Clements and Kazman recommend writing each quality as a **quality attribute scenario** with six parts [2]:

| Part | Meaning | PicShare feed example |
|---|---|---|
| Source | Who or what triggers it | Logged-in users |
| Stimulus | What happens | Open the home feed |
| Artifact | Which part of the system | Feed service |
| Environment | Under what conditions | Evening peak, 3× average traffic |
| Response | What the system does | Returns 20 photos |
| Response measure | How we test it | p99 latency ≤ 300 ms, error rate ≤ 0.1% |

Read as one sentence: *"When logged-in users open their home feed during the evening peak, the feed service returns 20 photos with p99 latency at or below 300 ms and an error rate at or below 0.1%."* That sentence can be load-tested, monitored and argued about with numbers.

### 2.3 Measure latency with percentiles, not averages

The response measure above says **p99**, not "average". This matters so much that it deserves its own example.

A **percentile** tells you the value below which a given share of requests fall. The **median (p50)** is the latency half the requests beat. The **p99** is the latency 99% of requests beat, so 1 in 100 requests is slower. DDIA [1] and the Google SRE book [5] both recommend percentiles over averages, because averages hide the slow requests that users actually notice.

!!! example "Worked example: 20 feed requests"
    PicShare logs 20 feed requests (in ms). Eighteen are quick; two hit a slow database query:

    `80, 85, 90, 90, 95, 100, 100, 105, 110, 110, 115, 120, 120, 125, 130, 140, 150, 180, 1500, 3000`

    | Statistic | Working | Result |
    |---|---|---|
    | Mean | (2,045 + 1,500 + 3,000) ÷ 20 = 6,545 ÷ 20 | **327 ms** |
    | Median (p50) | 10th of 20 sorted values (nearest-rank: ⌈0.50 × 20⌉ = 10) | **110 ms** |
    | p90 | ⌈0.90 × 20⌉ = 18th value | **180 ms** |
    | p95 | ⌈0.95 × 20⌉ = 19th value | **1,500 ms** |

    The mean (327 ms) describes **no actual request**: 18 requests were far faster and 2 were far slower. The median says the typical user is happy. The p95 says 1 in 20 users waits 1.5 seconds or more. That's the number to fix.

<figure markdown="span">
  ![Bar chart of 20 sorted request latencies with lines for the median, the mean and the 95th percentile](img/latency-percentiles.svg){ width="700" }
  <figcaption>Two slow requests drag the mean up to 327 ms, a value no request actually had. The median shows the typical experience, and the p95 shows the tail.</figcaption>
</figure>

Why care about 1 slow request in 100? Because one user action often fans out to many servers, and the user waits for the **slowest** one. Dean and Barroso showed this in *The Tail at Scale* [6]: if each server is slow on 1% of calls, a page that waits on 100 servers is slow for

\[
1 - 0.99^{100} = 1 - 0.366 = 0.634 \approx 63\% \text{ of users.}
\]

A rare problem on one server becomes the common case for the user. That's why large systems set targets at p99 or even p99.9.

<figure markdown="span">
  ![Line chart: share of slow user requests rising with the number of servers each request touches](img/fan-out-tail.svg){ width="700" }
  <figcaption>Tail latency gets amplified by fan-out. With a 1% slow rate per server, a request touching 100 servers is slow 63% of the time. Pushing the per-server slow rate down to 0.1% brings it to about 10%.</figcaption>
</figure>

### 2.4 Availability in "nines"

**Availability** is usually stated as a percentage, nicknamed by its number of nines. The Google SRE book gives the downtime each level allows [7]:

| Availability | Downtime per year | Per quarter | Per day |
|---|---|---|---|
| 99% ("two nines") | 3.65 days | 21.6 hours | 14.4 minutes |
| 99.9% ("three nines") | 8.76 hours | 2.16 hours | 1.44 minutes |
| 99.99% ("four nines") | 52.6 minutes | 12.96 minutes | 8.64 seconds |
| 99.999% ("five nines") | 5.26 minutes | 1.30 minutes | 0.87 seconds |

The SRE book also shows a second way to measure it [5]. Instead of uptime, count **successful requests ÷ total requests**. This fits large systems that are never fully up or fully down, only partly degraded.

!!! example "Worked example: error budget"
    PicShare serves 2.5M feed requests a day and targets 99.99% success.

    Allowed failures = 2,500,000 × (1 − 0.9999) = 2,500,000 × 0.0001 = **250 failed requests per day**.

    This allowance is called an **error budget**. While the budget isn't used up, the team can ship risky changes. Once it is, they slow down and fix reliability. Error budgets get a full post in [Observability & Operations](../../layers/index.md#observability).

### 2.5 Constraints

A **constraint** is a limit you must design within, not a quality you aim for. Typical constraints are:

- **Budget:** "$40k a month for infrastructure."
- **Team:** "six engineers, all strong in Java, none in Go."
- **Time:** "launch in four months."
- **Regulation:** "EU users' personal data must stay in the EU" (GDPR data residency).
- **Existing systems:** "must use the company's identity provider and Oracle database."

Constraints often rule out designs before quality attributes even come into play. A brilliant design that needs a 20-person platform team is wrong for a team of six.

!!! failure "Drawback"
    Once every quality is written down as a number, a new problem shows up: **they conflict**. Making the feed faster (cache it) makes it less fresh. Making it more available (more replicas in more regions) makes it more expensive and harder to keep consistent. You can't max out every quality at once.

!!! success "What came next"
    Design becomes the art of **trade-offs**: choosing which quality wins in which part of the system, and saying out loud what you gave up.

## 3. Trade-offs

!!! question "Why needed?"
    There is no "best" architecture, only one that fits a given set of priorities. Interviewers at senior and staff level care less about the boxes you draw than about whether you can explain *why* you drew them and what each choice costs.

A **trade-off** is a decision where improving one quality makes another worse. The skill is not to avoid trade-offs (that's impossible) but to make them **on purpose**, in the places where the business can afford them.

### 3.1 The trade-offs that come up again and again

| Trade-off | You gain | You pay | PicShare example | Covered in |
|---|---|---|---|---|
| **Consistency vs availability** | Every reader sees the latest write | Some requests fail during a network split | Like counts may lag; payments must not | [Distributed Systems Basics](../index.md#distributed-basics) |
| **Latency vs consistency** | Fast reads from a nearby copy | Copy may be a few seconds stale | Feed reads from a cache or a replica | [Caching](../../storage/index.md#caching) |
| **Read speed vs write speed** | Precomputed feeds load instantly | Every upload fans out writes to followers | "Fan-out on write" vs "fan-out on read" | [Case Studies](../../case-studies/index.md#large-scale) |
| **Availability vs cost** | Survive a whole region failing | Pay for 2× infrastructure | Multi-region for the feed, single region for admin tools | [Reliability](../../layers/index.md#reliability) |
| **Simplicity vs flexibility** | One codebase, one deploy, easy to debug | Teams block each other as the system grows | Monolith now, split later | [Application Architecture](../../compute/index.md#application-architecture) |
| **Synchronous vs asynchronous** | Immediate, simple result | Coupling: one slow service slows everything | Make thumbnails in the background via a queue | [Messaging](../../network/index.md#messaging) |
| **Security vs convenience** | Stronger protection | More friction for users and engineers | MFA for admins, not for every like | [Security & Identity](../../layers/index.md#security) |
| **Time to market vs scalability** | Ship in weeks | Rework later | Managed services first, custom later | [Cost](../../layers/index.md#cost) |

Two famous results formalise the first two rows. The **CAP theorem** (conjectured by Brewer in 2000 and proved by Gilbert and Lynch in 2002 [8]) says that when the network splits (a **partition**), a replicated system must choose between consistency and availability. **PACELC** (Abadi, 2012 [9]) adds that *even with no partition*, there's a trade-off between latency and consistency. Both get a full post later. For now, remember: **when copies of data exist, freshness costs something.**

### 3.2 Worked trade-off: availability of a chain vs a team of replicas

!!! example "Worked example: series and parallel availability"
    **In series.** A PicShare request passes through a load balancer, an app server and a database, each 99.9% available. All three must work, so (assuming independent failures):

    \[
    A_{\text{series}} = 0.999 \times 0.999 \times 0.999 = 0.997 \;(99.7\%)
    \]

    Downtime = (1 − 0.997) × 8,760 hours ≈ **26 hours a year**, three times worse than any single part.

    **In parallel.** Two database replicas, each only 99% available, where either one can serve a read:

    \[
    A_{\text{parallel}} = 1 - (1 - 0.99)^2 = 1 - 0.0001 = 0.9999 \;(99.99\%)
    \]

    Two mediocre replicas beat one excellent server. **The trade-off:** double the hardware cost, plus the work of keeping the two copies in sync. That's the consistency problem from row 1 again.

<figure markdown="span">
  ![Diagram: three components in series give 99.7%; two replicas in parallel give 99.99%](img/availability-series-parallel.svg){ width="700" }
  <figcaption>Every part in series multiplies the downtime. Redundant parts in parallel divide it, as long as their failures are independent, which is the part that's hard in practice.</figcaption>
</figure>

??? note "Why each extra nine costs so much more"
    The Google SRE book notes that each extra step of reliability can cost far more than the last, "100x" in its words, and that users often can't tell the difference: someone on a phone that is only 99% reliable can't distinguish a 99.99% service from a 99.999% one [5]. It also measured typical ISP background error rates of 0.01% to 1%, so errors below that level disappear into the noise of the user's own connection.

    The lesson for design: **pick the availability target from business need, not ambition.** Five nines for a photo feed wastes money that could have bought features.

### 3.3 How to talk about a trade-off

In design reviews and interviews, a strong trade-off statement has four parts:

1. **The options:** "We could precompute each user's feed when a photo is uploaded, or build it when the feed is opened."
2. **The deciding requirement:** "Feed reads outnumber uploads about 250 to 1, and feed p99 must be under 300 ms."
3. **The choice and its cost:** "So we precompute. Uploads get slower and use more storage."
4. **The escape hatch:** "Celebrities with 50M followers would make uploads explode, so for them we merge their posts in at read time."

!!! failure "Drawback"
    Reasoning about every trade-off from scratch is slow, and the same problems (too many reads, a single point of failure, slow background work) appear in nearly every system. Reinventing the solution each time wastes effort and invites mistakes.

!!! success "What came next"
    Engineers collected the recurring answers into **architecture patterns** and standard **building blocks**, so a design becomes a composition of well-understood parts.

## 4. Architecture patterns and building blocks

!!! question "Why needed?"
    A shared toolbox lets you design quickly and lets others understand your design instantly. When you say "put a cache in front of the database", everyone knows the benefit (fast reads) and the risk (stale data).

### 4.1 Architecture patterns: the overall shape

An **architecture pattern** (or *style*) is a proven overall structure for a whole system. The main ones you'll meet in this blog:

| Pattern | Idea | Good for | Watch out for |
|---|---|---|---|
| **Client–server** | Clients send requests; servers own data and logic | Almost every web and mobile app | Server becomes the bottleneck |
| **Layered (n-tier)** | Presentation → business logic → data, each layer calls only the one below | Clear separation; classic enterprise apps | Changes can ripple through every layer |
| **Monolith** | One deployable unit with all features | Small teams, early products | Teams block each other as it grows |
| **Microservices** | Many small services, each owning its data, deployed independently | Many teams, parts that scale differently | Network calls, distributed data, operational load |
| **Event-driven** | Services react to events on a broker instead of calling each other | Decoupling, spikes, audit trails | Harder to trace and debug; eventual consistency |

These get full posts in [Application Architecture](../../compute/index.md#application-architecture). A key insight for now: **they're trade-offs too**. Microservices trade simplicity for team independence. They aren't "more advanced" than monoliths, just suited to a different set of constraints.

### 4.2 Building blocks: the standard parts

Most large web systems are assembled from the same dozen components, and each one belongs to one of three **pillars**: **compute** (where code runs), **storage** (where data lives) and **network** (how requests and messages travel). Reliability, security, observability and delivery are **layers** that wrap around all three. Here's PicShare at 10M users, built from these parts:

<figure markdown="span">
  ![Reference architecture for PicShare: users, DNS, CDN, load balancer, stateless app servers, cache, database with replicas, message queue, workers and object storage](img/reference-architecture.svg){ width="760" }
  <figcaption>A reference web architecture. Every box solves one problem from the table at the start of this post, and each box has its own chapter in one of the three pillars.</figcaption>
</figure>

| Building block | Problem it solves for PicShare | Pillar › Chapter |
|---|---|---|
| **DNS** | Turns `picshare.com` into server addresses, and can route users to the nearest region | Network › [Networking Basics](../../network/index.md#networking) |
| **CDN** | Serves images from a location near each user, fixing the 400 ms wait in Europe | Network › [Traffic Management](../../network/index.md#traffic) |
| **Load balancer** | Spreads requests over many app servers; removes a failed one | Network › [Traffic Management](../../network/index.md#traffic) |
| **Stateless app servers** | Any server can handle any request, so you scale by adding servers | Compute › [Scaling Compute](../../compute/index.md#scaling-compute) |
| **Cache** | Serves hot feeds from memory instead of the database | Storage › [Caching](../../storage/index.md#caching) |
| **Database + replicas** | Stores users, follows and likes durably; replicas take read load and survive failures | Storage › [Databases](../../storage/index.md#databases), [Distributing Data](../../storage/index.md#distributed-data) |
| **Object storage** | Stores billions of photo files cheaply and durably (instead of a server's disk) | Storage › [Files, Objects & Search](../../storage/index.md#files-search) |
| **Message queue + workers** | Makes thumbnails and fans out feed updates in the background | Network › [Messaging](../../network/index.md#messaging) |

Compare this with the failure table at the top of the post. Every failure now has a box that answers it: the CDN fixes slow images abroad, replicas and object storage stop data loss, stateless servers behind a load balancer survive restarts, and the cache takes the 8 pm load off the database.

!!! example "Worked example: does PicShare need all this?"
    Rough numbers for 10M daily active users decide which boxes are justified (the [next post](../index.md#thinking) shows how to make these estimates):

    | Quantity | Working | Result |
    |---|---|---|
    | Feed reads per second (average) | 10M users × 50 photos viewed ÷ 86,400 s | ≈ **5,800 /s** |
    | Feed reads at peak (3× average) | 5,800 × 3 | ≈ **17,000 /s** |
    | Uploads per second | 10M × 0.2 uploads ÷ 86,400 s | ≈ **23 /s** |
    | Read : write ratio | 5,800 ÷ 23 | ≈ **250 : 1** |
    | New photo storage per day | 2M photos × 2 MB | **4 TB/day** ≈ 1.5 PB/year |

    A 250:1 read-heavy load justifies a cache and read replicas. 1.5 PB a year rules out storing photos on app servers' disks and points to object storage. Only 23 uploads a second means the write path can stay simple. **The numbers tell you which boxes to draw, and which to leave out.**

!!! failure "Drawback"
    Building blocks tell you *what* you could use, but not *how many* or *whether at all*. Without numbers, a design either over-builds (a Kafka cluster for 23 events a second) or under-builds (one database for 17,000 reads a second).

!!! success "What came next"
    **Back-of-the-envelope estimation** turns requirements into numbers such as requests per second, storage and bandwidth, so you can size each block and justify each trade-off. It's the next post in this chapter, followed by latency and bottlenecks, and then a **45-minute framework** for running the whole conversation in an interview.

## Trade-offs at a glance

A one-screen summary of the ideas in this post, for revision:

| Concept | One-line definition | Key number or rule | Common mistake |
|---|---|---|---|
| Functional requirement | What the system does | 3–5 in scope, rest out of scope | Designing before agreeing on scope |
| Non-functional requirement | How well it does it | Write as a scenario with a response measure | "It should be fast and scalable" |
| Constraint | What you can't change | Budget, team, time, law, existing systems | Ignoring the team's size and skills |
| Latency percentile | Value that X% of requests beat | Target p99 (or p99.9), not the mean | Reporting averages |
| Tail amplification | Fan-out makes rare slowness common | 1 − 0.99¹⁰⁰ ≈ 63% | Measuring one server, not the user request |
| Availability | Share of time or requests that succeed | 99.9% ≈ 8.8 h/yr; 99.99% ≈ 53 min/yr | Picking five nines by default |
| Series vs parallel | Chains multiply failure; replicas divide it | 0.999³ = 99.7%; 1 − 0.01² = 99.99% | Assuming replica failures are independent |
| Trade-off | Gaining one quality costs another | State options, driver, choice, cost | Presenting a choice with no downside |

## Interview questions

??? question "Q1. What's the difference between functional and non-functional requirements? Give an example of each for a URL shortener."
    **Functional** requirements describe behaviour: "given a long URL, return a short one" and "visiting the short URL redirects to the long one". **Non-functional** requirements describe qualities: "redirects complete in under 50 ms at p99", "99.99% availability for redirects", "short links never collide and are never lost". The non-functional ones drive the design: a 100:1 read/write ratio and a 50 ms redirect target push you towards caching and read replicas, while "never collide" drives the choice of ID generation scheme.

??? question "Q2. Why is the average a poor measure of latency? What would you use instead?"
    The average mixes fast and slow requests into a number that may describe no real request, and a few extreme values pull it far from the typical case. In the 20-request example in this post, the mean was 327 ms while the median was 110 ms and the p95 was 1,500 ms. Use **percentiles**: p50 for the typical user and p99 or p99.9 for the tail. The tail matters because fan-out amplifies it. With 100 backend calls per page and a 1% slow rate each, 63% of page loads are slow.

??? question "Q3. Your service depends on three downstream services, each 99.95% available. What's the best availability you can promise, and what would you do about it?"
    If all three are required on every request and fail independently: 0.9995³ ≈ 0.9985, so **99.85%**, about 13 hours of downtime a year. You can't promise more than your dependencies give you. Options: (1) make some calls optional, with graceful degradation (show the page without recommendations); (2) cache dependency responses so a short outage doesn't fail requests; (3) call redundant copies of a dependency in parallel; (4) move non-critical work to an asynchronous queue so it's off the request path.

??? question "Q4. A product manager asks for 99.999% availability for an internal reporting dashboard. How do you respond?"
    Translate it into cost and downtime: five nines allows about **5 minutes of downtime a year**, which needs multi-region redundancy, automated failover, and very careful deployments, at many times the cost of three nines. Then ask what the business actually loses when the dashboard is down for an hour. For an internal report, usually very little. Propose 99.5% to 99.9% (about 9 to 44 hours a year) and spend the difference on features. Cite the SRE principle that each extra nine costs far more and users often can't perceive it.

??? question "Q5. Write a quality attribute scenario for the scalability of a checkout service."
    Source: shoppers. Stimulus: traffic rises to 10× normal during a flash sale. Artifact: checkout service. Environment: normal operation, with autoscaling enabled. Response: the service adds capacity and keeps processing orders. Response measure: **p99 checkout latency stays under 800 ms and fewer than 0.1% of orders fail, with new capacity online within 3 minutes of the spike starting.** The measure is what makes it testable with a load test.

??? question "Q6. What is a trade-off you'd make in designing a social media feed, and how would you justify it?"
    Precompute feeds on write ("fan-out on write") instead of building them on read. **Driver:** reads outnumber writes about 250:1 and feed p99 must be under 300 ms. **Cost:** each upload writes to every follower's feed, which uses more storage and makes uploads slower, and feeds are eventually consistent (a new photo may take seconds to appear). **Escape hatch:** for accounts with millions of followers, skip the fan-out and merge their posts in at read time (a hybrid model).

??? question "Q7. How do constraints differ from non-functional requirements? Why do they matter in a design interview?"
    Non-functional requirements are qualities you aim for and can trade against each other. Constraints are fixed limits you must work within: budget, team size and skills, deadline, regulation, existing systems. They matter because they eliminate options early. For example, "EU data must stay in the EU" forces regional data partitioning, and "a team of four" argues against operating fifteen microservices and a self-hosted Kafka cluster. Asking about constraints shows the seniority interviewers look for.

??? question "Q8. Two replicas, each 99% available, serve reads. What's the combined availability, and why might the real figure be lower?"
    In theory, 1 − (0.01 × 0.01) = **99.99%**. In practice, replica failures are often **correlated**: both run the same software (a bad deploy breaks both), sit in the same data centre (a power or network failure hits both), or depend on the same database primary. The real figure can be much closer to 99%. That's why designs spread replicas across failure domains (racks, availability zones, regions) and roll out changes to one replica at a time.

??? question "Q9. Which of these is an architecture pattern and which is a building block: microservices, load balancer, event-driven architecture, cache?"
    **Patterns** (the overall shape of the system): microservices, event-driven architecture. **Building blocks** (individual components you place in a design): load balancer, cache. A pattern decides how the system is divided and how its parts communicate. Building blocks are the parts you assemble within any pattern. You can use a cache in a monolith or in microservices.

## Further learning

<a class="video-card" href="https://www.youtube.com/watch?v=i7twT3x5yv8">
  <img src="https://img.youtube.com/vi/i7twT3x5yv8/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">System Design Interview: A Step-By-Step Guide</span>
    <span class="video-card__meta">ByteByteGo · YouTube</span>
    <span class="video-card__text">A short walk through the interview flow, starting with clarifying functional and non-functional requirements, as in sections 1 and 2 here.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=m8Icp_Cid5o">
  <img src="https://img.youtube.com/vi/m8Icp_Cid5o/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">System Design for Beginners Course</span>
    <span class="video-card__meta">freeCodeCamp.org (Gaurav Sen) · YouTube</span>
    <span class="video-card__text">A 1.5-hour beginner course that designs a live-streaming app end to end, a good second running example after PicShare.</span>
  </span>
</a>

## References

1. M. Kleppmann and C. Riccomini, *Designing Data-Intensive Applications*, 2nd ed., O'Reilly, 2026. Ch. 1 "Trade-Offs in Data Systems Architecture" and ch. 2 "Defining Nonfunctional Requirements". [oreilly.com](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781098119058/ch02.html)
2. L. Bass, P. Clements and R. Kazman, *Software Architecture in Practice*, 4th ed., Addison-Wesley, 2021. Ch. 3 "Understanding Quality Attributes" (quality attribute scenarios). [pearson.com](https://www.pearson.com/en-us/subject-catalog/p/software-architecture-in-practice/P200000000111/9780137468218)
3. ISO/IEC 25010:2023, *Systems and software engineering: Systems and software Quality Requirements and Evaluation (SQuaRE): Product quality model*. [iso.org](https://www.iso.org/standard/78176.html)
4. Amazon Web Services, "AWS Well-Architected Framework: Definitions". [docs.aws.amazon.com](https://docs.aws.amazon.com/wellarchitected/latest/framework/definitions.html)
5. B. Beyer, C. Jones, J. Petoff and N. R. Murphy (eds.), *Site Reliability Engineering*, O'Reilly, 2016. Ch. 3 "Embracing Risk". [sre.google](https://sre.google/sre-book/embracing-risk/)
6. J. Dean and L. A. Barroso, "The Tail at Scale", *Communications of the ACM* 56(2), 2013. [research.google](https://research.google/pubs/pub40801/)
7. *Site Reliability Engineering*, Appendix A "Availability Table". [sre.google](https://sre.google/sre-book/availability-table/)
8. S. Gilbert and N. Lynch, "Brewer's Conjecture and the Feasibility of Consistent, Available, Partition-Tolerant Web Services", *ACM SIGACT News* 33(2), 2002.
9. D. Abadi, "Consistency Tradeoffs in Modern Distributed Database System Design: CAP is Only Part of the Story", *IEEE Computer* 45(2), 2012.
