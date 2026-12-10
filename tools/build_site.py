"""Single source of truth for Archbook's five learning paths.

Edit PATHS below, then run:   python tools/build_site.py

Regenerates:
  * the `nav:` block in mkdocs.yml (between "# >>> nav" and "# <<< nav")
  * docs/index.md                         home: the five paths
  * docs/<path>/index.md                  path page: chapters and posts
  * `title` / `status` front matter of every written post

Rules
  * Paths go from basics to whole systems: Foundations -> Building Blocks -> Distributed Systems
    -> Architecture & Patterns -> Case Studies.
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
        "key": "foundations", "title": "Foundations", "icon": "◇",
        "tagline": "How to think about a design, size it with rough numbers, and how requests travel between machines.",
        "chapters": [
            {"key": "thinking", "title": "Thinking in Systems",
             "why": "Before drawing boxes, know what the system must do, how big it is, and which trade-offs matter.",
             "topics": [
                 T("what-is-system-design", "What is System Design? Requirements, Quality Attributes & Trade-offs", "deep", "We know what to build, but not how big it is"),
                 T("estimation", "Back-of-the-Envelope Estimation: QPS, Storage & Bandwidth", None, "Numbers are known; need a repeatable way to run the design"),
                 T("interview-framework", "The System Design Interview: A 45-Minute Framework"),
             ]},
            {"key": "networking", "title": "Networking & Communication",
             "why": "Every design is machines talking over a network. Know what happens between a click and a response.",
             "topics": [
                 T("url-to-response", "From URL to Response: IP, TCP, UDP & DNS", None, "Raw bytes; need a shared language for requests"),
                 T("http-tls", "HTTP/1.1, HTTP/2, HTTP/3 & TLS", None, "One server can't take all the traffic"),
                 T("proxies-load-balancers", "Proxies, Reverse Proxies & Load Balancers (L4 vs L7)", None, "Many services means many entry points to secure"),
                 T("api-gateways", "API Gateways"),
             ]},
            {"key": "apis", "title": "API Design",
             "why": "Services are only as usable as the contracts between them.",
             "topics": [
                 T("api-styles", "API Styles: REST, gRPC, GraphQL & WebSockets", None, "Retries, big lists and new versions break naive APIs"),
                 T("api-design-practices", "API Design in Practice: Idempotency, Pagination, Versioning & Errors"),
             ]},
        ],
    },
    {
        "key": "building-blocks", "title": "Building Blocks", "icon": "▦",
        "tagline": "The standard parts every design is assembled from: databases, storage, caches, queues and common components.",
        "chapters": [
            {"key": "databases", "title": "Databases & Data Management",
             "why": "Data outlives code. Choosing how to store it is the hardest decision to undo.",
             "topics": [
                 T("relational-databases", "Relational Databases, SQL, ACID & Isolation Levels", None, "Lookups slow down as tables grow"),
                 T("indexing", "Indexing: B-Trees, LSM-Trees & Query Plans", None, "Rigid schema; joins get expensive at scale"),
                 T("nosql", "NoSQL: Key-Value, Document, Wide-Column & Graph", None, "One machine still holds all the data"),
                 T("partitioning-sharding", "Partitioning & Sharding", None, "Adding a shard moves almost all the data"),
                 T("consistent-hashing", "Consistent Hashing"),
             ]},
            {"key": "storage-search", "title": "Storage & Search",
             "why": "Not all data fits in rows: images, videos, logs and free text need their own stores.",
             "topics": [
                 T("block-file-object-storage", "Block, File & Object Storage (S3)", None, "Stores blobs, but can't search inside text"),
                 T("search-indexes", "Search: Inverted Indexes & Elasticsearch"),
             ]},
            {"key": "caching", "title": "Caching & Performance",
             "why": "The fastest request is the one that never reaches the database.",
             "topics": [
                 T("latency-throughput", "Latency, Throughput & Finding Bottlenecks", None, "Hot reads hit the database every time"),
                 T("caching-strategies", "Caching: Patterns, Eviction & Redis", None, "Cached data goes stale"),
                 T("cache-invalidation", "Cache Invalidation & Consistency", None, "Users far away still wait on distance"),
                 T("cdn", "Content Delivery Networks (CDN)"),
             ]},
            {"key": "messaging", "title": "Messaging & Asynchronous Processing",
             "why": "Not every task must finish before the user gets a reply. Queues decouple and absorb spikes.",
             "topics": [
                 T("message-queues", "Message Queues & RabbitMQ", None, "Messages vanish once read; can't replay history"),
                 T("event-streams-kafka", "Event Streams & Kafka", None, "Failures cause duplicates and lost or poison messages"),
                 T("delivery-retries-dlq", "Delivery Guarantees, Retries & Dead-Letter Queues"),
             ]},
            {"key": "common-components", "title": "Common Components",
             "why": "Small pieces that appear in almost every design interview.",
             "topics": [
                 T("rate-limiting", "Rate Limiting: Token Bucket, Leaky Bucket & Sliding Window"),
                 T("unique-ids", "Unique ID Generation: UUID, Snowflake & Ticket Servers"),
             ]},
        ],
    },
    {
        "key": "distributed-systems", "title": "Distributed Systems", "icon": "⋈",
        "tagline": "What changes when one machine becomes many: consistency, scaling, failure and data processing.",
        "chapters": [
            {"key": "fundamentals", "title": "Distributed Systems Fundamentals",
             "why": "Networks drop messages, clocks drift and nodes die. Correctness gets hard.",
             "topics": [
                 T("why-distributed", "Why Distributed? Partial Failure & the Eight Fallacies", None, "Keep copies to survive failure, but copies disagree"),
                 T("replication", "Replication: Leader-Follower, Multi-Leader & Leaderless", None, "Which copy is right, and what may readers see?"),
                 T("cap-pacelc", "CAP, PACELC & Consistency Models", None, "Ordering events needs a notion of time"),
                 T("clocks-ordering", "Time, Clocks & Ordering: Lamport & Vector Clocks", None, "Nodes must agree on one value or leader"),
                 T("consensus", "Consensus: Raft, Paxos & Leader Election", None, "Agreement inside a cluster, not across services"),
                 T("distributed-transactions", "Distributed Transactions: 2PC, Sagas & the Outbox Pattern"),
             ]},
            {"key": "scalability", "title": "Scalability & Capacity Planning",
             "why": "Traffic grows and swings. The system must grow with it without a rewrite.",
             "topics": [
                 T("vertical-horizontal-scaling", "Vertical vs Horizontal Scaling & Stateless Services", None, "Load changes faster than people can add servers"),
                 T("autoscaling", "Autoscaling & Load Patterns", None, "How many servers do we actually need?"),
                 T("capacity-planning", "Capacity Planning & Resource Estimation"),
             ]},
            {"key": "reliability", "title": "Reliability & Resilience",
             "why": "Everything fails eventually. Design so users barely notice.",
             "topics": [
                 T("redundancy-failover", "Redundancy, Failover & Fault Tolerance", None, "One slow dependency still drags everything down"),
                 T("resilience-patterns", "Timeouts, Retries, Circuit Breakers & Bulkheads", None, "A whole region can go down"),
                 T("disaster-recovery", "Disaster Recovery: RPO, RTO & Multi-Region", None, "Some overloads can't be avoided, only managed"),
                 T("graceful-degradation", "Graceful Degradation & Load Shedding"),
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
        "key": "architecture", "title": "Architecture & Patterns", "icon": "△",
        "tagline": "How systems are structured, secured, run, shipped, paid for and governed, up to TOGAF.",
        "chapters": [
            {"key": "application-architecture", "title": "Application Architecture",
             "why": "How code is split into deployable parts decides how teams and systems scale.",
             "topics": [
                 T("monoliths", "Monoliths & Modular Monoliths", None, "One codebase, one deploy: many teams block each other"),
                 T("soa", "Service-Oriented Architecture (SOA) & the ESB", None, "The central bus becomes a bottleneck"),
                 T("microservices", "Microservices: Boundaries, Communication & Data Ownership", None, "Synchronous calls couple services tightly"),
                 T("event-driven-architecture", "Event-Driven Architecture, Event Sourcing & CQRS"),
             ]},
            {"key": "security", "title": "Security & Identity",
             "why": "Every request must answer: who are you, can you prove it, and what may you do?",
             "topics": [
                 T("identity-authentication", "Identity & Authentication: LDAP, SAML, OIDC & Kerberos", None, "Logged in, but what are you allowed to do?"),
                 T("authorization", "Authorization: OAuth 2.0, JWT, RBAC & ABAC", None, "Data and secrets still travel and sit exposed"),
                 T("encryption-secrets", "Encryption, TLS/mTLS & Secrets Management", None, "Trusting anything inside the network is still risky"),
                 T("zero-trust", "Zero Trust Architecture"),
             ]},
            {"key": "cloud-infrastructure", "title": "Cloud & Infrastructure",
             "why": "Designs run on rented compute, storage and networks. Know the pieces and how they're packaged.",
             "topics": [
                 T("cloud-building-blocks", "Cloud Building Blocks: Compute, Storage & Networking (VPC)", None, "VMs are heavy and slow to ship"),
                 T("containers", "Containers & Docker", None, "Thousands of containers need scheduling and healing"),
                 T("kubernetes", "Kubernetes Architecture", None, "Tied to one provider; infra built by hand"),
                 T("multi-cloud-iac", "Multi-Cloud, Hybrid Cloud & Infrastructure as Code"),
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
                 T("ci-cd", "CI/CD Pipelines", None, "What runs drifts from what's in git"),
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
        "tagline": "Classic interview problems, designed end to end with the building blocks from the other paths.",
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
        out = [f'---\ntitle: "{p["title"]}"\nkind: path\n---\n',
               f'<p class="lead">{html.escape(p["tagline"])}</p>\n',
               f'<div class="path-progress"><div class="path-progress__bar" style="width:{100*w/n:.0f}%"></div></div>',
               f'<p class="path-progress__label">{w} of {n} posts written</p>\n',
               ""]
        for ci, ch in enumerate(p["chapters"], 1):
            out.append(f'## {ci}. {ch["title"]} {{#{ch["key"]}}}\n')
            out.append(f'{ch["why"]}\n')
            out.append(post_list([(s, t, st) for s, t, st, _ in ch["topics"]], f'{ch["key"]}/'))
            out.append("")
        (d / "index.md").write_text("\n".join(out))


def write_home():
    out = ['---\ntitle: "Archbook"\nkind: home\n---\n',
           '<p class="lead">System design and architecture notes for senior and staff engineering interviews, '
           "organised into five learning paths that go from basics to whole systems. Every post answers four questions: "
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
            '    F["1. Foundations<br/>requirements · estimation · networking · APIs"]',
            '    B["2. Building Blocks<br/>databases · caches · queues · storage"]',
            '    D["3. Distributed Systems<br/>consistency · scaling · reliability"]',
            '    A["4. Architecture & Patterns<br/>microservices · security · cloud · ops · TOGAF"]',
            '    C["5. Case Studies<br/>URL shortener · chat · feed · payments"]',
            "    F --> B --> D --> A", "    B --> C", "    D --> C", "    A --> C",
            '    click F "foundations/"', '    click B "building-blocks/"', '    click D "distributed-systems/"',
            '    click A "architecture/"', '    click C "case-studies/"',
            "```", "",
            "New to system design? Read the paths in order. Preparing for an interview next week? "
            "Start with the [interview framework](foundations/index.md#thinking), then jump to the case studies.", ""]
    (DOCS / "index.md").write_text("\n".join(out))


def update_posts():
    for p, pi, ch, ci, slug, title, status, limit in all_topics():
        f = DOCS / p["key"] / ch["key"] / f"{slug}.md"
        if not status:
            continue
        if not f.exists():
            raise SystemExit(f"Missing file for written topic: {f}")
        s = f.read_text()
        body = re.sub(r"\A---\n.*?\n---\n\n?", "", s, flags=re.S)
        fm = re.match(r"\A---\n(.*?)\n---\n", s, flags=re.S)
        extra = "".join(l + "\n" for l in fm.group(1).splitlines()
                        if not l.startswith(("title:", "status:"))) if fm else ""
        f.write_text(f'---\ntitle: "{title.replace(chr(34), chr(92) + chr(34))}"\nstatus: {status}\n{extra}---\n\n{body}')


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
    s = cfg.read_text()
    s = re.sub(r"# >>> nav\n.*?# <<< nav\n", "# >>> nav\n" + "\n".join(lines) + "\n# <<< nav\n", s, flags=re.S)
    cfg.write_text(s)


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
