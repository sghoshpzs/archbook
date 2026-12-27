---
title: "Block & File Storage: DAS, SAN, NAS, iSCSI, NFS & SMB"
status: deep
description: "Block vs file storage explained: DAS, SAN, iSCSI, NAS, NFS and SMB, plus cloud volumes and Kubernetes storage, with trade-offs and worked numbers."
---

Every database, VM and container eventually writes bytes to a disk. The real question is **who owns the file system**: the server that runs the application (**block storage**) or a separate file server that many machines share (**file storage**). This post follows how storage moved out of the server box: local disks, Fibre Channel SANs, iSCSI over ordinary Ethernet, NFS and SMB file shares, and finally EBS, EFS and Kubernetes volumes. Each step is backed by a real lab: an iSCSI target, an NFS server and an SMB server, built and captured with tcpdump.

!!! tip "TL;DR: remember these five things"
    1. **Block vs file is about where the file system lives.** Block (DAS, SAN, iSCSI, EBS): the host formats a raw disk and owns the file system. File (NAS, NFS, SMB, EFS): the server owns it, and clients ask for files by name.
    2. **A block device has one writer.** Two hosts mounting the same ext4/XFS LUN silently destroy data. Our lab lost 50 files with a clean `fsck`. Sharing a LUN needs a cluster file system (GFS2, OCFS2, VMFS) or a database that coordinates itself.
    3. **iSCSI = SCSI commands inside TCP (port 3260).** Same block semantics as a SAN, on normal Ethernet. Fibre Channel is the dedicated, lossless, more expensive alternative, and NVMe over Fabrics is the modern successor.
    4. **NFS for Linux/Unix (port 2049), SMB for Windows (port 445).** NFS with `sec=sys` trusts the UID the client claims, so use Kerberos (`sec=krb5p`) or trusted networks. SMB authenticates users (NTLM or Kerberos) and SMB 3.x encrypts. Disable SMB1.
    5. **In the cloud and Kubernetes:** EBS-like block volumes are `ReadWriteOnce` and tied to one zone. EFS/FSx file shares are `ReadWriteMany`. CSI drivers plug both into PVCs.

    **Memory hook: "Block gives you a disk, file gives you a folder. One disk, one writer. NFS trusts the UID, SMB checks the user."**

!!! abstract "Where this fits"
    **Path › Chapter:** Storage › Files, Objects & Search (post 1 of 3).

    **Prerequisites:** [Network Devices](../../network/networking/network-devices.md) (VLANs, switching) and [Identity & Authentication](../../layers/security/identity-authentication.md) (Kerberos).

## The problem: why is this needed?

PicShare's infrastructure has three storage needs that look similar but aren't:

- **PostgreSQL** needs a fast disk with low, predictable latency: about **4,000 random 8 KB writes per second** at peak, and it must survive a server failure.
- **20 transcoding workers** read uploads from a shared folder and write resized images back. Any worker must see any file.
- The **marketing team** (Windows laptops) needs a shared drive with per-user permissions from Active Directory.

And all of it is moving to **Kubernetes on AWS**. Each need maps to a different storage family:

```mermaid
flowchart TD
    A["1. DAS: disk inside the server"] -- "Capacity stranded per server; data dies or is stuck with the box" --> B["2. SAN: Fibre Channel disk arrays"]
    B -- "Dedicated fabric, HBAs and skills: expensive" --> C["3. iSCSI: block over Ethernet"]
    C -- "One writer per disk; hosts can't share files" --> D["4. NAS with NFS"]
    D -- "Trusts client UIDs; Windows users and ACLs need more" --> E["5. NAS with SMB"]
    E -- "Appliances in one data centre; cloud and pods need APIs" --> F["6. Cloud volumes and Kubernetes CSI"]
    F -- "Shared file systems don't scale to billions of files over the internet" --> G["<span style='color:#fff'>Next: Object Storage</span>"]
    style G fill:#3c5ac8
```

### First, the three access styles

| Style | You ask for | Who owns the file system | Examples |
|---|---|---|---|
| **Block** | "Read 8 blocks at block address 33112" | The **client host** | Local NVMe, SAN LUN, iSCSI, EBS |
| **File** | "Open `/photos/goa.jpg`, read 4 KB at offset 0" | The **storage server** | NFS, SMB, EFS, FSx |
| **Object** | "GET `photos/goa.jpg`" (whole object, over HTTP) | The **object store** (flat keys, no directories) | S3, GCS, Ceph RGW ([next post](../index.md#files-search)) |

<figure markdown="span">
  ![Three columns DAS, SAN, NAS showing an application, the file system and the disk; in DAS and SAN the file system is on the host, in NAS it is on the NAS server](img/das-san-nas.svg){ width="740" }
  <figcaption>The one question that separates block from file: which machine runs the file system?</figcaption>
</figure>

## 1. DAS: the disk inside the server

!!! question "Why needed?"
    The simplest possible option. **Direct-attached storage (DAS)** is a disk connected to one server over SATA, SAS or NVMe (PCIe). There's no network in the path, so it's the fastest and cheapest per GB.

How it works. The OS sees a **block device** (`/dev/nvme0n1`, `/dev/sda`): an array of fixed-size blocks numbered from 0. It knows nothing about files. A **file system** (ext4, XFS) on top maps names to blocks.

!!! example "Lab: a file is just a block number"
    I created a 256 MiB disk image, formatted it ext4, mounted it, wrote `hello` to `a.txt` and asked where it went:

    ```text
    $ filefrag -v /mnt/blk/a.txt
    File size of /mnt/blk/a.txt is 6 (1 block of 4096 bytes)
       0:        0..       0:       4139..      4139:      1:             last,eof
    $ dd if=disk.img bs=4096 skip=4139 count=1 | head -c 6
    hello
    ```

    The file is **block 4139**: byte offset 4139 × 4,096 = 16,953,344. In 512-byte sectors that's address 4139 × 8 = **33112**, the number you'll see in the iSCSI section. The disk only ever sees "write block 4139". The idea of a file lives entirely in ext4 on the host.

Typical numbers: a data-centre NVMe SSD does hundreds of thousands of random 4 KB reads per second at around **100 µs**. A spinning disk does about 100–200 IOPS at 5–10 ms, because the head must physically seek.

!!! failure "Drawback"
    - **Stranded capacity:** server A's disks are 90% full while server B's are 10% full, and you can't lend space across the box.
    - **Failure coupling:** if the server's motherboard dies, the data is healthy but unreachable until someone moves the disks.
    - **No live migration:** a VM can't move to another host without copying its whole disk.

!!! success "What came next"
    Pull the disks out into a shared **storage array** and reach them over a network built for storage: the **SAN**.

## 2. SAN: block storage over a dedicated network

!!! question "Why needed?"
    Pool disks centrally, protect them with RAID and snapshots, and carve them into virtual disks for any server. If a server dies, another one attaches the same disk.

How it works. A **storage area network (SAN)** connects servers to a **storage array** through a dedicated fabric, classically **Fibre Channel (FC)**. Each server has a **host bus adapter (HBA)** identified by a **WWPN** (like a MAC address). The array exposes **LUNs** (logical unit numbers: virtual disks), and two access controls decide who sees what:

- **Zoning** on the FC switches: which HBAs can talk to which array ports (like a VLAN).
- **LUN masking** on the array: which initiators may see which LUN (like a firewall rule).

The server still sees an ordinary block device and still runs its own file system on it. Fibre Channel is **lossless by design** (credit-based flow control, so frames aren't dropped under congestion) and runs at 8, 16, 32 or 64 Gbit/s per port. Servers usually connect through **two independent fabrics** (A and B), and **multipathing** (`dm-multipath` on Linux) combines the paths so a switch failure is invisible.

!!! example "Worked example: what pooling buys"
    PicShare's old setup: 20 servers × 4 TB local = 80 TB raw, of which only 28 TB is used, because each server was sized for its own peak. A SAN with **40 TB** usable, thin-provisioned, serves the same workloads with room to grow. That's half the disks, plus central snapshots and replication.

!!! failure "Drawback"
    Cost and specialisation: separate FC switches, HBAs, optics, cabling and people who know zoning. And it's still **block**: a LUN can't be safely mounted read-write by two ordinary servers at once (section 3 shows what happens).

!!! success "What came next"
    Carry the same SCSI commands over the **TCP/IP Ethernet** network you already have: **iSCSI**.

## 3. iSCSI: block storage over TCP/IP

!!! question "Why needed?"
    Most of the SAN's benefits without a second network: standard NICs, standard switches, routable IP.

How it works. **iSCSI** (RFC 7143 [1]) wraps SCSI commands and data in iSCSI **PDUs** carried over TCP, by default on **port 3260**. The client is the **initiator** and the storage server is the **target**. Both are named by **IQNs** such as `iqn.2026-12.example.picshare:db-lun` (year-month of domain ownership, reversed domain, then a free-form name).

<figure markdown="span">
  ![Two stacks side by side: initiator with PostgreSQL, ext4, SCSI READ, iSCSI PDU, TCP; target with LUN, backing store, SCSI target, iSCSI PDU, TCP, joined by Ethernet](img/iscsi-stack.svg){ width="740" }
  <figcaption>iSCSI swaps the cable, not the commands. The file system still runs on the initiator.</figcaption>
</figure>

On Linux the usual tools are `targetcli` (kernel LIO target) or `tgtd` (user-space target) on the server, and `iscsiadm` (open-iscsi) on the client:

```bash
iscsiadm -m discovery -t sendtargets -p 10.0.5.20          # ask the portal what targets exist
iscsiadm -m node -T iqn.2026-12.example.picshare:db-lun -l  # log in: a new /dev/sdX appears
mkfs.xfs /dev/sdb && mount /dev/sdb /var/lib/postgresql     # from here on it's "a local disk"
```

### 3.1 Lab: an iSCSI target, a login, and LUN masking

My lab kernel has no iSCSI modules, so I used **user-space** tools on both ends: `tgtd` as the target with a 1 GiB file as LUN 1, and **libiscsi**'s `iscsi-ls` / `iscsi-inq` / `iscsi-readcapacity16` as the initiator. The protocol on the wire is identical.

```text
$ iscsi-ls -i iqn.2026-12.example.picshare:app-node1 -s iscsi://127.0.0.1
Target:iqn.2026-12.example.picshare:db-lun Portal:127.0.0.1:3260,1
Lun:0    Type:STORAGE_ARRAY_CONTROLLER
Lun:1    Type:DIRECT_ACCESS (Size:1023M)

$ iscsi-readcapacity16 ... /1
RETURNED LOGICAL BLOCK ADDRESS:2097151
LOGICAL BLOCK LENGTH IN BYTES:512
Total size:1073741824
```

The target reports a plain SCSI disk: **2,097,152 blocks × 512 bytes = 1 GiB**. A tshark decode of the capture on port 3260 shows the session is pure SCSI after login:

```text
 4  iSCSI  Login Command
 6  iSCSI  Login Response (Success)
17  iSCSI  SCSI: Report LUNs LUN: 0x00
25  iSCSI  SCSI: Inquiry LUN: 0x00
29  iSCSI  SCSI: Test Unit Ready LUN: 0x01
33  iSCSI  SCSI: Read Capacity(10) LUN: 0x01
36  iSCSI  Logout Command (Close session)
```

Then I restricted the target to a single initiator name, which is iSCSI's version of LUN masking:

```text
$ tgtadm --lld iscsi --op bind --mode target --tid 1 -Q iqn.2026-12.example.picshare:app-node1
== app-node1:  Lun:1    Type:DIRECT_ACCESS (Size:1023M)
== app-node2:  Login Failed. Failed to log in to target. Status: Target not found(515)
```

An IQN is just a string the initiator *claims*, so production setups add **CHAP** authentication and put iSCSI on an isolated **storage VLAN**. iSCSI sends data in clear text unless you add IPsec.

### 3.2 Lab: why one block device means one writer

What if two servers mount the same LUN read-write? I attached the same ext4 image through two loop devices (two "hosts", each with its own page cache), mounted both, and had each write 50 files:

```text
run 1: unmount A, then B  ->  fromA: 0   fromB: 50   e2fsck: clean
run 2: unmount B, then A  ->  fromA: 50  fromB: 0    e2fsck: clean
```

<figure markdown="span">
  ![Host A and Host B each with ext4 and its own page cache write to one shared LUN; depending on unmount order, one host's 50 files survive and the other's vanish](img/double-mount.svg){ width="740" }
  <figcaption>Real result: whichever host flushes its metadata last wins, and fsck sees nothing wrong.</figcaption>
</figure>

Each ext4 instance believes it owns the disk. It caches the inode bitmap and directory blocks in RAM and writes them back on unmount, overwriting the other host's metadata. **Nothing crashed and no error was reported. 50 files were simply gone.** AWS's EBS documentation says the same about Multi-Attach volumes: "standard file systems, such as XFS and EXT4, are not designed to be accessed simultaneously by multiple servers" [6].

??? note "When shared block access is legitimate"
    - **Cluster file systems** coordinate through a distributed lock manager: GFS2 and OCFS2 on Linux, VMFS on VMware, CSV on Windows.
    - **Failover clusters** (Pacemaker, Windows Failover Cluster) attach a LUN to several nodes but mount it on only one at a time, using **SCSI-3 persistent reservations** to fence the old owner.
    - **Oracle RAC (ASM)** and some databases manage shared raw devices themselves.
    - ext4's optional **MMP** (multi-mount protection) feature makes a second mount fail instead of corrupting data. It's worth enabling on any shared-capable LUN.

??? note "NVMe over Fabrics: the successor"
    SCSI was designed for spinning disks with one command queue. **NVMe** gives SSDs up to 64K queues of 64K commands each. **NVMe over Fabrics (NVMe-oF)** carries NVMe commands over RDMA (RoCE, InfiniBand), Fibre Channel (FC-NVMe) or plain TCP (**NVMe/TCP**), adding only a few microseconds of latency on top of the drive. New arrays and cloud block services are moving to it, and the block-vs-file ideas in this post don't change.

!!! failure "Drawback"
    The transcoding workers need to **share files**: worker 7 writes `goa_1080.jpg` and worker 12 must read it a second later. Block storage can't do that without a cluster file system, and every worker would need one.

!!! success "What came next"
    Move the file system to the **server** and let clients ask for files by name: **network-attached storage (NAS)**, starting with **NFS**.

## 4. NAS with NFS: shared files for Linux and Unix

!!! question "Why needed?"
    Many machines reading and writing the same directory tree, with the server handling locking, permissions and consistency.

How it works. **NFS** (Network File System, from Sun in 1984) is a remote procedure call (RPC) protocol: `LOOKUP`, `OPEN`, `READ`, `WRITE`, `GETATTR`, `READDIR` and so on. The client kernel makes a remote directory look local (`mount -t nfs4 nas:/export /mnt/photos`).

| Version | Spec | What changed |
|---|---|---|
| **NFSv3** | RFC 1813 (1995) | Stateless server, needs side protocols (rpcbind, mountd, NLM locking) on extra ports |
| **NFSv4.0** | RFC 7530 [2] | Stateful, **single port 2049**, built-in locking, user@domain names, Kerberos via RPCSEC_GSS |
| **NFSv4.1** | RFC 8881 [3] | **Sessions** (exactly-once semantics) and **pNFS** (clients read data directly from multiple data servers) |
| **NFSv4.2** | RFC 7862 | Server-side copy, sparse files, labelled NFS for SELinux |

### 4.1 Lab: an NFS server and what's on the wire

I ran **NFS-Ganesha** (a user-space NFS server) exporting `/srv/nfs`, and the **libnfs** client tools. Reading a file over NFSv4 produced this exchange (tshark):

```text
 8  V4 Call SETCLIENTID                        <- client registers (v4.0; v4.1+ uses EXCHANGE_ID + sessions)
12  V4 Call LOOKUP srv | LOOKUP nfs | LOOKUP photos   <- one COMPOUND, three lookups, one round trip
14  V4 Call OPEN DH: 0xf29b2a16/beach.jpg
15  V4 Reply OPEN StateID: 0x94f4             <- server now tracks this open file (stateful)
20  V4 Call READ StateID: 0x9a03 Offset: 0 Len: 18
22  V4 Call CLOSE StateID: 0x9a03
```

Compare this with iSCSI: the client asks for **`beach.jpg` at offset 0**, not block 4139. The server's own file system decides where the bytes live, which is why 20 workers can share it safely. NFSv4's **COMPOUND** bundles several operations into one round trip, which matters because every round trip costs latency (see the [RTT costs](../../network/networking/url-to-response.md) in the networking path).

Two more observations from the same lab:

- The file content (`beach photo bytes`) appears **in clear text** in the packet capture. NFS has no encryption unless you use `sec=krb5p` or a TLS tunnel.
- Ganesha logged `no usable keytab entry found in keytab /etc/krb5.keytab`. NFS's strong security is Kerberos (see the [Kerberos section](../../layers/security/identity-authentication.md#3-kerberos-tickets-instead-of-passwords) of the identity post), and without a keytab only `sec=sys` is available.

### 4.2 Lab: `sec=sys` trusts whatever UID the client claims

With the default **AUTH_SYS** (`sec=sys`), the client sends a numeric UID and GID with each call, and the server **believes it**. I created Priya's home directory (owner UID 1234, mode 700) and a private file, then read it with two different claimed identities:

```text
== as uid 5000:
Failed to open file /payslip.pdf: NFS3ERR_ACCES(-13)
== claiming uid 1234:
secret
```

Nothing proved I was UID 1234. I just said so. Anyone with root on any allowed client machine can do the same. Defences, from weakest to strongest:

- **Export to specific hosts or subnets only** (`/srv/nfs 10.0.8.0/24(rw)`), ideally on an isolated network.
- **`root_squash`** (the default in Linux `exports`): maps client root to `nobody`. It stops `root` but not a spoofed UID 1234.
- **`sec=krb5` / `krb5i` / `krb5p`**: Kerberos authentication, then integrity, then privacy (encryption). The only option where the server actually verifies the user.

!!! example "Worked example: NFS for PicShare's transcoders"
    20 workers each write 15 resized images per second, about 300 small files per second, and each create costs several metadata round trips (`LOOKUP`, `OPEN`, `WRITE`, `CLOSE`). At about **1 ms** per round trip to the NAS that's fine. At **5,000 files per second** in one directory, the metadata server becomes the bottleneck long before bandwidth does. That limit pushes PicShare's main photo store to object storage ([next post](../index.md#files-search)).

!!! failure "Drawback"
    - **Weak default security** (UID trust, clear text) and UID/GID numbers that must match across all clients, or NFSv4 ID mapping configured. Our libnfs client showed root-owned files as `65534` (`nobody`) for this reason.
    - **Windows clients** expect user-based authentication against Active Directory, rich NTFS ACLs, and SMB.
    - **Close-to-open consistency:** clients cache, so another client's write is only guaranteed visible after the writer closes the file and the reader opens it.

!!! success "What came next"
    For Windows-centric environments: **SMB**.

## 5. NAS with SMB: shared files for Windows (and everyone else)

!!! question "Why needed?"
    The marketing team's Windows laptops, Active Directory users, per-user NTFS permissions, and mapped drives (`\\files\marketing`).

How it works. **SMB** (Server Message Block; an old dialect was called CIFS) runs over TCP **port 445**. A session goes: **negotiate** a dialect → **session setup** (authenticate the *user* with NTLM or Kerberos) → **tree connect** to a share → open, read and write files. Linux servers speak it through **Samba**, and Linux clients mount it with `mount -t cifs`.

| Dialect | Introduced with | Key features |
|---|---|---|
| SMB1 | 1980s–90s | Chatty, insecure. **Disable it.** WannaCry (2017) spread through an SMBv1 flaw (MS17-010). |
| SMB 2.0 / 2.1 | Windows Vista / 7 | Far fewer commands, pipelining, larger reads and writes |
| **SMB 3.0** | Windows 8 / Server 2012 | **Encryption**, **multichannel**, transparent failover, **SMB Direct** (RDMA) [4] |
| **SMB 3.1.1** | Windows 10 / Server 2016 | **Pre-authentication integrity** (SHA-512 over the negotiation), AES-GCM encryption [4] |

### 5.1 Lab: a Samba share, a login, and encryption

I ran Samba with one share, `marketing`, limited to user `priya`, with `smb encrypt = desired`, and connected with `smbclient`:

```text
$ smbclient //127.0.0.1/marketing -U priya -m SMB3 -c 'put brief.docx; ls'
  brief.docx                          A        9  Thu Dec 10 16:02:41 2026
== wrong password:  session setup failed: NT_STATUS_LOGON_FAILURE
== anonymous:       tree connect failed: NT_STATUS_ACCESS_DENIED
```

The tshark decode of port 445:

```text
 4  Negotiate Protocol Request    dialects offered: 0x0202,0x0210,0x0300,0x0302,0x0311
 6  Negotiate Protocol Response   dialect chosen:   0x0311   (SMB 3.1.1)
 8  Session Setup Request, NTLMSSP_NEGOTIATE
 9  Session Setup Response, STATUS_MORE_PROCESSING_REQUIRED, NTLMSSP_CHALLENGE
10  Session Setup Request, NTLMSSP_AUTH, User: WORKGROUP\priya
11  Session Setup Response        (success)
12+ Encrypted SMB3                 <- tree connect, create, write, close: all encrypted
```

Searching both captures for the file contents found the NFS file **twice in clear text** and the SMB file **zero times**. Note the difference from NFS `sec=sys`: SMB proves **who the user is** (challenge-response here, Kerberos tickets in an AD domain) before it touches a file, and the server enforces that user's ACLs.

!!! example "Worked example: NFS or SMB for each PicShare team"
    - **Transcoders (Linux pods):** NFSv4.1 on a private subnet. Use Kerberos if the network is shared with other tenants.
    - **Marketing (Windows + AD):** SMB 3.1.1 with Kerberos via AD, encryption on, SMB1 off.
    - **Analysts on Macs and Linux:** SMB also works well from macOS and Linux. A single SMB share is often simpler than running both protocols.

??? note "Multiprotocol NAS and the permission trap"
    Enterprise NAS (NetApp ONTAP, Dell PowerScale, Amazon FSx for NetApp ONTAP) can serve the same folder over NFS and SMB at once. The hard part is mapping identities and permissions: POSIX mode bits and UIDs vs NTFS ACLs and Windows SIDs. Pick one **security style** per volume (UNIX or NTFS) and configure name mapping (for example, AD user `PICSHARE\priya` ↔ UNIX user `priya`), or users will get surprising "access denied" errors.

!!! failure "Drawback"
    NAS appliances and SANs live in one data centre and are sized and bought up front. Cloud VMs and Kubernetes pods appear and vanish every minute, move between zones, and need storage created **by API**, not by a ticket to the storage team.

!!! success "What came next"
    Cloud block and file services, attached to pods through **CSI**.

## 6. Cloud volumes and Kubernetes storage

!!! question "Why needed?"
    Self-service, elastic storage whose lifecycle follows the workload, with the same block-vs-file choice underneath.

### 6.1 Cloud equivalents

| On-prem idea | AWS | Notes |
|---|---|---|
| SAN LUN / iSCSI | **EBS** (block) | One **Availability Zone**. gp3: 3,000 IOPS and 125 MiB/s baseline, up to 80,000 IOPS and 2,000 MiB/s, 1 GiB–64 TiB [5]. Multi-Attach only for io1/io2-class volumes, up to 16 Nitro instances in the same AZ, and needs a cluster file system [6]. |
| Local DAS | **Instance store** (NVMe) | Fastest, but **lost when the instance stops**. Use for caches and scratch only. |
| NFS NAS | **EFS** | NFSv4.0/4.1, **Regional** (data across multiple AZs) or One Zone. Read latency about 1 ms, write about 2.7 ms (Regional) [7]. |
| SMB NAS | **FSx for Windows File Server** | SMB with Active Directory integration. |
| Multiprotocol NAS | **FSx for NetApp ONTAP** | NFS, SMB and iSCSI from one service. |

!!! example "Worked example: sizing PicShare's database volume"
    PostgreSQL needs 4,000 write IOPS at peak, plus reads. Say **10,000 IOPS** total with headroom and 500 GiB of data. gp3 includes 3,000 IOPS, so provision 10,000 (allowed: 500 IOPS/GiB × 500 GiB = 250,000 cap, above the 80,000 volume maximum). Throughput: 10,000 × 8 KB ≈ 80 MB/s, within the 125 MiB/s baseline. Because EBS lives in one AZ, high availability comes from a **database replica in a second AZ**, not from the disk (see [Replication](../index.md#distributed-data)).

### 6.2 Kubernetes: PV, PVC, StorageClass and CSI

- A **PersistentVolumeClaim (PVC)** is a pod's request: size, access mode, StorageClass.
- A **StorageClass** names a provisioner (a **CSI driver**) and its parameters (`type: gp3`, IOPS).
- With dynamic provisioning, the CSI driver creates the real volume (an EBS volume, an EFS access point) and a **PersistentVolume (PV)** representing it, then binds it to the claim.
- **CSI** (Container Storage Interface) [8] is the plug-in standard, so vendors ship drivers outside the Kubernetes codebase. The same model works on OpenShift and ROSA.

<figure markdown="span">
  ![Pod uses a PVC of 100Gi RWO class gp3, bound to a PV created by a CSI driver, which provisions either EBS block storage (RWO) or EFS/FSx file storage (RWX)](img/k8s-storage.svg){ width="740" }
  <figcaption>The claim says what the pod needs. The CSI driver decides how to make it real.</figcaption>
</figure>

**Access modes** are where block-vs-file shows up in Kubernetes [9]:

| Mode | Meaning | Typical backing |
|---|---|---|
| `ReadWriteOnce` (RWO) | Read-write by **one node** (pods on that node may share it) | Block: EBS, iSCSI, Ceph RBD |
| `ReadWriteOncePod` (RWOP) | Read-write by **one pod** in the whole cluster | Block, CSI only |
| `ReadOnlyMany` (ROX) | Read-only by many nodes | File, or block mounted read-only |
| `ReadWriteMany` (RWX) | Read-write by **many nodes** | File: NFS, EFS, FSx, CephFS, Azure Files (SMB) |

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata: {name: transcode-shared}
spec:
  accessModes: [ReadWriteMany]       # 20 worker pods on many nodes
  storageClassName: efs-sc           # EFS CSI driver
  resources: {requests: {storage: 1Ti}}
```

Two operational gotchas: an EBS-backed RWO volume is **zonal**, so a pod rescheduled to another AZ can't attach it. Use `volumeBindingMode: WaitForFirstConsumer` so the volume is created in the pod's zone, and spread StatefulSets across zones with one volume each. And RWO is a **node**-level promise, so two pods on the same node can still both mount it. Use `ReadWriteOncePod` when exactly one writer must be guaranteed (our section 3.2 lab is the reason).

!!! failure "Drawback"
    Block volumes are tied to one AZ and one writer. File systems share well inside a VPC, but their metadata operations and POSIX semantics (rename, locks, directories) don't scale to **billions of photos served to millions of users over HTTP**, across regions, at low cost per GB.

!!! success "What came next"
    **Object storage** (S3): flat keys, whole-object PUT/GET over HTTP, eleven nines of durability, and no file system at all. That's the [next post](../index.md#files-search).

## Putting it together: PicShare's storage map

| Data | Access style | Choice | Why |
|---|---|---|---|
| PostgreSQL data files | Block, one writer | EBS gp3 (RWO) via CSI, replica in another AZ | Low latency, provisioned IOPS; HA through DB replication |
| Kafka / Elasticsearch data | Block, one writer per pod | EBS or local NVMe per pod (StatefulSet) | The software replicates across pods itself |
| Transcoding scratch and shared queue folder | File, many writers | EFS (RWX) | Any worker reads any file |
| Marketing drive | File, Windows users | FSx for Windows (SMB 3.1.1, AD, encryption) | User auth and NTFS ACLs |
| Photos themselves (billions) | Object | S3 | Next post |

## Trade-offs at a glance

| | DAS / local NVMe | SAN (FC) | iSCSI | NFS | SMB |
|---|---|---|---|---|---|
| **Access** | Block | Block | Block | File | File |
| **Shared by many hosts?** | No | Only with a cluster FS | Only with a cluster FS | Yes | Yes |
| **Network** | None (PCIe/SAS) | Dedicated FC fabric | Ethernet, TCP 3260 | Ethernet, TCP 2049 | Ethernet, TCP 445 |
| **Latency** | Lowest (~100 µs NVMe) | Low, predictable | Low; depends on network | ~1 ms+ per metadata op | ~1 ms+ per op |
| **Auth** | Physical | Zoning + LUN masking | IQN ACL + CHAP | Host + claimed UID (`sys`) or Kerberos | User: NTLM / Kerberos |
| **Encryption in transit** | n/a | Rarely | IPsec (rare) | `krb5p` or TLS | SMB 3.x built in |
| **Best for** | Caches, replicated DBs | Enterprise DBs, VMware | Budget SAN, VM disks | Linux shared data, home dirs | Windows shares, mixed offices |

## Interview questions

??? question "Q1. What's the difference between block, file and object storage? Give one use case each."
    **Block** exposes a raw disk addressed by block number. The host runs the file system, so it's fast and needs one writer per volume: databases, VM disks (EBS, iSCSI LUN). **File** exposes a shared directory tree. The server runs the file system and many clients can read and write by path: shared uploads, home directories (NFS, SMB, EFS). **Object** exposes whole immutable objects by key over HTTP, with metadata and huge scale: photos, backups, data lakes (S3). The deciding question is who owns the file system and how many writers you need.

??? question "Q2. Two VMs mount the same iSCSI LUN with ext4. What happens?"
    Silent corruption. Each kernel caches metadata (bitmaps, inodes, directory blocks) and assumes it is the only writer, so each overwrites the other's changes. In our lab, two hosts each wrote 50 files. After unmounting, only the last host's 50 survived, and `e2fsck` reported the file system clean. Fixes: one writer at a time (failover with SCSI-3 persistent reservations), a cluster file system (GFS2, OCFS2, VMFS), ext4 MMP to block a second mount, or switch to file storage (NFS) if sharing is the goal.

??? question "Q3. How does iSCSI work, and how do you secure it?"
    The initiator wraps SCSI commands (`READ(16)`, `WRITE(16)`, `INQUIRY`) in iSCSI PDUs over TCP port 3260 to a target that exposes LUNs, and the OS then sees a normal block device. Initiators and targets are named by IQNs. Secure it with: target ACLs on initiator IQN (like LUN masking), **CHAP** (mutual if possible) since IQNs can be spoofed, a dedicated storage VLAN or subnet with no user traffic, jumbo frames and multipathing for performance and availability, and IPsec if data crosses untrusted links, because iSCSI itself is clear text.

??? question "Q4. NFS vs SMB: how do they authenticate, and what's the classic NFS security problem?"
    NFS with `sec=sys` (AUTH_SYS) sends the client's numeric UID/GID with each call, and the server trusts it, so anyone with root on an allowed client can claim any UID. Our lab read a mode-600 file just by claiming UID 1234. The fix is Kerberos (`sec=krb5`, `krb5i`, `krb5p`) plus host restrictions and `root_squash`. SMB authenticates the **user** in session setup (NTLM challenge-response or Kerberos in AD), enforces NTFS ACLs per user, and since 3.0 can encrypt everything (our capture showed no plaintext). SMB1 must be disabled.

??? question "Q5. What do NFSv4 and v4.1 improve over NFSv3?"
    v4.0: one well-known port (2049) instead of rpcbind/mountd/NLM side protocols (firewall-friendly), a stateful protocol with built-in locking and delegations, COMPOUND requests to cut round trips, string user@domain identities, and mandatory support for strong security via RPCSEC_GSS/Kerberos. v4.1: **sessions** with exactly-once semantics (safe retries after network blips) and **pNFS**, where clients fetch data in parallel directly from multiple data servers while the metadata server handles the namespace.

??? question "Q6. You need shared storage for 50 Kubernetes pods across three AZs. What do you choose and why?"
    A `ReadWriteMany` file system, such as EFS (Regional, NFSv4.1, multi-AZ) via the EFS CSI driver, or CephFS/ODF on OpenShift. EBS can't work: it's zonal and single-writer (Multi-Attach is io-class only, same AZ, and needs a cluster FS). Check the workload's metadata pattern first: many small files in one directory can bottleneck on metadata latency (about 1 ms reads, 2.7 ms writes on EFS Regional). If the data is really write-once blobs, use S3 instead.

??? question "Q7. Size an EBS volume for a database needing 12,000 IOPS at 16 KB and 2 TB of data."
    Throughput = 12,000 × 16 KB = 192 MB/s ≈ 183 MiB/s. gp3 includes 3,000 IOPS and 125 MiB/s, so provision **12,000 IOPS** and about **200 MiB/s**. Check the ratios: 2,000 GiB × 500 IOPS/GiB allows up to the 80,000 cap, and 12,000 IOPS × 0.25 MiB/s per IOPS allows 3,000 MiB/s (capped at 2,000), so 200 MiB/s is fine. Also confirm the **instance's EBS bandwidth** limit can carry 200 MiB/s. For HA, replicate the database to another AZ, because the volume itself is zonal.

??? question "Q8. What are RWO, RWOP and RWX in Kubernetes, and which storage backs each?"
    `ReadWriteOnce`: mounted read-write by a single **node** (several pods on that node can share it). Backed by block storage such as EBS, Ceph RBD or iSCSI. `ReadWriteOncePod`: exactly one **pod** cluster-wide (CSI only). Use it when a second writer would corrupt data. `ReadWriteMany`: many nodes read-write. Needs a shared file system such as NFS, EFS, CephFS or SMB-based Azure Files. A StatefulSet usually gives each replica its own RWO volume, and the application replicates the data.

??? question "Q9. Fibre Channel vs iSCSI vs NVMe-oF: when does each make sense?"
    **FC**: existing enterprise SANs that need predictable, lossless, isolated storage networking, with mature multipathing and zoning, at the cost of separate hardware and skills. **iSCSI**: block storage on existing Ethernet, cheaper and routable. Good for VM disks and mid-tier databases, with a dedicated VLAN and jumbo frames. **NVMe-oF** (RDMA, FC-NVMe, NVMe/TCP): for all-flash arrays where SCSI's single-queue design is the bottleneck. Many parallel queues and microsecond-level added latency. NVMe/TCP gives most of the benefit on ordinary Ethernet.

## Further learning

Hands-on references for this topic:

- **Red Hat Enterprise Linux documentation**, "Managing storage devices": configuring iSCSI targets with `targetcli`, initiators with `iscsiadm`, multipath and NFS. These match sections 3 and 4. [docs.redhat.com](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/managing_storage_devices/index)
- **Samba Wiki**, "Setting up Samba as a Standalone Server", a step-by-step version of the lab in section 5.1. [wiki.samba.org](https://wiki.samba.org/index.php/Setting_up_Samba_as_a_Standalone_Server)
- **Kubernetes documentation**, "Persistent Volumes", for access modes, StorageClasses and volume binding in section 6.2. [kubernetes.io](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)

## References

1. M. Chadalapaka, J. Satran, K. Meth and D. Black, RFC 7143, "Internet Small Computer System Interface (iSCSI) Protocol (Consolidated)", 2014. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7143)
2. T. Haynes and D. Noveck (eds.), RFC 7530, "Network File System (NFS) Version 4 Protocol", 2015. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc7530)
3. D. Noveck (ed.), RFC 8881, "Network File System (NFS) Version 4 Minor Version 1 Protocol", 2020. [rfc-editor.org](https://www.rfc-editor.org/rfc/rfc8881)
4. Microsoft, "SMB overview" (Windows Server) and [MS-SMB2] "Server Message Block (SMB) Protocol Versions 2 and 3". [learn.microsoft.com](https://learn.microsoft.com/en-us/windows-server/storage/file-server/file-server-smb-overview)
5. AWS, "Amazon EBS General Purpose SSD volumes" (gp3 limits). [docs.aws.amazon.com](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
6. AWS, "Attach a volume to multiple instances with Amazon EBS Multi-Attach". [docs.aws.amazon.com](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes-multi.html)
7. AWS, "Amazon EFS performance specifications" and "What is Amazon EFS?". [docs.aws.amazon.com](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
8. Container Storage Interface specification, CNCF. [github.com/container-storage-interface/spec](https://github.com/container-storage-interface/spec)
9. Kubernetes documentation, "Persistent Volumes". [kubernetes.io](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
10. M. Kleppmann, *Designing Data-Intensive Applications*, O'Reilly, 2017. Chapter 5 (replication) for why database HA comes from replicas, not shared disks.
