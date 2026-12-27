---
title: "Container Networking: Namespaces, veth, Bridges, VXLAN & CNI"
status: deep
description: "How container networking works: Linux namespaces, veth pairs, bridges and NAT in Docker, then VXLAN overlays, routing and CNI in Kubernetes."
---

A container's network is built from the virtual devices in the [previous post](network-devices.md): a **network namespace** for isolation, a **veth pair** as its cable, a **bridge** as its switch, and **iptables NAT** for the outside world. Kubernetes adds two requirements: every pod gets a routable IP across the whole cluster, and all this must be wired automatically by a **CNI plugin**, often over a **VXLAN overlay**. In this post we build each layer by hand in Linux, then map it to Docker and Kubernetes.

!!! tip "TL;DR: remember these five things"
    1. **A container's network is a network namespace:** its own interfaces, IPs, routes and iptables. `eth0` inside is one end of a **veth pair**, and the other end is plugged into a host **bridge** (`docker0`, `cni0`).
    2. **Docker's default bridge = bridge + NAT.** Outbound traffic is `MASQUERADE`d to the host IP, and `-p 8080:5000` is a `DNAT` rule. Containers aren't reachable by their own IPs from outside the host.
    3. **Kubernetes forbids that NAT between pods.** Every pod gets a unique IP and must reach every other pod directly, on any node.
    4. **Cross-node pod traffic is solved by an overlay** (VXLAN/Geneve: wrap L2 frames in UDP, 50 bytes of overhead, so the pod MTU drops to 1450) **or by routing** (BGP, cloud routes: no overhead, but the underlay must know pod routes).
    5. **CNI is a tiny contract:** the container runtime calls a plugin binary with `ADD`/`DEL` and a JSON config. Flannel, Calico, Cilium and OVN-Kubernetes are all implementations of it.

    **Memory hook: "Box, cable, switch, NAT; then tunnel or route; CNI wires it all."**

!!! abstract "Where this fits"
    **Path › Chapter:** Network & Communication › Networking Basics (post 4 of 5).

    **Prerequisites:** [Network Devices](network-devices.md) (bridge, veth, router, NAT, VXLAN in the device table).

## The problem: why is this needed?

PicShare moves to containers. Each server will run about **50 containers**, and the cluster has **200 servers**. That's 10,000 containers, created and destroyed many times a day. Each one needs:

- its own network stack, so two containers can both listen on port 8080,
- an IP address, and a way to reach other containers, on the **same** host and on **other** hosts,
- a way out to the internet, and a way in for users, and
- all of it set up in **under a second** when the container starts, with nobody typing `ip link` commands.

```mermaid
flowchart TD
    A["Processes share the host's network stack"] -- "Port clashes; every process sees every interface" --> B["1. Network namespaces + veth"]
    B -- "Isolated, but containers can't reach each other" --> C["2. Bridge + NAT: Docker's model"]
    C -- "NAT hides pod IPs; only works inside one host" --> D["3. Multi-host: VXLAN overlay or routing"]
    D -- "Must be wired per pod, on every node, automatically" --> E["4. Kubernetes model & CNI plugins"]
    E -- "On-prem tricks; the cloud has its own virtual network" --> F["<span style='color:#fff'>Next post: Cloud Networking</span>"]
    style F fill:#3c5ac8
```

## 1. Network namespaces and veth pairs

!!! question "Why needed?"
    Without isolation, two containers can't both bind port 8080, and any process can sniff or reconfigure the host's interfaces. A **network namespace** gives each container a private copy of the whole network stack.

A **network namespace** contains its own interfaces, IP addresses, routing table, ARP table, iptables rules and sockets. A new namespace has only a loopback interface, which is down. Containers (Docker, containerd, CRI-O) create one per container, or per **pod** in Kubernetes: all containers in a pod share one network namespace, so they talk over `localhost`.

To connect a namespace to anything, you use a **veth pair**: two virtual interfaces joined like a cable. One end goes inside the container and is renamed `eth0`. The other stays on the host. The commands are exactly what a runtime does:

```bash
ip netns add c1
ip link add c1-eth0 type veth peer name veth-c1
ip link set c1-eth0 netns c1                    # one end into the container
ip netns exec c1 ip link set c1-eth0 name eth0  # containers always see "eth0"
ip netns exec c1 ip addr add 172.17.0.2/16 dev eth0
ip netns exec c1 ip link set eth0 up
```

??? note "Finding a Docker container's namespace and veth on a real host"
    Docker keeps namespaces under `/var/run/docker/netns/` rather than `/var/run/netns/`, so `ip netns` can't see them until you link one in:

    ```bash
    pid=$(docker inspect -f '{{.State.Pid}}' <container>)
    sudo ln -s /proc/$pid/ns/net /var/run/netns/mycontainer
    sudo ip netns exec mycontainer ip addr     # shows eth0@ifN
    ip link | grep "^N:"                       # host side: vethXXXX@ifM master docker0
    ```

    The `@ifN` suffix is the interface index of the **peer** end, which is how you match a container's `eth0` to its host-side veth. `nsenter --net=/proc/$pid/ns/net` does the same without the symlink. It's also what `kubectl debug` with an ephemeral container gives you inside a pod.

!!! failure "Drawback"
    A veth pair connects exactly **two** endpoints. With 50 containers on a host, you'd need a pair between every two containers. And nothing yet connects them to the outside world.

!!! success "What came next"
    Plug every container's veth into one **bridge** (a software switch), make the bridge their default gateway, and NAT their traffic out of the host. That's Docker's default network.

## 2. Bridge + NAT: Docker's single-host model

!!! question "Why needed?"
    It's the simplest working model, used by Docker, Podman and libvirt by default. Its NAT rules also explain the port publishing (`-p`) that every developer uses daily.

On startup, Docker creates the bridge **`docker0`** with `172.17.0.1/16`. Each container gets a veth into it, an IP from `172.17.0.0/16`, and a default route via `172.17.0.1`. Docker then adds iptables rules:

- **`MASQUERADE`** in `POSTROUTING` for traffic from `172.17.0.0/16` leaving through anything other than `docker0`, so outbound traffic uses the host's IP.
- **`DNAT`** in `PREROUTING` (via the `DOCKER` chain) for each published port: `-p 8080:5000` rewrites `host:8080` to `container-ip:5000`.

### 2.1 Lab: rebuilding Docker's network by hand

We recreated this setup with namespaces: a `host` namespace with bridge `cbr0` (172.17.0.1/16) and an uplink `198.51.100.2`, two containers `c1` and `c2`, and an `inet` namespace playing "the internet" (198.51.100.1).

<figure markdown="span">
  ![A host with bridge cbr0, two containers attached by veth pairs, iptables NAT, and an uplink to an internet client](img/docker-bridge.svg){ width="740" }
  <figcaption>Our hand-built copy of Docker's default network. The bridge switches between containers, MASQUERADE handles outbound traffic, and DNAT publishes a port.</figcaption>
</figure>

Real results:

| Test | Result | Why |
|---|---|---|
| `c1` → `c2` (172.17.0.3) | `ttl=64`, 0% loss | Same bridge: pure L2 switching, no router hop |
| `c1` → internet, no NAT rule | 100% loss | The internet has no route back to `172.17.0.0/16`, a private range |
| Add `MASQUERADE` rule | `ttl=63`, 0% loss | Host routes (one hop) and rewrites the source to `198.51.100.2` |
| Internet → `198.51.100.2:8080`, DNAT to `172.17.0.2:5000` | `{"msg":"Hello from c1"}` | Port publishing |

The NAT table after the test (real output, columns trimmed):

```text
Chain PREROUTING
 pkts target  prot  destination    tcp dpt:8080 to:172.17.0.2:5000
    1 DNAT    tcp   198.51.100.2
Chain POSTROUTING
 pkts target      source          out
    1 MASQUERADE  172.17.0.0/16   !cbr0
```

These are the same two rule types `iptables -t nat -vnL` shows on any Docker host, with Docker's own chain names (`DOCKER`) in between.

??? note "Docker network drivers in one table"
    | Driver | What it builds | Use when |
    |---|---|---|
    | `bridge` (default) | `docker0` + veth + NAT | Single-host dev and test |
    | User-defined bridge (`docker network create webnet`) | A new bridge `br-<id>` plus **embedded DNS** (containers resolve each other by name) | Multi-container apps on one host (Compose) |
    | `host` | No namespace: shares the host's stack | Max performance, no port mapping |
    | `macvlan` / `ipvlan` | Container gets an address on the physical LAN | Legacy apps that need a "real" IP |
    | `overlay` | VXLAN between Docker hosts (Swarm) | Multi-host without Kubernetes |
    | `none` | Loopback only | Batch jobs with no network |

!!! failure "Drawback"
    Two big limits. First, **NAT hides container identity**: a service on another host sees the *host's* IP, not which container called, and every exposed service needs a unique host port. Second, it only works **inside one host**: `172.17.0.2` on server A and `172.17.0.2` on server B are different containers with the same IP, and neither is reachable from the other host.

!!! success "What came next"
    Give each host its own slice of one cluster-wide range (say `10.244.1.0/24` on node 1, `10.244.2.0/24` on node 2), then connect the hosts, either by **tunnelling** pod traffic in an overlay or by **routing** it.

## 3. Multi-host: overlay (VXLAN) or routing

!!! question "Why needed?"
    Pods on different nodes must talk directly. The physical network, though, only knows the **nodes'** IPs, not the pods'. There are only two ways out: hide pod packets inside node-to-node packets (**overlay**), or teach the network the pod routes (**routing**).

### 3.1 VXLAN overlay

**VXLAN** (RFC 7348 [1]) wraps a complete Ethernet frame inside a **UDP packet** (port 4789) between two hosts, called **VTEPs** (VXLAN tunnel endpoints). A 24-bit **VNI** identifies the virtual network, which allows about 16.7 million networks versus 4,094 VLANs. To the pods, it looks like they're on one big switch. To the physical network, it's ordinary UDP between nodes.

In our lab, two "nodes" (`nodeA` 192.168.50.10, `nodeB` 192.168.50.20) each have a bridge and one pod in `10.244.0.0/16`:

```bash
# on nodeA
ip link add vxlan101 type vxlan id 101 dev ul-a remote 192.168.50.20 dstport 4789
ip link set vxlan101 master br0 && ip link set vxlan101 up
# on nodeB: the same, with remote 192.168.50.10
```

Before the VXLAN link, `p1 → p2` had 100% loss. After it, the ping works, and a capture on the **underlay** interface shows the pod's packet inside a UDP envelope (real output):

```text
IP 192.168.50.10.35768 > 192.168.50.20.4789: VXLAN, flags [I] (0x08), vni 101
IP 10.244.0.2 > 10.244.0.3: ICMP echo request, id 1633, seq 1, length 64
```

The outer line is node-to-node UDP. The inner line is the pod-to-pod packet. The node's forwarding table shows that the remote pod's MAC address was learned **behind a remote VTEP**:

```console
$ bridge fdb show dev vxlan101
ea:ce:84:39:c6:ce dst 192.168.50.20 self
00:00:00:00:00:00 dst 192.168.50.20 via ul-a self permanent
```

<figure markdown="span">
  ![Two nodes each with a pod, a bridge and a VXLAN device, connected over the underlay by UDP 4789; below, the encapsulated packet with 50 bytes of extra headers](img/vxlan-overlay.svg){ width="740" }
  <figcaption>VXLAN carries pod frames between nodes inside UDP. The 50 bytes of outer headers are why overlay pod networks use an MTU of 1450 on a 1500-byte underlay.</figcaption>
</figure>

!!! example "Worked example: the MTU black hole, measured"
    VXLAN adds 14 (outer Ethernet) + 20 (outer IP) + 8 (UDP) + 8 (VXLAN) = **50 bytes**. On a 1,500-byte underlay, the inner packet can be at most 1,500 − 50 = **1,450 bytes**. Linux set the VXLAN device's MTU to exactly that (`ip -d link` showed `mtu 1450`). But our pod's `eth0` still said **1500**. We tested with "don't fragment" pings:

    | Ping payload (`-s`) | IP packet size | Result |
    |---|---|---|
    | 1,472 | 1,472 + 28 = 1,500 | **100% loss**, silently dropped |
    | 1,422 | 1,422 + 28 = 1,450 | 0% loss |

    Small requests work and large ones hang. That's the classic symptom of an MTU mismatch, and why CNI plugins set the pod MTU to the underlay MTU minus the overlay overhead (or use jumbo frames, 9,001 B on AWS, in the underlay).

    Overhead cost: 50 ÷ 1,500 = **3.3%** of bandwidth, plus CPU for encapsulation (NICs with VXLAN offload remove most of it).

### 3.2 Routing instead of tunnelling

The alternative is **no encapsulation**: each node announces "pods `10.244.2.0/24` live behind me (192.168.50.20)" and the network routes pod IPs natively. Calico does this with **BGP**, and cloud CNIs (AWS VPC CNI, Azure CNI) program the **cloud's own route tables** or give pods real VPC IPs.

| | Overlay (VXLAN / Geneve) | Routed (BGP / cloud routes) |
|---|---|---|
| Underlay must know pod IPs? | No: only node IPs | Yes |
| Overhead | 50 B per packet + encap CPU | None |
| MTU | Reduced (for example 1450) | Full |
| Works across L3 networks / clouds | Yes, anywhere UDP flows | Needs BGP peering or cloud route support |
| Debugging | Harder: two layers of headers | Easier: plain IP |
| Examples | Flannel (VXLAN), Calico VXLAN mode, OVN-Kubernetes (Geneve), Cilium tunnel mode | Calico BGP, Cilium native routing, AWS VPC CNI |

!!! failure "Drawback"
    We still configured everything **manually**: picking each pod's IP, creating veths, attaching bridges, setting MTUs and VTEP peers. Kubernetes starts and stops pods every few seconds on hundreds of nodes, and different clusters want different implementations (overlay, BGP, eBPF, cloud-native). The orchestrator shouldn't hard-code any of them.

!!! success "What came next"
    Kubernetes defines **what** the network must provide (its networking model) and delegates **how** to a pluggable **CNI** plugin.

## 4. The Kubernetes network model and CNI

!!! question "Why needed?"
    Every Kubernetes cluster you'll design, operate or interview about sits on this contract. Knowing where the CNI plugin's job ends and where kube-proxy, Services and NetworkPolicy begin is what lets you debug "pod can't reach service" quickly.

### 4.1 The model

The Kubernetes networking model [2] requires:

1. **Every pod gets its own IP address**, unique across the cluster.
2. **Pods can reach all other pods on any node without NAT.** The source IP a pod sees is the real pod IP.
3. **Agents on a node** (kubelet, system daemons) can reach all pods on that node.

Containers in the same pod share one network namespace and talk over `localhost`. Notice what the model *doesn't* say: overlay or routing, bridge or eBPF. That's the plugin's choice.

### 4.2 CNI: the plugin contract

The **Container Network Interface** [3] is a small specification. When the kubelet asks the container runtime (containerd or CRI-O) to start a pod, the runtime creates the pod's network namespace, then executes a CNI **plugin binary** (from `/opt/cni/bin`) with:

- environment variables such as `CNI_COMMAND=ADD`, `CNI_NETNS=/var/run/netns/…`, `CNI_IFNAME=eth0`, and
- a JSON network configuration on stdin (from `/etc/cni/net.d/`).

The plugin creates the interface, assigns an IP (often by calling an **IPAM** plugin such as `host-local`), sets up routes, and prints the result as JSON. `DEL` undoes it when the pod is removed. `CHECK` and `VERSION` complete the core verbs.

```mermaid
sequenceDiagram
    participant K as kubelet
    participant R as Runtime (containerd / CRI-O)
    participant P as CNI plugin (e.g. bridge)
    participant I as IPAM plugin (host-local)
    K->>R: RunPodSandbox(pod)
    R->>R: create network namespace
    R->>P: CNI_COMMAND=ADD + JSON config
    P->>I: allocate IP from node range 10.244.1.0/24
    I-->>P: 10.244.1.17/24, gw 10.244.1.1
    P->>P: veth pair, attach to cni0, set IP, routes, MTU
    P-->>R: result JSON (interfaces, IPs, routes)
    R-->>K: sandbox ready, pod IP 10.244.1.17
```

!!! example "Worked example: planning pod IP ranges"
    PicShare's cluster: up to 200 nodes, and the kubelet's default limit of **110 pods per node**.

    - Per node, 110 pods need at least 110 addresses. A `/25` (128) is the smallest fit, but the common default is a **`/24` (256)** per node for headroom.
    - Cluster pod CIDR: 200 nodes × 256 = 51,200 addresses, so a `/16` (65,536) holds 65,536 ÷ 256 = **256 nodes** at most.
    - Growth to 400 nodes would need a `/15`. Pick the cluster CIDR for the **largest** size you'll ever reach, because changing it later usually means rebuilding the cluster. And make sure it doesn't overlap the VPC, on-prem or VPN ranges you'll need to reach.

### 4.3 Popular CNI plugins

| Plugin | Data path | Cross-node | Network policy | Known for |
|---|---|---|---|---|
| **Flannel** | Linux bridge | VXLAN (default) or host-gw | No (pair with Calico) | Simplicity |
| **Calico** | Routed (no bridge) or eBPF | BGP, or VXLAN / IP-in-IP | Yes, rich | Routing without overlay, large clusters |
| **Cilium** | **eBPF** programs in the kernel | Native routing or VXLAN/Geneve | Yes, L3–L7 | Performance, observability (Hubble), kube-proxy replacement |
| **OVN-Kubernetes** | Open vSwitch | **Geneve** overlay | Yes | Default in OpenShift; logical routers and switches via OVN |
| **AWS VPC CNI** | Pod gets a real VPC IP (secondary ENI IP) | Native VPC routing | With add-ons | No overlay, but uses VPC IPs (plan subnets carefully) |

### 4.4 Services: where kube-proxy comes in

Pods die and get new IPs, so clients call a **Service** (a stable virtual IP, the ClusterIP) instead. CNI doesn't implement Services. **kube-proxy** (or Cilium's eBPF replacement) does, by programming DNAT rules on **every node**: "packets to `10.96.0.50:80` → pick one of the backend pod IPs". In the default iptables mode, the rules look like this (abridged, illustrative):

```text
-A KUBE-SERVICES -d 10.96.0.50/32 -p tcp --dport 80 -j KUBE-SVC-FEED
-A KUBE-SVC-FEED -m statistic --mode random --probability 0.33333 -j KUBE-SEP-POD1
-A KUBE-SVC-FEED -m statistic --mode random --probability 0.50000 -j KUBE-SEP-POD2
-A KUBE-SVC-FEED -j KUBE-SEP-POD3
-A KUBE-SEP-POD1 -p tcp -j DNAT --to-destination 10.244.1.17:8080
```

It's the same `DNAT` we wrote by hand for Docker, generated automatically and spread randomly across backends (1/3, then 1/2 of the remaining 2/3, then the rest, so each backend gets 1/3). Because iptables evaluates rules one after another, clusters with tens of thousands of Services move to the **IPVS**, **nftables** or **eBPF** modes, which use hash lookups instead.

!!! failure "Drawback"
    Everything here assumes **you own the network**: you can run BGP, choose MTUs, and send VXLAN between hosts. In a public cloud, the "physical" network is itself a virtual network run by the provider, with its own rules about which IPs exist, how routes work, and what traffic is allowed.

!!! success "What came next"
    **Cloud networking**: VPCs, subnets, route tables, security groups, NAT gateways and private connectivity. These are the provider's version of every device in this chapter. That's the [final post](cloud-networking.md) of Networking Basics.

## Trade-offs at a glance

| Decision | Options | Guidance |
|---|---|---|
| Single-host container network | Default bridge / user-defined bridge / host | User-defined bridge for apps (gives DNS by name). Host mode only when you need raw performance. |
| Cross-node pod traffic | Overlay (VXLAN/Geneve) / routed (BGP, cloud routes) | Overlay works anywhere with zero underlay changes. Routing gives full MTU, no overhead, and easier debugging, but needs underlay cooperation. |
| Pod MTU | Underlay MTU − overhead / jumbo-frame underlay | Always set it explicitly. Mismatches cause "big requests hang" bugs. |
| CNI plugin | Flannel / Calico / Cilium / OVN-K / cloud-native | Simplicity → Flannel. Policy + BGP → Calico. eBPF, L7 policy and observability → Cilium. OpenShift → OVN-K. Pods as first-class VPC citizens → cloud CNI. |
| Service implementation | iptables / IPVS / nftables / eBPF | iptables is fine for small clusters. Very large Service counts need hash-based modes. |
| Pod CIDR size | Small / generous | Size for maximum future nodes × per-node block, and avoid overlap with every network you'll peer with. |

## Interview questions

??? question "Q1. What actually isolates a container's network, and how does traffic get out of it?"
    A **network namespace** gives the container its own interfaces, routes, iptables and sockets. A **veth pair** connects it to the host: one end is `eth0` in the container, the other is attached to a **bridge** (`docker0`/`cni0`) that acts as a switch and default gateway. Outbound traffic is routed by the host and source-NATed (`MASQUERADE`) to the host IP. Inbound published ports are `DNAT`ed from a host port to the container IP and port.

??? question "Q2. What does `docker run -p 8080:5000` do at the network level?"
    It adds a DNAT rule (in Docker's `DOCKER` chain, reached from `PREROUTING`) that rewrites packets arriving at the host on TCP 8080 to the container's IP on port 5000, with connection tracking rewriting replies back. Depending on settings, Docker may also start `docker-proxy` (the userland proxy) for traffic from the host itself. Outbound replies follow the conntrack entry, not the MASQUERADE rule.

??? question "Q3. State the Kubernetes networking model. Why does it forbid NAT between pods?"
    Every pod has a unique cluster-wide IP. Pods on any node can reach pods on any other node without NAT, and node agents can reach local pods. Avoiding NAT means a pod sees the **real source IP** of its caller, which is needed for network policies, logging and auditing. It also removes port-mapping coordination, and lets a pod behave like a VM or host on a flat network.

??? question "Q4. Compare a VXLAN overlay with BGP-routed pod networking."
    **Overlay:** pod frames are wrapped in UDP between nodes, so the underlay only needs node-to-node reachability. It works on any network, but costs 50 bytes per packet (pod MTU 1450 on a 1500 underlay), adds encap/decap CPU, and makes captures harder to read. **Routed:** nodes advertise their pod CIDRs (BGP or cloud route tables), so packets travel natively with full MTU and no overhead, but the underlay must accept and route pod prefixes. That's sometimes impossible in locked-down or cloud networks.

??? question "Q5. Small HTTP requests between pods work, but large uploads hang. What do you suspect, and how do you confirm it?"
    An **MTU mismatch**. The pod interface thinks it can send 1,500-byte packets, but the overlay path only carries 1,450 (VXLAN adds 50 bytes), and the oversized packets are dropped, often silently if ICMP "fragmentation needed" messages are filtered. Confirm with `ping -M do -s 1472` (fails) versus `-s 1422` (works), and compare `ip link` MTUs on the pod, the VXLAN device and the underlay. Fix: set the CNI MTU correctly, or raise the underlay MTU (jumbo frames).

??? question "Q6. What happens, step by step, when the kubelet starts a pod?"
    The kubelet calls the runtime's `RunPodSandbox`. The runtime creates a network namespace (and a pause container that holds it), then runs the CNI plugin with `CNI_COMMAND=ADD`, the netns path, the interface name and the JSON config. The plugin creates the veth pair, attaches it (bridge, OVS, or eBPF-routed), asks IPAM for an IP from the node's range, sets routes and MTU, and returns the result. The runtime starts the app containers inside that namespace, and the kubelet reports the pod IP to the API server, which updates Service endpoints.

??? question "Q7. A cluster uses a /16 pod CIDR with a /24 per node. What's the node limit, and what happens if you need more?"
    65,536 ÷ 256 = **256 nodes**. Beyond that, the controller can't allocate node ranges, and new nodes get no pod CIDR (pods stay pending or fail networking). Options: smaller per-node blocks (a `/25` still fits 110 pods), adding secondary pod CIDRs if the CNI supports it, or building a new cluster with a bigger range. That's why the pod CIDR is chosen up front for the maximum cluster size and checked against every network you'll need to reach.

??? question "Q8. How does a ClusterIP Service reach a pod if no interface owns the Service IP?"
    The ClusterIP is virtual. kube-proxy (or an eBPF dataplane) programs rules on every node that match the Service IP and port and DNAT the packet to one backend pod IP, chosen randomly (iptables), round-robin or by hash (IPVS/eBPF). Connection tracking rewrites replies. So the "load balancer" is distributed across every node, in the kernel, right where the client pod runs.

## Further learning

Good video walk-throughs for this topic were hard to verify from here, so these are written, hands-on alternatives:

- **iximiuz Labs**, "How Container Networking Works: Building a Bridge Network From Scratch". It rebuilds `docker0` step by step, like section 2. [labs.iximiuz.com](https://labs.iximiuz.com/tutorials/container-networking-from-scratch)
- **Kubernetes documentation**, "Cluster Networking", the official statement of the model in section 4. [kubernetes.io](https://kubernetes.io/docs/concepts/cluster-administration/networking/)

## References

1. M. Mahalingam et al., RFC 7348, "Virtual eXtensible Local Area Network (VXLAN)", 2014. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7348)
2. Kubernetes documentation, "Cluster Networking" and "Services, Load Balancing, and Networking". [kubernetes.io](https://kubernetes.io/docs/concepts/services-networking/)
3. Container Network Interface specification (CNCF). [github.com/containernetworking/cni](https://github.com/containernetworking/cni/blob/main/SPEC.md)
4. Docker documentation, "Networking overview" and "Packet filtering and firewalls" (iptables rules). [docs.docker.com](https://docs.docker.com/engine/network/)
5. J. Gross, I. Ganga and T. Sridhar (eds.), RFC 8926, "Geneve: Generic Network Virtualization Encapsulation", 2020. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc8926)
6. Linux manual page `ip-netns(8)`. [man7.org](https://man7.org/linux/man-pages/man8/ip-netns.8.html)
