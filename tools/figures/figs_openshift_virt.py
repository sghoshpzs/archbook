"""Figures for compute/platforms/openshift-virtualization.md.

Some are redrawn and adapted from ideas in Red Hat DO346 course figures
(KubeVirt components, operators, NMState + Multus node, MTV resources); none are copied.
Usage: python tools/figures/figs_openshift_virt.py docs/compute/platforms/img [png_dir]
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)


def frame(ax, x, y, w, h, title=None, fs=10, ls="--"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18", fc="none", ec="#9a9a9a", lw=1.2, ls=ls))
    if title:
        ax.text(x + 0.18, y + h - 0.38, title, fontsize=fs, weight="bold", color=GREY)


def label(ax, x, y, t, fs=9.5, color=GREY, ha="center", weight="normal", style="normal"):
    ax.text(x, y, t, fontsize=fs, color=color, ha=ha, va="center", weight=weight, style=style)


# 1. Hypervisor types vs containers --------------------------------------------------------
fig, ax = canvas(10, 4.6, 15, 6.9)
cols = [
    ("Type 1 (bare metal)", [("VM 1\napp + guest OS", "green"), ("VM 2\napp + guest OS", "green")], [("hypervisor = the OS\nESXi · KVM in Linux · Nitro", "orange")], "hardware (VT-x / AMD-V)"),
    ("Type 2 (hosted)", [("VM 1\napp + guest OS", "green"), ("VM 2\napp + guest OS", "green")], [("hypervisor app\nVirtualBox · Workstation", "orange"), ("host OS (Windows / macOS)", "purple")], "hardware"),
    ("Containers", [("app A\n+ libs", "green"), ("app B\n+ libs", "green")], [("container runtime\ncgroups + namespaces", "orange"), ("one shared Linux kernel", "purple")], "hardware or a VM"),
]
for i, (title, tops, mids, hw) in enumerate(cols):
    x = 0.2 + i * 5.0
    label(ax, x + 2.3, 6.55, title, 10.5, GREY, weight="bold")
    for j, (t, c) in enumerate(tops):
        box(ax, x + j * 2.35, 4.55, 2.2, 1.55, t, c, 9.5)
    y = 3.35
    for t, c in mids:
        box(ax, x, y, 4.55, 1.0, t, c, 9.5); y -= 1.15
    box(ax, x, 0.3, 4.55, 0.85, hw, "blue", 9.5)
label(ax, 2.5, 0.0, "guest kernel per VM: any OS", 9, GREY)
label(ax, 7.5, 0.0, "extra OS layer: slower, desktops", 9, GREY)
label(ax, 12.5, 0.0, "no guest kernel: MBs, starts in ms", 9, GREY)
save(fig, OUT, "hypervisor-types.svg", PNG)

# 2. Platform stacks: AWS, VMware, OpenStack, RHV, OpenShift Virtualization ------------------
fig, ax = canvas(10.5, 7.0, 15.5, 10.2)
plats = [
    ("AWS EC2", ["EC2 API +\ncontrol plane", "Nitro cards\n(network, EBS,\nmgmt offload)", "Nitro hypervisor\n(minimal KVM)", "EBS volumes", "VPC / ENI"], "orange"),
    ("VMware vSphere", ["vCenter\n(DRS, HA)", "hostd + vpxa\nagents", "ESXi\nVMkernel + VMM", "VMFS / vSAN\ndatastores", "vSwitch / vDS\nport groups"], "purple"),
    ("OpenStack", ["Nova API +\nscheduler", "nova-compute\n→ libvirt", "QEMU / KVM", "Cinder (+ Ceph)\nGlance images", "Neutron\n(OVS / OVN)"], "red"),
    ("RHV / oVirt", ["RHV-M engine\n(Java + Postgres)", "VDSM agent\n→ libvirt", "QEMU / KVM", "storage domains\n(NFS, iSCSI, FC)", "logical networks\n(bridges, OVN)"], "green"),
    ("OpenShift Virt.", ["kube-apiserver +\nvirt-controller", "kubelet +\nvirt-handler →\nlauncher pod", "QEMU / KVM\ninside the pod", "PVC via CSI\n(DataVolume)", "OVN-K pod net\n+ Multus / UDN"], "blue"),
]
rows = ["Manager", "Node agent", "Hypervisor", "Disks", "Network"]
for r, name in enumerate(rows):
    label(ax, 0.75, 7.55 - r * 1.7, name, 9.5, GREY, weight="bold")
for i, (title, cells, c) in enumerate(plats):
    x = 1.6 + i * 2.8
    box(ax, x, 8.65, 2.6, 0.75, title, c, 10, solid=True, bold=True)
    for r, t in enumerate(cells):
        box(ax, x, 6.95 - r * 1.7, 2.6, 1.3, t, c, 9)
label(ax, 8.5, -0.45, "Every platform: a manager, a per-host agent, a hypervisor (mostly KVM), a disk service and a virtual network.\nOpenShift Virtualization swaps the manager for Kubernetes controllers and puts QEMU in a pod.", 9.5, GREY)
save(fig, OUT, "platform-stacks.svg", PNG)

# 3. KubeVirt architecture --------------------------------------------------------------------
fig, ax = canvas(10.5, 6.4, 15.5, 9.4)
frame(ax, 0.2, 5.0, 5.6, 4.2, "Cluster services (openshift-cnv)")
box(ax, 3.1, 7.4, 2.4, 1.0, "kube-apiserver\n(+ etcd)", "purple", 9.5)
box(ax, 0.5, 7.4, 2.4, 1.0, "virt-api\n(webhooks,\nconsole proxy)", "blue", 9.5)
box(ax, 3.1, 5.4, 2.4, 1.2, "virt-controller\nVM → VMI → pod", "blue", 9.5)
box(ax, 0.5, 5.4, 2.4, 1.2, "virt-operator\n(installs the rest)", "blue", 9.5)
arrow(ax, (4.3, 6.6), (4.3, 7.4), both=True)
arrow(ax, (2.9, 7.9), (3.1, 7.9), both=True)
label(ax, 4.3, 9.75, "oc / virtctl / console", 9.5, GREY)
arrow(ax, (4.3, 9.55), (4.3, 8.4))
frame(ax, 6.3, 0.2, 9.0, 9.0, "Worker node (RHCOS)")
box(ax, 6.6, 7.4, 2.6, 1.0, "kubelet + CRI-O", "purple", 9.5)
box(ax, 6.6, 5.6, 2.6, 1.3, "virt-handler\n(DaemonSet pod)", "blue", 9.5)
arrow(ax, (5.5, 7.9), (6.6, 7.9))
arrow(ax, (5.5, 7.7), (6.6, 6.4), both=True)
frame(ax, 9.6, 0.5, 5.5, 8.0, "virt-launcher pod (one per VM)", 9.5, ls="-")
box(ax, 9.9, 6.55, 4.9, 1.0, "virt-launcher-monitor → virt-launcher\n(builds libvirt domain XML)", "green", 9)
box(ax, 9.9, 5.15, 4.9, 1.0, "virtqemud (libvirt) + virtlogd", "green", 9.5)
box(ax, 9.9, 3.2, 4.9, 1.55, "qemu-kvm process = the VM\n1 thread per vCPU · guest RAM\nvirtio NIC → tap  · virtio disk → PVC", "orange", 9)
box(ax, 9.9, 0.8, 4.9, 1.6, "/dev/kvm  (KVM kernel module)\ncgroups · SELinux (svirt) · netns\napply to the VM like any pod", "purple", 9)
arrow(ax, (12.35, 6.55), (12.35, 6.15)); arrow(ax, (12.35, 5.15), (12.35, 4.75)); arrow(ax, (12.35, 3.2), (12.35, 2.4))
arrow(ax, (9.2, 6.25), (9.9, 7.0), both=True)
arrow(ax, (7.9, 7.4), (7.9, 6.9))
label(ax, 7.85, 3.2, "kubelet watches pods;\nvirt-handler watches\nVMIs (both through\nkube-apiserver).\nhandler → launcher:\ngRPC socket.\n\nOne compute container\nholds launcher,\nlibvirt and QEMU.", 9, GREY)
save(fig, OUT, "kubevirt-architecture.svg", PNG)

# 4. Operators -------------------------------------------------------------------------------
fig, ax = canvas(10.5, 5.6, 15.5, 8.2)
box(ax, 0.2, 3.6, 3.4, 1.4, "HyperConverged CR\nkubevirt-hyperconverged\n(one per cluster)", "blue", 9.5, solid=True)
box(ax, 0.2, 1.6, 3.4, 1.4, "HCO operator\n(OpenShift Virtualization\nin openshift-cnv)", "blue", 9.5)
arrow(ax, (1.9, 3.6), (1.9, 3.0), text="reconciles", toff=(0.85, -0.2))
subs = [
    ("virt-operator → KubeVirt CR", "VM, VMI, live migration", "green"),
    ("cdi-operator → CDI CR", "DataVolume, DataSource, StorageProfile", "green"),
    ("cluster-network-addons-operator", "bridge CNI, kubemacpool (MAC pool)", "green"),
    ("ssp-operator", "templates, instancetypes, golden images", "green"),
    ("hostpath-provisioner-operator", "optional local-disk storage (HPP CR)", "green"),
    ("aaq-operator (optional)", "application-aware quotas", "green"),
]
for i, (a, b, c) in enumerate(subs):
    y = 7.2 - i * 1.25
    box(ax, 5.0, y, 5.0, 1.0, a, c, 8.8)
    label(ax, 10.2, y + 0.5, b, 9, GREY, ha="left")
    arrow(ax, (3.6, 2.3), (5.0, y + 0.5))
box(ax, 0.2, 6.0, 3.6, 1.8, "Separate operators,\nadded as needed:\nNMState · MTV\nSR-IOV · ODF", "purple", 9)
save(fig, OUT, "virt-operators.svg", PNG)

# 5. VM object model ---------------------------------------------------------------------------
fig, ax = canvas(10.5, 5.4, 16.5, 8.0)
C = [0.2, 4.8, 9.4, 13.8]; W = [3.2, 3.2, 3.0, 2.6]
box(ax, C[0], 5.8, W[0], 1.6, "VirtualMachine (VM)\nkubevirt.io/v1\nsurvives stop/start", "blue", 9, solid=True)
box(ax, C[1], 5.8, W[1], 1.6, "VirtualMachineInstance\n(VMI) = the running VM\ndeleted on stop", "blue", 9)
box(ax, C[2], 5.8, W[2], 1.6, "virt-launcher pod\n(compute container\nruns QEMU)", "purple", 9)
box(ax, C[3], 5.8, W[3], 1.6, "VMIM\n(migration):\nnew pod, same VMI", "orange", 9)
arrow(ax, (3.4, 6.6), (4.8, 6.6), text="starts", toff=(0, 0.1), fs=9)
arrow(ax, (8.0, 6.6), (9.4, 6.6), text="creates", toff=(0, 0.1), fs=9)
arrow(ax, (13.8, 6.6), (12.4, 6.6))
box(ax, C[0], 3.4, W[0], 1.5, "instancetype u1.medium\n+ preference rhel.9\n(size + OS defaults)", "green", 9)
arrow(ax, (1.8, 4.9), (1.8, 5.8))
box(ax, C[1], 3.4, W[1], 1.5, "dataVolumeTemplates\n→ DataVolume (CDI)", "orange", 9)
arrow(ax, (3.4, 5.8), (5.6, 4.9))
box(ax, C[1], 0.7, W[1], 1.8, "DataSource rhel9\n(golden image in\nopenshift-virtualization-\nos-images)", "orange", 9)
arrow(ax, (6.4, 2.5), (6.4, 3.4), text="sourceRef", toff=(0.8, -0.15), fs=9)
box(ax, C[2], 3.4, W[2], 1.5, "PVC\n(Block, RWX)", "purple", 9)
box(ax, C[3], 3.4, W[3], 1.5, "PV on CSI\nstorage", "purple", 9)
arrow(ax, (8.0, 4.15), (9.4, 4.15), text="fills", toff=(0, 0.1), fs=9)
arrow(ax, (12.4, 4.15), (13.8, 4.15), text="binds", toff=(0, 0.1), fs=9)
arrow(ax, (10.9, 4.9), (10.9, 5.8), text="disk", toff=(0.4, -0.15), fs=9)
box(ax, C[2], 0.7, 7.0, 1.8, "networks: pod (masquerade)\nMultus NAD (bridge, localnet, layer2)\nprimary UDN (l2bridge) → guest NICs", "red", 9)
save(fig, OUT, "vm-objects.svg", PNG)

# 6. Default pod network with masquerade ------------------------------------------------------
fig, ax = canvas(10.5, 4.4, 15.5, 6.5)
box(ax, 0.2, 4.4, 2.6, 1.4, "client\n(other pod or\nvia Route / LB)", "purple", 9)
box(ax, 3.4, 4.4, 2.9, 1.4, "Service demo-ssh\n172.30.14.7:22\nselector app=demo", "orange", 9)
arrow(ax, (2.8, 5.1), (3.4, 5.1))
frame(ax, 6.9, 0.2, 8.4, 6.0, "virt-launcher pod  (netns, pod IP 10.128.2.45 from OVN-K)")
box(ax, 7.2, 4.4, 2.4, 1.0, "eth0 (pod)\n10.128.2.45", "blue", 9)
arrow(ax, (6.3, 5.1), (7.2, 4.9))
box(ax, 7.2, 2.4, 2.4, 1.4, "nftables NAT\nDNAT → 10.0.2.2\nSNAT ← guest", "red", 9)
box(ax, 10.1, 2.4, 2.2, 1.4, "k6t-eth0 bridge\n10.0.2.1/24\n+ tap0", "blue", 9)
box(ax, 12.7, 1.0, 2.4, 2.8, "guest OS\neth0 10.0.2.2\n(DHCP from\nvirt-launcher)\ngw 10.0.2.1", "green", 9)
arrow(ax, (8.4, 4.4), (8.4, 3.8), both=True); arrow(ax, (9.6, 3.1), (10.1, 3.1), both=True); arrow(ax, (12.3, 3.1), (12.7, 3.1), both=True)
label(ax, 3.3, 2.0, "Guest always sees 10.0.2.2; \nthe outside sees the pod IP.\nPod IP changes on restart\nor migration: use the Service.\nService → pod via OVN load balancer.", 9, GREY)
save(fig, OUT, "pod-network-masquerade.svg", PNG)

# 7. Multihomed node: NMState builds the road, Multus plugs in the door ------------------------
fig, ax = canvas(10.5, 7.0, 15.5, 10.3)
frame(ax, 0.2, 2.0, 15.1, 8.1, "Worker node")
frame(ax, 0.5, 6.9, 14.5, 2.8, "virt-launcher pod", 9.5, ls="-")
box(ax, 0.8, 8.1, 13.9, 0.9, "VM guest OS:   eth0 (default route)        eth1 192.168.10.50/24        eth2 (VLAN 200, DC IP)", "green", 9.5)
for x, t in [(1.0, "eth0 → pod net\nmasquerade"), (6.0, "net1 → NAD storage-net\nbridge binding"), (11.0, "net2 → NAD/CUDN localnet\nbridge binding")]:
    box(ax, x, 7.05, 3.4, 0.85, t, "blue", 8.8)
box(ax, 0.8, 5.6, 13.9, 0.9, "Multus (built in, managed by Cluster Network Operator): calls one CNI plug-in per attachment", "orange", 9.5, solid=True)
for x in (2.7, 7.7, 12.7):
    arrow(ax, (x, 7.05), (x, 6.5), both=True)
box(ax, 0.8, 3.7, 4.2, 1.5, "OVN-Kubernetes\nbr-ex (OVS)\nGeneve to other nodes", "purple", 9)
box(ax, 5.6, 3.7, 4.2, 1.5, "Linux bridge br1\non ens5\ncreated by NNCP", "blue", 9)
box(ax, 10.4, 3.7, 4.3, 1.5, "OVS bridge ovs-br1\nbridge-mapping\nlocalnet: dc-net (NNCP)", "red", 9)
for x in (2.9, 7.7, 12.55):
    arrow(ax, (x, 5.6), (x, 5.2), both=True)
box(ax, 0.8, 2.3, 4.2, 0.9, "bond0: ens3 + ens4", "purple", 9)
box(ax, 5.6, 2.3, 4.2, 0.9, "ens5", "blue", 9)
box(ax, 10.4, 2.3, 4.3, 0.9, "bond1: ens6 + ens7 (trunk)", "red", 9)
for x in (2.9, 7.7, 12.55):
    arrow(ax, (x, 3.7), (x, 3.2), both=True)
    arrow(ax, (x, 2.3), (x, 1.55))
label(ax, 2.9, 1.25, "machine network (default)", 9.5, GREY)
label(ax, 7.7, 1.25, "storage LAN 192.168.10.0/24", 9.5, GREY)
label(ax, 12.55, 1.25, "datacenter VLANs 100–300", 9.5, GREY)
label(ax, 7.75, 0.4, "NMState (NNCP → NNCE per node, NNS = current state) builds the node side.  NAD / CUDN + VM spec build the pod side.  Link = bridge or localnet name.", 9, GREY)
save(fig, OUT, "multihomed-node.svg", PNG)

# 8. OVN-K topologies ----------------------------------------------------------------------------
fig, ax = canvas(10.5, 5.4, 15.5, 8.0)
titles = [("Layer3 (default pod net)", "per-node subnet, routed"), ("Layer2 (UDN / CUDN / NAD)", "one switch spans all nodes"), ("Localnet (CUDN / NAD)", "OVN switch → physical VLAN")]
for i, (t, s) in enumerate(titles):
    x = 0.2 + i * 5.15
    frame(ax, x, 0.2, 4.9, 7.5)
    label(ax, x + 2.45, 7.3, t, 10, GREY, weight="bold")
    label(ax, x + 2.45, 6.85, s, 9, GREY)
# layer3
box(ax, 0.5, 5.0, 4.3, 0.9, "ovn_cluster_router", "purple", 9.5)
for j, (n, sub) in enumerate([("node A", "10.128.0.0/23"), ("node B", "10.128.2.0/23")]):
    x = 0.5 + j * 2.2
    box(ax, x, 3.2, 2.1, 1.2, f"{n} switch\n{sub}", "blue", 8.8)
    box(ax, x, 1.5, 2.1, 1.1, "VM pod\n" + ("10.128.0.9" if j == 0 else "10.128.2.7"), "green", 8.8)
    arrow(ax, (x + 1.05, 4.4), (x + 1.05, 5.0), both=True); arrow(ax, (x + 1.05, 2.6), (x + 1.05, 3.2), both=True)
label(ax, 2.65, 0.75, "migrate A→B = new IP", 9, RED, weight="bold")
# layer2
box(ax, 5.65, 3.2, 4.3, 1.2, "one logical switch 10.100.0.0/16\n(Geneve between nodes)", "blue", 8.8)
for j, ip in enumerate(["10.100.0.5", "10.100.0.6"]):
    x = 5.65 + j * 2.2
    box(ax, x, 1.5, 2.1, 1.1, f"VM on node {'AB'[j]}\n{ip}", "green", 8.8)
    arrow(ax, (x + 1.05, 2.6), (x + 1.05, 3.2), both=True)
box(ax, 5.65, 5.0, 4.3, 0.9, "isolated: no route out (secondary)\nor SNAT via node (primary)", "purple", 8.8)
label(ax, 7.8, 0.75, "migrate = same IP", 9, GREEN, weight="bold")
# localnet
box(ax, 10.8, 5.0, 4.3, 0.9, "physical switch, VLAN 200\nDC router / DHCP", "purple", 8.8)
box(ax, 10.8, 3.2, 4.3, 1.2, "OVN localnet switch\n→ OVS bridge → NIC", "red", 8.8)
for j, ip in enumerate(["172.16.20.31", "172.16.20.32"]):
    x = 10.8 + j * 2.2
    box(ax, x, 1.5, 2.1, 1.1, f"VM\n{ip}", "green", 8.8)
    arrow(ax, (x + 1.05, 2.6), (x + 1.05, 3.2), both=True)
arrow(ax, (12.95, 4.4), (12.95, 5.0), both=True)
label(ax, 12.95, 0.75, "on the DC LAN; not on cloud", 9, GREY, weight="bold")
save(fig, OUT, "ovn-topologies.svg", PNG)

# 9. Storage: DataVolume to disk --------------------------------------------------------------
fig, ax = canvas(10.5, 6.0, 15.5, 8.8)
srcs = ["http / s3 URL\n(qcow2, raw, iso)", "registry\n(containerDisk image)", "pvc clone /\nsnapshot", "upload\n(virtctl image-upload)", "blank: {}"]
for i, s in enumerate(srcs):
    box(ax, 0.2 + i * 3.05, 7.2, 2.85, 1.2, s, "orange", 9)
    arrow(ax, (1.6 + i * 3.05, 7.2), (7.7, 6.5))
box(ax, 4.6, 5.2, 6.2, 1.4, "DataVolume (CDI): size + source\n→ importer / cloner / upload pod", "blue", 9.5, solid=True)
box(ax, 11.6, 5.2, 3.7, 1.4, "StorageProfile\nfills access mode\n+ volume mode", "green", 9)
arrow(ax, (11.6, 5.95), (10.8, 5.95))
box(ax, 4.6, 3.5, 6.2, 1.2, "PVC (RWX, Block)\nclass: ceph-rbd-virtualization", "purple", 9.5)
arrow(ax, (7.7, 5.2), (7.7, 4.7))
box(ax, 11.6, 3.5, 3.7, 1.2, "StorageClass → CSI\nprovisioner", "purple", 9)
arrow(ax, (11.6, 4.15), (10.8, 4.15), both=True)
box(ax, 0.2, 0.5, 7.0, 2.4, "volumeMode: Block\nPV is a raw device → handed to QEMU as the disk\nfastest, recommended for VMs", "green", 9.5)
box(ax, 8.3, 0.5, 7.0, 2.4, "volumeMode: Filesystem\nCDI writes /disk.img inside the PV\n(PVC sized +5.5 % for FS overhead)", "orange", 9.5)
arrow(ax, (6.0, 3.6), (3.7, 2.9)); arrow(ax, (9.4, 3.6), (11.8, 2.9))
save(fig, OUT, "storage-datavolume.svg", PNG)

# 10. Live migration steps ----------------------------------------------------------------------
fig, ax = canvas(10.5, 5.4, 15.5, 7.9)
frame(ax, 0.2, 0.2, 5.6, 5.9, "node A (source)")
frame(ax, 9.7, 0.2, 5.6, 5.9, "node B (target)")
box(ax, 0.5, 3.6, 5.0, 1.7, "virt-launcher (source)\nVM running, 16 GiB RAM\ndisk: RWX PVC", "green", 9.5)
box(ax, 10.0, 3.6, 5.0, 1.7, "virt-launcher (target)\ncreated by virt-controller\nsame PVC mounted (RWX)", "blue", 9.5)
box(ax, 0.5, 0.6, 5.0, 2.2, "virt-handler A\nlibvirt migration source", "purple", 9.5)
box(ax, 10.0, 0.6, 5.0, 2.2, "virt-handler B\nlibvirt migration target", "purple", 9.5)
arrow(ax, (5.5, 4.6), (10.0, 4.6), text="① copy all RAM pages", toff=(0, 0.12))
arrow(ax, (5.5, 3.9), (10.0, 3.9), text="② re-send dirty pages (rounds)", toff=(0, 0.12))
arrow(ax, (5.5, 1.7), (10.0, 1.7), text="③ pause, last pages + CPU state", toff=(0, 0.12))
label(ax, 7.75, 7.45, "VMIM created (virtctl migrate, node drain, policy)", 9.5, GREY, weight="bold")
label(ax, 7.75, 0.8, "④ resume on B,\nsource pod exits", 9.5, GREEN, weight="bold")
label(ax, 7.75, 6.85, "network: pod net or dedicated migration NAD", 9, GREY)
save(fig, OUT, "live-migration.svg", PNG)

# 11. Pre-copy convergence (real calculation) ---------------------------------------------------
GIB = 1024 ** 3
def precopy(mem_gib, bw_gbps, dirty_mbps, stop_mb=64, max_rounds=30):
    bw = bw_gbps * 1e9 / 8          # bytes/s
    dirty = dirty_mbps * 1e6        # bytes/s
    left, t, rounds = mem_gib * GIB, 0.0, []
    for _ in range(max_rounds):
        dt = left / bw; t += dt; rounds.append((t, left / GIB))
        left = min(dirty * dt, mem_gib * GIB)
        if left <= stop_mb * 1e6:
            t += left / bw; rounds.append((t, left / GIB)); return rounds, True
    return rounds, False
fig, ax = axes(9.5, 3.8)
for dirty, c in [(200, GREEN), (800, ORANGE), (1400, RED)]:
    r, ok = precopy(16, 10, dirty)
    xs = [0] + [a for a, _ in r[:-1]] + ([r[-1][0]] if ok else [])
    ys = [b for _, b in r] + ([0] if ok else [])
    ax.plot(xs[:len(ys)], ys[:len(xs)], color=c, lw=2, marker="o", ms=4, label=f"dirty {dirty} MB/s → " + (f"done in {r[-1][0]:.1f} s, {len(r)} rounds" if ok else "never converges (needs auto-converge / post-copy)"))
ax.set_xlabel("time (s)"); ax.set_ylabel("GiB to send in next round"); ax.set_xlim(0, 60)
ax.legend(frameon=False, fontsize=9.5, labelcolor=GREY, loc="upper center", bbox_to_anchor=(0.5, -0.2))
ax.set_title("16 GiB VM over a 10 Gb/s migration link (1.25 GB/s)", fontsize=10.5, color=GREY)
save(fig, OUT, "precopy-convergence.svg", PNG)
for d in (200, 800, 1400):
    r, ok = precopy(16, 10, d)
    print(d, ok, [(round(a, 2), round(b, 3)) for a, b in r][:8])

# 12. MTV resources ------------------------------------------------------------------------------
fig, ax = canvas(10.5, 5.4, 15.5, 8.0)
frame(ax, 0.2, 0.2, 3.4, 7.6, "Source platform", 9.5)
label(ax, 1.9, 6.95, "vSphere · RHV · OpenStack", 8.3, GREY)
for i, t in enumerate(["VMs", "networks\n(port groups)", "datastores"]):
    box(ax, 0.5, 4.8 - i * 2.0, 2.8, 1.3, t, "purple", 9.5)
frame(ax, 11.9, 0.2, 3.4, 7.6, "Target cluster", 9.5)
label(ax, 13.6, 6.95, "OpenShift Virtualization", 8.5, GREY)
for i, t in enumerate(["VirtualMachines", "pod net / NADs", "StorageClasses"]):
    box(ax, 12.2, 4.8 - i * 2.0, 2.8, 1.3, t, "blue", 9.5)
box(ax, 4.2, 6.5, 3.3, 1.1, "Provider (source)\n+ Secret", "orange", 9)
box(ax, 8.1, 6.5, 3.3, 1.1, "Provider (host)\nthis cluster", "orange", 9)
box(ax, 4.2, 4.6, 3.3, 1.3, "Plan\nVMs, warm/cold,\ntargetNamespace", "green", 9, solid=True)
box(ax, 8.1, 4.6, 3.3, 1.3, "Migration\nruns the Plan\n(cutover time)", "red", 9)
box(ax, 4.2, 2.65, 3.3, 1.0, "NetworkMap", "orange", 9.5)
box(ax, 4.2, 0.65, 3.3, 1.0, "StorageMap", "orange", 9.5)
arrow(ax, (5.85, 6.5), (5.85, 5.9)); arrow(ax, (8.1, 6.6), (7.2, 5.9))
arrow(ax, (5.2, 4.6), (5.2, 3.65)); arrow(ax, (4.5, 4.6), (4.5, 1.65))
arrow(ax, (7.5, 5.25), (8.1, 5.25))
arrow(ax, (3.3, 3.45), (4.2, 3.15)); arrow(ax, (7.5, 3.15), (12.2, 3.45))
arrow(ax, (3.3, 1.45), (4.2, 1.15)); arrow(ax, (7.5, 1.15), (12.2, 1.45))
arrow(ax, (3.3, 5.45), (4.2, 6.9)); arrow(ax, (11.4, 5.25), (12.2, 5.45))
save(fig, OUT, "mtv-resources.svg", PNG)

# 13. Boot sources: DataImportCron -> DataSource -> DataVolume ----------------------------------
fig, ax = canvas(10.5, 4.2, 15.5, 6.2)
box(ax, 0.2, 2.3, 2.8, 1.6, "registry image\nrhel9:latest\n(qcow2 in a\ncontainerDisk)", "purple", 9)
frame(ax, 3.5, 0.3, 6.3, 5.6, "openshift-virtualization-os-images", 9)
box(ax, 3.8, 2.3, 2.7, 1.6, "DataImportCron\nschedule: every 12 h\nimportsToKeep: 3", "orange", 9)
box(ax, 7.0, 2.3, 2.5, 1.6, "DataSource\nrhel9\n→ newest PVC", "orange", 9, solid=True)
box(ax, 3.8, 0.6, 5.7, 1.1, "golden PVCs: rhel9-a1b2 (old) · rhel9-c3d4 (new)", "purple", 9)
arrow(ax, (3.0, 3.1), (3.8, 3.1))
arrow(ax, (6.5, 3.1), (7.0, 3.1)); arrow(ax, (5.15, 2.3), (5.15, 1.7)); arrow(ax, (8.25, 1.7), (8.25, 2.3))
frame(ax, 10.3, 0.3, 5.0, 5.6, "VM namespace (legacybank)", 9)
box(ax, 10.6, 3.8, 4.4, 1.2, "VM app01\ndataVolumeTemplates:\nsourceRef → DataSource rhel9", "blue", 9)
box(ax, 10.6, 2.0, 4.4, 1.2, "DataVolume app01-root\n(smart clone: CSI clone\nor snapshot, seconds)", "orange", 9)
box(ax, 10.6, 0.6, 4.4, 0.9, "PVC app01-root (30 Gi)", "purple", 9)
arrow(ax, (12.8, 3.8), (12.8, 3.2)); arrow(ax, (12.8, 2.0), (12.8, 1.5))
arrow(ax, (9.5, 3.1), (10.6, 2.6))
save(fig, OUT, "boot-sources.svg", PNG)

# 14. Scheduling controls ------------------------------------------------------------------------
fig, ax = canvas(10.5, 6.4, 15.5, 9.4)
def nodes(x0, y0, labels, marks):
    for i, (t, m) in enumerate(zip(labels, marks)):
        c = {"ok": "green", "no": "red", "maybe": "blue"}[m]
        box(ax, x0, y0 - i * 1.15, 3.0, 0.9, t, c, 8.8)
panels = [(0.2, 4.8, "nodeSelector (hard)"), (7.95, 4.8, "nodeAffinity preferred (soft)"),
          (0.2, 0.2, "VM anti-affinity (spread)"), (7.95, 0.2, "taint + toleration")]
for x, y, t in panels:
    frame(ax, x, y, 7.35, 4.3, t, 9.5)
box(ax, 0.5, 6.1, 3.4, 1.3, "VM\nnodeSelector:\ncpu=fast", "blue", 9)
nodes(4.1, 7.6, ["node1", "node2  cpu=fast", "node3"], ["no", "ok", "no"])
arrow(ax, (3.9, 6.75), (4.1, 6.9))
box(ax, 8.25, 6.1, 3.4, 1.3, "VM\nprefer cpu=fast\n(weight 100)", "blue", 9)
nodes(11.85, 7.6, ["node1", "node2  cpu=fast", "node3"], ["maybe", "ok", "maybe"])
arrow(ax, (11.65, 6.75), (11.85, 6.9))
box(ax, 0.5, 2.25, 3.4, 1.3, "db-1, db-2\nanti-affinity\napp=db, topology\nkubernetes.io/hostname", "blue", 8.6)
nodes(4.1, 3.0, ["node1: db-1", "node2: db-2", "node3"], ["ok", "ok", "maybe"])
arrow(ax, (3.9, 2.9), (4.1, 2.9))
box(ax, 8.25, 2.25, 3.4, 1.3, "VM tolerates\ntype=critical:\nNoSchedule", "blue", 9)
nodes(11.85, 3.0, ["node1", "node2  taint critical", "node3"], ["maybe", "ok", "maybe"])
arrow(ax, (11.65, 2.9), (11.85, 2.0))
label(ax, 7.75, -0.3, "green = chosen / allowed, blue = allowed if needed, red = excluded. Other VMs without the toleration never land on node2.", 9, GREY)
save(fig, OUT, "vm-scheduling.svg", PNG)

# 15. OADP backup and restore ----------------------------------------------------------------------
fig, ax = canvas(10.5, 5.6, 15.5, 8.2)
frame(ax, 0.2, 0.2, 6.0, 7.0, "app namespace (legacybank)", 9.5)
frame(ax, 6.7, 0.2, 5.0, 7.0, "openshift-adp", 9.5)
box(ax, 12.3, 5.4, 3.0, 1.5, "object storage\n(S3 / NooBaa /\nMinIO bucket)", "purple", 9)
box(ax, 7.0, 5.4, 4.4, 1.3, "Velero + plug-ins\nopenshift · kubevirt · csi · aws", "orange", 9, solid=True)
box(ax, 7.0, 3.2, 4.4, 1.3, "③ Data Mover (node agent,\nKopia) copies snapshot data", "orange", 9)
box(ax, 0.5, 5.4, 5.4, 1.3, "① VM, DataVolumes, PVCs, NADs,\nSecrets (Kubernetes objects)", "blue", 9)
box(ax, 0.5, 3.2, 5.4, 1.3, "② VolumeSnapshot (CSI)\nof each VM disk PVC", "green", 9)
box(ax, 0.5, 1.0, 5.4, 1.3, "PVC → PV on Ceph RBD\n(guest frozen via guest agent)", "purple", 9)
box(ax, 12.1, 1.0, 3.2, 1.6, "Backup / Schedule\n/ Restore CRs\n(velero.io/v1)", "red", 9)
arrow(ax, (12.1, 2.2), (11.0, 5.4)); arrow(ax, (9.2, 5.4), (9.2, 4.5))
arrow(ax, (5.9, 6.05), (7.0, 6.05))
arrow(ax, (3.2, 2.3), (3.2, 3.2))
arrow(ax, (5.9, 3.85), (7.0, 3.85))
arrow(ax, (11.4, 6.05), (12.3, 6.05)); arrow(ax, (11.4, 3.85), (13.8, 5.4), text="④", toff=(0.3, 0.0))
label(ax, 7.75, -0.35, "Restore runs the arrows backwards: objects first, Data Mover writes PVCs, then the VM starts.", 9, GREY)
save(fig, OUT, "oadp-backup.svg", PNG)
print("ok")
