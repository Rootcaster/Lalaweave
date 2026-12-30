# Patch notes · 1.0.0-beta.17

## English

**This is a beta, and it still has many bugs.**

- **Black window on Linux with an NVIDIA card.** Under Wayland, the program asked the driver for the wrong kind of OpenGL and nothing was drawn. It now opens normally.
- **When the 3D display is refused.** On Linux, the program tries other ways of drawing before it opens. If none works, a message says what to check.

## Français

**C’est une bêta, et il reste beaucoup de bugs.**

- **Fenêtre noire sous Linux avec une carte NVIDIA.** Sous Wayland, le programme demandait au pilote le mauvais type d’OpenGL, et rien ne s’affichait. Il s’ouvre maintenant normalement.
- **Quand l’affichage 3D est refusé.** Sous Linux, le programme essaie d’autres façons de dessiner avant de s’ouvrir. Si aucune ne marche, un message dit quoi vérifier.

## Deutsch

**Dies ist eine Beta mit noch vielen Fehlern.**

- **Schwarzes Fenster unter Linux mit einer NVIDIA-Karte.** Unter Wayland verlangte das Programm vom Treiber die falsche Art von OpenGL, und nichts wurde gezeichnet. Es öffnet sich jetzt normal.
- **Wenn die 3D-Anzeige verweigert wird.** Unter Linux probiert das Programm vor dem Öffnen andere Wege zum Zeichnen. Funktioniert keiner, sagt eine Meldung, was zu prüfen ist.

## Download · Téléchargement

- **Windows x64**: `Lalaweave.exe`
- **Linux x86_64** (AppImage): `chmod +x Lalaweave-x86_64.AppImage && ./Lalaweave-x86_64.AppImage`
- **Linux x86_64** (Flatpak): `flatpak install --user ./Lalaweave.flatpak`, `flatpak run io.github.rootcaster.Lalaweave`
- `SHA256SUMS.txt`: checksums · empreintes · Prüfsummen

[English](https://github.com/Rootcaster/Lalaweave/blob/main/README.md) · [Français](https://github.com/Rootcaster/Lalaweave/blob/main/README.fr.md) · [Deutsch](https://github.com/Rootcaster/Lalaweave/blob/main/README.de.md)
