<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.19

The library lists each PMP inside ZIP archives separately. You can also open a mod installed in Penumbra: it is only read.

**Lalaweave converts Hyur outfits, for women or for men (TBSE), to FluxHD2 or Otopop, and Otopop outfits to FluxHD2. With FluxHD2, for female and male Lalafell.**

[Website](https://rootcaster.github.io/Lalaweave/) · [Download beta 19](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.19) · [Multilingual website sources](docs/)

Linux · `./Lalaweave.sh`

**English** · [Français](README.fr.md) · [Deutsch](README.de.md)

Lalaweave fits Final Fantasy XIV outfits made for **Hyur, women or men (TBSE),** onto the **FluxHD2** or **Otopop** Lalafell body. It reads a Penumbra pack (`.pmp`) or a TexTools pack (`.ttmp2`), adapts it, and creates a new pack. You do not need Blender or any 3D knowledge.

> [!WARNING]
> **This is a beta, and it still has many bugs.**
>


## What you need

- Final Fantasy XIV and [Penumbra](https://github.com/xivdev/Penumbra).
- The **FluxHD2** Lalafell body, installed in Penumbra. **Otopop** too, if you want to convert to it or from it.
- The body your outfit was made for, installed in Penumbra: **Rue+**, **YAB+**, **Tre+**, **Bibo+** or **Neolithe**.

Lalaweave contains none of these. It recognises them by the name of their folder in your Penumbra mod folder, so keep words such as `FluxHD2`, `Rue+`, `YAB+`, `Tre+`, `Bibo+` or `Neolithe` in those names.

## Install


| System | File | How to start it |
|---|---|---|
| Windows 10 or 11 | `Lalaweave.exe` | Double-click. Nothing to install. |
| Linux | `Lalaweave-x86_64.AppImage` | Make it executable, then double-click. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows shows a warning?** The program is not signed, because a certificate costs money. SmartScreen may therefore say it does not know it. You can choose “More info”, then “Run anyway”. If you prefer, compare the file with `SHA256SUMS.txt` on the releases page, or run the program from source.

## Convert an outfit

1. **First start.** Check the two folders Lalaweave found (Penumbra mods and the game), then click **Prepare**. This happens only once.
2. **Choose a mod.** Click **Choose a mod…** or drop a `.pmp` file into the window. The recommended variants are already selected. On the right, choose the Lalafell: female or male FluxHD2, or Otopop.
3. **Convert.** The first time with a given body takes about a minute.
4. **Compare.** The original is on the left, your outfit on the right.
5. **Create the pack** and import it into Penumbra. Choose the same chest shape as in FluxHD2 (Vanilla, Middy or Shini).
   If the author provided a “None” choice, it stays available in Penumbra. If a ZIP contains multiple PMPs, choose one when you open the archive or select it directly in the library.
6. **Try it in game, while moving.** If you see a problem, click **I saw a problem in game** on the home page: your work resumes where you left it.

## Which body to choose for the top

Keep the recommended top or select another variant. Select the FluxHD2 shapes you use and click **Convert**.

## Adjust the outfit

**Mod options**, on the left: tick or untick the options the author built into the outfit. This only changes the preview; they all stay available in Penumbra.

**Workshop**, on the right: click a part of the outfit or pick it in the list, then choose one of the 28 tools. They are sorted in four groups (Transform, Tailoring, Sculpt, Fit and layers) and there is a search box. Look at the preview, then apply it. You can undo everything, and your corrections apply to every chest shape, unless you tick “Only …” for the one you are looking at.

## How it works

1. **Recognise the body.** The skin contained in the outfit is compared with the bodies you have installed.
2. **Match the two bodies.** Every point of the Hyur body gets its counterpart on the Lalafell body.
3. **Move the fabric.** Close-fitting fabric follows the body. Loose fabric, such as a skirt, keeps its fall. Jewels and buckles stay rigid.
4. **Transfer the movement.** The fabric receives the bone weights of the Lalafell body.
5. **Write a new pack.** The original mod is never changed, and an existing pack is never overwritten.

Everything runs on your computer. None of your files leave it. Once a day, Lalaweave asks GitHub whether there is a new version: you can turn this off in the settings. The Flatpak has no internet access, so it never asks.

## Limits

- Only outfits for Hyur women or men (TBSE and the bodies derived from it), towards FluxHD2 or Otopop, and Otopop outfits towards FluxHD2 for women.
- Outfits for men are new, and less tried than the others. FluxHD2 has a single chest for men, and its legs are the ones without relief at the crotch. Tops made only for Highlander men are not read.
- Earrings are not converted. Necklaces, bracelets and rings are, including jackets that a mod puts in one of these slots.
- The preview can play some of the game’s animations, but long fabrics do not swing there. Check the result in game too.
- High heels may need corrections by hand.
- Very layered outfits, or those with many small parts, often need manual corrections.

## Troubleshooting

- **“FluxHD2 is not installed”** or **“No compatible Hyur or Otopop body was found”**: check that you chose the folder that contains all your Penumbra mods, not a single mod.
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
