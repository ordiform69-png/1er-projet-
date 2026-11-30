# Demande n°22 : des couleurs vives et nettes, et les derniers défauts du son (pour le chef des bots)

**Trois agents (A, B, E) et le chef.** La correction par scène (anciens C et D) et la recherche
d'une IA de couleurs (ancien F) sont dans `DEMANDE-GROK-BUILD-23.md` : **ne pas les lancer
maintenant**, elles attendent un essai sur les vraies cassettes.

Base : `ccr-5856e8d6-8xt8uh` au commit le plus récent (au moins `00509ef`). Lis la fin de
`DECISIONS.md` avant de commencer : la dominante et la lumière sont mesurées sur 24 moments, les
couleurs pâlies sont ravivées d'office (`couleurs_auto`), le calage voix-lèvres et l'IA ont été
vérifiés de bout en bout, et l'aperçu lit le son avec 8 s de contexte.

**Le but de l'utilisateur**, pour son père de 76 ans : des cassettes de caméscope VHS (années
80-90) au rendu moderne. Il trouve aujourd'hui les couleurs ternes et fades.

| Agent | Branche | Objectif | Fichiers et fonctions à lui (personne d'autre n'y touche) |
|---|---|---|---|
| A | `grok/n22-a-vibrance` | Des couleurs vives, sans visages orangés | `pipeline.py` : `_filtres_eq`, `reglages_image`, `crans_couleurs` ; `lumiere.py` : `filtres_utilisateur` ; `tests/test_vibrance.py` |
| B | `grok/n22-b-couleur-nette` | Des couleurs qui ne bavent plus | `pipeline.py` : `pre_filters` (un bloc nouveau) ; `profiles.py` (un champ) ; `tests/test_couleur_nette.py` |
| E | `grok/n22-e-son-arrets` | Les derniers défauts du son et des arrêts | `pipeline.py` : `_atempo_filters`, `_atempo_chain`, collage des passages (`_export_morceaux`, `_concat_sans_recompression`), `check_fat32` ; `partage.py` (séparation) ; `tools.py` (lancement de FFmpeg) ; `tests/test_bugs_n20_a.py`, `_d.py`, `_e.py`, `tests/test_son_n22.py` |
| Chef | `grok/n22-integration` | Assembler A, B, E dans cet ordre | conflits réglés sans rien perdre ; rapport |

`pipeline.py` est partagé : chacun ne touche que ses fonctions, ne déplace pas de code et ne
renomme rien. **Une mesure avant, une mesure après, pour chaque objectif chiffré** : c'est ce qui
sera vérifié à la livraison.

## A : des couleurs vives, sans visages orangés

**Aujourd'hui** : un cran « Plus vives » (ou le conseil `couleurs_auto`) multiplie toute la
saturation par 1,12 (`PAS_COULEURS`), peau et couleurs déjà vives comprises.

**Méthode imposée** : les crans passent par le filtre FFmpeg `vibrance`, qui avive surtout les
couleurs ternes. La saturation de base du profil (×1,04 / ×1,08 / ×1,12) ne change pas. Le plafond
ne change pas : +3 crans au total, clics et conseil ensemble.

**Objectifs chiffrés** (scène réaliste avec trois aplats : terne, vif, peau `0xd2a082`) :

| Mesure | Objectif |
|---|---|
| Couleur terne, par cran | saturation +10 à +14 % |
| Couleur déjà vive, par cran | au plus la moitié de la hausse de la couleur terne |
| Peau, par cran | au plus la moitié de la hausse de la couleur terne ; teinte décalée de 2° au plus, même à 3 crans |
| 0 cran | image identique à aujourd'hui, à 1 niveau près |
| « Lumière et couleurs », avant / après, film | même saturation moyenne, à 3 niveaux près |
| Temps d'export | +10 % au plus |

**Pièges** : `vibrance` travaille en RVB. La conversion YUV → RVB → YUV doit garder les mêmes
couleurs (matrice BT.601 pour une VHS, BT.709 en Full HD : voir `_in_matrix` et `post_filters`).
Pas de passage en 8 bits si la chaîne est en 10 bits (`_monter_precision`).

## B : des couleurs qui ne bavent plus

**Aujourd'hui** : une VHS enregistre la couleur avec environ quatre fois moins de détail que la
luminance. Les couleurs bavent autour des visages et des objets.

**Méthode imposée** : la couleur (U, V) est recalée sur les contours de la luminance par le filtre
FFmpeg `guided` (la luminance sert de guide), dans `pre_filters`, après le débruitage. Actif dans
« Bien nettoyé » et « Nettoyage au plus fort », absent dans « Nettoyage léger » (un champ du
profil). **Aucune case nouvelle à l'écran.** `guided` prend deux entrées : `split`,
`extractplanes`, `mergeplanes`. En 4:2:0, la couleur a moitié moins de lignes et de colonnes :
passe en 4:4:4 avant, ou ramène le guide à la taille de la couleur. Dis lequel, et pourquoi.

**Objectifs chiffrés** (scène réaliste dont la couleur a été floutée comme une VHS : couleur
réduite ×4 en largeur puis remise à la taille, plus un léger flou ; image 720 × 576) :

| Mesure | Objectif |
|---|---|
| Largeur de la transition de couleur (10 % → 90 %) sur un bord net | réduite d'au moins 40 % |
| Bord gris sur gris (aucune couleur) | U et V restent neutres, à 1 niveau près |
| Position du bord de couleur | aucun décalage d'un pixel ou plus |
| Halo (dépassement de part et d'autre du bord) | 3 niveaux au plus |
| Avant / après et film | même résultat, à 3 niveaux près |
| Temps d'export en 720 × 576 | +30 % au plus |

## E : les derniers défauts du son et des arrêts

**Mesure d'abord chaque point sur la base actuelle** : certains ont pu changer depuis la n°20.
Film à repères (éclair d'une image et bip toutes les 2 s) : reprends celui de
`tests/test_calage_apercu_export.py`.

| Point | Aujourd'hui | Objectif |
|---|---|---|
| 1. Avance d'atempo | avec une dérive réglée, le son arrive 15 à 20 ms trop tôt, dans l'aperçu comme dans le film | 5 ms au plus, avec une dérive de ±92 et ±400 ms par minute ; l'aperçu égal au film à 5 ms près |
| 2. A1 : passages enlevés | environ 3 ms de retard par raccord (12 coupes : dernier bip 54 ms trop tard, en n°20) | dernier bip à 10 ms au plus, avec 12 coupes |
| 3. E3 : « Arrêter » pendant la séparation en films | le premier film écrit reste, et l'écran dit « Votre film n'a pas été modifié » | les films déjà écrits de cette séparation sont effacés ; sinon le message dit exactement ce qui reste |
| 4. D2 : disque de type inconnu, film de plus de 4 Go | refus | un avertissement, jamais un refus (un disque réseau NTFS est courant) |
| 5. D1 : FFmpeg survit au logiciel sous Windows | FFmpeg continue après « Fin de tâche » | « Job Object » avec `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, en `ctypes` ; sous Linux, rien ne change |

**Pièges** :
- **Point 1** : un `adelay` placé après le gain dynamique puis recalé (`asetpts`) perd 2 048
  échantillons (voir `56ca19a`). Mets toute compensation **en tête de chaîne**, sur un son lu sans
  saut. Un `adelay` au début d'un son lu après un saut (`-ss`) donne une horloge invalide.
- **Point 5** : le test D1 de la n°20 marche maintenant (`-re`, `d=30`) ; retire son `xfail`
  seulement s'il passe sous Windows. Sinon, écris « non lancé (Windows) » et ajoute un test qui
  vérifie, avec des fonctions remplacées, que le chemin Windows rattache bien chaque FFmpeg au Job.
- Si une chaîne de filtres du son change, les assertions exactes de `tests/test_son.py` vérifient
  la nouvelle chaîne, avec la raison dans le commit.

## Tests

- Chaque agent lance seulement ses fichiers, plus :
  - **A** : `test_lumiere.py`, `test_couleurs_pales.py`, `test_plafonds.py`, `test_pipeline.py` ;
  - **B** : `test_pipeline.py`, `test_chroma.py`, `test_couleur_film.py` ;
  - **E** : `test_son.py`, `test_montage.py`, `test_partage.py`, `test_partage_gui.py`,
    `test_calage_apercu_export.py`, `test_ia_apercu.py`.
- Pas la suite complète : Claude la lance avant la fusion.
- Chaque correction a un test qui échoue avec l'ancien code : donne la sortie dans le rapport.
- Pour juger la couleur : **jamais une mire seule** (`testsrc2` trompe les estimateurs). Utilise
  les scènes de `tests/test_couleur_film.py` (pièce, jardin, neige, grain et mollesse de VHS).
- Disque : les tests de film long demandent environ 4 Go libres.
- Bac à sable sans FFmpeg ou PySide6 : écris quand même, et marque « non lancé ». Claude mesure.

## Règles

- Chaque commit poussé tout de suite, avec `[skip ci]` à la fin du titre. Un point par commit.
- Aucune nouvelle dépendance Python. Aucun test existant affaibli ; un texte d'écran changé :
  l'assertion vérifie le nouveau texte.
- Fenêtre tenue à 1280 × 641 (100, 125, 150 %) : `tests/test_ecran_unique.py` si tu touches à l'écran.
- Jamais de vidéo de famille ni de binaire dans le dépôt.
- Ni fusion dans `ccr-5856e8d6-8xt8uh`, ni pull request. L'utilisateur dira « fusionner ».
- Rapport du chef : `partage-grok/RAPPORT-N22-POUR-CLAUDE.md` sur `grok/n22-integration`. Pour
  chaque objectif chiffré : la mesure avant, la mesure après, la méthode et la précision ; le
  commit ; le test vert ou « non lancé » ; ce qui reste.
