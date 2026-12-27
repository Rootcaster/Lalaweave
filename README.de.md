<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.3

Die Bibliothek zeigt jede PMP-Datei in ZIP-Archiven einzeln an. Du kannst Fehlalarme für die aktuelle Form ausblenden und in der Diagnose wieder einblenden. Deine Auswahl wird im Projekt gespeichert.

**Lalaweave passt Outfits für weibliche Hyuran derzeit nur an weibliche Lalafell mit FluxHD2 an.**

Eine Version für männliche Lalafell auf Basis der TBSE-Körper ist denkbar. Es gibt noch keine Zusage und keinen Veröffentlichungstermin.

[Website](https://rootcaster.github.io/Lalaweave/) · [Beta 3 herunterladen](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.3) · [Quellcode der mehrsprachigen Website](docs/)

Linux · `./Lalaweave.sh`

[English](README.md) · [Français](README.fr.md) · **Deutsch**

Lalaweave passt Final-Fantasy-XIV-Outfits für **weibliche Hyuran** an den Körper **FluxHD2 für Lalafell** an. Es liest ein Penumbra-Paket (`.pmp`), passt es an und erstellt ein neues Paket. Du brauchst weder Blender noch 3D-Kenntnisse.

> [!WARNING]
> **Dies ist eine Beta mit noch vielen Fehlern.**
>


## Was du brauchst

- Final Fantasy XIV und [Penumbra](https://github.com/xivdev/Penumbra).
- Den Lalafell-Körper **FluxHD2**, in Penumbra installiert.
- Den Körper, für den das Outfit gemacht wurde, in Penumbra installiert: **Rue+**, **YAB+**, **Tre+** oder **Bibo+**.

Lalaweave enthält nichts davon. Es erkennt die Körper am Namen ihres Ordners in deinem Penumbra-Mod-Ordner. Lass deshalb `FluxHD2`, `Rue+`, `YAB+`, `Tre+` oder `Bibo+` in diesen Namen stehen.

## Installation


| System | Datei | So startest du es |
|---|---|---|
| Windows 10 oder 11 | `Lalaweave.exe` | Doppelklick. Keine Installation nötig. |
| Linux | `Lalaweave-x86_64.AppImage` | Ausführbar machen, dann Doppelklick. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows zeigt eine Warnung?** Das Programm ist nicht signiert, weil ein Zertifikat Geld kostet. SmartScreen meldet deshalb eventuell, dass es das Programm nicht kennt. Du kannst „Weitere Informationen“ und dann „Trotzdem ausführen“ wählen. Wenn dir das lieber ist, vergleiche die Datei mit `SHA256SUMS.txt` auf der Release-Seite oder starte das Programm aus dem Quellcode.

## Ein Outfit umwandeln

1. **Erster Start.** Prüfe die beiden Ordner, die Lalaweave gefunden hat (Penumbra-Mods und Spiel), und klicke auf **Vorbereiten**. Das ist nur einmal nötig.
2. **Mod auswählen.** Klicke auf **Mod auswählen…** oder ziehe eine `.pmp`-Datei ins Fenster. Die empfohlenen Varianten sind schon ausgewählt.
3. **Umwandeln.** Beim ersten Mal mit einem bestimmten Körper dauert es etwa eine Minute.
4. **Vergleichen.** Links steht das Original, rechts dein Outfit. Zweifelhafte Stellen sind eingekreist.
5. **Paket erstellen** und in Penumbra importieren. Wähle dieselbe Brustform wie in FluxHD2 (Vanilla, Middy oder Shini).
   Hatte der Autor eine Option „None“ vorgesehen, bleibt sie in Penumbra verfügbar. Bei mehreren PMP-Dateien in einem ZIP wählst du die gewünschte Datei beim Öffnen oder direkt in der Bibliothek aus.
6. **Im Spiel in Bewegung testen.** Wenn du einen Fehler siehst, klicke auf der Startseite auf **Ich habe im Spiel einen Fehler gesehen**: Du machst dort weiter, wo du aufgehört hast.

## Welchen Körper für das Oberteil wählen

Viele Mods bieten dasselbe Oberteil für mehrere Körper und Größen an. Der beste ist von Outfit zu Outfit verschieden, eine feste Regel gibt es nicht. **Lass Lalaweave vergleichen:**

1. Kreuze nur die FluxHD2-Brustformen an, die du benutzt. Dann geht der Vergleich schneller.
2. Klicke auf dem zweiten Bildschirm auf **Besten Körper finden**. Lalaweave wandelt dein Outfit von bis zu vier Varianten desselben Oberteils um, Korrekturen inbegriffen, und öffnet dann das Ergebnis mit den wenigsten Fehlern.
3. Mach wie gewohnt weiter. Wenn du eine andere Variante bevorzugst, wähle sie selbst und klicke auf **Umwandeln**.

Das dauert einige Minuten und lässt sich abbrechen. Der Knopf erscheint nur, wenn der Mod mehrere Körper oder Größen in einem Paket anbietet.

**Keine Zeit zum Vergleichen?** Behalte die empfohlene Auswahl. Sie ist für die meisten Outfits ein guter Start.

Der Vergleich betrachtet das Outfit in Ruhepose.

## Einen Fehler korrigieren

**Einfacher Modus.** Klicke auf **Etwas stimmt nicht**, dann auf die Stelle, und wähle den passenden Satz. Lalaweave zeigt mehrere Versionen, und du wählst das beste Bild.

**Erweiterter Modus.** Zwölf Werkzeuge, deren Name sagt, was sie tun:


Alles lässt sich rückgängig machen. Deine Korrekturen gelten für alle drei Brustformen.

## So funktioniert es

1. **Körper erkennen.** Die im Outfit enthaltene Haut wird mit deinen installierten Körpern verglichen.
2. **Beide Körper zuordnen.** Jeder Punkt des Hyuran-Körpers bekommt sein Gegenstück auf dem Lalafell-Körper.
3. **Stoff verschieben.** Enger Stoff folgt dem Körper. Weiter Stoff, etwa ein Rock, behält seinen Fall. Schmuck und Schnallen bleiben starr.
4. **Bewegung übertragen.** Der Stoff erhält die Knochengewichte des Lalafell-Körpers.
5. **Prüfen und reparieren.** Lalaweave sucht nach durchscheinender Haut, sich durchdringenden Kleidungsstücken, zerknittertem Stoff und Säumen unter den Füßen und behebt, was möglich ist.
6. **Neues Paket schreiben.** Der Original-Mod wird nie verändert, und ein vorhandenes Paket wird nie überschrieben.

Alles läuft auf deinem Computer. Lalaweave sendet nichts ins Internet; der Kontakt-Link öffnet nur deinen Browser.

## Grenzen

- Nur Outfits für weibliche Hyuran, und nur für Lalafell mit FluxHD2.
- Ohrringe werden nicht umgewandelt. Halsketten, Armbänder und Ringe schon, auch Jacken, die ein Mod auf einen dieser Plätze legt.
- Geprüft wird in Ruhehaltung. Fehler bei Bewegungen siehst du nur im Spiel.
- Absatzschuhe brauchen eventuell Korrekturen von Hand.
- Outfits mit vielen Schichten oder kleinen Teilen brauchen oft Korrekturen von Hand.

## Fehlerbehebung

- **„FluxHD2 ist … nicht installiert“** oder **„… kein weiblicher Hyuran-Körper“**: Prüfe, ob du den Ordner mit allen Penumbra-Mods gewählt hast und nicht einen einzelnen Mod.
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
