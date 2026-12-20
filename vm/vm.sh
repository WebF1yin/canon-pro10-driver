#!/usr/bin/env bash
# Windows capture VM for running Canon's official PRO-10 driver.
#
#   vm/vm.sh create                 make the 64 GB disk and UEFI variable store
#   vm/vm.sh run [--iso WIN.iso] [--pcap]
#                                   boot the VM (add --iso for the first install;
#                                   --pcap records all VM network traffic to vm/state/net-<time>.pcap)
#
# Needs: qemu-desktop edk2-ovmf swtpm (see vm/README.md). Everything the VM
# writes stays in vm/state/ (git-ignored). Networking is QEMU user mode: the
# guest reaches the internet, and the host as 10.0.2.2 (capture sink on :9100).
#
# Environment overrides:
#   VM_CPUS=12 VM_RAM=8192   vCPUs (presented as cores) and MiB of RAM
#   VM_DISK_BUS=virtio       boot disk on virtio-blk (install virtio-win guest tools first)
#   VM_DISPLAY=none          headless
#   VM_QEMU_EXTRA="..."      extra QEMU arguments (word-split)
# If vm/state/virtio-win.iso exists it is attached as a second CD drive.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE="$HERE/state"
DISK="$STATE/win.qcow2"
VARS="$STATE/OVMF_VARS.fd"
TPMDIR="$STATE/tpm"
SOCK="${XDG_RUNTIME_DIR:-/tmp}/pro10-vm-swtpm.sock"   # short path: unix sockets max 108 chars
RAM="${VM_RAM:-8192}"
CPUS="${VM_CPUS:-12}"
VIRTIO_ISO="$STATE/virtio-win.iso"

# Hyper-V enlightenments: Windows runs far faster under KVM with these.
HV="hv-relaxed,hv-vapic,hv-spinlocks=0x1fff,hv-vpindex,hv-runtime,hv-time,hv-synic"
HV+=",hv-stimer,hv-frequencies,hv-tlbflush,hv-ipi,hv-reset"

find_fw() {  # first existing file from the arguments
  for f in "$@"; do [[ -f "$f" ]] && { echo "$f"; return; }; done
  echo "missing OVMF firmware ($1); install edk2-ovmf" >&2; exit 1
}
code_fw() { find_fw /usr/share/edk2/x64/OVMF_CODE.secboot.4m.fd /usr/share/edk2/x64/OVMF_CODE.4m.fd \
                    /usr/share/edk2-ovmf/x64/OVMF_CODE.secboot.fd /usr/share/OVMF/OVMF_CODE.secboot.fd; }
vars_fw() { find_fw /usr/share/edk2/x64/OVMF_VARS.4m.fd /usr/share/edk2-ovmf/x64/OVMF_VARS.fd \
                    /usr/share/OVMF/OVMF_VARS.fd; }

need() { command -v "$1" >/dev/null || { echo "missing $1: see vm/README.md" >&2; exit 1; }; }

cmd="${1:-}"; shift || true
case "$cmd" in
  create)
    need qemu-img
    mkdir -p "$STATE" "$TPMDIR"
    [[ -f "$DISK" ]] && { echo "$DISK already exists; not touching it"; exit 0; }
    # On btrfs, copy-on-write fragments VM images badly: new files here skip it.
    chattr +C "$STATE" 2>/dev/null || true
    qemu-img create -f qcow2 "$DISK" 64G
    cp "$(vars_fw)" "$VARS"
    echo "created $DISK and $VARS"
    ;;
  run)
    need qemu-system-x86_64; need swtpm
    [[ -f "$DISK" ]] || { echo "run 'vm/vm.sh create' first" >&2; exit 1; }
    CODE="$(code_fw)"
    ISO=""; PCAP=""
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --iso) ISO="$(realpath "$2")"; shift 2 ;;
        --pcap) PCAP="$STATE/net-$(date +%Y%m%d-%H%M%S).pcap"; shift ;;
        *) echo "unknown option $1" >&2; exit 1 ;;
      esac
    done

    # Software TPM 2.0 (Windows 11 requires one). Exits when QEMU disconnects.
    mkdir -p "$TPMDIR"
    swtpm socket --tpm2 --tpmstate dir="$TPMDIR" \
      --ctrl type=unixio,path="$SOCK" --terminate --daemon
    for _ in $(seq 50); do [[ -S "$SOCK" ]] && break; sleep 0.1; done

    args=(
      -name pro10-capture
      -enable-kvm -machine q35,smm=on,hpet=off -cpu "host,$HV"
      -smp "$CPUS",sockets=1,cores="$CPUS",threads=1 -m "$RAM"
      -global driver=cfi.pflash01,property=secure,value=on
      -drive if=pflash,format=raw,unit=0,readonly=on,file="$CODE"
      -drive if=pflash,format=raw,unit=1,file="$VARS"
      -chardev socket,id=chrtpm,path="$SOCK"
      -tpmdev emulator,id=tpm0,chardev=chrtpm -device tpm-tis,tpmdev=tpm0
      -device ahci,id=ahci
      -drive id=disk0,if=none,format=qcow2,cache=none,aio=io_uring,discard=unmap,detect-zeroes=unmap,file="$DISK"
      -netdev user,id=net0 -device e1000e,netdev=net0
      -device qemu-xhci -device usb-tablet
      -vga std -display "${VM_DISPLAY:-gtk}"
      -rtc base=localtime,driftfix=slew -global kvm-pit.lost_tick_policy=delay
    )
    if [[ "${VM_DISK_BUS:-ahci}" == virtio ]]; then
      args+=(-device virtio-blk-pci,drive=disk0,bootindex=1)
    else
      args+=(-device ide-hd,drive=disk0,bus=ahci.0,bootindex=1,rotation_rate=1)  # rotation_rate=1: SSD
    fi
    if [[ -f "$VIRTIO_ISO" ]]; then
      args+=(-drive id=cd1,if=none,media=cdrom,readonly=on,file="$VIRTIO_ISO"
             -device ide-cd,drive=cd1,bus=ahci.2)
    fi
    if [[ -n "$ISO" ]]; then
      args+=(-drive id=cd0,if=none,media=cdrom,readonly=on,file="$ISO"
             -device ide-cd,drive=cd0,bus=ahci.1,bootindex=0)
    fi
    if [[ -n "$PCAP" ]]; then
      args+=(-object filter-dump,id=dump0,netdev=net0,file="$PCAP")
      echo "recording VM network traffic to $PCAP"
    fi
    # shellcheck disable=SC2206
    [[ -n "${VM_QEMU_EXTRA:-}" ]] && args+=(${VM_QEMU_EXTRA})
    echo "starting VM: $CPUS vCPUs, $RAM MiB RAM, disk on ${VM_DISK_BUS:-ahci}"
    exec qemu-system-x86_64 "${args[@]}"
    ;;
  *)
    sed -n '2,19p' "$0"; exit 1 ;;
esac
