# Canon PIXMA PRO-10: open Linux driver

A CUPS driver for the Canon PIXMA PRO-10 photo printer. It sends the printer its
native job format (the same one Canon's own driver sends), in Canon's
"Photo Paper Pro Platinum" mode: 1200 dpi, ten inks, Canon's ink separation and
Chroma Optimizer amounts.

It prints from any Linux program that prints: photo editors, browsers, PDF
viewers, office programs.

## Install

You need a C compiler and the CUPS headers:

| System | Command |
|---|---|
| Debian, Ubuntu, Mint | `sudo apt install build-essential libcups2-dev` |
| Fedora | `sudo dnf install gcc make cups-devel` |
| Arch, EndeavourOS, Manjaro | `sudo pacman -S --needed base-devel cups` |
| openSUSE | `sudo zypper install gcc make cups-devel` |

Then, from this folder:

```sh
sudo ./install.sh
```

Add the printer in your system's printer settings: pick the PRO-10, then the
driver **"Canon PIXMA PRO-10, open driver"**. Or do both in one step:

```sh
sudo ./install.sh --queue PRO-10 --media HawksTune
```

This finds the printer on the network by itself. If it can't, give the address:
`--uri ipp://PRINTER-IP:631/ipp/printer`. `./install.sh --find` lists the PRO-10
printers your computer can see. `--media` sets the paper the queue starts on
(`PhotoProPlat`, the default, or `HawksTune`); you can change it in any print dialog.
Running the command again updates an existing queue.

CUPS 2.4 prints `lpadmin: Printer drivers are deprecated and will stop working in a
future version of CUPS` while adding the queue. Every PPD-based driver gets it; it
refers to CUPS 3 and doesn't affect printing.

To remove it: `sudo ./uninstall.sh` (add `--queue PRO-10` to delete the queue too).

## Options

- **Media Size**: 4 x 6 in, 4 x 6 in (Borderless), US Letter.
- **Media Type** (the paper; both print in Canon's Pro Platinum mode):
  - **Photo Paper Pro Platinum** (`PhotoProPlat`): the colours Canon's own driver
    gives on Canon Pro Platinum paper.
  - **Budget glossy - Hawk's Tune** (`HawksTune`): lighter and less inky, for
    budget glossy papers that print dark with Canon's settings: about 2/3 stop
    brighter in the mid-tones (less in the highlights, more in the shadows), a
    colour correction, deeper blues. Tuned on Canon's entry-level 4x6 glossy,
    checked against an X-Rite ColorChecker.

Pick the paper in the print dialog, or set the queue's default once:
`lpadmin -p PRO-10 -o MediaType=HawksTune`. From the command line:
`lp -d PRO-10 -o media=4x6 -o MediaType=HawksTune photo.jpg`, or
`-o PageSize=4x6.Fullbleed` for borderless.

Driver 0.1 had a separate Colour Profile option (`Profile=Canon` or
`Profile=HawksTune`). The filter still honours it, from a job or from a queue set
up with 0.1.

## Limits (version 0.2)

- Bordered margins are 3.4 mm at the sides (6.4 mm on Letter), 3 mm at the
  top and 5 mm at the bottom. Programs that "fit to page" scale into that area.
- Borderless on 4 x 6 only. The printer sprays ink slightly past each edge
  (about 3 mm left and right, 2 mm at the top, 5 mm at the bottom, as Canon's
  driver does). Like Canon's driver, this one enlarges the page about its
  centre to cover that strip, so the picture is 1.8 mm wider than the paper on
  each side (3.5% on 4 x 6) and that much of it is lost past each edge. That also hides the thin white lines some programs leave at the
  page edge, which the paper's small feed offset would otherwise show on one
  or two sides.
- Two paper sizes, one paper mode. Other sizes, matte and fine-art modes and
  the manual feed slot need more captures of Canon's driver, and come later.
- Images print at 300 dpi (each pixel becomes 4 x 4 printer dots).
- Tested over the network (IPP). USB should work, since the printer reads the
  same job format, but hasn't been tried.

## How it works

`rastertopro10` reads CUPS raster (8-bit RGB, 300 dpi). Each pixel goes through
the chosen profile, then Canon's RGB-to-ink table for the paper size, to the
amount of each ink. A blue-noise threshold turns the amounts into dots. The dots
are packed two bits per dot, compressed, and framed as the printer expects. The
colour tables are compiled in (`src/pro10-tables.h`), so the driver needs
nothing at run time but CUPS.

Canon's ink tables were measured from what Canon's Windows driver sends for a
9 x 9 x 9 RGB test chart. The output matches the research pipeline in
`tools/pro10re` byte for byte (`tests/test_driver.py`).

## Licence

GPL-2.0-or-later, like Gutenprint and CUPS's own filters.
