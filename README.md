# Canon PIXMA PRO-10 driver for Linux

A free, open-source driver for the Canon PIXMA PRO-10 photo printer. It prints the
way Canon's own driver does: all ten inks, Canon's settings and colours for each
paper, borderless prints, and every paper size up to A3+ (13 x 19 in).

**Install** the newest version:

```sh
(cd "$(mktemp -d)" && curl -fsSL https://github.com/WebF1yin/canon-pro10-driver/releases/latest/download/canon-pro10-driver.tar.gz | tar xz && sudo ./canon-pro10-driver/install.sh)
```

Then add the printer in your printer settings with the driver **Canon PIXMA PRO-10,
open driver** ([step 4](#install-step-by-step) below). Run the same line again to update.

**Uninstall:**

```sh
curl -fsSL https://github.com/WebF1yin/canon-pro10-driver/releases/latest/download/uninstall.sh | sudo sh
```

**Version 0.6.2.** It works and is in daily use, but not every paper has been tested
yet (see [Status](#status)).

## Install step by step

The one-line install above does steps 1 to 3 for you (it offers to install the
tools of step 1 if they're missing).

1. **Install the tools to build the driver**, with the line for your Linux:

   | Linux | Command |
   |---|---|
   | Debian, Ubuntu, Linux Mint | `sudo apt install build-essential libcups2-dev` |
   | Fedora | `sudo dnf install gcc make cups-devel` |
   | Arch, EndeavourOS, Manjaro | `sudo pacman -S --needed base-devel cups` |
   | openSUSE | `sudo zypper install gcc make cups-devel` |

2. **Download** `canon-pro10-driver-0.6.2.zip` from the
   [Releases](https://github.com/WebF1yin/canon-pro10-driver/releases) page and unzip it.
   (To check the download, get `SHA256SUMS` from the same page and run
   `sha256sum -c --ignore-missing SHA256SUMS`.)

3. **Install the driver**: open a terminal in the unzipped folder and run

   ```sh
   sudo ./install.sh
   ```

   It first checks every file against the checksums made when the release was
   built, and installs nothing if one is damaged or changed.

4. **Add the printer** in your system's printer settings: add the PRO-10 (on the
   network or USB), and when it asks for a driver, choose
   **Canon PIXMA PRO-10, open driver**.
   - In KDE it is listed as **PPD File**, after "IPP Everywhere" and "Driverless".
     Click it, then *Select Recommended Driver*.
   - Not listed? Search the drivers for Canon, or add the printer from a terminal
     instead: `sudo ./install.sh --queue PRO-10`.

To update, download the new version and run `sudo ./install.sh` again. Your printer
keeps its settings. To remove the driver: `sudo ./uninstall.sh`.

## Printing

Print from any program and pick the PRO-10. In the print dialog (often under
*Properties* or *Printer Options*):

- **Media Type**: the paper you load. **Hawk's Tune (lighter, less ink)** is for budget
  glossy paper that prints too dark with Canon's settings.
- **Media Size**: the "Borderless" sizes print to the edges. For a size that isn't
  listed, choose *Custom* in the program's print dialog and enter it.
- **Print Quality**: Fast (plain paper only), Standard or High.
- **Color Mode**: Color or Grayscale.
- **Resolution**: 600 dpi is right for most prints; 1200 dpi for the finest detail
  (slower); 300 dpi is the fastest.

Fine-art papers and canvas print on the "Art Paper Margin 30" sizes (30 mm margins
at the top and bottom), as with Canon's driver. Load Museum Etching, Premium Matte,
Premium Fine Art and Canvas in the manual feed slot at the back.

## Maintenance

In your printer settings, the printer's maintenance commands: **Print Self-Test
Page** prints the nozzle check pattern, and **Clean Print Heads** cleans them. Or
from a terminal:

```sh
pro10-maintenance nozzle-check
pro10-maintenance clean
pro10-maintenance deep-clean      # only if two cleanings didn't help; uses a lot of ink
```

## If something goes wrong

- **The printer stops mid-page, or pushes out a half-printed sheet:** the photo isn't
  reaching the printer fast enough over Wi-Fi. Connect the printer with an Ethernet
  cable or USB, or move it closer to the router. Turning the computer's Wi-Fi off and
  on, or restarting the printer, clears a stuck connection.
- **The print isn't what you chose:** the job's status in your print queue says which
  paper, quality and size it printed, and why if the driver changed one (for
  example, Fast quality on photo paper).

## Status

- **Tested on paper:** Photo Paper Pro Platinum and budget glossy (Hawk's Tune),
  bordered and borderless, 4 x 6 to Letter; nozzle check and cleaning.
- **Matches Canon's driver, not yet printed:** the other papers and sizes.
- **Built from the nearest Canon setting:** a few modes Canon's driver wasn't recorded
  in, such as High quality on some papers. The
  [full guide](https://github.com/WebF1yin/canon-pro10-driver/blob/main/driver/README.md#extrapolated)
  lists them.
- **Not yet:** printing on discs, Canon's Black and White Photo Print mode.

## More

- [Full guide](https://github.com/WebF1yin/canon-pro10-driver/blob/main/driver/README.md):
  every paper, size and option, and command-line printing.
- [How it was made](https://github.com/WebF1yin/canon-pro10-driver/blob/main/docs/DEVELOPMENT.md):
  the research and the developer tools.
- Licence: GPL-2.0-or-later ([LICENSE](LICENSE)). Not made by or affiliated with Canon.
