<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.14

La bibliothèque affiche chaque PMP des archives ZIP séparément. Tu peux aussi ouvrir un mod installé dans Penumbra : il est seulement lu.

**Lalaweave adapte les tenues Hyur, féminines ou masculines (TBSE), à FluxHD2 ou Otopop, et les tenues Otopop à FluxHD2. Avec FluxHD2, pour Lalafelle et Lalafell homme.**

[Site officiel](https://rootcaster.github.io/Lalaweave/) · [Télécharger la bêta 14](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.14) · [Sources du site multilingue](docs/)

Linux · `./Lalaweave.sh`

[English](README.md) · **Français** · [Deutsch](README.de.md)

Lalaweave adapte les tenues de Final Fantasy XIV faites pour **Hyur, femme ou homme (TBSE),** à **ton Lalafell avec FluxHD2 ou Otopop**. Il lit un pack Penumbra (`.pmp`) ou TexTools (`.ttmp2`), l’adapte et crée un nouveau pack. Pas besoin de Blender ni de connaissances en 3D.

> [!WARNING]
> **C’est une bêta, et il reste beaucoup de bugs.**
>


## Ce qu’il te faut

- Final Fantasy XIV et [Penumbra](https://github.com/xivdev/Penumbra).
- Le corps **FluxHD2** pour ta Lalafelle, installé dans Penumbra. **Otopop** aussi, si tu veux convertir vers lui ou depuis lui.
- Le corps pour lequel ta tenue a été faite, installé dans Penumbra : **Rue+**, **YAB+**, **Tre+**, **Bibo+** ou **Neolithe**.

Lalaweave ne contient aucun de ces fichiers. Il les reconnaît au nom de leur dossier parmi tes mods Penumbra : garde donc `FluxHD2`, `Rue+`, `YAB+`, `Tre+`, `Bibo+` ou `Neolithe` dans ces noms.

## Installer


| Système | Fichier | Pour le lancer |
|---|---|---|
| Windows 10 ou 11 | `Lalaweave.exe` | Double-clique. Rien à installer. |
| Linux | `Lalaweave-x86_64.AppImage` | Rends-le exécutable, puis double-clique. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows affiche un avertissement ?** Le programme n’est pas signé, car un certificat est payant. SmartScreen peut donc dire qu’il ne le connaît pas. Tu peux choisir « Informations complémentaires », puis « Exécuter quand même ». Si tu préfères, compare le fichier avec `SHA256SUMS.txt` sur la page des versions, ou lance le programme depuis son code source.

## Convertir une tenue

1. **Premier lancement.** Vérifie les deux dossiers trouvés par Lalaweave (mods Penumbra et jeu), puis clique sur **Préparer**. Cela n’arrive qu’une fois.
2. **Choisir un mod.** Clique sur **Choisir un mod…** ou dépose un fichier `.pmp` dans la fenêtre. Les variantes conseillées sont déjà choisies. À droite, choisis le Lalafell : FluxHD2 femme ou homme, ou Otopop.
3. **Convertir.** La première fois avec un corps donné, il faut environ une minute.
4. **Comparer.** L’original est à gauche, ta tenue à droite.
5. **Créer le pack** et l’importer dans Penumbra. Choisis la même forme de poitrine que dans FluxHD2 (Vanilla, Middy ou Shini).
   Si l’auteur avait prévu un choix « Aucun », il reste disponible dans Penumbra. Si un ZIP contient plusieurs PMP, choisis celui à convertir dès l’ouverture ou sélectionne-le directement dans la bibliothèque.
6. **Essayer en jeu, en bougeant.** Si tu vois un défaut, clique sur **J’ai vu un défaut en jeu** à l’accueil : ton travail reprend là où tu l’avais laissé.

## Quel corps choisir pour le haut

Si plusieurs versions du haut sont disponibles, garde le choix conseillé ou sélectionne la variante que tu préfères. Coche les formes FluxHD2 que tu utilises, puis clique sur **Convertir**.

## Retoucher la tenue

**Options du mod**, à gauche : coche ou décoche les options prévues par l’auteur. Cela ne change que l’aperçu ; elles restent toutes disponibles dans Penumbra.

**Atelier**, à droite : clique sur une pièce de la tenue ou choisis-la dans la liste, puis prends un des 28 outils. Ils sont rangés en quatre groupes (Transformer, Coupe, Sculpter, Ajustement et couches), avec un champ de recherche. Regarde l’aperçu, puis applique-le. Tout peut être annulé, et tes retouches valent pour toutes les formes de poitrine, sauf si tu coches « … seulement » pour celle qui est affichée.

## Comment ça marche

1. **Reconnaître le corps.** La peau contenue dans la tenue est comparée aux corps que tu as installés.
2. **Faire correspondre les deux corps.** Chaque point du corps Hyur reçoit son équivalent sur le corps du Lalafell.
3. **Déplacer le tissu.** Le tissu près du corps suit le corps. Le tissu ample, comme une jupe, garde son tombé. Les bijoux et les boucles restent rigides.
4. **Transférer les mouvements.** Le tissu reçoit les poids d’os du corps du Lalafell.
5. **Écrire un nouveau pack.** Le mod d’origine n’est jamais modifié, et un pack existant n’est jamais écrasé.

Tout se passe sur ton ordinateur. Aucun de tes fichiers n’en sort. Une fois par jour, Lalaweave demande à GitHub s’il existe une nouvelle version : tu peux le désactiver dans les réglages. Le Flatpak n’a pas accès à internet, il ne le demande donc jamais.

## Limites

- Uniquement les tenues pour Hyur, femme ou homme (TBSE et les corps dérivés), vers FluxHD2 ou Otopop, et les tenues Otopop vers FluxHD2 pour Lalafelle.
- Les tenues d’homme sont une nouveauté, moins essayée que le reste. FluxHD2 n’a qu’un torse pour les hommes, et ses jambes sont celles sans relief à l’entrejambe. Les hauts faits seulement pour Hyurgoth homme ne sont pas lus.
- Les boucles d’oreilles ne sont pas converties. Les colliers, bracelets et bagues le sont, y compris les vestes qu’un mod range à un de ces emplacements.
- L’aperçu peut jouer des animations du jeu, mais les tissus longs n’y balancent pas. Vérifie aussi le résultat en jeu.
- Les chaussures à talons peuvent demander des corrections à la main.
- Les tenues avec beaucoup de couches ou de petites pièces demandent souvent des corrections à la main.

## Dépannage

- **« FluxHD2 n’est pas installé »** ou **« Aucun corps Hyur ou Otopop compatible trouvé »** : vérifie que tu as choisi le dossier qui contient tous tes mods Penumbra, et pas un seul mod.
- **« Ce dossier n’est pas celui du jeu »** : choisis le dossier qui contient `game` et `boot`.
- **La tenue s’affiche mal en jeu** : vérifie que la forme de poitrine est la même dans les deux mods, puis redessine ton personnage.
- **L’AppImage ne démarre pas** : il faut un système Linux de 2022 ou plus récent (glibc 2.35). Sinon, prends le Flatpak.

<details>
<summary>Lancer depuis le code source ou en ligne de commande</summary>

Python 3.12 ou plus récent :

```bash
pip install -r requirements.txt
python -m lalaweave
```

Sans fenêtre :

```bash
python -m lalaweave --prepare --mods "chemin/des mods penumbra" --game "chemin/FINAL FANTASY XIV"
python -m lalaweave --convert tenue.pmp --output "tenue FluxHD2.pmp"
```

Les paquets sont fabriqués par GitHub Actions : voir [`.github/workflows/build.yml`](.github/workflows/build.yml).

</details>

## Respecter les auteurs de mods

Une tenue convertie reste l’œuvre de son auteur. Garde-la pour toi, sauf si l’auteur autorise le partage.

## Transparence


## Licence

[MIT](LICENSE), © 2026 RootCaster. Les paquets contiennent Python, NumPy, PyOpenGL, Pillow et Qt for Python (LGPL), chacun sous sa propre licence.

Projet de fan, sans lien avec Square Enix, FluxHD2 ou Penumbra. FINAL FANTASY XIV © SQUARE ENIX.
