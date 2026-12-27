---
title: "Archbook"
kind: home
description: "System design and architecture notes for senior and staff engineering interviews: compute, storage, network, security and more, with diagrams and Q&A."
---

<p class="lead">System design and architecture notes for senior and staff engineering interviews, organised like a system itself: fundamentals first, then the three pillars every system stands on (compute, storage and network), then the add-on layers that wrap around them. Every post answers four questions: <b>why</b> it's needed, <b>how</b> it works, <b>where it fails</b>, and <b>what came next</b>.</p>

<div class="path-grid">
<a class="path-card" href="fundamentals/"><span class="path-card__num">Path 1</span><span class="path-card__title">Fundamentals</span><span class="path-card__text">How to think about a design, size it with numbers, and the rules that apply once one machine becomes many.</span><span class="path-card__meta">2 chapters · 1/8 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:12%"></span></span></a>
<a class="path-card" href="compute/"><span class="path-card__num">Path 2</span><span class="path-card__title">Pillar 1: Compute</span><span class="path-card__text">Where code runs and how it is split up: architecture styles, scaling, platforms and data processing.</span><span class="path-card__meta">4 chapters · 1/13 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:8%"></span></span></a>
<a class="path-card" href="storage/"><span class="path-card__num">Path 3</span><span class="path-card__title">Pillar 2: Storage</span><span class="path-card__text">Where data lives: databases, replication and sharding, caches, files and search.</span><span class="path-card__meta">4 chapters · 1/13 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:8%"></span></span></a>
<a class="path-card" href="network/"><span class="path-card__num">Path 4</span><span class="path-card__title">Pillar 3: Network &amp; Communication</span><span class="path-card__text">How requests and messages travel: protocols, traffic management, APIs and queues.</span><span class="path-card__meta">4 chapters · 5/14 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:36%"></span></span></a>
<a class="path-card" href="layers/"><span class="path-card__num">Path 5</span><span class="path-card__title">Add-on Layers</span><span class="path-card__text">Concerns that wrap around all three pillars: reliability, security, observability, delivery, cost and governance.</span><span class="path-card__meta">6 chapters · 2/21 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:10%"></span></span></a>
<a class="path-card" href="case-studies/"><span class="path-card__num">Path 6</span><span class="path-card__title">Case Studies</span><span class="path-card__text">Classic interview problems, designed end to end with the pillars and layers from the other paths.</span><span class="path-card__meta">2 chapters · 0/8 posts written</span><span class="path-progress"><span class="path-progress__bar" style="width:0%"></span></span></a>
</div>

## How the paths connect

```mermaid
flowchart TD
    F["Fundamentals<br/>requirements · estimation · distributed basics"]
    subgraph P["The three pillars"]
        C["Compute<br/>architecture styles · scaling · containers"]
        S["Storage<br/>databases · sharding · caching"]
        N["Network<br/>protocols · load balancing · APIs · queues"]
    end
    L["Add-on layers<br/>reliability · security · observability · delivery · cost · governance"]
    X["Case Studies<br/>URL shortener · chat · feed · payments"]
    style P fill:transparent
    F --> C
    F --> S
    F --> N
    C --> L
    S --> L
    N --> L
    L --> X
    click F "fundamentals/"
    click C "compute/"
    click S "storage/"
    click N "network/"
    click L "layers/"
    click X "case-studies/"
```

New to system design? Read the paths in order. Preparing for an interview next week? Start with the [interview framework](fundamentals/index.md#thinking), then jump to the case studies.
