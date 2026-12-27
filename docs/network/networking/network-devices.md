---
title: "Network Devices: Switches, Bridges, Routers & VLANs (with Linux)"
status: deep
description: "What hubs, switches, bridges, routers and VLANs do, at which layer each one works, and how to build them in Linux with the ip and bridge commands."
---

Packets don't teleport. They cross **hubs, switches, bridges and routers**, and in modern infrastructure most of those devices are **software inside the Linux kernel**. This post explains what each device does, at which layer it works, and how to build each one with `ip` and `bridge` commands. Those same building blocks power Docker, Kubernetes and cloud networks in the next two posts: [Container Networking](container-networking.md) and [Cloud Networking](cloud-networking.md).

!!! tip "TL;DR: remember these five things"
    1. **Hub = L1 repeater** (sends every frame out of every port). **Switch = L2**: it learns which MAC address lives behind which port and forwards only there. **Router = L3**: it forwards between subnets using IP routing tables.
    2. **A bridge is a switch.** Historically a bridge joined two segments, and a switch is a many-port bridge. The **Linux bridge** (`ip link add br0 type bridge`) is a full software switch with MAC learning.
    3. **A broadcast domain ends at a router.** Everything behind one switch hears every ARP broadcast. Routers (and VLANs) split broadcast domains.
    4. **VLANs split one physical switch into many logical ones** using a 4-byte 802.1Q tag with a 12-bit ID, which gives 4,094 usable VLANs. Access ports are untagged; trunk ports carry tags.
    5. **Linux is a router** once you set `net.ipv4.ip_forward=1`, and a NAT gateway with one `iptables … MASQUERADE` rule.

    **Memory hook: "Hub shouts, switch learns, router decides, VLAN divides."**

!!! abstract "Where this fits"
    **Path › Chapter:** Network & Communication › Networking Basics (post 3 of 5).

    **Prerequisites:** [From URL to Response](url-to-response.md) (layers, MAC vs IP addresses, ARP, subnets).

## The problem: why is this needed?

PicShare's first office has 40 laptops, 10 servers and one internet link. The team needs to:

1. connect all machines so they can talk to each other,
2. keep the **finance** laptops separate from the **engineering** servers,
3. connect the office network to the **internet** with one public IP, and
4. later, run 50 **containers** on each server, each with its own IP.

Each requirement maps to a device: a **switch** connects machines, a **VLAN** separates them, a **router with NAT** reaches the internet, and a **Linux bridge** gives containers a switch inside the server. If you understand these four, Docker networking, Kubernetes CNI plugins and cloud VPCs stop being magic.

```mermaid
flowchart TD
    A["Shared cable / hub"] -- "Every frame goes everywhere: collisions, no privacy" --> B["1. Switch & bridge: learn MACs, forward to one port"]
    B -- "One big broadcast domain; can't separate teams" --> C["2. VLANs: many logical switches in one"]
    C -- "VLANs and subnets are isolated; how do they talk?" --> D["3. Router & NAT: forward between subnets"]
    D -- "Physical boxes don't fit containers created every second" --> E["4. Virtual devices in Linux: veth, bridge, macvlan, VXLAN"]
    E -- "Must be wired per container, on every host, automatically" --> F["<span style='color:#fff'>Next post: Container Networking</span>"]
    style F fill:#3c5ac8
```

### Devices at a glance

| Device | OSI layer | Forwards based on | Broadcast domain | Linux equivalent |
|---|---|---|---|---|
| **Hub** | L1 | Nothing: repeats bits to all ports | One | (None. A bridge with `ageing_time 0` behaves like one.) |
| **Bridge / switch** | L2 | Destination **MAC**, learned table | One (per VLAN) | `bridge` device, Open vSwitch |
| **VLAN** | L2 | 802.1Q tag (VLAN ID) | One per VLAN | VLAN sub-interface (`type vlan`), VLAN-aware bridge |
| **Router** | L3 | Destination **IP**, routing table | Splits them | Any host with `ip_forward=1` and routes |
| **L3 switch** | L2 + L3 | MAC within a VLAN, IP between VLANs | One per VLAN | Bridge + VLAN interfaces + forwarding |
| **NAT gateway / firewall** | L3–L4 | IP + port rules, connection state | (n/a) | `iptables` / `nftables` |

## 1. Switches and bridges: learning where MACs live

!!! question "Why needed?"
    On a shared medium (old coax Ethernet, or a hub), every frame reaches every machine. Bandwidth is shared, collisions waste it, and any machine can read everyone's traffic. A switch sends each frame only where it needs to go.

A **switch** keeps a **MAC address table** (also called the CAM table or forwarding database, FDB):

1. **Learn.** When a frame arrives on port P, remember "source MAC lives on port P".
2. **Forward.** Look up the destination MAC. If it's known, send the frame only out of that port.
3. **Flood.** If the destination is unknown, or is the broadcast address `ff:ff:ff:ff:ff:ff` (for example an ARP request), send the frame out of **all ports except the one it came in on**.
4. **Age.** Forget entries not seen for a while (300 s by default on Linux), so moved machines are relearned.

A **bridge** originally meant a device joining two LAN segments. A switch is simply a bridge with many ports and hardware acceleration. The IEEE standard calls both "bridges" (IEEE 802.1Q [1]). In Linux, the **bridge** device is a complete software switch.

### 1.1 Lab: a Linux bridge with three hosts

We created three network namespaces (h1, h2, h3), each acting as a separate machine, connected each one to a bridge with a **veth pair** (a virtual cable: whatever goes in one end comes out of the other), and gave them addresses in `192.168.10.0/24`:

```bash
ip link add br0 type bridge
ip link set br0 up
for h in h1 h2 h3; do
  ip netns add $h
  ip link add $h-eth type veth peer name $h-port   # virtual cable
  ip link set $h-eth netns $h                       # one end inside the "machine"
  ip link set $h-port master br0                    # other end plugged into the switch
  ip link set $h-port up
done
ip netns exec h1 ip addr add 192.168.10.1/24 dev h1-eth   # likewise .2 for h2, .3 for h3
ip netns exec h1 ip link set h1-eth up
```

After h1 pings h2, the bridge has **learned** the MACs (real output, permanent entries removed):

```console
$ bridge fdb show br br0
8a:8b:06:c8:4d:50 dev h1-port master br0
aa:f2:8b:76:b1:fc dev h2-port master br0
6a:6e:a5:62:16:d9 dev h3-port master br0
```

<figure markdown="span">
  ![Lab topology: three namespaces connected by veth pairs to the br0 Linux bridge, with its learned MAC table](img/bridge-lab.svg){ width="720" }
  <figcaption>Our lab: three namespaces wired to a Linux bridge. The bridge learns each source MAC and forwards known destinations to one port only.</figcaption>
</figure>

!!! example "Worked example: switch vs hub, measured"
    We ran `tcpdump` inside **h3** while **h1** pinged **h2** three times (3 requests + 3 replies = 6 frames):

    | Bridge mode | ICMP frames h3 could see | Why |
    |---|---|---|
    | Normal (learning, `ageing_time` 300 s) | **1** | Only the very first request was flooded, before the bridge learned where h2 lives |
    | `ageing_time 0` (forgets every MAC immediately) | **6** | Every frame is "unknown", so it's flooded to every port, exactly like a hub |

    On a 48-port hub, each machine gets 1/48 of the shared bandwidth and sees everyone's traffic. On a 48-port switch, each port gets its full speed, and traffic stays private (until someone floods the table: the MAC-flooding attack).

??? note "Loops and the Spanning Tree Protocol"
    If two switches are connected by two cables (for redundancy), a broadcast frame circles the loop **forever**, because Ethernet frames have no TTL. Each pass multiplies the copies until the network melts down: a **broadcast storm**. The **Spanning Tree Protocol** (STP, originally IEEE 802.1D; Rapid STP is now part of 802.1Q) has switches elect a root and **block** redundant links, re-enabling them only if an active link fails. Linux bridges support it (`ip link set br0 type bridge stp_state 1`). Modern data centres avoid large L2 domains altogether and route at L3 instead, which is one reason cloud VPCs are L3 networks.

!!! failure "Drawback"
    Everything connected to one switch, or to switches linked together, is **one broadcast domain**. Every ARP request reaches every machine, which wastes bandwidth as the network grows to thousands of hosts. Worse, the finance laptops and the engineering servers can reach each other directly, so there's no isolation.

!!! success "What came next"
    **VLANs** split one physical switch into several logical switches, each its own broadcast domain.

## 2. VLANs: many logical switches in one

!!! question "Why needed?"
    Buying a separate physical switch for every team, environment or tenant doesn't scale. VLANs give isolation (security, compliance, smaller broadcast domains) on shared hardware. They're also the ancestor of every cloud "virtual network".

A **VLAN** (virtual LAN) is a set of switch ports that behave as their own switch. Frames never cross from VLAN 10 to VLAN 20 at L2. To get from one to the other, traffic must go through a router.

To carry several VLANs over one cable between switches, frames are **tagged** with an **IEEE 802.1Q** header [1]: 4 bytes inserted after the source MAC, containing the marker `0x8100` and a **12-bit VLAN ID**.

| Port type | Carries | Typical use |
|---|---|---|
| **Access port** | One VLAN, **untagged** (the device doesn't know VLANs exist) | Laptop, printer, simple server |
| **Trunk port** | Many VLANs, **tagged** | Switch-to-switch links, hypervisors, Kubernetes nodes carrying several networks |
| **Native VLAN** | The one VLAN sent untagged on a trunk | Legacy compatibility (a classic source of misconfigurations) |

<figure markdown="span">
  ![Two switches joined by a trunk carrying VLAN 10 and VLAN 20, and the 802.1Q tag layout inside an Ethernet frame](img/vlan-trunk.svg){ width="720" }
  <figcaption>Access ports send untagged frames, and the trunk between switches tags each frame with its VLAN ID. A PC in VLAN 10 can only reach the server in VLAN 10 at layer 2.</figcaption>
</figure>

!!! example "Worked example: VLAN arithmetic"
    - VLAN ID field = 12 bits gives 2¹² = 4,096 values. IDs 0 and 4,095 are reserved, so **4,094 usable VLANs**.
    - Tag overhead = 4 bytes per frame. On a full 1,518-byte frame that's 4 ÷ 1,522 ≈ **0.26%**, which is negligible.
    - A cloud provider with 1 million customer networks can't give each one a VLAN: 1,000,000 ÷ 4,094 ≈ 244 times too few. That limit is why **VXLAN** (24-bit ID, about 16.7 million segments) was invented. It's in the [next post](container-networking.md).

### 2.1 VLANs on Linux

Linux supports VLANs in two ways. These are standard iproute2 commands [2][3]. *(Our lab VM's kernel was built without the 802.1Q module, so this block wasn't run there. On a normal Ubuntu, Fedora or RHEL kernel it works as shown.)*

```bash
# (a) VLAN sub-interfaces on a trunk: one interface per VLAN
ip link add link eth0 name eth0.10 type vlan id 10
ip link add link eth0 name eth0.20 type vlan id 20
ip addr add 10.10.0.5/24 dev eth0.10
ip addr add 10.20.0.5/24 dev eth0.20
ip link set eth0.10 up; ip link set eth0.20 up

# (b) A VLAN-aware bridge: one switch, ports assigned to VLANs
ip link add br0 type bridge vlan_filtering 1
bridge vlan add dev h1-port vid 10 pvid untagged   # access port in VLAN 10
bridge vlan add dev h3-port vid 20 pvid untagged   # access port in VLAN 20
bridge vlan add dev eth0    vid 10                 # trunk port: tagged 10 ...
bridge vlan add dev eth0    vid 20                 # ... and tagged 20
bridge vlan show
```

With (b), h1 can still ping other VLAN 10 ports, but pings from h1 to h3 fail. They're on different VLANs, even though they share one bridge and one subnet. This is how hypervisors such as KVM/libvirt and OpenShift Virtualization attach VMs to different VLANs over one physical NIC.

!!! failure "Drawback"
    VLANs isolate **too well**: finance still needs to reach the shared printer, and every VLAN needs to reach the internet. Something must forward traffic **between** VLANs and subnets, and apply rules about what's allowed.

!!! success "What came next"
    A **router** forwards packets between subnets (and therefore between VLANs) using IP addresses. Add **NAT**, and many private addresses can share one public one.

## 3. Routers and NAT

!!! question "Why needed?"
    Routing is what turns isolated LANs into an internet. Every design that involves more than one subnet (VPCs, pod networks, office networks, multi-region links) depends on routing tables and gateways being right.

A **router** has interfaces in several subnets. For each packet, it:

1. looks up the destination IP in its **routing table** (longest prefix match wins),
2. **decrements the TTL**, dropping the packet if it reaches 0 (this prevents loops),
3. rewrites the L2 header for the next hop (new source and destination MACs), and
4. sends it out of the chosen interface.

Unlike a switch, a router **doesn't forward broadcasts**, so each interface is its own broadcast domain.

### 3.1 Lab: turning a Linux namespace into a router

We built `a` (10.1.0.0/24) and `b` (10.2.0.0/24) with a router namespace `r` in between:

```bash
ip netns exec r ip addr add 10.1.0.1/24 dev r-eth0
ip netns exec r ip addr add 10.2.0.1/24 dev r-eth1
ip netns exec a ip route add default via 10.1.0.1     # a's gateway is the router
ip netns exec b ip route add default via 10.2.0.1
```

Real results, step by step:

| Step | Output | Lesson |
|---|---|---|
| Before adding the default route | `ping: connect: Network is unreachable` | A host only knows its own subnet. Anything else needs a route. |
| Route added, `net.ipv4.ip_forward = 0` | `100% packet loss` | Linux drops packets not addressed to itself unless forwarding is enabled. |
| `sysctl -w net.ipv4.ip_forward=1` | `64 bytes from 10.2.0.20: icmp_seq=1 ttl=63` | It works. TTL is 63, not 64, because the router decremented it once. |
| `traceroute -n 10.2.0.20` | `1  10.1.0.1` then `2  10.2.0.20` | One router hop, then the destination. |

The router's table is just its two connected subnets:

```console
$ ip netns exec r ip route
10.1.0.0/24 dev r-eth0 proto kernel scope link src 10.1.0.1
10.2.0.0/24 dev r-eth1 proto kernel scope link src 10.2.0.1
```

<figure markdown="span">
  ![Router lab: namespace a in 10.1.0.0/24, router r with two interfaces, namespace b in 10.2.0.0/24](img/router-lab.svg){ width="720" }
  <figcaption>Two subnets joined by a Linux router. The TTL drops by one per hop. With MASQUERADE enabled, b sees the router's address instead of a's.</figcaption>
</figure>

### 3.2 NAT: many private hosts, one public address

Add one rule, and the router rewrites the **source address** of packets leaving `r-eth1` to its own address, then rewrites replies back using its **connection tracking** table:

```bash
ip netns exec r iptables -t nat -A POSTROUTING -s 10.1.0.0/24 -o r-eth1 -j MASQUERADE
```

Capturing inside `b` while `a` (10.1.0.10) pings it:

```text
IP 10.2.0.1 > 10.2.0.20: ICMP echo request, id 1389, seq 1, length 64
IP 10.2.0.20 > 10.2.0.1: ICMP echo reply, id 1389, seq 1, length 64
```

`b` never sees 10.1.0.10, only the router's 10.2.0.1. This is exactly what your home Wi-Fi router, a cloud **NAT gateway**, and **Docker's default bridge** do (Docker installs this same MASQUERADE rule for `172.17.0.0/16`, as we'll see in the next post).

!!! example "Worked example: how many connections can one NAT IP carry?"
    NAT maps each internal connection to a unique (public IP, public port) pair for each destination. With about 64,000 usable ports per public IP:

    - 1 public IP can hold about **64,000 simultaneous connections to the same destination IP and port**.
    - PicShare's 500 servers each keep 200 connections open to one external payment API (same IP:443): 500 × 200 = 100,000. That's more than 64,000, so connections start failing (**SNAT port exhaustion**).
    - The fix: add public IPs to the NAT gateway (2 IPs give about 128,000), or reuse connections with pooling.

    Cloud NAT gateways have the same per-destination limit. AWS documents 55,000 simultaneous connections per IP to each unique destination (see [Cloud Networking](cloud-networking.md)), so this is a common production incident.

??? note "Inter-VLAN routing: router-on-a-stick and L3 switches"
    To route between VLANs, give the router one **sub-interface per VLAN** on a single trunk link (`eth0.10` with 10.10.0.1, `eth0.20` with 10.20.0.1). This is "router on a stick". Every inter-VLAN packet crosses that one link twice, so data centres instead use **L3 switches**, which route between VLANs in hardware. Each VLAN gets a virtual interface (SVI) as its gateway. On Linux, the equivalent is a VLAN-aware bridge with an IP address on each VLAN interface of the bridge, plus `ip_forward=1`.

!!! failure "Drawback"
    Physical switches and routers are configured by hand, through change tickets, in minutes or hours. A Kubernetes node creates and deletes **pods every few seconds**, each needing its own interface, IP address, switch port and routes, on hundreds of nodes at once.

!!! success "What came next"
    Linux provides all of these devices **in software**, created with one command each. The next section lists them, and the [next post](container-networking.md) wires them together automatically for containers.

## 4. Virtual network devices in Linux

!!! question "Why needed?"
    Every container, VM and Kubernetes pod network is built from a handful of virtual devices. When a pod "can't reach" something, debugging means finding which of these devices dropped the packet.

| Virtual device | Behaves like | Created with | Used by |
|---|---|---|---|
| **veth pair** | A patch cable between two interfaces | `ip link add a type veth peer name b` | Every container: one end in the container, one on the host |
| **bridge** | A switch | `ip link add br0 type bridge` | Docker `docker0`, libvirt `virbr0`, Kubernetes bridge CNI |
| **VLAN sub-interface** | A tagged port | `ip link add link eth0 name eth0.10 type vlan id 10` | Hypervisors, multi-network pods (Multus) |
| **macvlan / ipvlan** | Many "virtual NICs" sharing one physical NIC | `ip link add mv0 link eth0 type macvlan mode bridge` | Containers that need an IP on the physical LAN |
| **bond / team** | Two NICs acting as one (redundancy or speed) | `ip link add bond0 type bond mode 802.3ad` | Servers with dual uplinks |
| **tun / tap** | An interface backed by a program (L3 / L2) | `ip tuntap add tap0 mode tap` | VPNs (WireGuard, OpenVPN), VM NICs (QEMU) |
| **VXLAN** | An L2 network tunnelled over UDP/IP (L3) | `ip link add vx0 type vxlan id 42 dstport 4789 …` | Overlay networks: Flannel, Calico (VXLAN mode), OVN |
| **Open vSwitch** | A programmable, OpenFlow-controlled switch | `ovs-vsctl add-br br-int` | OpenStack, OVN-Kubernetes (OpenShift's default CNI) |
| **network namespace** | A whole separate machine's network stack | `ip netns add x` | Every container and pod |

??? note "Linux bridge or Open vSwitch?"
    The **Linux bridge** is simple, fast and built into the kernel, so it's the right default for a host's containers or VMs. **Open vSwitch (OVS)** adds a programmable flow table (match on any header field, rewrite, tunnel), central control (OVN) and richer tunnelling. That's why OpenStack and OVN-Kubernetes use it to implement network policies and logical routers across a whole cluster. Use OVS when you need SDN features, and a bridge when you need a switch.

!!! failure "Drawback"
    We wired every veth, bridge port, IP address and route **by hand**. A container platform must do this automatically for every container on every host, give each one a unique IP across the cluster, and connect containers on **different hosts**, which a single bridge can't do.

!!! success "What came next"
    **Container networking** (Docker's bridge mode, port publishing with NAT, VXLAN overlays and Kubernetes CNI plugins) automates exactly these devices. That's the [next post](container-networking.md).

## Trade-offs at a glance

| Decision | Option A | Option B | Choose A when | Choose B when |
|---|---|---|---|---|
| Separate teams or environments | VLANs on shared switches | Separate subnets routed at L3 | Small sites, L2 needed (VMs moving between hosts) | Large or cloud networks; L3 scales and fails better |
| L2 redundancy | STP blocking spare links | L3 routing with ECMP | Legacy L2 designs | Data centres: all links active, no broadcast storms |
| Inter-VLAN routing | Router on a stick | L3 switch / distributed routing | Low traffic between VLANs | High east-west traffic |
| Internet access for private hosts | NAT gateway | Public IP per host | Most servers (smaller attack surface, fewer public IPs) | Hosts that must accept inbound connections directly |
| Software switch | Linux bridge | Open vSwitch | Simple host networking | SDN features, flow rules, cluster-wide logical networks |
| Container NIC | veth + bridge | macvlan / ipvlan | Default, works everywhere | Containers need first-class IPs on the physical LAN |

## Interview questions

??? question "Q1. What's the difference between a hub, a switch and a router?"
    A **hub** (L1) repeats every bit to every port: one collision domain, shared bandwidth, no privacy. A **switch** (L2) learns which MAC address is on which port and forwards frames only there, flooding only unknown and broadcast frames. Each port gets full bandwidth, but all ports share one broadcast domain. A **router** (L3) forwards packets between subnets by destination IP using a routing table, decrements the TTL, and doesn't forward broadcasts, so each interface is its own broadcast domain.

??? question "Q2. How does a switch learn MAC addresses, and what happens when the table is full?"
    It records the **source** MAC of each incoming frame against the ingress port, refreshing the entry on every frame and ageing it out after a timeout (300 s by default on Linux). For forwarding, it looks up the **destination** MAC. When the table is full, new MACs can't be learned, so frames to them are flooded like on a hub. The **MAC-flooding** attack exploits this to sniff traffic. Port security (limiting MACs per port) prevents it.

??? question "Q3. What is a VLAN, and what's the difference between an access port and a trunk port?"
    A VLAN is a logical L2 network on shared switches: its own broadcast domain, isolated from other VLANs at L2. An **access port** belongs to one VLAN and sends untagged frames, so the end device is unaware of VLANs. A **trunk port** carries many VLANs, each frame tagged with a 4-byte 802.1Q header containing a 12-bit VLAN ID (4,094 usable). Traffic between VLANs must go through a router or L3 switch.

??? question "Q4. Why can't a cloud provider just use VLANs to isolate customers?"
    Scale and topology. The 12-bit VLAN ID allows only 4,094 networks, while a cloud has millions of customer networks. VLANs also need L2 stretched across the data centre, which brings broadcast storms, STP-blocked links and huge MAC tables. Clouds instead use **overlays** such as VXLAN (24-bit IDs, about 16.7 million segments) or Geneve, tunnelled over a routed L3 fabric, plus SDN control planes that program each host's virtual switch.

??? question "Q5. How do you turn a Linux machine into a router with NAT?"
    Give it interfaces in both networks, enable forwarding with `sysctl -w net.ipv4.ip_forward=1`, make sure hosts on each side route via it (default gateway or static routes), and for internet access add `iptables -t nat -A POSTROUTING -s <private-subnet> -o <uplink> -j MASQUERADE`. Connection tracking then rewrites replies back to the original private hosts. Also set FORWARD-chain filter rules to allow only what's needed.

??? question "Q6. A packet from a container reaches the destination with TTL 61. The sender used 64. What does that tell you?"
    It crossed **three** routing hops (64 − 61 = 3). Each L3 hop decrements the TTL by one, while L2 switches and bridges don't touch it. In a container setup, the host's routing (for example the bridge to eth0) usually counts as one hop, so the rest are routers on the path. `traceroute` would list them.

??? question "Q7. Your 500 servers each hold 200 connections to one external API through a single NAT IP. What breaks, and how do you fix it?"
    500 × 200 = 100,000 concurrent connections to the same destination IP and port, but one NAT IP has only about 64,000 source ports, so new connections fail with SNAT port exhaustion. Fixes: add more NAT public IPs (2 IPs give about 128,000), reduce connections through pooling and keep-alive or HTTP/2 multiplexing, or use private connectivity (for example a private endpoint) that bypasses NAT.

??? question "Q8. What virtual devices does a typical container use, and what does each do?"
    A **network namespace** (its own interfaces, routes and iptables), a **veth pair** (one end `eth0` inside the container, the other on the host), plugged into a **bridge** (`docker0` or `cni0`) that switches between containers on the host, plus **iptables NAT** rules for outbound traffic (MASQUERADE) and published ports (DNAT). Multi-host networks add a **VXLAN** device or routing (BGP) to reach containers on other nodes.

## Further learning

<a class="video-card" href="https://www.youtube.com/watch?v=MGAaTqFct_I">
  <img src="https://img.youtube.com/vi/MGAaTqFct_I/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">Lower layers of the OSI model</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">What layers 1 and 2 actually do, and where hubs, switches and routers sit among them.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=aamG4-tH_m8">
  <img src="https://img.youtube.com/vi/aamG4-tH_m8/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">ARP: Mapping between IP and Ethernet</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">The broadcast that every switch floods and every router stops: why broadcast domains matter.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=VWJ8GmYnjTs">
  <img src="https://img.youtube.com/vi/VWJ8GmYnjTs/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">Hop-by-hop routing</span>
    <span class="video-card__meta">Ben Eater · YouTube</span>
    <span class="video-card__text">How each router picks the next hop from its routing table, as our Linux router did in section 3.</span>
  </span>
</a>

## References

1. IEEE Std 802.1Q-2022, *IEEE Standard for Local and Metropolitan Area Networks: Bridges and Bridged Networks* (VLAN tagging, MAC learning, spanning tree).
2. Linux kernel documentation, "Ethernet Bridging". [docs.kernel.org](https://docs.kernel.org/networking/bridge.html)
3. iproute2 manual pages: `ip-link(8)` (veth, vlan, vxlan, macvlan, bridge types) and `bridge(8)` (fdb, vlan). [man7.org](https://man7.org/linux/man-pages/man8/ip-link.8.html)
4. D. Plummer, RFC 826, "An Ethernet Address Resolution Protocol", 1982. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc826)
5. P. Srisuresh and K. Egevang, RFC 3022, "Traditional IP Network Address Translator (Traditional NAT)", 2001. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc3022)
6. M. Mahalingam et al., RFC 7348, "Virtual eXtensible Local Area Network (VXLAN)", 2014. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7348)
7. Open vSwitch documentation, "What Is Open vSwitch?". [docs.openvswitch.org](https://docs.openvswitch.org/en/latest/intro/what-is-ovs/)
