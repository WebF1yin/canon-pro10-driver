# Windows capture VM

A Windows 11 VM on this PC, used only to run Canon's official PRO-10 driver.
The driver "prints" to a fake printer on the host (`tools/capture_sink.py`), so
captures cost no ink.

## 1. Install the host packages (once)

```bash
sudo pacman -S --needed qemu-desktop edk2-ovmf swtpm wireshark-qt
```

`wireshark-qt` is optional (a GUI for `--pcap` recordings).

## 2. Create and install the VM (once)

Download a Windows 11 ISO from Microsoft (x64). It runs fine without
activation for this purpose.

```bash
vm/vm.sh create
vm/vm.sh run --iso ~/Downloads/Win11_*.iso
```

- Press a key when it says *Press any key to boot from CD*.
- Choose *I don't have a product key*.
- **Local account (no Microsoft login):** at the network/account screen press
  Shift+F10 and run `start ms-cxh:localonly`. On older builds use `OOBE\BYPASSNRO` instead.
- If setup says the PC can't run Windows 11: press Shift+F10 → `regedit`, create
  `HKLM\SYSTEM\Setup\LabConfig` with DWORDs `BypassTPMCheck=1` and
  `BypassSecureBootCheck=1`, then go back one step.

After install, boot with just `vm/vm.sh run`.

**Resources and speed.** Defaults: 12 vCPUs (of the host's 16 threads) and
8 GB RAM. Override per run, e.g. `VM_CPUS=14 VM_RAM=10240 vm/vm.sh run`. The VM
also turns on Hyper-V enlightenments (Windows is much faster under KVM with
them), and the disk lives in a no-copy-on-write folder (btrfs would otherwise
fragment it).

**Optional, faster disk (virtio).** `vm/state/virtio-win.iso` shows up as a
second CD drive in Windows. Run `virtio-win-guest-tools.exe` from it, shut
Windows down, then boot with `VM_DISK_BUS=virtio vm/vm.sh run`. If Windows
fails to boot (INACCESSIBLE_BOOT_DEVICE), boot once without `VM_DISK_BUS` and
retry the guest tools install.

## 3. Install Canon's driver on a capture port (once)

1. In the VM, download the **PRO-10 series printer driver** for Windows from
   Canon's support site. Write the exact version into your notes.
2. Run the downloaded `.exe`. It unpacks itself before the installer starts.
   - If the installer lets you finish without a connected printer, do that.
   - If not, leave it on the *connect the printer* screen, copy the unpacked
     folder out of `%TEMP%` (the one with the `.inf` file), then cancel.
3. On the host, start the sink: `uv run tools/capture_sink.py`
4. Windows *Settings → Printers → Add device → Add manually → Add a local
   printer → Create a new port: Standard TCP/IP Port*:
   - Hostname `10.0.2.2`, uncheck *Query the printer*, device type *Custom →
     Settings*: **Raw**, port **9100**.
   - Driver: pick *Canon PRO-10 series* (or *Have Disk…* → the `.inf` from step 2).
5. Printer properties → *Ports* tab: **uncheck "Enable bidirectional support"**.

## 4. Get the test images into the VM

On the host:

```bash
uv run tools/make_testimages.py
python3 -m http.server -d testimages/out -b 127.0.0.1 8000
```

In the VM, open `http://10.0.2.2:8000/` in Edge and download what you need.
Print PDFs from Edge with **Scale: Actual size** and margins as the driver sets them.

## 5. Capture

With the sink running, print from the VM. Each job appears in
`captures/inbox/`. File it as described in [docs/captures/README.md](../docs/captures/README.md).

## Alternatives if the capture port doesn't work

- *Print to file* (checkbox in classic print dialogs, e.g. Notepad): saves `.prn` inside the VM.
- `vm/vm.sh run --pcap`, then print to the **real** printer (`10.0.0.82`) from
  the VM: the full network conversation, including any status handshake, lands in
  `vm/state/net-*.pcap`. This one prints for real.
