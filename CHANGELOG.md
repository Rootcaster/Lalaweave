# Changelog

Notable changes of each published version, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the numbers follow [Semantic Versioning](https://semver.org/): new features raise the middle number, fixes raise the last one.

Patch notes in English, French and German: [releases](https://github.com/Rootcaster/Lalaweave/releases).

## [Unreleased]

## [1.0.0-beta.19] - 2027-01-02

### Fixed

- “Missing Hyur reference” when a mod is converted after an update: the list of bodies made by a former version was kept, without the feet for example. Lalaweave now reads the installed bodies again by itself when a part to convert is missing.
- Hands and feet installed in a folder of their own, or under another file name, are found when no other body brings them. Neolithe is also read in the former format of Penumbra.

## [1.0.0-beta.18] - 2026-12-31

### Fixed

- Penumbra refused some exported mods ("Multiple groups or options with the GUID … exist inside this mod") when a garment that can be switched off was exported in several sizes: each size now has its own identifier. Mods already exported this way have to be exported again.

## [1.0.0-beta.17] - 2026-12-30

### Fixed

- On Linux, the window stayed black under Wayland with an NVIDIA graphics card: the program now asks for desktop OpenGL, not OpenGL ES.
- On Linux, when the graphics driver refuses OpenGL 3.3, the program tries OpenGL 3.0, X11, then software drawing. If nothing works, a message says so.

## [1.0.0-beta.16] - 2026-12-30

### Fixed

- A mod with a group of combined boxes (“Combining” in Penumbra) is exported again: the export stopped with an error. Its boxes and their files are kept.
- Leaving the outfit page during an animation, to create a pack for example, no longer leaves the outfit frozen in its last pose.
- The skin of the last correction is computed on the way back to the outfit page: the former skin stayed when the page was left too early.
- The brushes used on a moving outfit act on the point under the mouse, and no longer elsewhere on the outfit.
- The light on a previewed part no longer turns at each picture of the animation.
- Models that hold two different addresses for their data are read like in the game, and no longer stop the conversion with an error (“index … is out of bounds”).
- In a mod made for Otopop and other Lalafell bodies, only the Otopop garments are offered: the ones for the body of the game were recommended by mistake.
- “Prepare” takes the parts that the first folder of a body lacks, feet for example, from the other folders of that body. The conversion stopped with “Missing Hyur reference”.
- A very dense garment no longer fills the memory: the same result with a third of the memory, or less.

## [1.0.0-beta.15] - 2026-12-29

### Added

- Open `.ttmp` packs, and TexTools packs inside a `.zip`.
- Open a mod installed in Penumbra: “Mods installed in Penumbra”, “Open a mod folder…”, or drop its folder into the window. The mod is only read.
- An outfit that was already converted opens again without computing everything: the results are kept on disk.

### Changed

- The skin of the preview appears faster after a correction, then becomes exact.

### Fixed

- Pieces hidden by the author and shapes that adapt (`Atr` and `Shp`) are kept in the pack. Those that were only for the Hyur are now for the Lalafell.
- Mods with checkboxes: a converted garment is always installed with its textures, and the box that brought it is gone.
- Garments of the game whose path shares its index entry with another one (“type 27491”) are read correctly, without the peak of memory.
- Changing the language saves the open project first, then opens it again.

## [1.0.0-beta.14] - 2026-12-29

### Added

- Outfits for men: mods made for TBSE, or a body derived from it (TBSE-X, TBSE-Q…), can be converted.
- FluxHD2 for male Lalafell. Any Hyur outfit, for women or for men, can go to a female or a male Lalafell. If a mod holds clothes for both, choose which ones to convert.
- The bodies for men are read the first time they are needed: preparing the bodies again is not necessary.
- History, on the left of the workshop: click a step to go back to it, or to restore it.
- “Reuse values”: a tool can start from the values of its last correction on the same part.
- The mouse pointer becomes a brush while a brush is used.

### Changed

- Animations are prepared behind the window as soon as the outfit is open: they start at once, and go on while you correct. After a correction, the picture is brought to the exact shape of the pack within seconds.

## [1.0.0-beta.13] - 2026-12-28

### Added

- “Duplicate” next to each project: a second project with the same corrections, to try others without changing the first one.
- Restore Brush, in the workshop: rub a spot to bring it back to the converted shape, without undoing the other corrections. Older versions refuse to open an outfit that uses it; a copy of the former file is kept in `projects/before`.

### Fixed

- 3D preview: when an enabled option of the mod and its always-present files give the same texture, the option is shown, as in Penumbra.
- 3D preview: the textures taken from the game are found even when the game folder is not saved in the settings.

## [1.0.0-beta.12] - 2026-12-28

### Added

- Otopop: female Hyur outfits to Otopop, and Otopop outfits to FluxHD2.
- TexTools packs (`.ttmp2`).
- Animations of the game in the 3D views (walking, running, sitting, emotes…), with pause.
- Corrections limited to the size on screen. Older versions apply them to every size; a copy of the former file is kept in `projects/before`.
- Tool “Move one layer”, for a panel that goes through another one of the same part.
- Tool “Restore overlapping layers”, experimental, for Otopop tops.

### Fixed

- Textures missing from the 3D view for some mods.
- Clear message when GitHub limits the requests.
- A download no longer replaces a file that arrived in the meantime.

## [1.0.0-beta.11] - 2026-12-28

### Changed

- Shorter names for the versions of a mod in a ZIP.

### Fixed

- “Corrections made” opens again after a conversion or when an outfit is resumed.

## [1.0.0-beta.10] - 2026-12-27

### Added

- Yellow bar and “Save again” button when the work cannot be saved, and question before leaving.
- The chosen language is remembered.

### Changed

- Clear message for a damaged mod.

### Fixed

- High heels are recognised in more mods.
- Old calculations are no longer reused after an update of FluxHD2, and uninstalled bodies are no longer offered.

## [1.0.0-beta.9] - 2026-12-27

### Added

- Search for a new version on GitHub, once a day at most, and on demand in the settings. It can be turned off.

## [1.0.0-beta.8] - 2026-12-27

### Added

- Neolithe bodies.
- Models renamed by the pack are read.
- Hip sizes on one-piece outfits, including Neobelly.

## [1.0.0-beta.7] - 2026-12-27

### Added

- Hands and feet of Bibo+: outfits with gloves or shoes can use Bibo+ alone.

## [1.0.0-beta.6] - 2026-12-27

### Changed

- The message names the slot when a reference is missing.

### Fixed

- Crash when a part of the reference body is missing.

## [1.0.0-beta.5] - 2026-12-27

### Added

- Thirteen more tools (XYZ dimensions, twist, flare, cinch, hem, train…), 26 in all, in four groups with a search box.
- Version number on the home page.

### Changed

- New workspace: options of the mod on the left, 3D views in the middle, workshop on the right.
- New colours.

### Fixed

- Belts, straps and braids follow the fabric when it is adjusted.
- A shirt, a belt and a jacket worn on top of each other are better kept in order.

### Removed

- Check, suggestions and comparison of bodies: the program no longer edits an outfit on its own.

## [1.0.0-beta.4] - 2026-12-27

### Changed

- About a third less memory for a conversion.

## [1.0.0-beta.3] - 2026-12-27

### Fixed

- Skin that showed through tight-fitting bottoms in motion.

## [1.0.0-beta.2] - 2026-12-26

### Added

- Each PMP of a ZIP is listed separately, and can be chosen without extracting it.
- “False positive” button to hide a warning.

## [1.0.0-beta.1] - 2026-12-26

### Added

- First public version: female Hyur outfits to female Lalafell using FluxHD2.
- Library, 3D comparison, corrections and PMP export.

[Unreleased]: https://github.com/Rootcaster/Lalaweave/compare/v1.0.0-beta.19...HEAD
[1.0.0-beta.19]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.19
[1.0.0-beta.18]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.18
[1.0.0-beta.17]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.17
[1.0.0-beta.16]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.16
[1.0.0-beta.15]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.15
[1.0.0-beta.14]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.14
[1.0.0-beta.13]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.13
[1.0.0-beta.12]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.12
[1.0.0-beta.11]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.11
[1.0.0-beta.10]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.10
[1.0.0-beta.9]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.9
[1.0.0-beta.8]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.8
[1.0.0-beta.7]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.7
[1.0.0-beta.6]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.6
[1.0.0-beta.5]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.5
[1.0.0-beta.4]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.4
[1.0.0-beta.3]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.3
[1.0.0-beta.2]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.2
[1.0.0-beta.1]: https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.1
