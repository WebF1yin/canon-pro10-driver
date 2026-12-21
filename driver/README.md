# Canon PIXMA PRO-10: open Linux driver, full guide

The short version (install, print, maintenance) is in the [main README](../README.md).

A CUPS driver for the Canon PIXMA PRO-10 photo printer. It sends the printer its
native job format, the way Canon's own driver sends it for each paper: its
resolution, ten inks, and Canon's ink and Chroma Optimizer amounts for that paper.

It prints from any Linux program that prints: photo editors, browsers, PDF
viewers, office programs. It also runs the printer's nozzle check and head
cleaning (see Maintenance).

It is free software, GPL-2.0-or-later (see `LICENSE`), written from scratch by
watching what Canon's driver sends. It contains no Canon code or data blocks.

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

For a PRO-10 on the network, printer settings also recommend the printer's own
driverless modes ("IPP Everywhere", "Driverless") and list them first: those print
at 600 dpi with a few papers and no colour control. Pick this driver instead. In
KDE's printer settings it is listed after them as "PPD File",
`lsb/usr/canon-pro10/canon-pro10.ppd`, or under *Manual Driver Search*: Canon.
Over USB it is the only recommendation.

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

`install.sh` installs two CUPS filters, `rastertopro10` (printing) and
`commandtopro10` (maintenance), the PPD, and the `pro10-maintenance` command in
`/usr/local/bin`.

## Options

- **Media Size**: every size Canon's driver offers, with Canon's margins: US
  Letter, US Legal, 11 x 17 in, A5, A4, A3, A3+ (329 x 483 mm), B5 and B4 (JIS),
  4 x 6, 5 x 7, 8 x 10, 10 x 12 and 14 x 17 in, L (89 x 127 mm), 2L (127 x 178 mm),
  Hagaki (100 x 148 mm), Hagaki 2 (200 x 148 mm), and the Art Paper Margin 30
  versions of Letter, 11 x 17, A4, A3 and A3+ (30 mm at top and bottom).
  **Borderless** (the "(Borderless)" entries) on the sizes where Canon offers it:
  Letter, A4, A3, A3+, 4 x 6, 5 x 7, 8 x 10, 10 x 12, 14 x 17, L, 2L and Hagaki.

  **Custom sizes**: any size from 3.5 x 5 in to 14 x 26.6 in (89 x 127 mm to
  355.6 x 676 mm), from the print dialog's custom size, or
  `-o media=Custom.5x5in` / `-o PageSize=Custom.130x180mm` on the command line.
  Custom sizes print with the standard margins (30 mm at top and bottom on the
  papers that need Art Paper Margin 30), never borderless. The rear tray takes paper
  up to 329 mm (12.95 in) wide; wider paper goes in the manual feed slot. Some
  programs show a custom size as "5x5.Borderless": that's CUPS's name for it,
  and it still prints with margins.

  Enter a custom size in the program's print dialog when you print (Qt and KDE
  programs: paper size "Custom", then width and height; GTK and GNOME programs:
  "Manage Custom Sizes"). KDE's printer settings window lists "Custom" among the
  printer's default sizes but has no boxes for the width and height, so choosing it
  there changes nothing. To make a custom size the printer's default, use the CUPS
  page instead: http://localhost:631/printers/, the printer, *Administration* > *Set
  Default Options*, Media Size "Custom", which shows the width and height boxes.
- **Media Type** (the paper): Canon's papers, in the order of Canon's menu, each
  sent the way Canon's driver 1.06 sends it (resolution, inks, Chroma Optimizer,
  paper source, quality) with Canon's ink amounts for that paper, plus Hawk's Tune.

  | Media Type | Keyword | Notes |
  |---|---|---|
  | Plain Paper | `Plain` | 600 dpi, Matte Black; Fast, Standard, High |
  | Photo Paper Plus Glossy II | `PhotoPlusGloss2` | 600 dpi; High: 1200 dpi, its own ink amounts |
  | Photo Paper Pro Platinum N | `PhotoProPlatN` | 1200 dpi; High\*, borderless\* |
  | Photo Paper Pro Platinum | `PhotoProPlat` | 1200 dpi |
  | Photo Paper Pro Crystal Grade | `PhotoProCrystalGrade` | \* as Pro Platinum N at High |
  | Photo Paper Pro Luster | `PhotoProLuster` | 600 dpi; High\* |
  | Photo Paper Plus Semi-gloss | `PhotoProSemiGloss` | as Pro Luster (Canon sends the same dots); High\* |
  | Matte Photo Paper | `PhotopaperMatte` | 600 dpi, no Chroma Optimizer; High\* |
  | Other Glossy Paper (Wide Margins) | `OtherGlossyWide` | 1200 dpi, High, Art Paper Margin 30 sizes |
  | Other Glossy Paper | `OtherGlossy` | 1200 dpi, High; borderless\* |
  | Fine Art Museum Etching | `FineArtMuseumEtching` | 600 dpi, Matte Black, Art Paper Margin 30, manual feed slot; High\* |
  | Photo Paper Pro Premium Matte | `PhotoProPremiumMatte` | \* as Museum Etching at High, its own ink amounts |
  | Premium Fine Art Smooth | `FineArtPremiumSmooth` | \* as Museum Etching at High, its own ink amounts |
  | Premium Fine Art Rough | `FineArtPremiumRough` | \* as Premium Fine Art Smooth |
  | Other Fine Art Paper 1 | `FineArtOther1` | as Museum Etching, from the rear tray, High |
  | Other Fine Art Paper 2 | `FineArtOther2` | as Canvas, from the rear tray, High |
  | Canvas | `Canvas` | 600 dpi, Matte Black, High, Art Paper Margin 30, manual feed slot |
  | Hagaki A, Ink Jet Hagaki, Hagaki | `HagakiA`, `InkJetHagaki`, `Hagaki` | Canon's setup; colours\* from plain paper (Hagaki, Hagaki A) or Matte (Ink Jet Hagaki) |
  | Hawk's Tune (lighter, less ink) | `HawksTune` | Pro Platinum mode, lighter, less ink |

  \* Extrapolated: not captured from Canon's driver, so it hasn't been compared
  with Canon's output. See "Extrapolated" below.

  Hawk's Tune is for budget glossy papers that print dark with Canon's settings:
  about 2/3 stop brighter in the mid-tones (less in the highlights, more in the
  shadows), a colour correction, deeper blues. Tuned on Canon's entry-level 4x6
  glossy, checked against an X-Rite ColorChecker.

  Other Glossy Paper (Wide Margins) and the fine-art papers print only on the "Art
  Paper Margin 30" sizes (or a custom size), as in Canon's driver; on any other
  size the job stops with a message that names them. Museum Etching, Premium Matte,
  both Premium Fine Art papers and Canvas feed from the manual feed slot at the
  back (the job's status says so).
- **Print Quality**: Fast, Standard or High (`cupsPrintQuality=Draft`, `Normal`,
  `High`, or IPP `print-quality=3`, `4`, `5`).
  - **Fast** is for plain paper only, as in Canon's driver: 600 dpi with only
    cyan, magenta, yellow and Matte Black, one dot size, less ink. On any other
    paper Fast prints at Standard.
  - **High** is on every paper except the Hagaki papers. The papers Canon's driver
    prints only at High (Crystal Grade, both Other Glossy, the fine-art papers
    other than Museum Etching, Canvas) always print at High.
- **Color Mode**: Color or Grayscale (`ColorModel=Gray`, or IPP
  `print-color-mode=monochrome`). Grayscale turns the picture to gray the way
  Canon's driver does (0.299 R + 0.587 G + 0.114 B) and tells the printer it's a
  grayscale job. On plain paper it uses Canon's own gray ink mix (measured from
  Canon's grayscale ramps); on the other papers it uses each paper's neutral grays
  from its colour table\*.
- **Resolution**: how finely the page is drawn before the driver turns it into
  ink dots: 300, 600 (the default) or 1200 dpi (`-o Resolution=1200dpi`). The
  printer prints 1200 dots per inch on Pro Platinum, Pro Platinum N, Crystal Grade,
  Hawk's Tune, both Other Glossy papers, and Plus Glossy II at High. It prints 600
  dots per inch, with bigger dot sizes, on the other papers; there, 1200 dpi is
  averaged down to 600 and only adds time. The job sent to the printer is the same
  size at any setting; only the computer's work grows: a 4 x 6 photo takes about 3 s
  at 300, 5 s at 600 and 8 s at 1200 dpi, and a Letter page about three times that.
  Fine detail (small text, thin lines, very sharp photos) gains from 600 and 1200;
  smooth photos look the same at 300.

Pick the paper in the print dialog, or set the queue's default once:
`lpadmin -p PRO-10 -o MediaType=HawksTune`. From the command line:
`lp -d PRO-10 -o media=4x6 -o MediaType=HawksTune photo.jpg`, or
`-o PageSize=4x6.Borderless` for borderless, `-o print-quality=5` for High,
`-o print-color-mode=monochrome` for grayscale, `-o Resolution=1200dpi` for the
finest detail,
`-o MediaType=Canvas -o PageSize=Letter.Art30` for canvas.

Driver 0.1 had a separate Colour Profile option (`Profile=Canon` or
`Profile=HawksTune`). The filter still honours it, from a job or from a queue set
up with 0.1.

## Maintenance

From the printer's page in your system's printer settings (or the CUPS page,
http://localhost:631, *Maintenance* menu): **Print Test Page** prints the
printer's nozzle check pattern, and **Clean Print Heads** cleans all colours. Or
from a terminal:

```sh
pro10-maintenance nozzle-check   # the nozzle check pattern (load Letter or A4 plain paper)
pro10-maintenance clean          # Cleaning, all colours
pro10-maintenance deep-clean     # Deep Cleaning, all colours (uses much more ink)
```

It picks the first printer set up with this driver; add the printer's name to pick
another (`pro10-maintenance clean PRO-10`). Clean only when the nozzle check shows
gaps, and run Deep Cleaning only when two cleanings didn't fix them.

The commands are the BJL commands Canon's Linux drivers and Gutenprint use
(`@Cleaning=1ALL`, `@Cleaning=2ALL`, `@TestPrint=NozzleCheck`), framed as Canon's
Windows driver frames a maintenance job. The nozzle check and cleaning work on the
PRO-10 (2026-12-21); Deep Cleaning is sent the same way but hasn't been run yet\*.
Ink levels show in your system's
printer settings already: the printer reports them over the network.

## Troubleshooting

- **The printer stops mid-page, or feeds out a half-printed page.** The data
  isn't reaching the printer fast enough: a 4 x 6 photo is 10-25 MB, a Letter page
  up to 60 MB. On a weak Wi-Fi link the printer waits, then gives up and ejects the
  sheet. Use Ethernet (the PRO-10 has a port) or USB, or put the computer and the
  printer on a stronger Wi-Fi link (5 GHz, closer to the router). Reconnecting the
  computer's Wi-Fi or restarting the printer clears a stalled link. In the CUPS
  error log this shows up as `Broken pipe` or `write failed`.
- **A paper or quality isn't what you picked.** The job's status line says what
  printed (for example "Canon PRO-10, Photo Paper Pro Platinum, High quality,
  colour, colour profile Canon"), and why when the driver changed something
  (Fast on photo paper, High on Hagaki, a paper that needs the manual feed slot).

## Extrapolated

These are built from the parts of Canon's driver that were captured, not captured
themselves, so they haven't been compared with Canon's output:

- High on Pro Platinum N, Luster, Semi-gloss, Matte and Museum Etching: the
  Standard setup with the High quality code, as Canon's High is on Pro Platinum and
  plain paper.
- Borderless on Pro Platinum N, Crystal Grade and Other Glossy.
- Crystal Grade, Premium Matte and Premium Fine Art Smooth and Rough. Canon's
  driver sends each of them a block of data whose meaning isn't known; this driver
  doesn't copy it. Crystal Grade prints as Pro Platinum N at High (Canon sends it
  the same dots); the other three as Museum Etching at High, with their own ink
  amounts (Rough with Smooth's).
- The Hagaki papers' colours (their setups are Canon's).
- Fast quality's ink amounts: fitted from Canon's Fast and Standard gray ramps
  (`tools/plain_modes.py`). The setup is Canon's.
- Grayscale on papers other than plain paper.
- Custom sizes: the page setup uses the size code Gutenprint uses for custom
  sizes on Canon printers.
- Deep Cleaning (the nozzle check and cleaning, framed the same way, work).

## Limits (version 0.6)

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
- Not yet: printable discs, Black and White Photo Print (Canon's gray-inks-only
  mode), the borderless enlargement slider, and maintenance beyond nozzle check
  and cleaning (head alignment, bottom plate cleaning, quiet mode).
- Borderless on Pro Platinum, Plus Glossy II, Luster, Semi-gloss, Matte and
  Hawk's Tune, and (extrapolated) Pro Platinum N, Crystal Grade and Other Glossy.
- The ink amounts for the papers other than Pro Platinum and Glossy II come from
  one colour chart per paper; with no gray ramp on those, the darkest grays are
  estimated, so near-black tones may differ slightly from Canon's. So far only
  the Pro Platinum mode (Canon's colours and Hawk's Tune) has been on paper.
- Only 4 x 6 and Letter have been printed so far; the other sizes send exactly
  Canon's page setup (`tests/test_sizes.py`) but haven't been on paper yet.
- Tested over the network (IPP). USB should work, since the printer reads the
  same job format, but hasn't been tried.

## How it works

`rastertopro10` reads CUPS raster (8-bit RGB, 300, 600 or 1200 dpi). Each pixel goes through
the chosen profile, then Canon's RGB-to-ink table for the paper, to the
amount of each ink. A blue-noise threshold turns the amounts into dots. The dots
are packed (one, two or four bits per dot, by mode), compressed, and framed as
the printer expects. The colour tables are compiled in (`src/pro10-tables.h`),
so the driver needs nothing at run time but CUPS.

`commandtopro10` turns the CUPS maintenance commands (`Clean`,
`PrintSelfTestPage`) into the printer's maintenance job.

Canon's ink tables were measured from what Canon's Windows driver sends for a
9 x 9 x 9 RGB test chart. The output matches the research pipeline in
`tools/pro10re` byte for byte (`tests/test_driver.py`).

## Licence

GPL-2.0-or-later, like Gutenprint and CUPS's own filters: free to use, change and
share. The full text is in `LICENSE`.
