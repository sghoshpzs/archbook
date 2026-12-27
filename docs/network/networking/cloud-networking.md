---
title: "Cloud Networking: VPCs, Subnets & Private Connectivity"
status: deep
description: "Cloud networking explained: VPCs, subnets, route tables, NAT gateways, security groups vs network ACLs, peering, transit gateways, VPN and PrivateLink."
---

In the cloud you don't own switches or routers. You get a **Virtual Private Cloud (VPC)**: a software-defined network carved out of the provider's shared hardware, with **subnets**, **route tables**, **gateways** and **firewalls** that you configure through an API. Every device from this chapter is still there (bridges, routers, NAT, overlays), just run by the provider. This post maps them to AWS terms (with Azure and GCP equivalents) and shows how to plan a VPC that won't need rebuilding later.

!!! tip "TL;DR: remember these five things"
    1. **A VPC is your private, isolated IP network in one region,** built on the provider's overlay. **Subnets** live in one Availability Zone (on AWS) and lose 5 addresses each to the provider.
    2. **"Public" vs "private" is just a route:** a public subnet's route table sends `0.0.0.0/0` to an **internet gateway**, while a private subnet sends it to a **NAT gateway**. Put one NAT gateway per AZ.
    3. **Security groups are stateful allow-lists on each interface. Network ACLs are stateless, ordered allow/deny lists on each subnet.** Use security groups first.
    4. **Peering is 1-to-1 and non-transitive** (n VPCs need n(n−1)/2 links). A **transit gateway** is a hub (n attachments). **PrivateLink/endpoints** reach services without the internet.
    5. **Plan CIDRs for the biggest future you can imagine,** with no overlaps with on-prem, other VPCs or pod ranges. Re-addressing a live VPC is one of the most painful migrations there is.

    **Memory hook: "Fence, roads, gates, guards, bridges."** VPC, route tables, IGW/NAT, SG/NACL, peering/transit.

!!! abstract "Where this fits"
    **Path › Chapter:** Network & Communication › Networking Basics (post 5 of 5).

    **Prerequisites:** [Network Devices](network-devices.md) (routers, NAT) and [Container Networking](container-networking.md) (overlays, pod CIDRs).

## The problem: why is this needed?

PicShare moves from its own servers to AWS's **Mumbai region** (`ap-south-1`), running Kubernetes (EKS) across **three Availability Zones**. The requirements:

- web traffic from the internet reaches the load balancers, **and nothing else**,
- app servers and pods download packages and call partner APIs, **but can't be reached from the internet**,
- the photo bucket (S3) is accessed **without** paying for internet traffic,
- a second VPC for analytics, and the office network over VPN, must connect **without overlapping addresses**, and
- one AZ failing mustn't cut off the other two.

In the data centre, we'd buy switches, routers and firewalls. In the cloud, all of this is **configuration**, and mistakes in it (an open security group, overlapping CIDRs, a single NAT gateway) are among the most common causes of breaches, outages and surprise bills.

```mermaid
flowchart TD
    A["Own racks: switches, routers, firewalls"] -- "Slow to change; tenants can't share hardware safely" --> B["1. VPC & subnets: isolated virtual networks"]
    B -- "Isolated: no way in or out" --> C["2. Route tables, internet & NAT gateways"]
    C -- "Routes allow traffic; nothing filters it" --> D["3. Security groups & network ACLs"]
    D -- "One VPC is never enough: other VPCs, on-prem, SaaS" --> E["4. Peering, transit gateways, VPN & PrivateLink"]
    E -- "Traffic arrives; now spread it across servers" --> F["<span style='color:#fff'>Next chapter: Traffic Management</span>"]
    style F fill:#3c5ac8
```

### The chapter so far, in cloud terms

| What we built on Linux | Cloud equivalent (AWS) | Azure | GCP |
|---|---|---|---|
| Network namespace / isolated network | **VPC** | Virtual Network (VNet) | VPC network |
| Bridge + subnet (`10.1.0.0/24`) | **Subnet** | Subnet | Subnet |
| `ip route` table | **Route table** | Route table (UDR) | Routes |
| Router with `ip_forward=1` | Implicit **VPC router** (the `.1` address) | System routes | Implicit routing |
| `MASQUERADE` NAT box | **NAT gateway** | NAT Gateway | Cloud NAT |
| Uplink with public IPs | **Internet gateway** | (implicit) | (implicit) |
| Stateful iptables (conntrack) | **Security group** | Network Security Group | Firewall rules / policies |
| Stateless ACL | **Network ACL** | (NSG on subnet) | (n/a) |
| VXLAN/Geneve overlay | The provider's own SDN encapsulation (invisible to you) | Same | Same |

## 1. VPCs and subnets

!!! question "Why needed?"
    Thousands of customers share the same physical hosts and network. Each needs a private address space it fully controls, isolated from everyone else, which is exactly what VLANs couldn't scale to and overlays can.

A **VPC** is a private IP range (for example `10.0.0.0/16`) in one region, isolated from all other VPCs by the provider's software-defined network. Inside it, you create **subnets**:

| Provider | VPC scope | Subnet scope |
|---|---|---|
| AWS | Region | **One Availability Zone** |
| Azure | Region | Region (spans zones) |
| GCP | **Global** | Region |

On AWS, IPv4 subnets range from `/28` (16 addresses) to `/16`, and **5 addresses in every subnet are reserved** [1]: the network address, `.1` for the VPC router, `.2` for DNS, `.3` for future use, and the last address.

!!! example "Worked example: planning PicShare's VPC"
    EKS with the AWS VPC CNI gives **every pod a real VPC IP** (no overlay), so pods consume subnet addresses.

    - Peak plan: 30 nodes per AZ × 110 pods = **3,300 pod IPs per AZ**, plus node IPs.
    - A `/24` gives 256 − 5 = 251 usable, far too small. A `/20` gives 4,096 − 5 = **4,091 usable**, so it fits with about 24% headroom.
    - Layout of `10.0.0.0/16` (65,536 addresses):

    | Subnet | AZ a | AZ b | AZ c | Size each |
    |---|---|---|---|---|
    | Public (load balancers, NAT) | 10.0.0.0/24 | 10.0.1.0/24 | 10.0.2.0/24 | 251 usable |
    | Private (nodes + pods) | 10.0.16.0/20 | 10.0.32.0/20 | 10.0.48.0/20 | 4,091 usable |
    | Data (databases) | 10.0.64.0/24 | 10.0.65.0/24 | 10.0.66.0/24 | 251 usable |

    Used: 3 × 4,096 + 6 × 256 = 13,824 of 65,536 (≈ 21%). The rest is free for growth, new tiers or a second cluster. The VPC range must not overlap the office network (`192.168.0.0/16`), the analytics VPC (`10.1.0.0/16`) or any partner network you'll connect to.

<figure markdown="span">
  ![VPC 10.0.0.0/16 with three Availability Zones, each with a public /24 subnet containing a NAT gateway and a private /20 subnet routing through it](img/vpc-layout.svg){ width="760" }
  <figcaption>A standard three-AZ layout. Each AZ has a public subnet (load balancer nodes, NAT gateway) and a private subnet whose default route points at the NAT gateway in the same AZ.</figcaption>
</figure>

!!! failure "Drawback"
    A brand-new VPC is a sealed box. Its instances can talk to each other (the implicit VPC router connects all subnets), but nothing can reach the internet and the internet can't reach anything.

!!! success "What came next"
    **Route tables** decide where each subnet's traffic goes, and **gateways** are the doors out.

## 2. Route tables, internet gateways and NAT gateways

!!! question "Why needed?"
    Routes are what makes a subnet public or private. Getting them right decides your attack surface, your availability during an AZ failure, and a surprisingly large part of your bill.

Every subnet is associated with a **route table**. The most specific matching route wins (longest prefix match, as in our Linux router):

```text
Public subnet route table            Private subnet route table (AZ a)
Destination     Target               Destination      Target
10.0.0.0/16     local                10.0.0.0/16      local
0.0.0.0/0       igw-0abc (IGW)       0.0.0.0/0        nat-0aaa (NAT GW in AZ a)
                                     pl-s3 (S3 list)  vpce-0s3 (gateway endpoint)
```

| Component | What it does | Linux analogy |
|---|---|---|
| **`local` route** | All subnets in the VPC reach each other | Connected routes on a router |
| **Internet gateway (IGW)** | Two-way door to the internet for resources with **public IPs** (1:1 NAT between public and private IP) | Uplink router doing 1:1 NAT |
| **NAT gateway** | **Outbound-only** internet for private subnets: many private IPs share its public IP | The `MASQUERADE` router from [Network Devices](network-devices.md) |
| **Gateway endpoint** (S3, DynamoDB) | Route to the AWS service over the provider's network, no NAT | A static route to a private link |

A subnet is **public** if its route table sends `0.0.0.0/0` to an IGW, and **private** otherwise. There's no checkbox, only the route.

### 2.1 NAT gateways: availability, limits and cost

AWS documents three facts that shape the design [2]:

1. A NAT gateway is **zonal**. If private subnets in AZ b and AZ c route through the NAT gateway in AZ a and AZ a fails, **all three lose outbound internet**. So: **one NAT gateway per AZ**, with each AZ's private route table pointing at its own.
2. Each NAT IP supports **55,000 simultaneous connections to each unique destination** (IP, port, protocol). Up to 8 IPs can be attached, giving 8 × 55,000 = 440,000.
3. Bandwidth scales from 5 to 100 Gbps.

!!! example "Worked example: the NAT gateway bill"
    Prices from the AWS VPC pricing page (US East (Ohio): **$0.045 per NAT gateway-hour** and **$0.045 per GB processed** [3]; Mumbai prices differ slightly). PicShare's pods move **10 TB a month** of photos to and from S3, plus 0.5 TB of other internet traffic.

    | Design | Hourly cost (3 gateways × 730 h × $0.045) | Data processing | Monthly total |
    |---|---|---|---|
    | S3 traffic through NAT | $98.55 | (10,240 + 512) GB × $0.045 = $483.84 | **≈ $582** |
    | S3 via **gateway endpoint** (no charge for gateway endpoints) | $98.55 | 512 GB × $0.045 = $23.04 | **≈ $122** |

    One route-table entry saves about **$460 a month**, and S3 traffic no longer depends on the NAT gateway at all. "Unexpected NAT gateway charges" is one of the most common cloud cost surprises, and it's a networking design issue.

!!! failure "Drawback"
    Routes decide **where** traffic can go, not **whether it should**. With only routes, every instance in the VPC can reach every port on every other instance. A compromised web pod could connect straight to the database.

!!! success "What came next"
    **Security groups** and **network ACLs** filter traffic at the instance and subnet level.

## 3. Security groups and network ACLs

!!! question "Why needed?"
    Firewalls inside the VPC turn a flat network into tiers (web, app, data) where each tier accepts only what it needs. That's the first layer of defence in depth, and an auditor's first question.

| | Security group (SG) | Network ACL (NACL) |
|---|---|---|
| Attached to | Each network interface (instance, pod ENI, load balancer) | Each subnet |
| Rules | **Allow only** (everything else denied) | **Allow and deny** |
| State | **Stateful**: return traffic allowed automatically | **Stateless**: return traffic needs its own rule |
| Evaluation | All rules considered together | In number order; **first match wins** |
| Can reference | Other security groups ("allow from `sg-web`") | CIDR blocks only |
| Typical use | Primary control, per tier | Coarse guard rails (block a bad range), defence in depth |

This comparison is from the AWS VPC documentation [4], which recommends security groups as the primary control.

!!! example "Worked example: three tiers with security groups"
    | Security group | Inbound rule | Source |
    |---|---|---|
    | `sg-alb` | TCP 443 | `0.0.0.0/0` (the internet) |
    | `sg-app` | TCP 8080 | **`sg-alb`** (not an IP range) |
    | `sg-db` | TCP 5432 | **`sg-app`** |

    Because the rules reference **groups**, not IPs, they stay correct as pods and nodes come and go with new addresses. The database accepts connections only from things in `sg-app`. Even an attacker inside the VPC in some other group can't reach port 5432.

!!! warning "The stateless trap: NACLs and ephemeral ports"
    A NACL that allows inbound TCP 443 to the public subnet must **also** allow **outbound** traffic to the client's **ephemeral port** range (for example 1024–65535), or the responses are dropped. It's the same 4-tuple logic as in [From URL to Response](url-to-response.md): the reply goes to the client's random high port. Security groups track connections, so they don't have this problem.

On Kubernetes, security groups work at the node or ENI level. **NetworkPolicy** (implemented by the CNI: Calico, Cilium, OVN-K) adds pod-to-pod rules using labels, the same idea as SG-to-SG references, one level down.

!!! failure "Drawback"
    So far, there's one VPC. Real organisations have dozens: per team, per environment, per account. They also have on-prem data centres and SaaS providers to connect to, all without sending private traffic over the public internet.

!!! success "What came next"
    **Peering, transit gateways, VPNs and private endpoints** connect networks privately.

## 4. Connecting networks: peering, transit, VPN and PrivateLink

!!! question "Why needed?"
    Multi-VPC and hybrid connectivity is where cloud network designs usually go wrong: overlapping CIDRs, mesh sprawl and accidental transitive paths. Knowing the four options and their limits prevents a painful re-architecture.

| Option | Connects | Key properties |
|---|---|---|
| **VPC peering** | Two VPCs, 1-to-1 | Private, low latency, no bandwidth bottleneck. **Non-transitive** (A↔B and B↔C doesn't give A↔C). **CIDRs must not overlap.** |
| **Transit gateway** | Many VPCs, VPNs and Direct Connect, as a **hub** | Central route tables, can segment (prod can't reach dev). Per-attachment and per-GB charges. |
| **Site-to-site VPN** | VPC ↔ on-prem over the internet (IPsec) | Quick to set up, encrypted, limited bandwidth per tunnel, internet latency |
| **Direct Connect / ExpressRoute / Interconnect** | VPC ↔ on-prem over a dedicated private line | Predictable latency and bandwidth. Weeks to provision. Usually paired with a VPN as backup. |
| **PrivateLink / interface endpoint** | Your VPC → **one service** (AWS API, SaaS vendor, another team's service) | Appears as a private IP (ENI) in your subnet. Only that service is exposed, not whole networks, and **overlapping CIDRs don't matter**. |

<figure markdown="span">
  ![Left: six VPCs fully meshed with 15 peering links. Right: six VPCs attached to a central transit gateway](img/peering-vs-transit.svg){ width="720" }
  <figcaption>Peering every pair of VPCs grows quadratically. A transit gateway grows linearly and gives one place to control routing between them.</figcaption>
</figure>

!!! example "Worked example: mesh vs hub"
    Full-mesh peering needs n(n−1)/2 connections, each with route-table entries on both sides:

    | VPCs | Peering links | Transit attachments |
    |---|---|---|
    | 3 | 3 | 3 |
    | 6 | 15 | 6 |
    | 20 | 190 | 20 |
    | 50 | 1,225 | 50 |

    Rule of thumb: peering for a handful of VPCs, or for very high-volume pairs (it has no per-GB hub charge), and a transit gateway once you pass roughly 5–10 VPCs or need on-prem in the mix.

??? note "Why PrivateLink is often the better answer"
    Peering and transit connect **networks**: every reachable IP becomes a potential target, and both sides must coordinate CIDRs. PrivateLink connects a consumer to **one service** behind a Network Load Balancer: the consumer sees a private IP in its own subnet, the provider sees connections arriving from its NLB, and neither can reach anything else. That's why SaaS vendors (and internal platform teams) expose services this way, and why AWS's own APIs (STS, ECR, CloudWatch) are reachable through **interface endpoints**, letting fully private subnets work with no NAT gateway at all.

!!! failure "Drawback"
    Now packets can get into the VPC safely, from the internet, other VPCs and the office. But one server can't handle all of PicShare's traffic, and users far from Mumbai still wait on distance.

!!! success "What came next"
    The next chapter, **Traffic Management**, covers load balancers (L4 and L7), CDNs, API gateways and rate limiting: how to spread, cache and protect the traffic that this chapter taught you to route.

## Trade-offs at a glance

| Decision | Options | Guidance |
|---|---|---|
| VPC size | Small (/20) / large (/16 or more) | Go large and plan with no overlaps. Running out of IPs (especially with VPC-native pod IPs) forces painful re-addressing. |
| NAT gateways | One shared / one per AZ | One per AZ for production (zonal failure isolation). One shared only for dev, to save cost. |
| AWS service access | Through NAT / gateway or interface endpoints | Gateway endpoints for S3 and DynamoDB (free, no NAT charges). Interface endpoints for fully private subnets. |
| Filtering | Security groups / NACLs / NetworkPolicy | SGs as the primary control with SG-to-SG references. NACLs as coarse guard rails. NetworkPolicy for pod-level rules. |
| Multi-VPC | Peering / transit gateway / PrivateLink | Few VPCs → peering. Many or hybrid → transit. Expose a single service → PrivateLink. |
| Hybrid link | VPN / dedicated line | VPN to start and as backup. Dedicated line for steady high bandwidth or strict latency. |

## Interview questions

??? question "Q1. What makes a subnet 'public' in AWS?"
    Only its route table: a public subnet has a route for `0.0.0.0/0` to an **internet gateway**. Instances in it also need a public IP (or Elastic IP) to be reachable, because the IGW performs 1:1 NAT between public and private addresses. A private subnet routes `0.0.0.0/0` to a NAT gateway (outbound only) or nowhere at all.

??? question "Q2. Why should you deploy one NAT gateway per Availability Zone?"
    NAT gateways are zonal. If all private subnets route through one NAT gateway in AZ a and that AZ fails, every AZ loses outbound internet access, which turns a single-AZ failure into a regional outage for anything needing external calls. One per AZ, with each AZ's route table pointing at its local gateway, keeps failures contained. It also avoids cross-AZ data transfer charges.

??? question "Q3. Security group vs network ACL: when would you use each?"
    Security groups are stateful, allow-only, attached to interfaces, and can reference other security groups. Use them as the **primary** control, defining tiers (web → app → db). NACLs are stateless, ordered allow/deny rules on subnets. Use them for coarse guard rails, such as blocking a known-bad CIDR or adding defence in depth. With NACLs, remember to allow return traffic on ephemeral ports.

??? question "Q4. Your pods download 10 TB a month from S3 through a NAT gateway. How do you cut the cost?"
    Add an **S3 gateway VPC endpoint** and associate it with the private route tables. S3 traffic then bypasses the NAT gateway, and gateway endpoints have no hourly or data-processing charges. At $0.045 per GB processed, 10 TB is about $460 a month saved. Also check for other heavy NAT users: container image pulls (use an ECR interface endpoint or a pull-through cache) and cross-AZ paths.

??? question "Q5. You have 12 VPCs that all need to talk to each other and to on-prem. Peering or transit gateway?"
    A full mesh would need 12 × 11 ÷ 2 = 66 peering connections, plus route entries on both ends, and peering isn't transitive, so on-prem connectivity would need separate VPNs per VPC. A **transit gateway** needs 12 VPC attachments plus one VPN or Direct Connect attachment, with central route tables that can also segment environments (prod isolated from dev). Choose the transit gateway, and keep peering only for very high-volume pairs if the per-GB transit cost matters.

??? question "Q6. Two companies merge, and both use 10.0.0.0/16. How do you connect their applications?"
    Peering and transit routing fail with overlapping CIDRs. Options: (1) **PrivateLink**: expose specific services through endpoint services, so overlap doesn't matter because the consumer sees a local IP; (2) NAT between the networks (a private NAT gateway translating one side into a non-overlapping range); (3) longer term, re-address one side. For most application integrations, PrivateLink is the cleanest answer.

??? question "Q7. With the AWS VPC CNI, why can an EKS cluster run out of IPs even if the VPC is a /16?"
    Each pod takes a real VPC IP from its node's subnet, and nodes pre-allocate (warm) IPs. If private subnets are `/24` (251 usable), a few nodes with dozens of pods each exhaust them, regardless of free space elsewhere in the VPC. Fixes: larger subnets (`/20` or more), adding secondary CIDRs (for example from `100.64.0.0/10`) for pods with custom networking, prefix delegation, tuning warm-IP settings, or using an overlay CNI.

??? question "Q8. How would you let fully private subnets (no NAT gateway) still use AWS APIs and pull container images?"
    Create **interface VPC endpoints** (PrivateLink) for the required services (ECR API and ECR Docker, STS, CloudWatch Logs, and so on) and a **gateway endpoint** for S3 (image layers live there). Enable private DNS so the normal service hostnames resolve to the endpoint IPs. Workloads then reach AWS APIs over private IPs with no internet path, a common requirement in regulated environments.

## Further learning

Hands-on references rather than videos this time:

- **AWS documentation**, "How Amazon VPC works", the official guide to the components in sections 1–3. [docs.aws.amazon.com](https://docs.aws.amazon.com/vpc/latest/userguide/how-it-works.html)
- **AWS whitepaper**, "Building a Scalable and Secure Multi-VPC AWS Network Infrastructure", for peering, transit gateways and PrivateLink at scale (section 4). [docs.aws.amazon.com](https://docs.aws.amazon.com/whitepapers/latest/building-scalable-secure-multi-vpc-network-infrastructure/welcome.html)

## References

1. AWS documentation, "Subnet CIDR blocks" (reserved addresses, subnet sizes). [docs.aws.amazon.com](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html)
2. AWS documentation, "NAT gateway basics" (zonal, 55,000 connections per destination per IP, up to 8 IPs, 5–100 Gbps). [docs.aws.amazon.com](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-basics.html)
3. AWS, "Amazon VPC pricing" (NAT gateway hourly and per-GB rates; gateway endpoints have no hourly or data-processing charges). [aws.amazon.com](https://aws.amazon.com/vpc/pricing/)
4. AWS documentation, "Infrastructure security in Amazon VPC" (security groups vs network ACLs). [docs.aws.amazon.com](https://docs.aws.amazon.com/vpc/latest/userguide/infrastructure-security.html)
5. Google Cloud documentation, "VPC network overview" (global VPCs, regional subnets). [cloud.google.com](https://cloud.google.com/vpc/docs/vpc)
6. Microsoft Learn, "What is Azure Virtual Network?". [learn.microsoft.com](https://learn.microsoft.com/azure/virtual-network/virtual-networks-overview)
7. Y. Rekhter et al., RFC 1918, "Address Allocation for Private Internets", 1996. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc1918)
