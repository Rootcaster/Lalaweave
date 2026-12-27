<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.4

The library lists each PMP inside ZIP archives separately. You can dismiss a false positive for the current shape and restore hidden alerts in Diagnostics. Your choice is saved with the project.

**Lalaweave currently converts female Hyur outfits for female Lalafell using FluxHD2 only.**

A future version for male Lalafell based on TBSE bodies is possible. No plans or release date have been confirmed.

[Website](https://rootcaster.github.io/Lalaweave/) · [Download beta 4](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.4) · [Multilingual website sources](docs/)

Linux · `./Lalaweave.sh`

**English** · [Français](README.fr.md) · [Deutsch](README.de.md)

Lalaweave fits Final Fantasy XIV outfits made for **female Hyur** onto the **FluxHD2 Lalafell** body. It reads a Penumbra pack (`.pmp`), adapts it, and creates a new pack. You do not need Blender or any 3D knowledge.

> [!WARNING]
> **This is a beta, and it still has many bugs.**
>


## What you need

- Final Fantasy XIV and [Penumbra](https://github.com/xivdev/Penumbra).
- The **FluxHD2** Lalafell body, installed in Penumbra.
- The body your outfit was made for, installed in Penumbra: **Rue+**, **YAB+**, **Tre+** or **Bibo+**.

Lalaweave contains none of these. It recognises them by the name of their folder in your Penumbra mod folder, so keep words such as `FluxHD2`, `Rue+`, `YAB+`, `Tre+` or `Bibo+` in those names.

## Install


| System | File | How to start it |
|---|---|---|
| Windows 10 or 11 | `Lalaweave.exe` | Double-click. Nothing to install. |
| Linux | `Lalaweave-x86_64.AppImage` | Make it executable, then double-click. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows shows a warning?** The program is not signed, because a certificate costs money. SmartScreen may therefore say it does not know it. You can choose “More info”, then “Run anyway”. If you prefer, compare the file with `SHA256SUMS.txt` on the releases page, or run the program from source.

## Convert an outfit

1. **First start.** Check the two folders Lalaweave found (Penumbra mods and the game), then click **Prepare**. This happens only once.
2. **Choose a mod.** Click **Choose a mod…** or drop a `.pmp` file into the window. The recommended variants are already selected.
3. **Convert.** The first time with a given body takes about a minute.
4. **Compare.** The original is on the left, your outfit on the right. Doubtful spots are circled.
5. **Create the pack** and import it into Penumbra. Choose the same chest shape as in FluxHD2 (Vanilla, Middy or Shini).
   If the author provided a “None” choice, it stays available in Penumbra. If a ZIP contains multiple PMPs, choose one when you open the archive or select it directly in the library.
6. **Try it in game, while moving.** If you see a problem, click **I saw a problem in game** on the home page: your work resumes where you left it.

## Which body to choose for the top

Many mods offer the same top for several bodies and sizes. The best one changes from one outfit to another, so there is no rule that always works. **Let Lalaweave compare:**

1. Tick only the FluxHD2 chest shapes you use. The comparison is faster that way.
2. Click **Find the best body** on the second screen. Lalaweave converts your outfit from up to four variants of the same top, corrections included, then opens the result with the fewest problems.
3. Continue as usual. If you prefer another variant, choose it yourself and click **Convert**.

It takes a few minutes, and you can cancel. The button only appears if the mod offers several bodies or sizes in one pack.

**No time to compare?** Keep the recommended choice. It is a good start for most outfits.

The comparison looks at the outfit in a resting pose.

## Fix a problem

**Simple mode.** Click **Something is wrong**, click the spot, then choose the sentence that describes it. Lalaweave shows several versions and you pick the best picture.

**Advanced mode.** Twelve tools, each named after what it does:


You can undo everything. Your corrections apply to all three chest shapes.

## How it works

1. **Recognise the body.** The skin contained in the outfit is compared with the bodies you have installed.
2. **Match the two bodies.** Every point of the Hyur body gets its counterpart on the Lalafell body.
3. **Move the fabric.** Close-fitting fabric follows the body. Loose fabric, such as a skirt, keeps its fall. Jewels and buckles stay rigid.
4. **Transfer the movement.** The fabric receives the bone weights of the Lalafell body.
5. **Check and repair.** Lalaweave looks for skin showing through, garments clipping, crumpled fabric and hems below the feet, and fixes what it can.
6. **Write a new pack.** The original mod is never changed, and an existing pack is never overwritten.

Everything runs on your computer. Lalaweave sends nothing over the internet; the contact link only opens your browser.

## Limits

- Only outfits for female Hyur, towards FluxHD2 Lalafell only.
- Earrings are not converted. Necklaces, bracelets and rings are, including jackets that a mod puts in one of these slots.
- The check uses a resting pose. Problems that appear during movement can only be seen in game.
- High heels may need corrections by hand.
- Very layered outfits, or those with many small parts, often need manual corrections.

## Troubleshooting

- **“FluxHD2 is not installed”** or **“No female Hyur body”**: check that you chose the folder that contains all your Penumbra mods, not a single mod.
- **“This is not the game folder”**: choose the folder that contains `game` and `boot`.
- **The outfit looks wrong in game**: check that the chest shape is the same in both mods, then redraw your character.
- **The AppImage does not start**: it needs a Linux system from 2022 or later (glibc 2.35). Otherwise use the Flatpak.

<details>
<summary>Run from source, or from the command line</summary>

Python 3.12 or newer:

```bash
pip install -r requirements.txt
python -m lalaweave
```

Without a window:

```bash
python -m lalaweave --prepare --mods "path/to/penumbra mods" --game "path/to/FINAL FANTASY XIV"
python -m lalaweave --convert outfit.pmp --output "outfit FluxHD2.pmp"
```

Packages are built by GitHub Actions: see [`.github/workflows/build.yml`](.github/workflows/build.yml).

</details>

## Respect the mod authors

A converted outfit is still the work of its author. Keep it for yourself unless the author allows sharing.

## Transparency


## Licence

[MIT](LICENSE), © 2026 RootCaster. The packages include Python, NumPy, PyOpenGL, Pillow and Qt for Python (LGPL), each under its own licence.

Fan project, not affiliated with Square Enix, FluxHD2 or Penumbra. FINAL FANTASY XIV © SQUARE ENIX.
