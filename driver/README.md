# Canon PIXMA PRO-10: open Linux driver

A CUPS driver for the Canon PIXMA PRO-10 photo printer. It sends the printer its
native job format, the way Canon's own driver sends it for each paper: its
resolution, ten inks, and Canon's ink and Chroma Optimizer amounts for that paper.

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

Then, from this folder, install the driver:

```sh
sudo ./install.sh
```

Then add the printer the usual way, in your system's printer settings (or the
CUPS page, http://localhost:631): add the PRO-10 (on the network or USB), and when
asked for a driver, choose **"Canon PIXMA PRO-10, open driver"**. Pick the paper and
quality in any print dialog; the printer's defaults are in its settings there too.

To update, get the new version and run `sudo ./install.sh` again. Printers already
set up with this driver get the new version and keep their settings.

From the command line instead, `install.sh` can add the printer too:
`sudo ./install.sh --queue PRO-10` finds the printer on the network (or give its
address, `--uri ipp://PRINTER-IP:631/ipp/printer`; `./install.sh --find` lists the
PRO-10 printers your computer can see), and `--media HawksTune` sets its default
paper (`PhotoProPlat` if left out; the keywords are in the table below).

When `install.sh` adds or updates a printer, CUPS 2.4 prints `lpadmin: Printer
drivers are deprecated and will stop working in a future version of CUPS`. Every
PPD-based driver gets it; it refers to CUPS 3 and doesn't affect printing.

To remove it: `sudo ./uninstall.sh` (add `--queue PRO-10` to delete the queue too).

## Options

- **Media Size**: every size Canon's driver offers, with Canon's margins: US
  Letter, US Legal, 11 x 17 in, A5, A4, A3, A3+ (329 x 483 mm), B5 and B4 (JIS),
  4 x 6, 5 x 7, 8 x 10, 10 x 12 and 14 x 17 in, L (89 x 127 mm), 2L (127 x 178 mm),
  Hagaki (100 x 148 mm), Hagaki 2 (200 x 148 mm), and the Art Paper Margin 30
  versions of Letter, 11 x 17, A4, A3 and A3+ (30 mm at top and bottom).
  **Borderless** (the "(Borderless)" entries) on the sizes where Canon offers it:
  Letter, A4, A3, A3+, 4 x 6, 5 x 7, 8 x 10, 10 x 12, 14 x 17, L, 2L and Hagaki.
- **Media Type** (the paper): Canon's papers, in the order of Canon's menu, each
  sent the way Canon's driver 1.06 sends it (resolution, inks, Chroma Optimizer,
  paper source, quality) with Canon's ink amounts for that paper, plus Hawk's Tune.

  | Media Type | Keyword | Notes |
  |---|---|---|
  | Plain Paper | `Plain` | 600 dpi, Matte Black |
  | Photo Paper Plus Glossy II | `PhotoPlusGloss2` | 600 dpi; High: 1200 dpi, its own ink amounts |
  | Photo Paper Pro Platinum N | `PhotoProPlatN` | 1200 dpi; bordered only (see Limits) |
  | Photo Paper Pro Platinum | `PhotoProPlat` | 1200 dpi |
  | Photo Paper Pro Luster | `PhotoProLuster` | 600 dpi |
  | Photo Paper Plus Semi-gloss | `PhotoProSemiGloss` | as Pro Luster (Canon sends the same dots) |
  | Matte Photo Paper | `PhotopaperMatte` | 600 dpi, no Chroma Optimizer |
  | Other Glossy Paper (Wide Margins) | `OtherGlossyWide` | 1200 dpi, High, Art Paper Margin 30 sizes |
  | Other Glossy Paper | `OtherGlossy` | 1200 dpi, High; bordered only |
  | Fine Art Museum Etching | `FineArtMuseumEtching` | 600 dpi, Matte Black, Art Paper Margin 30, manual feed slot |
  | Other Fine Art Paper 1 | `FineArtOther1` | as Museum Etching, from the rear tray, High |
  | Other Fine Art Paper 2 | `FineArtOther2` | as Canvas, from the rear tray, High |
  | Canvas | `Canvas` | 600 dpi, Matte Black, High, Art Paper Margin 30, manual feed slot |
  | Hawk's Tune (lighter, less ink) | `HawksTune` | Pro Platinum mode, lighter, less ink |

  Hawk's Tune is for budget glossy papers that print dark with Canon's settings:
  about 2/3 stop brighter in the mid-tones (less in the highlights, more in the
  shadows), a colour correction, deeper blues. Tuned on Canon's entry-level 4x6
  glossy, checked against an X-Rite ColorChecker.

  Other Glossy Paper (Wide Margins) and the fine-art papers print only on the "Art
  Paper Margin 30" sizes, as in Canon's driver; on any other size the job stops
  with a message that names them. Museum Etching and Canvas feed from the manual
  feed slot at the back (the job's status says so).
- **Print Quality**: Standard or High (`cupsPrintQuality=High`, or IPP
  `print-quality=5`). High is on Plain, Pro Platinum, Hawk's Tune and Plus Glossy
  II. The papers Canon's driver prints only at High (both Other Glossy, Other Fine
  Art 1 and 2, Canvas) always print at High; the others print at Standard.

Pick the paper in the print dialog, or set the queue's default once:
`lpadmin -p PRO-10 -o MediaType=HawksTune`. From the command line:
`lp -d PRO-10 -o media=4x6 -o MediaType=HawksTune photo.jpg`, or
`-o PageSize=4x6.Borderless` for borderless, `-o print-quality=5` for High,
`-o MediaType=Canvas -o PageSize=Letter.Art30` for canvas.

Driver 0.1 had a separate Colour Profile option (`Profile=Canon` or
`Profile=HawksTune`). The filter still honours it, from a job or from a queue set
up with 0.1.

## Limits (version 0.4)

- Bordered margins are 3.4 mm at the sides (6.4 mm on Letter and Legal), 3 mm
  at the top and 5 mm at the bottom. Programs that "fit to page" scale into that
  area.
- Borderless: the printer sprays ink slightly past each edge (about 3 mm left
  and right, 2 mm at the top, 5 mm at the bottom, as Canon's driver does). Like
  Canon's driver, this one enlarges the page about its centre to cover that
  strip, so the picture is 1.8 mm wider than the paper on each side (3.5% on
  4 x 6, 1% on 14 x 17) and that much of it is lost past each edge. That also
  hides the thin white lines some programs leave at the page edge, which the
  paper's small feed offset would otherwise show on one or two sides.
- Sizes print from the rear tray, as Canon's driver sends them (14 x 17
  included); Museum Etching and Canvas from the manual feed slot.
- Not yet: Photo Paper Pro Crystal Grade, Photo Paper Pro Premium Matte and
  Premium Fine Art Smooth and Rough (Canon's driver sends each of them a block of
  data whose meaning isn't known), the Hagaki papers, printable discs, Fast
  quality, and High on Pro Platinum N, Luster, Semi-gloss, Matte and Museum
  Etching (not captured from Canon's driver).
- Borderless on Pro Platinum, Plus Glossy II, Luster, Semi-gloss, Matte and
  Hawk's Tune. Canon's driver may offer it on Pro Platinum N and Other Glossy
  too; that isn't captured yet, so they print with borders.
- The ink amounts for the papers other than Pro Platinum and Glossy II come from
  one colour chart per paper; with no gray ramp on those, the darkest grays are
  estimated, so near-black tones may differ slightly from Canon's. So far only
  the Pro Platinum mode (Canon's colours and Hawk's Tune) has been on paper.
- Only 4 x 6 and Letter have been printed so far; the other sizes send exactly
  Canon's page setup (`tests/test_sizes.py`) but haven't been on paper yet.
- Images print at 300 dpi (each pixel becomes 4 x 4 printer dots).
- Tested over the network (IPP). USB should work, since the printer reads the
  same job format, but hasn't been tried.

## How it works

`rastertopro10` reads CUPS raster (8-bit RGB, 300 dpi). Each pixel goes through
the chosen profile, then Canon's RGB-to-ink table for the paper, to the
amount of each ink. A blue-noise threshold turns the amounts into dots. The dots
are packed two bits per dot, compressed, and framed as the printer expects. The
colour tables are compiled in (`src/pro10-tables.h`), so the driver needs
nothing at run time but CUPS.

Canon's ink tables were measured from what Canon's Windows driver sends for a
9 x 9 x 9 RGB test chart. The output matches the research pipeline in
`tools/pro10re` byte for byte (`tests/test_driver.py`).

## Licence

GPL-2.0-or-later, like Gutenprint and CUPS's own filters.
