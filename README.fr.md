<p align="center"><img src="lalaweave/icon.svg" width="96" alt=""></p>

# Lalaweave 1.0.0-beta.4

La bibliothèque affiche chaque PMP des archives ZIP séparément. Tu peux aussi masquer un faux positif pour la forme affichée et rétablir les alertes depuis le diagnostic. Ce choix est enregistré dans le projet.

**Pour le moment, Lalaweave adapte les tenues Hyur féminin uniquement aux Lalafelles utilisant FluxHD2.**

Une version masculine basée sur les corps TBSE reste envisageable. Rien n’est encore confirmé et aucune date n’est annoncée.

[Site officiel](https://rootcaster.github.io/Lalaweave/) · [Télécharger la bêta 4](https://github.com/Rootcaster/Lalaweave/releases/tag/v1.0.0-beta.4) · [Sources du site multilingue](docs/)

Linux · `./Lalaweave.sh`

[English](README.md) · **Français** · [Deutsch](README.de.md)

Lalaweave adapte les tenues de Final Fantasy XIV faites pour **Hyur féminin** à **ta Lalafelle avec FluxHD2**. Il lit un pack Penumbra (`.pmp`), l’adapte et crée un nouveau pack. Pas besoin de Blender ni de connaissances en 3D.

> [!WARNING]
> **C’est une bêta, et il reste beaucoup de bugs.**
>


## Ce qu’il te faut

- Final Fantasy XIV et [Penumbra](https://github.com/xivdev/Penumbra).
- Le corps **FluxHD2** pour ta Lalafelle, installé dans Penumbra.
- Le corps pour lequel ta tenue a été faite, installé dans Penumbra : **Rue+**, **YAB+**, **Tre+** ou **Bibo+**.

Lalaweave ne contient aucun de ces fichiers. Il les reconnaît au nom de leur dossier parmi tes mods Penumbra : garde donc `FluxHD2`, `Rue+`, `YAB+`, `Tre+` ou `Bibo+` dans ces noms.

## Installer


| Système | Fichier | Pour le lancer |
|---|---|---|
| Windows 10 ou 11 | `Lalaweave.exe` | Double-clique. Rien à installer. |
| Linux | `Lalaweave-x86_64.AppImage` | Rends-le exécutable, puis double-clique. |
| Linux | `Lalaweave.flatpak` | `flatpak install --user Lalaweave.flatpak` |

**Windows affiche un avertissement ?** Le programme n’est pas signé, car un certificat est payant. SmartScreen peut donc dire qu’il ne le connaît pas. Tu peux choisir « Informations complémentaires », puis « Exécuter quand même ». Si tu préfères, compare le fichier avec `SHA256SUMS.txt` sur la page des versions, ou lance le programme depuis son code source.

## Convertir une tenue

1. **Premier lancement.** Vérifie les deux dossiers trouvés par Lalaweave (mods Penumbra et jeu), puis clique sur **Préparer**. Cela n’arrive qu’une fois.
2. **Choisir un mod.** Clique sur **Choisir un mod…** ou dépose un fichier `.pmp` dans la fenêtre. Les variantes conseillées sont déjà choisies.
3. **Convertir.** La première fois avec un corps donné, il faut environ une minute.
4. **Comparer.** L’original est à gauche, ta tenue à droite. Les endroits douteux sont entourés.
5. **Créer le pack** et l’importer dans Penumbra. Choisis la même forme de poitrine que dans FluxHD2 (Vanilla, Middy ou Shini).
   Si l’auteur avait prévu un choix « Aucun », il reste disponible dans Penumbra. Si un ZIP contient plusieurs PMP, choisis celui à convertir dès l’ouverture ou sélectionne-le directement dans la bibliothèque.
6. **Essayer en jeu, en bougeant.** Si tu vois un défaut, clique sur **J’ai vu un défaut en jeu** à l’accueil : ton travail reprend là où tu l’avais laissé.

## Quel corps choisir pour le haut

Beaucoup de mods proposent le même haut pour plusieurs corps et plusieurs tailles. Le meilleur change d’une tenue à l’autre : aucune règle ne marche à tous les coups. **Laisse Lalaweave comparer :**

1. Coche seulement les formes de poitrine FluxHD2 que tu utilises. La comparaison sera plus rapide.
2. Clique sur **Trouver le meilleur corps** sur le deuxième écran. Lalaweave convertit ta tenue à partir de quatre variantes du même haut au maximum, corrections comprises, puis ouvre le résultat qui a le moins de défauts.
3. Continue comme d’habitude. Si tu préfères une autre variante, choisis-la toi-même et clique sur **Convertir**.

Cela prend quelques minutes, et tu peux annuler. Le bouton n’apparaît que si le mod propose plusieurs corps ou plusieurs tailles dans un même pack.

**Pas le temps de comparer ?** Garde le choix conseillé. C’est un bon départ pour la plupart des tenues.

La comparaison regarde la tenue au repos.

## Corriger un défaut

**Mode simple.** Clique sur **Quelque chose ne va pas**, puis sur l’endroit, et choisis la phrase qui lui correspond. Lalaweave montre plusieurs versions et tu choisis la meilleure image.

**Mode avancé.** Douze outils, dont le nom dit ce qu’ils font :


Tout peut être annulé. Tes corrections valent pour les trois formes de poitrine.

## Comment ça marche

1. **Reconnaître le corps.** La peau contenue dans la tenue est comparée aux corps que tu as installés.
2. **Faire correspondre les deux corps.** Chaque point du corps Hyur reçoit son équivalent sur le corps de ta Lalafelle.
3. **Déplacer le tissu.** Le tissu près du corps suit le corps. Le tissu ample, comme une jupe, garde son tombé. Les bijoux et les boucles restent rigides.
4. **Transférer les mouvements.** Le tissu reçoit les poids d’os du corps de ta Lalafelle.
5. **Contrôler et réparer.** Lalaweave cherche la peau qui traverse, les vêtements qui se croisent, le tissu froissé et les bas qui passent sous les pieds, puis corrige ce qu’il peut.
6. **Écrire un nouveau pack.** Le mod d’origine n’est jamais modifié, et un pack existant n’est jamais écrasé.

Tout se passe sur ton ordinateur. Lalaweave n’envoie rien sur Internet ; le lien de contact ouvre seulement ton navigateur.

## Limites

- Uniquement les tenues pour Hyur féminin, et uniquement vers ta Lalafelle avec FluxHD2.
- Les boucles d’oreilles ne sont pas converties. Les colliers, bracelets et bagues le sont, y compris les vestes qu’un mod range à un de ces emplacements.
- Le contrôle se fait au repos. Les défauts qui apparaissent en mouvement ne se voient qu’en jeu.
- Les chaussures à talons peuvent demander des corrections à la main.
- Les tenues avec beaucoup de couches ou de petites pièces demandent souvent des corrections à la main.

## Dépannage

- **« FluxHD2 n’est pas installé »** ou **« Aucun corps Hyur féminin »** : vérifie que tu as choisi le dossier qui contient tous tes mods Penumbra, et pas un seul mod.
- **« Ce dossier n’est pas celui du jeu »** : choisis le dossier qui contient `game` et `boot`.
- **La tenue s’affiche mal en jeu** : vérifie que la forme de poitrine est la même dans les deux mods, puis redessine ta Lalafelle.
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
