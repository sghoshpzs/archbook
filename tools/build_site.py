"""Single source of truth for Archbook's six learning paths.

Edit PATHS below, then run:   python tools/build_site.py

Regenerates:
  * the `nav:` block in mkdocs.yml (between "# >>> nav" and "# <<< nav")
  * docs/index.md                         home: the six paths
  * docs/<path>/index.md                  path page: chapters and posts
  * `title` / `status` front matter of every written post

Rules
  * Paths follow the shape of a system: Fundamentals -> three pillars (Compute, Storage,
    Network & Communication) -> Add-on Layers that wrap all three -> Case Studies.
  * Inside a chapter, topics are ordered by how the ideas EVOLVED (each one fixes the previous one's limit).
  * Every topic is written ONCE. Other posts link to it instead of repeating it.
  * status: "deep" = in-depth · "basic" = early version · None = planned (no file yet)
  * limit: the drawback of this topic that the NEXT topic fixes (labels the arrows).
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

STATUS_LABEL = {"deep": "In-depth", "basic": "Early version", None: "Planned"}


def T(slug, title, status=None, limit=None):
    return (slug, title, status, limit)


PATHS = [
    {
        "key": "fundamentals", "title": "Fundamentals", "icon": "◇",
        "tagline": "How to think about a design, size it with numbers, and the rules that apply once one machine becomes many.",
        "seo_title": "System Design Fundamentals: Requirements, Estimation & Trade-offs",
        "seo_desc": "System design fundamentals for interviews: how to think about a design, size it with numbers, and the rules that apply once one machine becomes many.",
        "chapters": [
            {"key": "thinking", "title": "Thinking in Systems",
             "why": "Before drawing boxes, know what the system must do, how big it is, and which trade-offs matter.",
             "topics": [
                 T("what-is-system-design", "What is System Design? Requirements, Quality Attributes & Trade-offs", "deep", "We know what to build, but not how big it is"),
                 T("estimation", "Back-of-the-Envelope Estimation: QPS, Storage & Bandwidth", None, "Averages hide where time is actually spent"),
                 T("latency-throughput", "Latency, Throughput & Finding Bottlenecks", None, "Numbers are known; need a repeatable way to run the design"),
                 T("interview-framework", "The System Design Interview: A 45-Minute Framework"),
             ]},
            {"key": "distributed-basics", "title": "Distributed Systems Basics",
             "why": "Every pillar below is spread over many machines. Networks drop messages, clocks drift and nodes die.",
             "topics": [
                 T("why-distributed", "Why Distributed? Partial Failure & the Eight Fallacies", None, "Copies of data can disagree"),
                 T("cap-pacelc", "CAP, PACELC & Consistency Models", None, "Ordering events needs a notion of time"),
                 T("clocks-ordering", "Time, Clocks & Ordering: Lamport & Vector Clocks", None, "Nodes must agree on one value or leader"),
                 T("consensus", "Consensus: Raft, Paxos & Leader Election"),
             ]},
        ],
    },
    {
        "key": "compute", "title": "Pillar 1: Compute", "icon": "▣",
        "tagline": "Where code runs and how it is split up: architecture styles, scaling, platforms and data processing.",
        "seo_title": "Compute in System Design: Architecture, Scaling & Platforms",
        "seo_desc": "Compute for system design interviews: where code runs and how it is split up, from architecture styles and scaling to platforms and data processing.",
        "chapters": [
            {"key": "application-architecture", "title": "Application Architecture",
             "why": "How code is split into deployable parts decides how teams and systems scale.",
             "topics": [
                 T("monoliths", "Monoliths & Modular Monoliths", None, "One codebase, one deploy: many teams block each other"),
                 T("soa", "Service-Oriented Architecture (SOA) & the ESB", None, "The central bus becomes a bottleneck"),
                 T("microservices", "Microservices: Boundaries, Communication & Data Ownership", None, "Synchronous calls couple services tightly"),
                 T("event-driven-architecture", "Event-Driven Architecture, Event Sourcing & CQRS"),
             ]},
            {"key": "scaling-compute", "title": "Scaling Compute",
             "why": "Traffic grows and swings. Compute must grow with it without a rewrite.",
             "topics": [
                 T("vertical-horizontal-scaling", "Vertical vs Horizontal Scaling & Stateless Services", None, "Load changes faster than people can add servers"),
                 T("autoscaling", "Autoscaling & Load Patterns", None, "How many servers do we actually need?"),
                 T("capacity-planning", "Capacity Planning & Resource Estimation"),
             ]},
            {"key": "platforms", "title": "Compute Platforms",
             "why": "The same code can run on a VM, in a container or as a function. Each changes cost, speed and operations.",
             "topics": [
                 T("compute-options", "Compute Options: Bare Metal, VMs, Containers & Serverless", None, "Containers are light, but thousands need managing"),
                 T("containers", "Containers & Docker", None, "Need scheduling, healing and scaling across machines"),
                 T("kubernetes", "Kubernetes Architecture", None, "Legacy VMs still need a separate virtualization stack"),
                 T("openshift-virtualization", "OpenShift Virtualization: VMs on Kubernetes with KubeVirt", "deep"),
             ]},
            {"key": "data-processing", "title": "Data Processing",
             "why": "Analytics, feeds and recommendations need data crunched in bulk or as it arrives.",
             "topics": [
                 T("batch-processing", "Batch Processing: MapReduce & Spark", None, "Results arrive hours late"),
                 T("stream-processing", "Stream Processing: Windows, Exactly-Once, Lambda & Kappa"),
             ]},
        ],
    },
    {
        "key": "storage", "title": "Pillar 2: Storage", "icon": "▤",
        "tagline": "Where data lives: databases, replication and sharding, caches, files and search.",
        "seo_title": "Storage in System Design: Databases, Sharding, Caches & Files",
        "seo_desc": "Storage for system design interviews: databases, replication and sharding, caches, files and search, ordered by how each idea fixed the previous one.",
        "chapters": [
            {"key": "databases", "title": "Databases",
             "why": "Data outlives code. Choosing how to store it is the hardest decision to undo.",
             "topics": [
                 T("relational-databases", "Relational Databases, SQL, ACID & Isolation Levels", None, "Lookups slow down as tables grow"),
                 T("indexing", "Indexing: B-Trees, LSM-Trees & Query Plans", None, "Rigid schema; joins get expensive at scale"),
                 T("nosql", "NoSQL: Key-Value, Document, Wide-Column & Graph"),
             ]},
            {"key": "distributed-data", "title": "Distributing Data",
             "why": "One machine can't hold all the data or survive its own failure.",
             "topics": [
                 T("replication", "Replication: Leader-Follower, Multi-Leader & Leaderless", None, "Every copy still holds all the data"),
                 T("partitioning-sharding", "Partitioning & Sharding", None, "Adding a shard moves almost all the data"),
                 T("consistent-hashing", "Consistent Hashing", None, "Keys are spread out, but IDs must stay unique"),
                 T("unique-ids", "Unique ID Generation: UUID, Snowflake & Ticket Servers", None, "One operation now spans several nodes"),
                 T("distributed-transactions", "Distributed Transactions: 2PC, Sagas & the Outbox Pattern"),
             ]},
            {"key": "caching", "title": "Caching",
             "why": "The fastest read is the one that never reaches the database.",
             "topics": [
                 T("caching-strategies", "Caching: Patterns, Eviction & Redis", None, "Cached data goes stale"),
                 T("cache-invalidation", "Cache Invalidation & Consistency"),
             ]},
            {"key": "files-search", "title": "Files, Objects & Search",
             "why": "Not all data fits in rows: disks, shared folders, images, videos and free text need their own stores.",
             "topics": [
                 T("block-file-storage", "Block & File Storage: DAS, SAN, NAS, iSCSI, NFS & SMB", "deep", "Shared file systems don't scale to billions of files over the internet"),
                 T("object-storage", "Object Storage: S3 and How It Scales", None, "Stores blobs, but can't search inside text"),
                 T("search-indexes", "Search: Inverted Indexes & Elasticsearch"),
             ]},
        ],
    },
    {
        "key": "network", "title": "Pillar 3: Network & Communication", "icon": "⇄",
        "tagline": "How requests and messages travel: protocols, traffic management, APIs and queues.",
        "seo_title": "Networking in System Design: Protocols, APIs & Queues",
        "seo_desc": "Networking for system design interviews: how requests and messages travel, from protocols and traffic management to APIs and message queues.",
        "chapters": [
            {"key": "networking", "title": "Networking Basics",
             "why": "Every design is machines talking over a network. Know what happens between a click and a response.",
             "topics": [
                 T("url-to-response", "From URL to Response: Layers, IP, TCP, UDP & DNS", "deep", "Plain-text requests that anyone on the path can read or change"),
                 T("http-tls", "HTTP/1.1, HTTP/2, HTTP/3, TLS & mTLS", "deep", "Explains the protocols, not the boxes packets cross"),
                 T("network-devices", "Network Devices: Switches, Bridges, Routers & VLANs (with Linux)", "deep", "Physical boxes; containers on one host need virtual networks"),
                 T("container-networking", "Container Networking: Namespaces, veth, Bridges, VXLAN & CNI", "deep", "Cloud tenants need isolated networks on shared hardware"),
                 T("cloud-networking", "Cloud Networking: VPCs, Subnets & Private Connectivity", "deep"),
            ]},
            {"key": "traffic", "title": "Traffic Management",
             "why": "Spread load, keep it close to users, and protect services from too much of it.",
             "topics": [
                 T("proxies-load-balancers", "Proxies, Reverse Proxies & Load Balancers (L4 vs L7)", None, "Users far away still wait on distance"),
                 T("cdn", "Content Delivery Networks (CDN)", None, "Many services means many entry points to secure"),
                 T("api-gateways", "API Gateways & Service Mesh", None, "One noisy client can still overload everyone"),
                 T("rate-limiting", "Rate Limiting: Token Bucket, Leaky Bucket & Sliding Window"),
             ]},
            {"key": "apis", "title": "API Design",
             "why": "Services are only as usable as the contracts between them.",
             "topics": [
                 T("api-styles", "API Styles: REST, gRPC, GraphQL & WebSockets", None, "Retries, big lists and new versions break naive APIs"),
                 T("api-design-practices", "API Design in Practice: Idempotency, Pagination, Versioning & Errors"),
             ]},
            {"key": "messaging", "title": "Messaging & Asynchronous Communication",
             "why": "Not every task must finish before the user gets a reply. Queues decouple and absorb spikes.",
             "topics": [
                 T("message-queues", "Message Queues & RabbitMQ", None, "Messages vanish once read; can't replay history"),
                 T("event-streams-kafka", "Event Streams & Kafka", None, "Failures cause duplicates and lost or poison messages"),
                 T("delivery-retries-dlq", "Delivery Guarantees, Retries & Dead-Letter Queues"),
             ]},
        ],
    },
    {
        "key": "layers", "title": "Add-on Layers", "icon": "≋",
        "tagline": "Concerns that wrap around all three pillars: reliability, security, observability, delivery, cost and governance.",
        "seo_title": "Security, Reliability & Observability in System Design",
        "seo_desc": "The concerns that wrap around every system design: reliability, security, observability, delivery, cost and governance, explained for interviews.",
        "chapters": [
            {"key": "reliability", "title": "Reliability & Resilience",
             "why": "Everything fails eventually. Design so users barely notice.",
             "topics": [
                 T("redundancy-failover", "Redundancy, Failover & Fault Tolerance", None, "One slow dependency still drags everything down"),
                 T("resilience-patterns", "Timeouts, Retries, Circuit Breakers & Bulkheads", None, "A whole region can go down"),
                 T("disaster-recovery", "Disaster Recovery: RPO, RTO & Multi-Region", None, "Some overloads can't be avoided, only managed"),
                 T("graceful-degradation", "Graceful Degradation & Load Shedding"),
             ]},
            {"key": "security", "title": "Security & Identity",
             "why": "Every request must answer: who are you, can you prove it, and what may you do?",
             "topics": [
                 T("identity-authentication", "Identity & Authentication: LDAP, SAML, OIDC & Kerberos", "deep", "Logged in, but what are you allowed to do?"),
                 T("authorization", "Authorization: OAuth 2.0, JWT, RBAC & ABAC", "deep", "Data and secrets still travel and sit exposed"),
                 T("encryption-secrets", "Encryption, TLS/mTLS & Secrets Management", None, "Trusting anything inside the network is still risky"),
                 T("zero-trust", "Zero Trust Architecture"),
             ]},
            {"key": "observability", "title": "Observability & Operations",
             "why": "You can't fix what you can't see.",
             "topics": [
                 T("logs-metrics-traces", "Logs, Metrics & Distributed Traces", None, "Lots of data, but what counts as healthy?"),
                 T("sli-slo-sla", "SLIs, SLOs, SLAs & Error Budgets", None, "Breaches must reach a human, fast"),
                 T("alerting-incidents", "Alerting, On-Call & Incident Management"),
             ]},
            {"key": "delivery", "title": "Deployment & Delivery",
             "why": "Shipping safely and often is an architecture choice, not an afterthought.",
             "topics": [
                 T("ci-cd", "CI/CD Pipelines", None, "Infrastructure is still built by hand"),
                 T("infrastructure-as-code", "Infrastructure as Code, Multi-Cloud & Hybrid Cloud", None, "What runs drifts from what's in git"),
                 T("gitops", "GitOps: Argo CD & Flux", None, "Every release still risks all users at once"),
                 T("deployment-strategies", "Rolling, Blue-Green & Canary Deployments, Feature Flags & Rollback"),
             ]},
            {"key": "cost", "title": "Cost & Resource Optimization",
             "why": "In the cloud every design decision shows up on a bill.",
             "topics": [
                 T("finops-cost-modelling", "FinOps & Cloud Cost Modelling", None, "Bill is understood; now cut the waste"),
                 T("rightsizing", "Utilization, Rightsizing & Capacity Efficiency"),
             ]},
            {"key": "governance", "title": "Architecture Governance",
             "why": "Many teams, many choices. Record why, agree on standards, and align with the business.",
             "topics": [
                 T("cloud-design-patterns", "Cloud Design Patterns: Sidecar, Ambassador, Strangler Fig & More", None, "Many options; need to record why one was chosen"),
                 T("adrs-c4", "Architecture Decisions & Documentation: ADRs and the C4 Model", None, "Each team decides alone; need shared standards"),
                 T("standards-reviews", "Architecture Standards, Reviews & Governance", None, "Needs a method that spans the whole enterprise"),
                 T("togaf", "Enterprise Architecture & TOGAF"),
             ]},
        ],
    },
    {
        "key": "case-studies", "title": "Case Studies", "icon": "✦",
        "tagline": "Classic interview problems, designed end to end with the pillars and layers from the other paths.",
        "seo_title": "System Design Interview Case Studies",
        "seo_desc": "Classic system design interview problems, designed end to end using the same compute, storage, network and security building blocks as the other posts.",
        "chapters": [
            {"key": "warm-up", "title": "Warm-up Designs",
             "why": "Small systems that exercise one or two building blocks each.",
             "topics": [
                 T("url-shortener", "Design a URL Shortener"),
                 T("distributed-rate-limiter", "Design a Distributed Rate Limiter"),
                 T("key-value-store", "Design a Key-Value Store"),
                 T("notification-system", "Design a Notification System"),
             ]},
            {"key": "large-scale", "title": "Large-Scale Products",
             "why": "Full products where every trade-off from the other paths shows up at once.",
             "topics": [
                 T("news-feed", "Design a News Feed"),
                 T("chat-system", "Design a Chat System"),
                 T("video-streaming", "Design a Video Streaming Platform"),
                 T("payment-system", "Design a Payment System"),
             ]},
        ],
    },
]

# ----------------------------------------------------------------------------------------------
def all_topics():
    for pi, p in enumerate(PATHS, 1):
        for ci, ch in enumerate(p["chapters"], 1):
            for slug, title, status, limit in ch["topics"]:
                yield p, pi, ch, ci, slug, title, status, limit


def pill(status):
    return f'<span class="pill pill--{status or "planned"}">{STATUS_LABEL[status]}</span>'


def post_list(items, base):
    """items: (slug, title, status). base: relative path prefix to the chapter folder."""
    out = ['<div class="post-list">']
    for slug, title, status in items:
        t = html.escape(title)
        if status:
            out.append(f'<a class="post-item" href="{base}{slug}/"><span class="post-item__title">{t}</span>{pill(status)}</a>')
        else:
            out.append(f'<div class="post-item post-item--planned"><span class="post-item__title">{t}</span>{pill(None)}</div>')
    out.append("</div>")
    return "\n".join(out)


def progress(topics):
    w = sum(1 for t in topics if t[2])
    return w, len(topics)


# ----------------------------------------------------------------------------------------------
def write_path_pages():
    for pi, p in enumerate(PATHS, 1):
        d = DOCS / p["key"]
        d.mkdir(exist_ok=True)
        topics = [t for ch in p["chapters"] for t in ch["topics"]]
        w, n = progress(topics)
        out = [f'---\ntitle: "{p["title"]}"\nkind: path\nseo_title: "{p["seo_title"]}"\ndescription: "{p["seo_desc"]}"\n---\n',
               f'<p class="lead">{html.escape(p["tagline"])}</p>\n',
               f'<div class="path-progress"><div class="path-progress__bar" style="width:{100*w/n:.0f}%"></div></div>',
               f'<p class="path-progress__label">{w} of {n} posts written</p>\n',
               ""]
        for ci, ch in enumerate(p["chapters"], 1):
            out.append(f'## {ci}. {ch["title"]} {{#{ch["key"]}}}\n')
            out.append(f'{ch["why"]}\n')
            out.append(post_list([(s, t, st) for s, t, st, _ in ch["topics"]], f'{ch["key"]}/'))
            out.append("")
        (d / "index.md").write_text("\n".join(out), encoding="utf-8")


def write_home():
    out = ['---\ntitle: "Archbook"\nkind: home\ndescription: "System design and architecture notes for senior and staff engineering interviews: compute, storage, network, security and more, with diagrams and Q&A."\n---\n',
           '<p class="lead">System design and architecture notes for senior and staff engineering interviews, '
           "organised like a system itself: fundamentals first, then the three pillars every system stands on (compute, storage and network), then the add-on layers that wrap around them. Every post answers four questions: "
           "<b>why</b> it's needed, <b>how</b> it works, <b>where it fails</b>, and <b>what came next</b>.</p>\n",
           '<div class="path-grid">']
    for pi, p in enumerate(PATHS, 1):
        topics = [t for ch in p["chapters"] for t in ch["topics"]]
        w, n = progress(topics)
        out.append(
            f'<a class="path-card" href="{p["key"]}/">'
            f'<span class="path-card__num">Path {pi}</span>'
            f'<span class="path-card__title">{html.escape(p["title"])}</span>'
            f'<span class="path-card__text">{html.escape(p["tagline"])}</span>'
            f'<span class="path-card__meta">{len(p["chapters"])} chapters · {w}/{n} posts written</span>'
            f'<span class="path-progress"><span class="path-progress__bar" style="width:{100*w/n:.0f}%"></span></span>'
            f"</a>")
    out += ["</div>\n", "## How the paths connect\n",
            "```mermaid", "flowchart TD",
            '    F["Fundamentals<br/>requirements · estimation · distributed basics"]',
            '    subgraph P["The three pillars"]',
            '        C["Compute<br/>architecture styles · scaling · containers"]',
            '        S["Storage<br/>databases · sharding · caching"]',
            '        N["Network<br/>protocols · load balancing · APIs · queues"]',
            '    end',
            '    L["Add-on layers<br/>reliability · security · observability · delivery · cost · governance"]',
            '    X["Case Studies<br/>URL shortener · chat · feed · payments"]',
            "    style P fill:transparent",
            "    F --> C", "    F --> S", "    F --> N", "    C --> L", "    S --> L", "    N --> L", "    L --> X",
            '    click F "fundamentals/"', '    click C "compute/"', '    click S "storage/"', '    click N "network/"',
            '    click L "layers/"', '    click X "case-studies/"',
            "```", "",
            "New to system design? Read the paths in order. Preparing for an interview next week? "
            "Start with the [interview framework](fundamentals/index.md#thinking), then jump to the case studies.", ""]
    (DOCS / "index.md").write_text("\n".join(out), encoding="utf-8")


def update_posts():
    for p, pi, ch, ci, slug, title, status, limit in all_topics():
        f = DOCS / p["key"] / ch["key"] / f"{slug}.md"
        if not status:
            continue
        if not f.exists():
            raise SystemExit(f"Missing file for written topic: {f}")
        s = f.read_text(encoding="utf-8")
        body = re.sub(r"\A---\n.*?\n---\n\n?", "", s, flags=re.S)
        fm = re.match(r"\A---\n(.*?)\n---\n", s, flags=re.S)
        extra = "".join(l + "\n" for l in fm.group(1).splitlines()
                        if not l.startswith(("title:", "status:"))) if fm else ""
        if "description:" not in extra:
            print(f"Note: no description (search snippet) in {f.relative_to(ROOT)}")
        f.write_text(f'---\ntitle: "{title.replace(chr(34), chr(92) + chr(34))}"\nstatus: {status}\n{extra}---\n\n{body}', encoding="utf-8")


def write_nav():
    lines = ["nav:", "  - Home: index.md"]
    for pi, p in enumerate(PATHS, 1):
        lines.append(f'  - "{p["title"]}":')
        lines.append(f'      - {p["key"]}/index.md')
        for ci, ch in enumerate(p["chapters"], 1):
            written = [(slug, title) for slug, title, status, _ in ch["topics"] if status]
            if not written:
                continue                                  # chapters with no posts yet stay off the menu
            lines.append(f'      - "{ci}. {ch["title"].split(":")[0]}":')
            for slug, title in written:
                lines.append(f'          - "{title}": {p["key"]}/{ch["key"]}/{slug}.md')
    cfg = ROOT / "mkdocs.yml"
    s = cfg.read_text(encoding="utf-8")
    s = re.sub(r"# >>> nav\n.*?# <<< nav\n", "# >>> nav\n" + "\n".join(lines) + "\n# <<< nav\n", s, flags=re.S)
    cfg.write_text(s, encoding="utf-8")


def check_unique():
    seen = set()
    for p, pi, ch, ci, slug, *_ in all_topics():
        key = (p["key"], ch["key"], slug)
        if key in seen:
            raise SystemExit(f"Duplicate topic: {'/'.join(key)}")
        seen.add(key)


if __name__ == "__main__":
    check_unique()
    update_posts()
    write_path_pages()
    write_home()
    write_nav()
    tops = list(all_topics())
    print(f"{len(PATHS)} paths, {sum(len(p['chapters']) for p in PATHS)} chapters, "
          f"{len(tops)} topics, {sum(1 for t in tops if t[6])} written")
