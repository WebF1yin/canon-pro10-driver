# Batch 02: every paper size, borderless, media types, the packed ink format, maintenance

**Status: parts A–D and G done (`captures/2026-12-21/sizes__*`, `fine_ramps__*`, `rgb_cube9__*`; in B, Pro Luster and Plus Semi-gloss came out bordered: Page Layout was left at Normal-size). E and F (but its disc step) to capture.**
Driver 1.06, same VM and capture port as batch 01.

The first run of part A (13 jobs, filed in `captures/2026-12-21/`) came through as
**Photo Paper Plus Glossy II**, not Pro Platinum: the paper type from batch 01 was
still set. Those jobs are still useful. They give the page setup for 10 sizes, and they
show that Plus Glossy II uses one colour table on every size. But Edge's own size list
also leaves out most photo sizes (4 x 6, 5 x 7, 8 x 10, 10 x 12, L, B5, B4, 14 x 17,
the Art Paper Margin sizes). So from now on every print goes through the **Windows
print dialog**, where the Canon driver's own tabs set both the paper type and the size.

Nothing prints: every job goes to the capture sink on the host. Each job names its
own paper size, margins and borderless area in its bytes, so you don't fill in any
sidecars. Print in the order below. If you skip, repeat or mix up a step, write down
its number and tell me. I'll sort it out from the bytes.

About 80 prints, about an hour. Most useful first: **A, B and C** (sizes, borderless,
and the prints that unlock Plus Glossy II and plain paper in the Linux driver).
Parts D, E and F can be done another day.

## Before you start

On the host (Claude starts these and the VM for you; if you start them yourself):

```bash
uv run tools/capture_sink.py                                           # port 9100
python3 -m http.server -d testimages/out -b 127.0.0.1 8001             # test charts
```

1. `uv run tools/make_testimages.py` once, so the charts exist in `testimages/out/`.
2. Start the VM: `vm/vm.sh run`.
3. In the VM, open `http://10.0.2.2:8001/sizes.pdf` in Edge. It's a small 3.5 × 5 in
   chart (corner marks and 33 colour patches), so the captures stay small and it
   fits every paper at actual size. Part C uses `http://10.0.2.2:8001/fine_ramps.pdf`
   (open it in a second tab).
4. Reset the driver's defaults: *Settings → Bluetooth & devices → Printers & scanners →
   Canon PRO-10 series → Printing preferences*:
   - *Main* tab: Media Type **Photo Paper Pro Platinum**, Paper Source **Rear Tray**,
     Print Quality **Standard**, colour settings Auto.
   - *Page Setup* tab: Orientation **Portrait**, Page Layout **Normal-size**
     (not Borderless), Copies 1.
   - OK.

**How to print each one:** in Edge press **Ctrl+Shift+P** (or Ctrl+P, then *Print using
system dialog* at the bottom of the panel). In the Windows *Print* dialog pick *Canon
PRO-10 series* and click **Preferences**:

- *Main* tab: check **Media Type**. It's **Photo Paper Pro Platinum** unless the step
  says otherwise. Check it on every print: this is what went wrong the first time.
- *Page Setup* tab: set **Page Size**, and **Page Layout** if the step says so.
- OK, then Print.

The Windows dialog has no Scale setting. That's fine: the chart fits every paper, and I
measure its scale from the corner marks. If the driver warns about a combination (this
size on this paper, another paper source), accept its suggestion and note what it said.

**Check first:** print one `sizes.pdf` on **Letter** this way and tell me before you go
on. I'll read the paper type out of the job's bytes. That takes a minute.

## Part A: every paper size, with borders (redo on Pro Platinum)

Media Type **Photo Paper Pro Platinum**, Page Layout **Normal-size**. Go through the
driver's **Page Size** list (*Page Setup* tab) **from top to bottom** and print
`sizes.pdf` once on **every** entry, including ones that look odd (Hagaki, Art Paper
Margin, anything else). Before the first print, take a screenshot of the open Page
Size list (two if it scrolls) and send it with the captures. It gives me Canon's name
for each size and the order you printed them in.

Skip these:
- **Custom…** / *User Defined* (that's part E) and any **disc** size (part F).
- Anything marked **(Scaled)**. Those shrink the page onto 4 x 6 paper, and the first
  run already captured them.

The list below is what Canon says the PRO-10 takes. It's only a checklist: the
dropdown decides the order, and anything missing here still gets printed.

| Expected sizes | |
|---|---|
| Photo | 4 x 6 in (10x15 cm), 5 x 7 in (13x18 cm), 8 x 10 in (20x25 cm), 10 x 12 in (25x30 cm), L (89x127 mm) |
| US | Letter, Legal, 11 x 17 in, 14 x 17 in |
| ISO / JIS | A5, A4, A3, A3+ (13 x 19 in, 329x483 mm), B5, B4 |
| Art paper | "... (Art Paper Margin 30)" or "Margin 35" versions of A4, A3, A3+, Letter, 11 x 17 |
| Other | anything else listed |

- If the driver says a size needs another paper source, accept it. Set Paper Source
  back to **Rear Tray** afterwards. (Canon's spec says 14 x 17 in needs the Manual Feed
  slot, but the driver sends it from the rear tray and doesn't ask.)
- If an *Art Paper Margin* size is refused with Pro Platinum, skip it and note it. Part D
  covers those sizes with the fine-art media types.

## Part B: every paper size, borderless

Same as part A, Pro Platinum, but with *Page Setup* → Page Layout **Borderless** on
every print. Leave *Amount of Extension* where it is.

1. Go through the Page Size list from top to bottom again and print `sizes.pdf` on
   every entry, with the same skips as part A.
   - If the driver warns that a size can't be printed borderless, or won't let you pick
     it, click OK or Cancel, skip it, and write down its name. Which sizes refuse is
     useful information too.
2. Two extra 4 x 6 prints for the *Amount of Extension* slider (Page Setup tab, under
   Borderless). It may change how far the ink goes past the edges:
   - slider all the way to the **left** (minimum), print on 4 x 6;
   - slider all the way to the **right** (maximum), print on 4 x 6;
   - put the slider back where it was.
3. Borderless on the other glossy papers, 4 x 6: for each of **Photo Paper Plus
   Glossy II**, **Photo Paper Pro Luster** and **Photo Paper Plus Semi-gloss**, set
   Main → Media Type to it and print `sizes.pdf` on 4 x 6.
4. Afterwards, Page Layout goes back to **Normal-size** and Media Type to **Photo Paper
   Pro Platinum**.

## Part C: the packed ink format (7 prints)

Plain paper sends every ink, and Plus Glossy II its Chroma Optimizer, in a packed
format (three dots per byte) that is only half decoded. Without the rest, the Linux
driver can't print Plus Glossy II or plain paper. These prints use
`fine_ramps.pdf`: six ramps of 64 steps, so every dot level shows up on its own patch.
Print it bordered (Page Layout **Normal-size**), from the second tab, through the same
Windows dialog.

1. Main → Media Type **Plain Paper**, Print Quality **Standard**. Page Size
   **Letter**, print `fine_ramps.pdf`.
2. Still Plain Paper and Letter: Print Quality **High**, print. Then the lowest quality
   the driver offers (*Fast* or *Draft*, if there is one), print. Back to **Standard**.
3. Still Plain Paper and Letter: tick **Grayscale Printing** (Main tab), print, untick it.
4. Media Type **Photo Paper Plus Glossy II**, Page Size **4 x 6**: print
   `fine_ramps.pdf` at **Standard**, then at **High**. Back to Standard.
5. Media Type **Photo Paper Pro Platinum**, 4 x 6, Standard: print `fine_ramps.pdf`
   once more (the same chart in the format we already read, for comparison).

If a quality or option isn't offered for that paper, skip it and note it.

Done. The driver offers only Fast, Standard and High, and Fast only on Plain Paper. The
packed code is now fully decoded (docs/protocol/README.md, Raster formats).

## Part D: every media type (Letter, with borders)

Page Size **Letter** for this whole part. For each media type in *Preferences → Main →
Media Type*, from top to bottom: pick it, OK, then print `sizes.pdf` once.
Canon's manual for the PRO-10S, its near-twin, lists these. Version 1.06 of the
PRO-10 driver may differ a little:

> Plain Paper · Photo Paper Plus Glossy II · Photo Paper Pro Platinum · Photo Paper Pro
> Luster · Photo Paper Plus Semi-gloss · Matte Photo Paper · Photo Paper Pro Premium Matte ·
> Fine Art "Museum Etching" · Premium Fine Art Smooth · Other Fine Art Paper 1 · Other Fine
> Art Paper 2 · Other Glossy Paper · Other Glossy Paper (Wide Margins) · Canvas

- The fine-art types, Premium Matte, Canvas and *Other Glossy Paper (Wide Margins)* keep
  30 mm (older drivers: 35 mm) clear at the top and bottom. The driver may make you pick
  the **Letter (Art Paper Margin 30)** size for them: do that.
- If a media type forces another paper source (fine-art papers use the **Manual Feed**
  slot) or changes the quality options, accept the driver's choice. Leave quality at
  **Standard**, or the closest the driver offers, and note it.
- Skip the media types already captured on Letter: Photo Paper Pro Platinum and Photo
  Paper Plus Glossy II.
- At the end, set Media Type back to **Photo Paper Pro Platinum**.

Done: all 22 media types, in the menu order, Pro Platinum and Glossy II included
(`captures/2026-12-21/sizes__<media>__<quality>__<size>`). Driver 1.06 groups them in
submenus: Plain Paper; Photo Papers (Plus Glossy II, Pro Platinum N, Pro Platinum, Pro
Crystal Grade, Pro Luster, Plus Semi-gloss, Matte Photo Paper, Other Glossy Paper (Wide
Margins), Other Glossy Paper); Fine Art Papers (Museum Etching, Pro Premium Matte,
Premium Fine Art Smooth, Premium Fine Art Rough, Other Fine Art Paper 1 and 2, Canvas);
Hagaki (Hagaki A, Ink Jet Hagaki, Hagaki); Other Papers (Printable disc (recommended),
(others)). Where the driver switched to High, the Art Paper Margin 30 size or the
manual feed slot, that was accepted. The two disc types also cover Part F's disc step.
Setup bytes for each: docs/protocol/README.md, Media modes.

## Part E: paper source and custom size

1. **Manual feed:** Main → Paper Source **Manual Feed**, Letter, print. Set it back to
   **Rear Tray**.
2. **Custom size:** in Preferences → Page Setup → Page Size → **Custom…** (or *User
   Defined*). **Write down the allowed range the dialog shows** (minimum and maximum
   width and height). Then:
   - custom **5 x 5 in**: OK, OK, Print;
   - custom **13 in wide × the longest length allowed**: print the same way.
3. Set Page Size back to Letter.

## Part F: other options and maintenance (optional)

Letter, Photo Paper Pro Platinum, Rear Tray unless a step says otherwise. Put each
setting back after its print.

1. **Black and white photo:** Main tab → *Black and White Photo Print* on. Print once on
   Pro Platinum and once on Matte Photo Paper.
2. **Discs** (done in part D): the PRO-10 prints on CDs/DVDs from its disc tray. The Page Size list has
   *Disc tray K* (the first run of part A printed it on Plus Glossy II). If Media Type or
   Paper Source offers a disc option (*Printable Disc*, *Disc Tray*), select it, pick each
   disc Page Size, and print once on each. If the driver only does discs through Canon's
   own app, skip this.
3. **Maintenance tab:** click each of these once and confirm. Through the capture port
   nothing happens to the real printer; I only want the commands the driver sends.
   *Nozzle Check*, *Cleaning* (each ink group it offers, one at a time), *Deep Cleaning*
   (each group). Skip *Print Head Alignment*, which needs real paper. If the driver
   refuses because it can't reach the printer, skip the whole step and tell me.
4. **Custom Settings** (Maintenance tab), e.g. *Prevent paper abrasion*, *Ink drying wait
   time*: change one setting, click *Send*/OK, then change it back and send again.
5. **Chroma Optimizer:** if the Main tab (or *Color/Intensity → Manual*) has a Chroma
   Optimizer setting (*Auto* / *Overall*), set it to **Overall**, print `sizes.pdf` on
   4 x 6 Pro Platinum, then set it back to Auto.

## Part G: a colour table for each paper (after D)

**Done** (`captures/2026-12-21/rgb_cube9__*`): all ten, Glossy II at both High and
Standard. Tables: `tools/canon_lut.py --paper`, `data/canon_<paper>_cube9.npz`.

The Linux driver needs Canon's colour table for each paper before it can offer that
paper. The table comes from `rgb_cube9.pdf`: 729 colour patches on one 4 x 6 page.
It exists for Pro Platinum and Plus Glossy II (Standard) so far. Like every job here,
these go to the capture port and use no paper.

Page Layout **Normal-size**, Print Quality **Standard**, colour settings Auto. For each
media type below, pick it, set Page Size **4 x 6**, and print `rgb_cube9.pdf` at
*Actual size*. If the driver refuses 4 x 6 for a paper (fine-art papers, Canvas), use
**Letter (Art Paper Margin 30)** for it instead, and the paper source it asks for.

The driver will set High quality, the Art Paper Margin 30 size or the manual feed slot
for some of these, as in part D: accept that.

1. Photo Paper Plus Glossy II, Print Quality **High** (then back to Standard).
2. Plain Paper.
3. Photo Paper Pro Luster (Plus Semi-gloss sends the same raster: skip it).
4. Matte Photo Paper.
5. Other Glossy Paper.
6. Other Glossy Paper (Wide Margins).
7. Fine Art "Museum Etching" (stands for Other Fine Art Paper 1 too).
8. Photo Paper Pro Premium Matte.
9. Premium Fine Art Smooth (stands for Premium Fine Art Rough too).
10. Canvas (stands for Other Fine Art Paper 2 too).

Not needed: Pro Platinum N and Pro Crystal Grade (the Letter colour table from batch 01
is Pro Platinum N's, and Crystal Grade sends the same raster), Hagaki and discs.

At the end, set Media Type back to **Photo Paper Pro Platinum**.

## When you're done

Tell me:
- the screenshot of the driver's Page Size list;
- the custom size range from Part E;
- any steps you skipped or repeated, any size that refused borderless, and any quality
  level or option in Part C that wasn't offered.

I'll match the jobs to these steps, file them as
`captures/<date>/sizes__<media>__std__<size>[-bl].prn` (Part C:
`fine_ramps__<media>__<quality>__<size>.prn`), decode each one, and add every
size to the driver. `uv run tools/size_entry.py sizes__proplat__std__A4.prn
sizes__proplat__std__A4-bl.prn` prints the driver's table line and PPD lines for a size,
lists any page-setup command the driver doesn't send yet, and says which colour table
matches the patches.

## What each part answers

- **A:** Canon's code for each size, the paper dimensions it sends, the printable area
  (margins), and which colour table each size uses (on Pro Platinum, all sizes share
  one).
- **B:** which sizes can print borderless, and how far the ink goes past each edge. The
  slider shows whether that distance can be set.
- **C:** the rest of the packed three-dots-per-byte code. A smooth ramp shows the order
  in which the codes appear as the ink gets heavier (it did: the code is solved). Glossy II
  at High turned out to use the Pro Platinum format.
- **D:** the media code and ink setup for each paper type, and where the raster format
  changes (it did: 600 or 1200 dpi by paper, Matte Black on fine art, and six pairs of
  papers that send the same raster).
- **E:** the paper-source code, and how a custom size is sent, so the PPD can offer
  custom sizes within the printer's real range.
- **F:** black-and-white photo mode (grey inks only), disc printing, and
  the maintenance commands. Those let the Linux printer settings offer *Clean print
  heads* and *Print test page* buttons. The Chroma Optimizer print shows what *Overall*
  changes.
- **G:** Canon's colour table for each paper, so the Linux driver can offer it.

The research behind this list is in [docs/pro10-capabilities.md](../../docs/pro10-capabilities.md).
