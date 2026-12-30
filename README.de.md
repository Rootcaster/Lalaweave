<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.16

Die Bibliothek zeigt jede PMP-Datei in ZIP-Archiven einzeln an. Du kannst auch einen in Penumbra installierten Mod öffnen: Er wird nur gelesen.

**Lalaweave passt Outfits für weibliche oder männliche Hyuran (TBSE) an FluxHD2 oder Otopop an und Otopop-Outfits an FluxHD2. Mit FluxHD2 für weibliche und männliche Lalafell.**

[Website](https://rootcaster.github.io/Lalaweave/) · [Beta 16 herunterladen](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.16) · [Quellcode der mehrsprachigen Website](docs/)

Linux · `./Lalaweave.sh`

[English](README.md) · [Français](README.fr.md) · **Deutsch**

Lalaweave passt Final-Fantasy-XIV-Outfits für **weibliche oder männliche Hyuran (TBSE)** an den Lalafell-Körper **FluxHD2** oder **Otopop** an. Es liest ein Penumbra-Paket (`.pmp`) oder ein TexTools-Paket (`.ttmp2`), passt es an und erstellt ein neues Paket. Du brauchst weder Blender noch 3D-Kenntnisse.

> [!WARNING]
> **Dies ist eine Beta mit noch vielen Fehlern.**
>


## Was du brauchst

- Final Fantasy XIV und [Penumbra](https://github.com/xivdev/Penumbra).
- Den Lalafell-Körper **FluxHD2**, in Penumbra installiert. Auch **Otopop**, wenn du dafür oder davon umwandeln möchtest.
- Den Körper, für den das Outfit gemacht wurde, in Penumbra installiert: **Rue+**, **YAB+**, **Tre+**, **Bibo+** oder **Neolithe**.

Lalaweave enthält nichts davon. Es erkennt die Körper am Namen ihres Ordners in deinem Penumbra-Mod-Ordner. Lass deshalb `FluxHD2`, `Rue+`, `YAB+`, `Tre+`, `Bibo+` oder `Neolithe` in diesen Namen stehen.

## Installation


| System | Datei | So startest du es |
|---|---|---|
| Windows 10 oder 11 | `Lalaweave.exe` | Doppelklick. Keine Installation nötig. |
| Linux | `Lalaweave-x86_64.AppImage` | Ausführbar machen, dann Doppelklick. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows zeigt eine Warnung?** Das Programm ist nicht signiert, weil ein Zertifikat Geld kostet. SmartScreen meldet deshalb eventuell, dass es das Programm nicht kennt. Du kannst „Weitere Informationen“ und dann „Trotzdem ausführen“ wählen. Wenn dir das lieber ist, vergleiche die Datei mit `SHA256SUMS.txt` auf der Release-Seite oder starte das Programm aus dem Quellcode.

## Ein Outfit umwandeln

1. **Erster Start.** Prüfe die beiden Ordner, die Lalaweave gefunden hat (Penumbra-Mods und Spiel), und klicke auf **Vorbereiten**. Das ist nur einmal nötig.
2. **Mod auswählen.** Klicke auf **Mod auswählen…** oder ziehe eine `.pmp`-Datei ins Fenster. Die empfohlenen Varianten sind schon ausgewählt. Wähle rechts den Lalafell: FluxHD2 weiblich oder männlich, oder Otopop.
3. **Umwandeln.** Beim ersten Mal mit einem bestimmten Körper dauert es etwa eine Minute.
4. **Vergleichen.** Links steht das Original, rechts dein Outfit.
5. **Paket erstellen** und in Penumbra importieren. Wähle dieselbe Brustform wie in FluxHD2 (Vanilla, Middy oder Shini).
   Hatte der Autor eine Option „None“ vorgesehen, bleibt sie in Penumbra verfügbar. Bei mehreren PMP-Dateien in einem ZIP wählst du die gewünschte Datei beim Öffnen oder direkt in der Bibliothek aus.
6. **Im Spiel in Bewegung testen.** Wenn du einen Fehler siehst, klicke auf der Startseite auf **Ich habe im Spiel einen Fehler gesehen**: Du machst dort weiter, wo du aufgehört hast.

## Welchen Körper für das Oberteil wählen

Behalte das empfohlene Oberteil oder wähle eine andere Variante. Wähle die gewünschten FluxHD2-Formen und klicke auf **Umwandeln**.

## Das Outfit anpassen

**Mod-Optionen**, links: Aktiviere oder deaktiviere die Optionen, die der Autor eingebaut hat. Das ändert nur die Vorschau; in Penumbra bleiben alle verfügbar.

**Werkstatt**, rechts: Klicke auf ein Teil des Outfits oder wähle es in der Liste und nimm dann eines der 28 Werkzeuge. Sie sind in vier Gruppen sortiert (Transformieren, Schnitt, Modellieren, Passform und Lagen), dazu gibt es ein Suchfeld. Sieh dir die Vorschau an und übernimm sie. Alles lässt sich rückgängig machen, und deine Anpassungen gelten für alle Brustformen, außer du setzt das Häkchen „Nur …“ für die angezeigte.

## So funktioniert es

1. **Körper erkennen.** Die im Outfit enthaltene Haut wird mit deinen installierten Körpern verglichen.
2. **Beide Körper zuordnen.** Jeder Punkt des Hyuran-Körpers bekommt sein Gegenstück auf dem Lalafell-Körper.
3. **Stoff verschieben.** Enger Stoff folgt dem Körper. Weiter Stoff, etwa ein Rock, behält seinen Fall. Schmuck und Schnallen bleiben starr.
4. **Bewegung übertragen.** Der Stoff erhält die Knochengewichte des Lalafell-Körpers.
5. **Neues Paket schreiben.** Der Original-Mod wird nie verändert, und ein vorhandenes Paket wird nie überschrieben.

Alles läuft auf deinem Computer. Keine deiner Dateien verlässt ihn. Einmal am Tag fragt Lalaweave bei GitHub nach, ob es eine neue Version gibt: Das lässt sich in den Einstellungen abschalten. Das Flatpak hat keinen Internetzugang und fragt deshalb nie nach.

## Grenzen

- Nur Outfits für weibliche oder männliche Hyuran (TBSE und davon abgeleitete Körper), umgewandelt für FluxHD2 oder Otopop, und Otopop-Outfits für weibliche Lalafell mit FluxHD2.
- Outfits für Männer sind neu und weniger erprobt als der Rest. FluxHD2 hat für Männer nur einen Oberkörper, und verwendet werden die Beine ohne Wölbung im Schritt. Oberteile nur für männliche Hochländer werden nicht gelesen.
- Ohrringe werden nicht umgewandelt. Halsketten, Armbänder und Ringe schon, auch Jacken, die ein Mod auf einen dieser Plätze legt.
- Die Vorschau kann einige Animationen des Spiels abspielen, lange Stoffe schwingen dort aber nicht mit. Prüfe das Ergebnis auch im Spiel.
- Absatzschuhe brauchen eventuell Korrekturen von Hand.
- Outfits mit vielen Schichten oder kleinen Teilen brauchen oft Korrekturen von Hand.

## Fehlerbehebung

- **„FluxHD2 ist … nicht installiert“** oder **„Kein kompatibler Hyuran- oder Otopop-Körper gefunden“**: Prüfe, ob du den Ordner mit allen Penumbra-Mods gewählt hast und nicht einen einzelnen Mod.
- **„Das ist nicht der Spielordner“**: Wähle den Ordner, der `game` und `boot` enthält.
- **Das Outfit sieht im Spiel falsch aus**: Prüfe, ob die Brustform in beiden Mods gleich ist, und lass deinen Charakter neu zeichnen.
- **Das AppImage startet nicht**: Es braucht ein Linux-System ab 2022 (glibc 2.35). Nimm sonst das Flatpak.

<details>
<summary>Aus dem Quellcode oder über die Befehlszeile starten</summary>

Python 3.12 oder neuer:

```bash
pip install -r requirements.txt
python -m lalaweave
```

Ohne Fenster:

```bash
python -m lalaweave --prepare --mods "Pfad/zu den Penumbra-Mods" --game "Pfad/zu FINAL FANTASY XIV"
python -m lalaweave --convert outfit.pmp --output "outfit FluxHD2.pmp"
```

Die Pakete werden mit GitHub Actions gebaut: siehe [`.github/workflows/build.yml`](.github/workflows/build.yml).

</details>

## Respektiere die Mod-Autoren

Ein umgewandeltes Outfit bleibt das Werk seines Autors. Behalte es für dich, solange der Autor das Teilen nicht erlaubt.

## Transparenz


## Lizenz

[MIT](LICENSE), © 2026 RootCaster. Die Pakete enthalten Python, NumPy, PyOpenGL, Pillow und Qt for Python (LGPL), jeweils unter eigener Lizenz.

Fanprojekt ohne Verbindung zu Square Enix, FluxHD2 oder Penumbra. FINAL FANTASY XIV © SQUARE ENIX.
