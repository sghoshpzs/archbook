---
title: "Pillar 2: Storage"
kind: path
seo_title: "Storage in System Design: Databases, Sharding, Caches & Files"
description: "Storage for system design interviews: databases, replication and sharding, caches, files and search, ordered by how each idea fixed the previous one."
---

<p class="lead">Where data lives: databases, replication and sharding, caches, files and search.</p>

<div class="path-progress"><div class="path-progress__bar" style="width:8%"></div></div>
<p class="path-progress__label">1 of 13 posts written</p>


## 1. Databases {#databases}

Data outlives code. Choosing how to store it is the hardest decision to undo.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">Relational Databases, SQL, ACID &amp; Isolation Levels</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Indexing: B-Trees, LSM-Trees &amp; Query Plans</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">NoSQL: Key-Value, Document, Wide-Column &amp; Graph</span><span class="pill pill--planned">Planned</span></div>
</div>

## 2. Distributing Data {#distributed-data}

One machine can't hold all the data or survive its own failure.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">Replication: Leader-Follower, Multi-Leader &amp; Leaderless</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Partitioning &amp; Sharding</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Consistent Hashing</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Unique ID Generation: UUID, Snowflake &amp; Ticket Servers</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Distributed Transactions: 2PC, Sagas &amp; the Outbox Pattern</span><span class="pill pill--planned">Planned</span></div>
</div>

## 3. Caching {#caching}

The fastest read is the one that never reaches the database.

<div class="post-list">
<div class="post-item post-item--planned"><span class="post-item__title">Caching: Patterns, Eviction &amp; Redis</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Cache Invalidation &amp; Consistency</span><span class="pill pill--planned">Planned</span></div>
</div>

## 4. Files, Objects & Search {#files-search}

Not all data fits in rows: disks, shared folders, images, videos and free text need their own stores.

<div class="post-list">
<a class="post-item" href="files-search/block-file-storage/"><span class="post-item__title">Block &amp; File Storage: DAS, SAN, NAS, iSCSI, NFS &amp; SMB</span><span class="pill pill--deep">In-depth</span></a>
<div class="post-item post-item--planned"><span class="post-item__title">Object Storage: S3 and How It Scales</span><span class="pill pill--planned">Planned</span></div>
<div class="post-item post-item--planned"><span class="post-item__title">Search: Inverted Indexes &amp; Elasticsearch</span><span class="pill pill--planned">Planned</span></div>
</div>
