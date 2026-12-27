---
title: "OpenShift Virtualization: VMs on Kubernetes with KubeVirt"
status: deep
description: "Run virtual machines next to containers on OpenShift: KubeVirt architecture, VM creation, networking, storage, live migration and moving VMs from VMware."
---

**OpenShift Virtualization** runs ordinary virtual machines (VMs) as Kubernetes objects, next to containers, on the same OpenShift cluster. This post starts from what a hypervisor does, compares how AWS, VMware, OpenStack and Red Hat Virtualization built their platforms, and then covers what you do every day with OpenShift VMs: create them, network them, give them disks, move them, and keep them running (scheduling, high availability, backup).

!!! tip "TL;DR: remember these five things"
    1. **A VM is a QEMU/KVM process inside a pod.** The `virt-launcher` pod holds libvirt and QEMU; `virt-controller` turns a `VirtualMachine` (VM) into a `VirtualMachineInstance` (VMI) and a pod; `virt-handler` on each node starts it.
    2. **One operator, one CR.** The HyperConverged Operator (HCO) reads one `HyperConverged` CR and deploys KubeVirt, CDI (disks), CNAO (network add-ons) and SSP (templates). NMState, MTV and ODF are separate operators.
    3. **Networking = pod network + extra NICs.** `eth0` is the pod network (masquerade NAT, IP changes). Extra NICs come from Multus NetworkAttachmentDefinitions (NADs): Linux bridge, OVN **localnet** (physical VLAN) or OVN **layer2** (cluster-only overlay). NMState builds the node side. Primary **UDNs** give a VM a stable IP.
    4. **Disks are PVCs.** A **DataVolume** creates a PVC and fills it (URL, registry, clone, upload, blank). The **StorageProfile** picks access and volume mode. Use **Block + RWX** for speed and live migration.
    5. **Move it, keep it alive, back it up.** *Live migration* moves a running VM between nodes (`VirtualMachineInstanceMigration`, `MigrationPolicy`, needs RWX). **MTV** imports from vSphere/RHV/OpenStack/OVA (`Provider`, `NetworkMap`, `StorageMap`, `Plan`, `Migration`; cold or warm). Day 2: `runStrategy` + `evictionStrategy` + NodeHealthCheck for HA, affinity/taints/descheduler for placement, **OADP** (Velero + kubevirt plug-in) for backups.

    **Memory hook: "VM in a pod. HCO installs, CDI fills disks, NMState builds roads, Multus plugs doors, VMIM moves RAM, MTV moves estates, OADP saves them."**

!!! abstract "Where this fits"
    **Path › Chapter:** Compute › Compute Platforms (after Kubernetes).

    **Prerequisites:** [Container Networking](../../network/networking/container-networking.md) (veth, bridges, VXLAN/Geneve, CNI), [Network Devices](../../network/networking/network-devices.md) (bridges, VLANs) and [Block & File Storage](../../storage/files-search/block-file-storage.md) (PV, PVC, CSI, RWO vs RWX).

## The problem: why is this needed?

**Running example: "LegacyBank".** A bank runs 400 VMs on VMware vSphere: Windows app servers, an Oracle database, a mainframe gateway. New services are containers on OpenShift. Two platforms means two teams, two consoles, two licences and two sets of networking rules. The VMs cannot be containerised soon (vendor-certified OS, kernel modules, Windows).

**Goal:** run both on one OpenShift cluster, keep VM IPs on the bank's VLANs, and move off vSphere with minimal downtime.

```mermaid
flowchart TD
    A["1. Bare metal: one OS per server"] -- "Servers 10-15 % busy; new server takes weeks" --> B["2. Hypervisor + VMs (VMware, KVM)"]
    B -- "Manual, per-host; no self-service API" --> C["3. IaaS clouds (EC2, OpenStack)"]
    C -- "VMs and containers live on separate stacks and teams" --> D["4. Containers on Kubernetes"]
    D -- "Some apps can't be containerised (Windows, kernels, vendor OS)" --> E["<span style='color:#fff'>5. KubeVirt / OpenShift Virtualization</span>"]
    E -- "Moving 400 VMs from vSphere without long downtime" --> F["6. MTV: warm migration into the cluster"]
    F -- "Now they must stay placed, survive node failures and be backed up" --> G["7. Day 2: scheduling, HA, OADP backup"]
    style E fill:#3c5ac8
```

## Part 1 — Virtualization and how platforms built it { .part }

### 1. What virtualization is

!!! question "Why needed?"
    A physical server running one app is mostly idle. Virtualization splits one machine into many isolated machines, each with its own kernel.

- **Hypervisor (VMM, virtual machine monitor):** software that gives each guest virtual CPUs, memory, disks and NICs, and stops guests touching real hardware or each other.
- **Host** = the physical machine; **guest** = the OS inside a VM.
- **Type 1** runs on the hardware (ESXi, KVM in Linux, Nitro). **Type 2** runs as an app on a desktop OS (VirtualBox).
- **Hardware support:** Intel VT-x / AMD-V run guest code directly on the CPU; EPT/NPT (nested page tables) translate guest memory in hardware.
- **The KVM stack** (used by OpenStack, RHV and OpenShift): **KVM** is a Linux kernel module (`/dev/kvm`) that runs vCPUs; **QEMU** is the user-space process that emulates devices; **libvirt** is the management API that starts QEMU from an XML "domain" definition. **virtio** is the paravirtual device standard (fast NIC/disk drivers in the guest).

<figure markdown="span">
  ![Three stacks: Type 1 hypervisor on hardware, Type 2 hypervisor on a host OS, and containers sharing one kernel](img/hypervisor-types.svg){ width="700" }
  <figcaption>VMs carry their own kernel, so any OS runs. Containers share the host kernel, so they are smaller and faster but Linux-only.</figcaption>
</figure>

!!! example "Worked example: consolidation"
    LegacyBank's 400 servers average 12 % CPU. On 64-core hosts at a safe 60 % target: `400 × 8 cores × 0.12 ÷ (64 × 0.6) ≈ 10 hosts` instead of 400 (CPU only; RAM usually decides, see Q4).

!!! failure "Drawback"
    A hypervisor alone is one host. Placing, moving and protecting thousands of VMs needs a management layer, and every vendor built a different one.

!!! success "What came next"
    Management platforms: vCenter, EC2, OpenStack, RHV, and finally Kubernetes itself.

### 2. How AWS, VMware, OpenStack, RHV and OpenShift implemented it

!!! question "Why needed?"
    Every platform has the same five layers. Knowing the mapping lets you translate vSphere or OpenStack skills into OpenShift terms.

<figure markdown="span">
  ![Grid of five platforms by manager, node agent, hypervisor, disks and network](img/platform-stacks.svg){ width="720" }
  <figcaption>Same layers, different names. Four of the five use KVM; OpenShift moves QEMU into a pod and replaces the manager with Kubernetes controllers.</figcaption>
</figure>

| Platform | Hypervisor | Management | Signature ideas |
|---|---|---|---|
| **AWS EC2** (2006) | Xen first; **Nitro** since C5 (2017): a minimal **KVM-based** hypervisor, with networking, EBS and management offloaded to Nitro cards [1] | EC2 API, regional control plane | Self-service API, no live migration exposed to users; instance retirement instead |
| **VMware vSphere** | **ESXi** (own VMkernel, type 1) | **vCenter**: DRS (load balancing), HA, vMotion (live migration) | Mature ops, shared VMFS/vSAN datastores, port groups on vDS switches |
| **OpenStack** (2010) | Mostly **KVM via libvirt** | **Nova** (compute), Neutron (network), Cinder (block), Glance (images), Keystone (identity) | Open-source private IaaS, multi-tenant APIs |
| **Red Hat Virtualization (RHV, oVirt)** | **KVM via libvirt** | **RHV-M engine** (Java + PostgreSQL) talks to **VDSM** on each host | Datacenter virtualization; 4.4 is the last release, and Red Hat points customers to OpenShift Virtualization [2] |
| **OpenShift Virtualization** | **KVM via libvirt**, inside a pod | **Kubernetes API** + KubeVirt controllers | VMs are CRs: GitOps, RBAC, NetworkPolicy, same nodes as containers |

**KubeVirt** is the upstream project, started by Red Hat and a CNCF incubating project since 2022 [3]. OpenShift Virtualization is Red Hat's supported build of it.

!!! failure "Drawback"
    Separate VM platforms keep VMs and containers apart: two schedulers, two networks, two storage stacks, two teams.

!!! success "What came next"
    Run the VM *as a pod* so Kubernetes schedules, networks and stores it. Part 2.

## Part 2 — Creating VMs on OpenShift { .part }

### 3. Architecture: a VM is a process in a pod

!!! question "Why needed?"
    To debug a VM you need to know which component owns each step.

<figure markdown="span">
  ![KubeVirt architecture: virt-api, kube-apiserver, virt-controller, virt-operator in the cluster; on the node kubelet, virt-handler and the virt-launcher pod containing virt-launcher, virtqemud and qemu-kvm](img/kubevirt-architecture.svg){ width="720" }
  <figcaption>Redrawn from the KubeVirt component model (adapted from Red Hat DO346, figure 1.5). Only kube-apiserver talks to etcd; everything else watches objects through it.</figcaption>
</figure>

| Component | Kind | Job |
|---|---|---|
| **virt-api** | Deployment | Validating/mutating webhooks for VM specs; proxies `console`, VNC, guest-agent calls |
| **virt-controller** | Deployment | VM → VMI, VMI → `virt-launcher` pod; creates the target pod during migration |
| **virt-handler** | DaemonSet | Node agent: takes over once the VMI has a `nodeName`, tells the launcher to start the domain, reports status |
| **virt-launcher** | One pod per VM | `compute` container: virt-launcher → **virtqemud** (libvirt) → **qemu-kvm** |
| **virt-operator** | Deployment | Installs and upgrades the components above |

What happens on `virtctl start` (reconcile loops, not direct calls):

```mermaid
sequenceDiagram
    participant U as oc / virtctl
    participant A as kube-apiserver (+virt-api webhook)
    participant C as virt-controller
    participant S as kube-scheduler
    participant H as virt-handler (node)
    participant L as virt-launcher pod
    U->>A: PATCH VM runStrategy=Always (start)
    C-->>A: watch VM: create VMI (Pending)
    C-->>A: watch VMI: create virt-launcher pod
    S-->>A: bind pod to node (Scheduling)
    C-->>A: pod running: VMI.status.nodeName set (Scheduled)
    H-->>A: watch VMI on my node
    H->>L: gRPC SyncVMI (domain spec)
    L->>L: libvirt defines domain, qemu-kvm boots guest
    H->>A: VMI phase = Running, IPs from guest agent
```

!!! example "Worked example: what the VM costs the node"
    A `u1.medium` VM (1 vCPU, 4 GiB) requests 4 GiB plus launcher **overhead** (QEMU, libvirt, page tables, roughly 200–300 MiB; KubeVirt computes it per VM). 60 such VMs on a 256 GiB worker: `60 × ~4.25 GiB ≈ 255 GiB`, so ~60 is the ceiling before reserves. The scheduler counts this from the pod's memory request (check `oc get pod virt-launcher-… -o jsonpath='{.spec.containers[0].resources}'`). The overhead range is an estimate; measure it on your version.

### 4. The operators and their CRs

!!! question "Why needed?"
    Everything is installed and tuned through CRs. Knowing which operator owns which CR tells you where to change a setting.

<figure markdown="span">
  ![HyperConverged CR reconciled by HCO, which deploys virt-operator, cdi-operator, cluster-network-addons-operator, ssp-operator, hostpath-provisioner-operator and aaq-operator](img/virt-operators.svg){ width="720" }
  <figcaption>Adapted from Red Hat DO346 figure 1.6. You edit the <code>HyperConverged</code> CR; HCO rewrites the child CRs, so edits to <code>KubeVirt</code> or <code>CDI</code> directly are reverted.</figcaption>
</figure>

| Operator | CRs you meet | Purpose |
|---|---|---|
| **HCO** (OpenShift Virtualization) | `HyperConverged` | Single knob: feature gates, live-migration limits, eviction strategy, node placement |
| virt-operator | `KubeVirt`, `VirtualMachine`, `VirtualMachineInstance`, `VirtualMachineInstanceMigration`, `MigrationPolicy`, `VirtualMachineSnapshot`, `VirtualMachineClone` | VM lifecycle |
| CDI | `DataVolume`, `DataSource`, `DataImportCron`, `StorageProfile` | Disk import, clone, upload |
| CNAO | (deploys bridge CNI, kubemacpool) | Secondary-network plumbing for VMs |
| SSP | `VirtualMachineClusterInstancetype`, `VirtualMachineClusterPreference`, templates | Sizes, OS defaults, golden images |
| **NMState** (separate) | `NodeNetworkConfigurationPolicy` (NNCP), `NodeNetworkConfigurationEnactment` (NNCE), `NodeNetworkState` (NNS) | Node bridges, bonds, VLANs |
| **MTV** (separate) | `Provider`, `NetworkMap`, `StorageMap`, `Plan`, `Migration` | Import VMs from other platforms |

### 5. A VM manifest, piece by piece

<figure markdown="span">
  ![Object graph: VM to VMI to virt-launcher pod; instancetype and preference feed the VM; dataVolumeTemplates create a DataVolume from a DataSource, which fills a PVC bound to a PV](img/vm-objects.svg){ width="720" }
  <figcaption>The VM is the durable object. The VMI and pod exist only while it runs.</figcaption>
</figure>

```yaml title="rhel9-app.yaml: boot from the golden RHEL 9 image, pod network, cloud-init"
apiVersion: kubevirt.io/v1
kind: VirtualMachine
metadata:
  name: app01
  namespace: legacybank
spec:
  runStrategy: Always            # Always | RerunOnFailure | Manual | Halted
  instancetype:
    name: u1.medium              # 1 vCPU, 4 GiB
  preference:
    name: rhel.9                 # virtio bus, firmware, clock for RHEL 9
  dataVolumeTemplates:
  - metadata:
      name: app01-root
    spec:
      sourceRef:
        kind: DataSource
        name: rhel9
        namespace: openshift-virtualization-os-images
      storage:
        resources:
          requests:
            storage: 30Gi        # access/volume mode come from the StorageProfile
  template:
    metadata:
      labels:
        app: app01
    spec:
      domain:
        devices:
          interfaces:
          - name: default
            masquerade: {}
      networks:
      - name: default
        pod: {}
      volumes:
      - name: rootdisk
        dataVolume:
          name: app01-root
      - name: cloudinit
        cloudInitNoCloud:
          userData: |
            #cloud-config
            user: cloud-user
            ssh_authorized_keys: [ "ssh-ed25519 AAAA... ops@legacybank" ]
```

??? note "Without instancetypes (explicit CPU and memory)"
    Older templates set the size in the domain instead:

    ```yaml
    domain:
      cpu: { cores: 2, sockets: 1, threads: 1 }
      memory: { guest: 8Gi }
      devices:
        disks:
        - name: rootdisk
          disk: { bus: virtio }
    ```

    Instancetype series: **U** general purpose, **O** overcommitted, **CX** compute-exclusive (dedicated CPUs), **M** memory-intensive, **N** network (DPDK), **RT** realtime; sizes run from `nano` to `8xlarge` [4].

**Everyday commands**

```bash
virtctl create vm --name app02 --instancetype u1.medium --preference rhel.9 \
  --volume-import type:ds,src:openshift-virtualization-os-images/rhel9,size:30Gi | oc apply -f -
oc get vm,vmi -n legacybank                 # VM = desired, VMI = running
virtctl start|stop|restart app01            # change runStrategy
virtctl pause vm app01 ; virtctl unpause vm app01
virtctl console app01                        # serial console (Ctrl+] to leave)
virtctl vnc app01                            # graphical console
virtctl ssh cloud-user@vm/app01 -n legacybank
virtctl expose vm app01 --name app01-ssh --type NodePort --port 22
virtctl guestosinfo app01                    # needs qemu-guest-agent in the guest
oc get datasource -n openshift-virtualization-os-images
oc get virtualmachineclusterinstancetypes,virtualmachineclusterpreferences
oc exec -it $(oc get pod -l vm.kubevirt.io/name=app01 -o name) -c compute -- virsh list --all
```

#### 5.1 Templates, custom instance types and golden images

Three ways to stamp out VMs, from oldest to newest:

| Way | Object | Scope | Best for |
|---|---|---|---|
| **Template** | `Template` (template.openshift.io/v1) with a VM inside and `${PARAMS}` | Namespace (Red Hat's in `openshift`) | Full VM blueprints with generated names and passwords |
| **Instance type + preference** | `VirtualMachine(Cluster)Instancetype`, `VirtualMachine(Cluster)Preference` | Cluster or namespace | Fixed "T-shirt sizes"; CPU and memory can't be overridden on the VM |
| **Boot source** | `DataImportCron` → `DataSource` → golden PVC | Usually `openshift-virtualization-os-images` | Patched OS images, cloned in seconds |

```bash
oc get templates -n openshift -l template.kubevirt.io/type=base          # Red Hat templates (clone, don't edit)
oc process --parameters -f rhel9-template.yaml                           # list parameters
oc process -f rhel9-template.yaml -p NAME=cli-vm | oc create -f -        # VM from a template
virtctl create instancetype --name db-large --cpu 8 --memory 64Gi | oc apply -f -        # cluster-wide
virtctl create instancetype --namespaced --name gpu-small --cpu 2 --memory 8Gi \
  --gpu name:gpu1,devicename:nvidia.com/gpu | oc apply -f -
virtctl create preference --name ceph-pref --volume-storage-class ocs-storagecluster-ceph-rbd | oc apply -f -
```

<figure markdown="span">
  ![Registry image polled by a DataImportCron, which imports golden PVCs and points a DataSource at the newest; a VM's DataVolume clones from the DataSource](img/boot-sources.svg){ width="720" }
  <figcaption>Golden images: the DataImportCron keeps the DataSource pointing at the newest import; VMs clone from it (CSI clone or snapshot, so seconds, not minutes). Adapted from Red Hat DO256 chapter 5.</figcaption>
</figure>

```yaml title="Custom boot source refreshed from the bank's registry"
apiVersion: cdi.kubevirt.io/v1beta1
kind: DataImportCron
metadata: { name: rhel9-hardened, namespace: openshift-virtualization-os-images }
spec:
  schedule: "0 */12 * * *"          # poll twice a day
  managedDataSource: rhel9-hardened  # DataSource that VMs reference
  importsToKeep: 3
  garbageCollect: Outdated
  template:
    spec:
      source:
        registry:
          url: docker://registry.legacybank.local/os/rhel9-hardened:latest
          pullMethod: node
      storage:
        resources: { requests: { storage: 30Gi } }
```

!!! failure "Drawback"
    The VM now lives on the pod network: its IP is a pod IP that changes on every restart and migration, and it is not on LegacyBank's VLANs.

!!! success "What came next"
    Part 3: VM networking options.

## Part 3 — Virtualization networking { .part }

### 6. Terms you need

| Term | Plain meaning |
|---|---|
| **NIC / vNIC** | Network card; a vNIC is the guest's virtual card (`virtio` model is fastest) |
| **Binding** | How the vNIC is wired into the pod: `masquerade` (NAT), `bridge` (L2 pass-through), `l2bridge` (primary UDN), `sriov` |
| **Linux bridge / OVS bridge** | Software switch on the node; OVS (Open vSwitch) is programmable and used by OVN |
| **OVN-Kubernetes (OVN-K)** | OpenShift's default CNI: OVN programs OVS on every node; nodes connect with **Geneve** tunnels |
| **br-ex** | The OVS bridge that holds the node's main NIC (machine network) |
| **Multus** | Meta-CNI that adds `net1, net2…` to a pod by calling other CNIs. Built in, run by the Cluster Network Operator |
| **NAD** (NetworkAttachmentDefinition) | Namespaced "blueprint" for one extra network (which CNI, bridge, VLAN, IPAM) |
| **NMState / NNCP / NNCE / NNS** | Node network config: desired policy / per-node result / current state |
| **Bridge mapping** | NNCP entry linking an OVN *localnet* name to an OVS bridge |
| **Localnet** | OVN topology that puts VMs straight onto a physical VLAN |
| **Layer2 / Layer3 topology** | One switch across all nodes / one subnet per node with routing |
| **UDN / CUDN** | User-Defined Network (namespace) / ClusterUserDefinedNetwork (many namespaces). Can replace the pod network as **primary** |
| **IPAM** | IP address management: who hands out IPs (OVN, DHCP, static) |
| **MTU** | Largest packet a link carries: 1500 on Ethernet, ~1400 on the Geneve pod network (≈100 B for tunnel headers) |
| **kubemacpool** | Hands out unique MAC addresses to VM NICs |
| **SR-IOV** | NIC hardware splits into virtual functions (VFs) passed to VMs; near line rate |

### 7. Default pod network (masquerade)

!!! question "Why needed?"
    It works on every cluster (including ROSA) with no node changes, and Services, Routes and NetworkPolicy apply to the VM like to a pod.

<figure markdown="span">
  ![Client to Service to pod eth0, nftables NAT to the k6t-eth0 bridge and tap, guest eth0 10.0.2.2](img/pod-network-masquerade.svg){ width="720" }
  <figcaption>The guest always sees 10.0.2.2; the cluster sees the pod IP. Reach the VM through a Service, not its IP.</figcaption>
</figure>

```bash
virtctl expose vm app01 --name app01-web --port 8080 --target-port 80   # ClusterIP Service
oc create route edge app01 --service app01-web
```

!!! failure "Drawback"
    NAT hides the VM; its IP changes on migration and restart; it cannot join the bank's VLAN 200 where clients expect `172.16.20.31`.

### 8. Secondary networks: NMState builds the road, Multus plugs the door

<figure markdown="span">
  ![Worker node with a VM having three NICs: eth0 via OVN-K br-ex, eth1 via Linux bridge br1 on ens5, eth2 via OVS bridge mapped to localnet on a bond](img/multihomed-node.svg){ width="720" }
  <figcaption>Adapted from Red Hat DO346 figure 2.19. One bridge per physical network per node, shared by all VMs; one NAD per network (or VLAN) per namespace.</figcaption>
</figure>

Three layers, three objects:

1. **NNCP** (cluster-scoped, NMState): bridge on every worker the VM might run or migrate to.
2. **NAD** or **CUDN** (namespace): which CNI and which bridge / localnet name.
3. **VM spec**: an interface plus a `multus` network pointing at the NAD.

=== "Option A: Linux bridge"

    ```yaml
    apiVersion: nmstate.io/v1
    kind: NodeNetworkConfigurationPolicy
    metadata:
      name: br1-ens5
    spec:
      nodeSelector:
        node-role.kubernetes.io/worker: ""
      desiredState:
        interfaces:
        - name: br1
          type: linux-bridge
          state: up
          ipv4: { enabled: false }
          bridge:
            options: { stp: { enabled: false } }
            port:
            - name: ens5            # spare NIC, never the node's primary NIC
    ---
    apiVersion: k8s.cni.cncf.io/v1
    kind: NetworkAttachmentDefinition
    metadata:
      name: storage-net
      namespace: legacybank
      annotations:
        k8s.v1.cni.cncf.io/resourceName: bridge.network.kubevirt.io/br1   # schedule only where br1 exists
    spec:
      config: |
        { "cniVersion": "0.3.1", "name": "storage-net", "type": "bridge",
          "bridge": "br1", "vlan": 0, "macspoofchk": true }
    ```

    Older docs and the DO346 course use `"type": "cnv-bridge"`; current docs use `bridge` [5].

=== "Option B: OVN localnet (recommended for the underlay)"

    ```yaml
    apiVersion: nmstate.io/v1
    kind: NodeNetworkConfigurationPolicy
    metadata:
      name: dc-net-mapping
    spec:
      nodeSelector:
        node-role.kubernetes.io/worker: ""
      desiredState:
        ovn:
          bridge-mappings:
          - localnet: dc-net        # must match physicalNetworkName
            bridge: br-ex           # or a dedicated OVS bridge on a second bond
            state: present
    ---
    apiVersion: k8s.ovn.org/v1
    kind: ClusterUserDefinedNetwork
    metadata:
      name: vlan200
    spec:
      namespaceSelector:
        matchLabels: { kubernetes.io/metadata.name: legacybank }
      network:
        topology: Localnet
        localnet:
          role: Secondary
          physicalNetworkName: dc-net
          vlan: { mode: Access, access: { id: 200 } }
          ipam: { mode: Disabled }  # IPs come from the DC (DHCP or static)
    ```

    Or as a NAD: `"type": "ovn-k8s-cni-overlay", "topology": "localnet", "netAttachDefName": "legacybank/vlan200", "vlanID": 200`.

=== "Option C: OVN layer2 overlay (cluster-only)"

    ```yaml
    apiVersion: k8s.cni.cncf.io/v1
    kind: NetworkAttachmentDefinition
    metadata:
      name: db-repl
      namespace: legacybank
    spec:
      config: |
        { "cniVersion": "0.3.1", "name": "db-repl", "type": "ovn-k8s-cni-overlay",
          "topology": "layer2", "subnets": "10.200.0.0/24",
          "netAttachDefName": "legacybank/db-repl" }
    ```

    No node configuration at all. East-west only: these NICs cannot leave the cluster.

**Attach to the VM** (same for all three):

```yaml
spec:
  template:
    spec:
      domain:
        devices:
          interfaces:
          - { name: default, masquerade: {} }
          - { name: dc, bridge: {}, model: virtio }
      networks:
      - { name: default, pod: {} }
      - { name: dc, multus: { networkName: vlan200 } }
      volumes:
      - name: cloudinit
        cloudInitNoCloud:
          networkData: |
            version: 2
            ethernets:
              eth1: { addresses: [172.16.20.31/24], routes: [{ to: 172.16.0.0/16, via: 172.16.20.1 }] }
```

Keep **one default route** (normally `eth0`); give other NICs only subnet routes. The guest kernel chooses the NIC by longest-prefix match on the destination IP.

!!! warning "The DO346 OVN NAD example"
    The course shows `"type": "ovn-kubernetes"` with a `bridge` field and `host-local` IPAM. That mixes two features and is not a valid OVN-K NAD. Use `ovn-k8s-cni-overlay` with `topology: layer2` or `localnet` as above [5][6].

```bash
oc get nncp ; oc get nnce                   # policy status, per-node result (Available / Failed)
oc get nns worker-0 -o yaml                  # real NICs, bridges, IPs on the node
oc get net-attach-def -n legacybank
oc get clusteruserdefinednetwork,userdefinednetwork -A
oc get vmi app01 -o jsonpath='{.status.interfaces}'   # IPs reported by the guest agent
```

### 9. OVN topologies and User-Defined Networks

<figure markdown="span">
  ![Three panels: Layer3 with per-node subnets so a migrated VM gets a new IP, Layer2 with one switch so the IP is kept, Localnet bridging to a physical VLAN](img/ovn-topologies.svg){ width="720" }
  <figcaption>Layer3 suits pods; VMs want Layer2 (stable IP) or Localnet (datacenter IP).</figcaption>
</figure>

A **primary Layer2 UDN** replaces the pod network for a namespace: VMs keep their IP across restarts and live migration, with no NAT.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: tenant-blue
  labels:
    k8s.ovn.org/primary-user-defined-network: ""   # must be set at creation
---
apiVersion: k8s.ovn.org/v1
kind: UserDefinedNetwork
metadata: { name: blue-net, namespace: tenant-blue }
spec:
  topology: Layer2
  layer2:
    role: Primary
    subnets: ["10.0.0.0/24"]
    ipam: { lifecycle: Persistent }
# VM interface: binding: { name: l2bridge }  with network  pod: {}
```

Known limits of primary UDN VMs: no `virtctl ssh`, no `oc port-forward`, no headless Services [5].

```mermaid
flowchart TD
    Q1{"VM must keep a datacenter IP / VLAN?"} -- yes --> Q1b{"On bare metal on-prem?"}
    Q1b -- yes --> L["Localnet (CUDN or NAD) + NNCP bridge mapping"]
    Q1b -- "no (ROSA, public cloud)" --> X["Not supported: use Layer2 UDN + Service / LB"]
    Q1 -- no --> Q2{"Needs a stable IP across migration, or tenant isolation?"}
    Q2 -- yes --> Q3{"One namespace?"}
    Q3 -- yes --> U["Primary Layer2 UDN"]
    Q3 -- no --> C["Primary Layer2 CUDN"]
    Q2 -- no --> Q4{"Extra private VM-to-VM link (replication, heartbeat)?"}
    Q4 -- yes --> S["Secondary Layer2 (NAD or CUDN)"]
    Q4 -- no --> P["<span style='color:#fff'>Default pod network + Service</span>"]
    style P fill:#3c5ac8
```

| Need | Linux bridge | Localnet | Layer2 overlay | SR-IOV |
|---|---|---|---|---|
| Reach physical VLANs | Yes | Yes | No | Yes |
| Node config | NNCP bridge | NNCP mapping | None | SR-IOV operator + policy |
| NetworkPolicy | No | Yes (`ipBlock` only) | Yes (MultiNetworkPolicy) | No |
| VLAN trunk into the guest | Yes | No | n/a | Yes |
| Public cloud | No | No | **Yes** | Rare |
| Throughput | Good | Good | Good (Geneve, MTU 1400) | Near line rate |

!!! failure "Drawback"
    Every network option assumes the disk can follow the VM. That depends on storage.

## Part 4 — Virtualization storage { .part }

### 10. Disks are PVCs, filled by CDI

!!! question "Why needed?"
    A VM disk must outlive the pod, be cloneable from a golden image, and (for live migration) be readable from two nodes at once.

<figure markdown="span">
  ![DataVolume sources (http, registry, clone, upload, blank) feed a DataVolume; StorageProfile fills the modes; PVC bound through StorageClass and CSI; Block versus Filesystem disk.img](img/storage-datavolume.svg){ width="720" }
  <figcaption>DataVolume = PVC + "how to fill it". StorageProfile = "what modes to ask for on this StorageClass".</figcaption>
</figure>

| Object | Scope | Owned by | One-liner |
|---|---|---|---|
| **StorageClass** | Cluster | Admin / storage operator | Which backend and provisioner (CSI) |
| **StorageProfile** | Cluster, 1:1 with each StorageClass | CDI | Default `accessModes`, `volumeMode`, clone strategy for VM disks; first entry wins |
| **PVC / PV** | Namespace / cluster | Kubernetes | The claim and the actual volume |
| **DataVolume** | Namespace | CDI | Creates the PVC and imports, clones or uploads into it |
| **DataSource / DataImportCron** | Namespace | CDI + SSP | Named golden image, refreshed on a schedule |

```yaml title="Blank 50 GiB data disk; StorageProfile picks RWX + Block"
apiVersion: cdi.kubevirt.io/v1beta1
kind: DataVolume
metadata: { name: oracle-data, namespace: legacybank }
spec:
  source:
    blank: {}               # or http: {url: ...}, registry: {url: docker://...}, pvc: {name, namespace}, upload: {}
  storage:                  # use 'storage' (profile-aware), not 'pvc'
    storageClassName: ocs-storagecluster-ceph-rbd-virtualization
    resources: { requests: { storage: 50Gi } }
```

!!! example "Worked example: Filesystem overhead"
    On a Filesystem-mode PVC, CDI stores `disk.img` inside a file system and asks for 5.5 % more space: `50 GiB × 1.055 ≈ 52.75 GiB` requested. On Block mode the PV *is* the disk: exactly 50 GiB, one less layer [7].

### 11. Storage options

| Backend | Access / mode | Live migration | Snapshots / fast clone | Notes |
|---|---|---|---|---|
| **ODF (Ceph RBD)** `…-ceph-rbd-virtualization` | RWX **Block** | Yes | Yes (CSI) | Default choice on-prem; ODF creates the virt-tuned class |
| **Vendor CSI** (NetApp Trident, Pure Portworx, Dell, etc.) | RWX Block or FS | Yes if RWX | Usually | Fill the StorageProfile if CDI doesn't know the provisioner |
| **NFS CSI** | RWX **Filesystem** | Yes | Depends on driver | Simple, slower, `disk.img` layer |
| **LVMS / Local Storage / HPP** (node disks) | RWO | **No** | LVMS: yes | SNO, edge, labs |
| **Cloud block** (EBS gp3) | RWO | No | Yes | On ROSA use ODF or FSx for NetApp ONTAP for RWX [8] |
| **containerDisk** | Image in a registry | Yes (re-pulled) | n/a | Ephemeral: writes lost on restart |
| **cloudInitNoCloud / sysprep / configMap / secret** | Small config disks | Yes | n/a | Boot-time config, Windows unattend |

**Disk bus:** `virtio` (fastest, `/dev/vdX`, one PCIe slot each), `scsi` (virtio-scsi, `/dev/sdX`, hot-pluggable, many disks), `sata` (Windows before drivers are installed).

```bash
virtctl image-upload dv win2022-iso --size=7Gi --image-path=./win2022.iso -n legacybank --insecure
virtctl addvolume app01 --volume-name=oracle-data --persist     # hot-plug (scsi bus)
virtctl removevolume app01 --volume-name=oracle-data
oc get dv,pvc -n legacybank                                      # DV phase Succeeded, 100.0%
oc get storageprofile ocs-storagecluster-ceph-rbd-virtualization -o yaml   # status.claimPropertySets
oc get sc -o custom-columns=NAME:.metadata.name,VIRT-DEFAULT:'.metadata.annotations.storageclass\.kubevirt\.io/is-default-virt-class'
virtctl vmexport download ...                                    # export a disk (VirtualMachineExport)
```

```yaml title="Snapshot and restore"
apiVersion: snapshot.kubevirt.io/v1beta1
kind: VirtualMachineSnapshot
metadata: { name: app01-before-patch, namespace: legacybank }
spec:
  source: { apiGroup: kubevirt.io, kind: VirtualMachine, name: app01 }
---
apiVersion: snapshot.kubevirt.io/v1beta1
kind: VirtualMachineRestore
metadata: { name: app01-rollback, namespace: legacybank }
spec:
  target: { apiGroup: kubevirt.io, kind: VirtualMachine, name: app01 }
  virtualMachineSnapshotName: app01-before-patch
```

Inside the guest, a new disk is still raw: `lsblk`, `mkfs.xfs /dev/vdb`, mount by **UUID** in `/etc/fstab`. Windows needs the virtio drivers (the `virtio-win` container disk) before virtio disks appear.

!!! failure "Drawback"
    A node drain or kernel update must not take the bank's database down. The VM must move while it runs.

## Part 5 — Migrating VMs { .part }

### 12. Live migration inside the cluster

!!! question "Why needed?"
    Node maintenance, upgrades and rebalancing. OpenShift drains nodes during every upgrade; with `evictionStrategy: LiveMigrate` the VMs move instead of stopping.

<figure markdown="span">
  ![Source and target virt-launcher pods on two nodes; RAM copied, dirty pages re-sent, final pause and switch](img/live-migration.svg){ width="720" }
  <figcaption>Pre-copy live migration: the disk stays on the shared RWX PVC; only memory and device state cross the network.</figcaption>
</figure>

**Steps**

1. A **VirtualMachineInstanceMigration (VMIM)** appears: from `virtctl migrate`, a node drain (eviction), a workload update, or the console.
2. virt-controller creates a **target virt-launcher pod**; the scheduler picks a node with the same CPU features (node labels from virt-handler).
3. The target pod mounts the same **RWX** PVCs and the same networks.
4. libvirt **pre-copies** all RAM, then re-sends pages the guest dirtied, round after round.
5. When the remainder is small, the source **pauses** (milliseconds to a second), sends the last pages and CPU state.
6. Target **resumes**; the source pod exits; VMI status shows the new node. Pod-network IPs change (masquerade); UDN Layer2 and localnet IPs stay.

```yaml
apiVersion: kubevirt.io/v1
kind: VirtualMachineInstanceMigration
metadata: { name: app01-mig-1, namespace: legacybank }
spec:
  vmiName: app01
---
apiVersion: migrations.kubevirt.io/v1alpha1
kind: MigrationPolicy                     # cluster-scoped, overrides HCO defaults for matching VMs
metadata: { name: busy-databases }
spec:
  allowAutoConverge: true                 # throttle vCPUs if dirty rate is too high
  allowPostCopy: false
  bandwidthPerMigration: 1Gi
  completionTimeoutPerGiB: 300
  selectors:
    namespaceSelector: { workload: databases }
    virtualMachineInstanceSelector: { kubevirt.io/environment: production }
```

```yaml title="Cluster defaults live in the HyperConverged CR"
spec:
  liveMigrationConfig:
    parallelMigrationsPerCluster: 5        # default 5
    parallelOutboundMigrationsPerNode: 2   # default 2
    bandwidthPerMigration: 0               # default 0 = unlimited
    progressTimeout: 150                   # seconds without progress, default 150
    completionTimeoutPerGiB: 150           # recent default; older docs show 800
    allowPostCopy: false
    network: migration-net                 # optional dedicated NAD in openshift-cnv
  evictionStrategy: LiveMigrate
```

!!! example "Worked example: will it converge? (real calculation)"
    A 16 GiB VM on a 10 Gb/s migration network (`10 ÷ 8 = 1.25 GB/s`). Round 1 sends all RAM: `16 × 1.074 GB ÷ 1.25 GB/s ≈ 13.7 s`. If the guest dirties 200 MB/s, it dirtied `200 MB/s × 13.7 s ≈ 2.75 GB` meanwhile, so round 2 is 2.2 s, round 3 0.35 s, and so on: done in **16.4 s over 5 rounds**. At 800 MB/s it takes **38 s and 14 rounds**. At 1,400 MB/s the guest dirties faster than the link sends (`1.4 > 1.25 GB/s`), so it **never converges**: enable auto-converge (slows vCPUs), post-copy (switch first, fetch pages on demand; a network failure then kills the VM), or a faster link. The timeout is `completionTimeoutPerGiB × 16`, e.g. `150 × 16 = 2,400 s`. Model in `tools/figures/figs_openshift_virt.py` (assumes a constant dirty rate and a 64 MB stop threshold; not measured on a cluster).

<figure markdown="span">
  ![Line chart: remaining GiB per round for dirty rates 200, 800 and 1400 MB/s](img/precopy-convergence.svg){ width="660" }
  <figcaption>Pre-copy converges only when the dirty rate is well below the migration bandwidth.</figcaption>
</figure>

```bash
virtctl migrate app01                       # creates a VMIM
oc get vmim -n legacybank -w                # Pending → Scheduling → Scheduled → PreparingTarget → TargetReady → Running → Succeeded
oc get vmi app01 -o jsonpath='{.status.migrationState}' | jq
virtctl migrate-cancel app01                # or: oc delete vmim app01-mig-1
oc adm drain worker-3 --ignore-daemonsets --delete-emptydir-data   # VMs live-migrate out
oc get migrationpolicy
```

**Blockers:** an RWO disk, a `bridge` binding on the pod network, host devices (GPU/SR-IOV passthrough without support), a CPU model the target lacks, or not enough free RAM on other nodes.

### 13. Migrating from vSphere, RHV and OpenStack with MTV

!!! question "Why needed?"
    LegacyBank's 400 VMs live in vSphere. The **Migration Toolkit for Virtualization (MTV, upstream Forklift)** copies and converts them (virt-v2v installs virtio drivers, fixes boot).

<figure markdown="span">
  ![MTV resources: source and host Providers, Plan referencing NetworkMap and StorageMap, Migration running the Plan, mapping source VMs, networks and datastores to target VMs, NADs and StorageClasses](img/mtv-resources.svg){ width="720" }
  <figcaption>Adapted from Red Hat DO346 figure 4.1 (MTV resources). Maps translate source networks and datastores into NADs and StorageClasses.</figcaption>
</figure>

| | **Cold migration** | **Warm migration** |
|---|---|---|
| Steps | Shut down source → copy all disks → convert → start on OpenShift | Copy disks while running (vSphere CBT snapshots) → repeat deltas every precopy interval (default 60 min) → at **cutover**: shut down, copy last delta, convert, start |
| Downtime | Whole copy time | Only the final delta + conversion |
| Example: 500 GB VM, 1 Gb/s effective | `500 GB × 8 ÷ 1 Gb/s ≈ 4,000 s ≈ 67 min` down | Last delta of e.g. 5 GB: `5 × 8 ÷ 1 ≈ 40 s` + conversion (minutes) |
| Sources | vSphere, RHV, OpenStack, OVA, another OpenShift | vSphere and RHV |

```yaml title="MTV CRs (forklift.konveyor.io/v1beta1, in openshift-mtv)"
apiVersion: forklift.konveyor.io/v1beta1
kind: Provider
metadata: { name: vcenter-prod, namespace: openshift-mtv }
spec:
  type: vsphere
  url: https://vcenter.legacybank.local/sdk
  secret: { name: vcenter-creds, namespace: openshift-mtv }
  settings: { vddkInitImage: registry.legacybank.local/vddk:8.0 }
---
apiVersion: forklift.konveyor.io/v1beta1
kind: NetworkMap
metadata: { name: prod-net, namespace: openshift-mtv }
spec:
  provider:
    source: { name: vcenter-prod, namespace: openshift-mtv }
    destination: { name: host, namespace: openshift-mtv }
  map:
  - source: { name: "VLAN200-App" }
    destination: { type: multus, name: vlan200, namespace: legacybank }
  - source: { name: "VM Network" }
    destination: { type: pod }
---
apiVersion: forklift.konveyor.io/v1beta1
kind: StorageMap
metadata: { name: prod-storage, namespace: openshift-mtv }
spec:
  provider:
    source: { name: vcenter-prod, namespace: openshift-mtv }
    destination: { name: host, namespace: openshift-mtv }
  map:
  - source: { name: "DS-Gold-01" }
    destination: { storageClass: ocs-storagecluster-ceph-rbd-virtualization, accessMode: ReadWriteMany }
---
apiVersion: forklift.konveyor.io/v1beta1
kind: Plan
metadata: { name: wave-1, namespace: openshift-mtv }
spec:
  warm: true
  targetNamespace: legacybank
  preserveStaticIPs: true
  provider:
    source: { name: vcenter-prod, namespace: openshift-mtv }
    destination: { name: host, namespace: openshift-mtv }
  map:
    network: { name: prod-net, namespace: openshift-mtv }
    storage: { name: prod-storage, namespace: openshift-mtv }
  vms:
  - name: oracle-db-01
  - name: app-srv-07
---
apiVersion: forklift.konveyor.io/v1beta1
kind: Migration
metadata: { name: wave-1-run, namespace: openshift-mtv }
spec:
  plan: { name: wave-1, namespace: openshift-mtv }
  cutover: "2026-12-20T01:00:00+05:30"     # warm: precopy until this time
```

```bash
oc get provider,networkmap,storagemap,plan,migration -n openshift-mtv
oc get plan wave-1 -n openshift-mtv -o jsonpath='{.status.conditions}' | jq   # Ready / Executing / Succeeded
oc get pods -n legacybank                    # importer / virt-v2v pods while each VM copies
```

**Plan options worth knowing** (from the console's *Other settings* and the Plan spec):

| Option | What it does |
|---|---|
| **Provider type** | `vsphere`, `ovirt` (RHV), `openstack`, `ova` (an NFS share of OVA files, `url: nfs://server/export`), `openshift` (another cluster) |
| **Transfer network** | A NAD used for disk copy traffic, so imports don't saturate the pod network |
| **Preserve static IPs** | Keeps guest static IPs (vSphere); pair with a localnet/bridge network |
| **Root device** | Which disk or partition holds the root FS when a VM has several |
| **Disk decryption passphrases** | LUKS keys so virt-v2v can open encrypted guest disks |
| **Hooks** (`PreHook` / `PostHook`) | Run an Ansible playbook in a `Hook` CR before or after a VM migrates (stop the app, fix configs) |

```yaml
apiVersion: forklift.konveyor.io/v1beta1
kind: Hook
metadata: { name: quiesce-app, namespace: openshift-mtv }
spec:
  image: quay.io/kubev2v/hook-runner
  playbook: <base64 of an Ansible playbook>
# in the Plan: vms: [{ name: app-srv-07, hooks: [{ hook: {name: quiesce-app, namespace: openshift-mtv}, step: PreHook }] }]
```

!!! failure "Drawback"
    The VMs have landed. Now they must be placed sensibly, survive node failures and upgrades, and be backed up, which vCenter used to do for the bank.

!!! success "What came next"
    Part 6: Kubernetes-native day-2 operations for VMs.

## Part 6 — Running VMs in production { .part }

### 14. Scheduling: where a VM may run

!!! question "Why needed?"
    The Oracle VM needs fast CPUs; the two database replicas must not share a node; the PCI-scoped VMs need their own nodes. The VM spec uses the same scheduler fields as a pod.

<figure markdown="span">
  ![Four panels: nodeSelector restricts a VM to labelled nodes; preferred node affinity favours them; VM anti-affinity spreads replicas; a taint keeps other VMs off a node unless they tolerate it](img/vm-scheduling.svg){ width="720" }
  <figcaption>Redrawn from Red Hat DO256 chapter 6. Hard rules (selector, required affinity) can leave a VM Pending; soft rules never block it.</figcaption>
</figure>

```yaml
spec:
  template:
    spec:
      nodeSelector: { cpu: fast }
      affinity:
        podAntiAffinity:                       # VMs are pods, so pod (anti-)affinity applies
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector: { matchLabels: { app: oracle-db } }
            topologyKey: kubernetes.io/hostname
      tolerations:
      - { key: type, operator: Equal, value: pci, effect: NoSchedule }
      domain:
        cpu: { cores: 8, dedicatedCpuPlacement: true }   # pinned cores (needs CPU manager)
```

```bash
oc label node worker-2 cpu=fast
oc adm taint node worker-5 type=pci:NoSchedule
oc get vmi -o wide                                 # NODENAME column
oc describe pod virt-launcher-oracle-db-...        # "0/6 nodes are available: ..." explains Pending
```

**Rebalancing:** the scheduler only places a VM once. The **Kube Descheduler Operator** with the `KubeVirtRelieveAndMigrate` profile evicts VMs from overloaded nodes, and eviction means *live migration* when `evictionStrategy: LiveMigrate`. Match its `evictionLimits` to the HCO migration limits (e.g. node 2, total 5). Opt a VM out with the annotation `descheduler.alpha.kubernetes.io/prefer-no-eviction` on `spec.template.metadata` [12].

### 15. High availability: maintenance, upgrades and node failure

!!! question "Why needed?"
    vSphere HA restarted VMs after a host died, and maintenance mode emptied a host. OpenShift has the same pieces, spread over a few objects.

| Knob | Values | Effect |
|---|---|---|
| `spec.runStrategy` (VM) | `Always`, `RerunOnFailure`, `Manual`, `Halted` | Whether the VM is restarted (on another node) after it stops or its node is lost. `RerunOnFailure` restarts only after a failure, not after a guest shutdown |
| `evictionStrategy` (VM or HCO default) | `LiveMigrate` (default, multi-node), `LiveMigrateIfPossible`, `None` (default on SNO), `External` | What a drain does: migrate, migrate-or-shut-down, shut down, or let an external controller decide. `LiveMigrate` on a non-migratable VM **blocks** the drain and upgrades [13] |
| `NodeMaintenance` CR (Node Maintenance Operator) | `spec.nodeName`, `reason` | Cordon + drain declaratively; delete the CR to uncordon |
| `workloadUpdateStrategy` (HCO) | `LiveMigrate`, `Evict`; batch size and interval | How running VMs pick up a new virt-launcher after an operator upgrade |
| `NodeHealthCheck` + remediation | Self Node Remediation, Fence Agents Remediation | Detects a dead node and fences it so its VMs can safely restart elsewhere |

```yaml
apiVersion: nodemaintenance.medik8s.io/v1beta1
kind: NodeMaintenance
metadata: { name: worker-3-bios }
spec: { nodeName: worker-3, reason: "BIOS update" }
---
apiVersion: remediation.medik8s.io/v1alpha1
kind: NodeHealthCheck
metadata: { name: workers }
spec:
  selector: { matchExpressions: [{ key: node-role.kubernetes.io/worker, operator: Exists }] }
  minHealthy: 51%                     # don't remediate if half the cluster looks sick
  unhealthyConditions:
  - { type: Ready, status: "False", duration: 300s }
  - { type: Ready, status: Unknown, duration: 300s }
  remediationTemplate:
    apiVersion: self-node-remediation.medik8s.io/v1alpha1
    kind: SelfNodeRemediationTemplate
    name: self-node-remediation-automatic-strategy-template
    namespace: openshift-workload-availability
```

**Why a VM does not instantly restart when its node dies:** the cluster cannot tell "node dead" from "node cut off but still writing to the disk". Starting a second copy of the VM on the same RWX disk would corrupt it. So the old virt-launcher pod stays `Terminating` until the node is **fenced** (rebooted or powered off) or an admin confirms it:

```mermaid
flowchart TD
    A["worker-3 stops responding"] --> B["Node NotReady after the grace period; VMI stays on worker-3"]
    B --> C{"NodeHealthCheck installed?"}
    C -- yes --> D["Unhealthy for 300 s → remediation reboots / fences the node"]
    C -- no --> E["Admin confirms node is off: oc adm drain --force --disable-eviction, oc delete node"]
    D --> F["Old virt-launcher pods deleted"]
    E --> F
    F --> G{"runStrategy Always or RerunOnFailure?"}
    G -- yes --> H["<span style='color:#fff'>New VMI scheduled on a healthy node, boots from the same PVC</span>"]
    G -- "no (Manual / Halted)" --> I["VM stays stopped until someone starts it"]
    style H fill:#3c5ac8
```

!!! example "Worked example: downtime of a node failure"
    With NodeHealthCheck: Ready=Unknown is detected after the node-monitor grace period (tens of seconds), NHC waits its `duration` of **300 s**, Self Node Remediation reboots the node (a few minutes, depends on hardware), then the VM boots elsewhere (~1 min for RHEL). Total is roughly `≈ 0.5 + 5 + 2–3 + 1 ≈ 9 min`. That is a *restart*, not a live migration: the guest loses its memory. Applications that need less must run two VMs behind a Service (like the course's `web1`/`web2` exercise), with anti-affinity. These timings are rough estimates from defaults, not measured.

```bash
oc get vm -o custom-columns=NAME:.metadata.name,RUN:.spec.runStrategy,EVICT:.spec.template.spec.evictionStrategy
oc get vmi -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.conditions[?(@.type=="LiveMigratable")].status}{"\n"}{end}'
oc get nodemaintenance ; oc get nhc ; oc get selfnoderemediation -A
oc adm drain worker-3 --ignore-daemonsets --delete-emptydir-data --force --grace-period=0 --disable-eviction  # only when the node is truly off
oc get hco -n openshift-cnv kubevirt-hyperconverged -o jsonpath='{.spec.workloadUpdateStrategy}'
```

### 16. Backup and restore with OADP

!!! question "Why needed?"
    Snapshots live on the same Ceph cluster as the disks. If the cluster or the storage is lost, so are the snapshots. Backups must leave the cluster.

**OADP** (OpenShift API for Data Protection) is Red Hat's packaging of **Velero**. For VMs, enable the `kubevirt` and `csi` plug-ins. Red Hat supports two methods for VMs: **CSI snapshot backups**, and **CSI snapshots with the Data Mover**, which copies the snapshot contents to object storage. File-system backup alone is not supported for VMs [14].

<figure markdown="span">
  ![Backup flow: Velero saves Kubernetes objects to object storage, CSI snapshots each VM PVC, the Data Mover reads the snapshot and uploads it](img/oadp-backup.svg){ width="720" }
  <figcaption>Adapted from Red Hat DO256 chapter 4 (OADP backup and restore figures). With <code>snapshotMoveData: true</code> the data survives the loss of the cluster's storage.</figcaption>
</figure>

```yaml
apiVersion: oadp.openshift.io/v1alpha1
kind: DataProtectionApplication
metadata: { name: dpa, namespace: openshift-adp }
spec:
  configuration:
    velero:
      defaultPlugins: [openshift, aws, kubevirt, csi]   # aws = any S3-compatible store
    nodeAgent: { enable: true, uploaderType: kopia }    # Data Mover workers
  backupLocations:
  - velero:
      provider: aws
      default: true
      objectStorage: { bucket: vm-backups, prefix: legacybank }
      config: { region: us-east-1, s3ForcePathStyle: "true", s3Url: https://s3.legacybank.local }
      credential: { name: cloud-credentials, key: cloud }
---
apiVersion: velero.io/v1
kind: Schedule
metadata: { name: legacybank-nightly, namespace: openshift-adp }
spec:
  schedule: "0 1 * * *"                 # 01:00 every night
  template:
    includedNamespaces: [legacybank]
    snapshotMoveData: true              # Data Mover: copy snapshot data off-cluster
    ttl: 720h0m0s                       # keep 30 days
---
apiVersion: velero.io/v1
kind: Restore
metadata: { name: restore-oracle, namespace: openshift-adp }
spec:
  backupName: legacybank-nightly-20261210010000
  includedNamespaces: [legacybank]
  labelSelector: { matchLabels: { app: oracle-db } }
  restorePVs: true
```

!!! example "Worked example: nightly backup window"
    400 VMs × 60 GiB used ≈ 24 TiB. A first full Data Mover copy at an effective 4 Gb/s: `24 × 1,100 GB × 8 ÷ 4 Gb/s ≈ 52,800 s ≈ 15 h`, too long for one night, so seed it over a weekend. Kopia then uploads only changed chunks: at 3 % daily change, `0.03 × 26,400 GB ≈ 790 GB`, about `790 × 8 ÷ 4 ≈ 1,580 s ≈ 26 min`. Estimates; the real rate depends on Ceph, the network and Kopia's deduplication.

```bash
oc get dpa -n openshift-adp ; oc get backupstoragelocations -n openshift-adp   # Phase: Available
oc get backup,schedule,restore -n openshift-adp
oc get datauploads,datadownloads -n openshift-adp                              # Data Mover progress
velero backup describe <name> --details -n openshift-adp                       # if the velero CLI is installed
```

Guest consistency: with the QEMU guest agent running, KubeVirt **freezes** guest file systems during the snapshot (fsfreeze), so backups are file-system consistent. Databases still want their own dump or hot-backup mode for application consistency.

!!! failure "Drawback"
    VMs on OpenShift are still VMs: they boot slowly, patch like servers and cannot scale out like pods. The long-term path is to modernise the apps that can be containerised.

!!! success "What came next"
    With VMs and pods on one platform, teams can split a VM app into services piece by piece, using the same network and storage. See [Compute Platforms](../index.md#platforms).

## Trade-offs at a glance

| Option | Strengths | Weaknesses | Use when |
|---|---|---|---|
| **Classic hypervisor (vSphere, RHV)** | Mature ops, vMotion, rich VM features | Separate stack from containers; licence cost | Mostly-VM estate, no Kubernetes skills |
| **Public cloud VMs (EC2)** | No hardware, global regions, APIs | No user-visible live migration; egress and lock-in | Elastic or new workloads |
| **OpenStack** | Open private IaaS, multi-tenant | Heavy to operate | Telco / large private clouds |
| **OpenShift Virtualization** | One platform for VMs + pods, GitOps, RBAC, NetworkPolicy | Needs bare metal (or metal instances); VM features newer; skills shift to Kubernetes | Mixed estates, leaving vSphere, modernising gradually |
| Pod network (masquerade) | Works everywhere, Services/Routes | NAT, IP changes | Simple app VMs, cloud |
| Linux bridge / localnet | VM on datacenter VLAN, keeps IP | Node + switch config; not on cloud | Lift-and-shift keeping IPs |
| Layer2 UDN | Stable IP, isolation, live migration without NAT | Some tools (virtctl ssh, port-forward) unsupported | Tenant networks, cloud |
| RWX Block (ODF, vendor CSI) | Fast, live migration, snapshots | Needs a shared storage system | Production VMs |
| Local (LVMS, HPP) | Cheap, fast | No live migration | Edge, SNO, labs |
| Cold vs warm MTV | Cold: simple, any source | Cold: long downtime; warm: vSphere/RHV only, CBT needed | Cold for small/test, warm for big/critical |
| `RerunOnFailure` + NHC | Automatic restart after node loss | Minutes of downtime; memory lost | Single-instance VMs |
| Two VMs + Service + anti-affinity | Survives a node loss with no outage | Double resources; app must support it | Stateless or replicated apps |
| OADP CSI snapshot only | Fast, cheap | Lost with the storage cluster | Quick rollback points |
| OADP + Data Mover | Off-cluster copy, DR | Slower, needs object storage | Real backups and DR |

## Interview questions

??? question "Q1. How does a VM run inside a Kubernetes pod? Walk through starting one."
    The VM CR is reconciled by **virt-controller**, which creates a **VMI** and then a **virt-launcher** pod for it. kube-scheduler binds the pod; once it runs, virt-controller writes `nodeName` to the VMI and **virt-handler** on that node takes over. virt-handler sends the domain spec over gRPC to virt-launcher, which asks **libvirt (virtqemud)** to start **qemu-kvm**, using `/dev/kvm` for hardware acceleration. QEMU is just a process in the pod's `compute` container, so cgroups limit it, SELinux confines it, and the pod's network namespace is its network. Nothing talks to etcd except kube-apiserver; all steps are watches.

??? question "Q2. VM vs VMI vs virt-launcher pod: why three objects?"
    The **VM** is durable desired state (like a Deployment): it survives stop/start and holds `runStrategy`. The **VMI** is one running instance (like a Pod): it is created on start and deleted on stop. The **pod** is the Kubernetes container that hosts QEMU for that VMI. During live migration one VMI briefly has two pods (source and target), which is why the VMI and pod are separate.

??? question "Q3. A VM must keep its 172.16.20.31 address on VLAN 200 after moving from vSphere. Design the networking."
    On bare metal: an **NNCP** creates a bridge mapping `localnet: dc-net → br-ex` (or a dedicated OVS bridge on a trunked bond) on every worker. A **CUDN** with `topology: Localnet`, `physicalNetworkName: dc-net`, VLAN access 200, IPAM disabled, selects the namespace. The VM gets a second NIC with `bridge: {}` and `multus.networkName`; cloud-init or the guest keeps 172.16.20.31/24. MTV's NetworkMap maps the vSphere port group to that network and `preserveStaticIPs: true`. The switch ports must trunk VLAN 200. On ROSA this is impossible (the cloud drops unknown MACs), so use a Layer2 UDN and expose via Service/LB.

??? question "Q4. How many 8 GiB VMs fit on a 512 GiB worker?"
    Memory, not CPU, is usually the limit because RAM is not overcommitted by default. Reserve ~8 % for the OS, kubelet and OVN: `512 × 0.92 ≈ 471 GiB`. Each VM needs 8 GiB + ~0.25 GiB overhead (estimate): `471 ÷ 8.25 ≈ 57 VMs`. For live migration during drains, keep spare capacity: with 6 workers and one draining at a time, run each at `5/6` of capacity, so ~47 VMs per node. Memory overcommit (HCO `higherWorkloadDensity.memoryOvercommitPercentage`, backed by swap) can raise that, at a performance risk.

??? question "Q5. Why does live migration need RWX storage, and what else can block it?"
    The source and target pods run on different nodes at the same time and both attach the disk during handover; RWO volumes can attach to one node only. Other blockers: `bridge` binding on the pod network, passthrough devices (GPU, some SR-IOV), CPU features missing on the target, not enough free memory, or a guest dirtying memory faster than the link (no convergence). Check `oc get vmi -o jsonpath='{.status.conditions}'` for `LiveMigratable=False` and its reason.

??? question "Q6. Explain pre-copy vs post-copy, with numbers."
    Pre-copy copies all RAM while the VM runs, then re-copies dirtied pages until the rest is tiny, then pauses briefly. A 16 GiB VM on 10 Gb/s with 200 MB/s dirtying finishes in ~16 s; at 1.4 GB/s dirtying it never converges because the link moves 1.25 GB/s. Post-copy switches execution to the target early and pulls missing pages on demand: it always finishes, but every page fault is a network round trip and if the network breaks mid-way the VM is lost. Auto-converge is the middle path: it throttles vCPUs so the dirty rate drops below bandwidth.

??? question "Q7. DataVolume vs PVC vs StorageProfile: when do you touch each?"
    You create **DataVolumes** (or `dataVolumeTemplates`) for VM disks: they create the PVC and fill it from a URL, registry image, clone or upload, and are garbage-collected with the VM. You create plain **PVCs** only when you manage the content yourself. The **StorageProfile** is auto-created per StorageClass; you edit it only when CDI doesn't know your CSI driver and `status.claimPropertySets` is empty, setting e.g. `ReadWriteMany` + `Block` and a clone strategy (`csi-clone`, `snapshot`, `copy`).

??? question "Q8. Plan the migration of 400 vSphere VMs with a 4-hour weekend window."
    Inventory with MTV (it flags unsupported features like shared disks). Group into waves of ~20–40 VMs by app. Build NetworkMaps (port groups → localnet CUDNs / pod) and StorageMaps (datastores → ODF RBD virtualization class, RWX). Use **warm** plans: precopy runs during the week, so the cutover only moves the last delta; at 1 Gb/s a 5 GB delta is ~40 s plus virt-v2v conversion. Throughput check: if 30 TB total moves at an effective 2 Gb/s, the initial copy takes `30,000 GB × 8 ÷ 2 Gb/s = 120,000 s ≈ 33 h`, which is why it must start days before cutover. Validate one wave, then repeat; keep source VMs powered off (not deleted) for rollback.

??? question "Q9. Linux bridge vs OVN localnet vs SR-IOV for a secondary NIC?"
    **Linux bridge:** simplest, supports VLAN trunks into the guest, no NetworkPolicy. **Localnet:** goes through OVN, so MultiNetworkPolicy (ipBlock) works and Red Hat recommends it for the underlay; no trunk into the guest. **SR-IOV:** a NIC virtual function passed to the VM for near line-rate and low latency (telco, NFV), but needs SR-IOV NICs and the SR-IOV operator, and limits live migration and hot-unplug.

??? question "Q10. A worker running a single-instance VM loses power. What happens, and how do you make recovery faster or unnecessary?"
    The node goes NotReady, but the VM's pod is not deleted, because the cluster can't prove the node stopped writing to the shared disk. Starting a second copy on the same RWX PVC could corrupt it. Without remediation an admin must confirm the node is down (`oc adm drain --force --disable-eviction`, `oc delete node`). With **NodeHealthCheck + Self Node Remediation** (or fence agents), the node is fenced after the `duration` (300 s by default in the example) and the VM, if its `runStrategy` is `Always` or `RerunOnFailure`, boots on another node: roughly 5–10 minutes in total, with RAM state lost. To avoid an outage, run two VMs with anti-affinity behind a Service or load balancer. Live migration doesn't help here: it needs the source node alive.

## Further learning

<a class="video-card" href="https://www.youtube.com/watch?v=_z5Pjyl0Dq4">
  <img src="https://img.youtube.com/vi/_z5Pjyl0Dq4/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">KubeVirt Intro: Virtual Machine Management on Kubernetes</span>
    <span class="video-card__meta">Steve Gordon &amp; Chandrakanth Jakkidi · KubeCon NA 2019 · YouTube</span>
    <span class="video-card__text">Why KubeVirt exists and how VM, VMI and virt-launcher fit together. Matches sections 3 to 5.</span>
  </span>
</a>

<a class="video-card" href="https://www.youtube.com/watch?v=uusM5SyK-vc">
  <img src="https://img.youtube.com/vi/uusM5SyK-vc/hqdefault.jpg" alt="Video thumbnail" loading="lazy">
  <span class="video-card__body">
    <span class="video-card__title">KubeVirt introduction</span>
    <span class="video-card__meta">KubeVirt project · YouTube</span>
    <span class="video-card__text">A short conceptual introduction from kubevirt.io/videos; a quick refresher before Part 2.</span>
  </span>
</a>

Also useful: Red Hat's interactive demo "Live Migration for VMs on OpenShift Virtualization" ([redhat.com](https://www.redhat.com/en/interactive-demo/live-migration-vms-openshift-virtualization)) and the KubeVirt talks playlist linked from [kubevirt.io/videos](https://kubevirt.io/videos).

## References

1. AWS, *The Security Design of the AWS Nitro System*, "The Nitro System journey" (Nitro hypervisor is a minimised KVM-based VMM; C5 in 2017). [docs.aws.amazon.com](https://docs.aws.amazon.com/whitepapers/latest/security-design-of-aws-nitro-system/the-nitro-system-journey.html)
2. Red Hat, *Red Hat Virtualization Life Cycle*. [access.redhat.com](https://access.redhat.com/support/policy/updates/rhev)
3. KubeVirt project and user guide (architecture, migration policies). [kubevirt.io](https://kubevirt.io/user-guide/cluster_admin/migration_policies/)
4. Red Hat, *OpenShift Container Platform 4.22 Virtualization*, "Creating virtual machines" (instancetypes, preferences, DataSources). [docs.redhat.com](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html/virtualization/creating-virtual-machines)
5. Red Hat, *OpenShift Container Platform 4.21 Virtualization*, "Networking" (pod network, UDN, localnet, Linux bridge, SR-IOV). [docs.redhat.com](https://docs.redhat.com/en/documentation/openshift_container_platform/4.21/html/virtualization/networking)
6. Red Hat, *OpenShift Container Platform*, "Multiple networks" (OVN-K layer2 and localnet NADs, CUDN). [docs.redhat.com](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/observability/multiple_networks/index)
7. Red Hat Training, *DO346: Migrating Virtual Machines to Red Hat OpenShift Virtualization* (OpenShift 4.16), chapters 1 to 4 (components, Multus, NMState, storage, MTV). Course material; figures here are redrawn.
8. Red Hat, *OpenShift Container Platform 4.18 Virtualization*, "Live migration" (defaults, MigrationPolicy, VMIM, post-copy). [docs.redhat.com](https://docs.redhat.com/en/documentation/openshift_container_platform/4.18/html/virtualization/live-migration)
9. Red Hat, *Migration Toolkit for Virtualization 2.8*, "Migrating virtual machines from the command line" (Provider, NetworkMap, StorageMap, Plan, Migration). [docs.redhat.com](https://docs.redhat.com/en/documentation/migration_toolkit_for_virtualization/2.8/html/installing_and_using_the_migration_toolkit_for_virtualization/migrating-virtual-machines-from-the-command-line_mtv)
10. Clark et al., "Live Migration of Virtual Machines", NSDI 2005 (the pre-copy algorithm). [usenix.org](https://www.usenix.org/conference/nsdi-05/live-migration-virtual-machines)
11. Brendan Gregg, "AWS EC2 Virtualization 2017: Introducing Nitro" (Xen to Nitro history). [brendangregg.com](https://www.brendangregg.com/blog/2017-11-29/aws-ec2-virtualization-2017.html)
12. OpenShift documentation source, "Control which VMs the descheduler evicts" (`KubeVirtRelieveAndMigrate`, `evictionLimits`, `prefer-no-eviction`). [github.com/openshift/openshift-docs](https://github.com/openshift/openshift-docs/blob/main/modules/virt-configuring-descheduler-evictions.adoc)
13. Red Hat, *OpenShift Container Platform 4.21 Virtualization*, "Configure eviction and run strategies". [docs.redhat.com](https://docs.redhat.com/ko/documentation/openshift_container_platform/4.21/html/virtualization/virt-eviction-strategies)
14. OpenShift documentation source, "Install and configure OADP with OpenShift Virtualization" (supported methods: CSI, CSI with Data Mover) and "DataProtectionApplication CR examples by storage provider". [github.com/openshift/openshift-docs](https://github.com/openshift/openshift-docs/blob/main/modules/install-and-configure-oadp-kubevirt.adoc)
15. Red Hat Training, *DO256: Red Hat OpenShift Virtualization Administration II* (OpenShift 4.18), chapters 3 to 7 (MTV, OADP, templates and instance types, scheduling, high availability). Course material; figures here are redrawn.
