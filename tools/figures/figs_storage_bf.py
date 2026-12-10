import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT, PNG = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else None)

# 1. Where does the file system live? DAS vs SAN vs NAS
fig, ax = canvas(10.5, 4.6, 15, 6.6)
cols = [("DAS", "disk inside the server", "SATA / SAS / NVMe (PCIe)", False),
        ("SAN", "disk array over a network", "Fibre Channel, iSCSI, NVMe-oF", False),
        ("NAS", "file server over a network", "NFS, SMB", True)]
for i, (t, sub, proto, fs_remote) in enumerate(cols):
    x = 0.3 + i * 5.0
    ax.text(x + 2.1, 6.25, t, ha="center", fontsize=13, weight="bold", color=BLUE)
    ax.text(x + 2.1, 5.85, sub, ha="center", fontsize=9.5, color=GREY)
    ax.add_patch(FancyBboxPatch((x - 0.1, 1.05 if i == 0 else 2.95), 4.4, 4.55 if i == 0 else 2.65, boxstyle="round,pad=0.02,rounding_size=0.12", fc="none", ec="#9a9a9a", lw=1.0, ls="--", zorder=1))
    ax.text(x + 0.05, 5.35, "server", fontsize=9, color=GREY)
    box(ax, x + 0.3, 4.3, 3.6, 0.8, "application", "purple", 9.5)
    if fs_remote:
        box(ax, x + 0.3, 3.1, 3.6, 0.8, "NFS / SMB client", "orange", 9.5)
        box(ax, x + 0.3, 0.2, 3.6, 0.8, "file system (on NAS)", "green", 9.5, solid=True, bold=True)
        box(ax, x + 0.3, 1.25, 3.6, 0.75, "NAS head", "blue", 9.5)
        arrow(ax, (x + 2.1, 3.05), (x + 2.1, 2.05)); ax.text(x + 2.25, 2.3, "read /photos/a.jpg", fontsize=9, color=GREY)
        arrow(ax, (x + 2.1, 1.2), (x + 2.1, 1.05))
    else:
        box(ax, x + 0.3, 3.1, 3.6, 0.8, "file system (on host)", "green", 9.5, solid=True, bold=True)
        if i == 0:
            box(ax, x + 0.3, 1.25, 3.6, 0.75, "local disk", "blue", 9.5)
            arrow(ax, (x + 2.1, 3.05), (x + 2.1, 2.05)); ax.text(x + 2.25, 2.3, "block 4139", fontsize=9, color=GREY)
        else:
            box(ax, x + 0.3, 1.25, 3.6, 0.75, "storage array (LUN)", "blue", 9.5)
            arrow(ax, (x + 2.1, 3.05), (x + 2.1, 2.05)); ax.text(x + 2.25, 2.3, "block 4139, over the wire", fontsize=9, color=GREY)
    arrow(ax, (x + 2.1, 4.25), (x + 2.1, 3.95))
ax.text(7.5, -0.35, "Block storage (DAS, SAN): the host owns the file system.   File storage (NAS): the server owns it, so many hosts can share it.", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "das-san-nas.svg", PNG)

# 2. iSCSI stack
fig, ax = canvas(10.5, 4.2, 15, 6.0)
ax.text(2.1, 5.6, "Initiator (app server)", ha="center", fontsize=11, weight="bold", color=BLUE)
ax.text(12.9, 5.6, "Target (storage server)", ha="center", fontsize=11, weight="bold", color=BLUE)
layers_l = [("PostgreSQL", "purple"), ("ext4 / XFS", "green"), ("SCSI READ(16), LBA 33112", "orange"), ("iSCSI PDU", "blue"), ("TCP :3260 / IP", "blue")]
layers_r = [("LUN 1 (1 GiB)", "purple"), ("backing: disk, RAID, file", "green"), ("SCSI target", "orange"), ("iSCSI PDU", "blue"), ("TCP :3260 / IP", "blue")]
for j, (t, c) in enumerate(layers_l):
    box(ax, 0.2, 4.6 - j * 1.0, 3.8, 0.8, t, c, 9.5)
for j, (t, c) in enumerate(layers_r):
    box(ax, 11.0, 4.6 - j * 1.0, 3.8, 0.8, t, c, 9.5)
arrow(ax, (4.05, 0.9), (10.95, 0.9), both=True, text="ordinary Ethernet (often a storage VLAN)", tpos=0.5)
arrow(ax, (4.05, 2.9), (10.95, 2.9), dashed=True, both=True, text="same SCSI commands as a local disk", tpos=0.5)
ax.text(7.4, 4.75, "IQN names:\niqn.2026-12.example.picshare:app-node1\niqn.2026-12.example.picshare:db-lun", ha="center", fontsize=9, color=GREY)
save(fig, OUT, "iscsi-stack.svg", PNG)

# 3. Double mount: lab result
fig, ax = canvas(10.5, 3.6, 15, 5.2)
box(ax, 0.3, 3.4, 3.6, 1.2, "Host A\next4 + own page cache\nwrites fromA_1..50", "orange", 9.5)
box(ax, 0.3, 0.6, 3.6, 1.2, "Host B\next4 + own page cache\nwrites fromB_1..50", "purple", 9.5)
box(ax, 5.8, 1.9, 3.6, 1.4, "one shared LUN\n(no cluster lock)", "blue", 10, bold=True)
arrow(ax, (3.95, 4.0), (5.75, 2.9)); arrow(ax, (3.95, 1.2), (5.75, 2.3))
box(ax, 11.0, 3.2, 3.8, 1.4, "unmount B, then A:\nfromA 50, fromB 0", "red", 9.5)
box(ax, 11.0, 0.8, 3.8, 1.4, "unmount A, then B:\nfromA 0, fromB 50", "red", 9.5)
arrow(ax, (9.45, 2.9), (10.95, 3.8)); arrow(ax, (9.45, 2.3), (10.95, 1.5))
ax.text(7.5, 0.0, "e2fsck reported the file system clean both times: 50 files vanished with no error.", ha="center", fontsize=10, color=RED, weight="bold")
save(fig, OUT, "double-mount.svg", PNG)

# 4. Kubernetes storage
fig, ax = canvas(10.5, 3.6, 15, 5.2)
box(ax, 0.2, 2.0, 2.6, 1.3, "Pod\nmounts /data", "purple", 10)
box(ax, 3.6, 2.0, 3.0, 1.3, "PVC\n100Gi, RWO\nclass: gp3", "orange", 9.5)
box(ax, 7.4, 2.0, 2.6, 1.3, "PV\n(bound)", "orange", 10)
box(ax, 10.8, 2.0, 4.0, 1.3, "CSI driver\n(ebs.csi.aws.com,\nefs.csi.aws.com, ...)", "blue", 9.5)
arrow(ax, (2.85, 2.65), (3.55, 2.65)); arrow(ax, (6.65, 2.65), (7.35, 2.65)); arrow(ax, (10.05, 2.65), (10.75, 2.65))
box(ax, 10.8, 0.1, 1.9, 1.2, "EBS\nblock, RWO", "green", 9.5)
box(ax, 12.9, 0.1, 1.9, 1.2, "EFS / FSx\nfile, RWX", "green", 9.5)
arrow(ax, (12.0, 1.95), (11.75, 1.35)); arrow(ax, (13.6, 1.95), (13.85, 1.35))
ax.text(5.1, 4.2, "StorageClass + dynamic provisioning: the claim creates the volume", ha="center", fontsize=9.5, color=GREY)
ax.text(5.1, 0.6, "volumeMode: Filesystem (default) or Block (raw device)", ha="center", fontsize=9.5, color=GREY)
save(fig, OUT, "k8s-storage.svg", PNG)
print("ok")
