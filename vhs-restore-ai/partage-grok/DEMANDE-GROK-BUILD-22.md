# Demande n°22 : une image plus moderne, et les derniers défauts du son (pour le chef des bots)

Base : `ccr-5856e8d6-8xt8uh` au commit `00509ef` (ou plus récent). Depuis la n°21, Claude et
Astra ont ajouté : la dominante et la lumière mesurées sur 24 moments du film (`probe.lire_moments`),
les couleurs pâlies ravivées d'office (`couleurs_auto`, `probe.crans_couleurs_palies`), le calage
voix-lèvres vérifié de bout en bout, l'IA calée image par image, et le contexte sonore de l'aperçu
(8 s avant et après l'extrait). Lis `DECISIONS.md` (fin du fichier) avant de commencer.

Le but de l'utilisateur, pour son père de 76 ans : des cassettes de caméscope VHS (années 80-90)
au **rendu moderne**, des couleurs justes, vives sans être fausses, et nettes.

## Équipe

| Agent | Branche | Mission | Fichiers et fonctions à lui (personne d'autre n'y touche) |
|---|---|---|---|
| A | `grok/n22-a-vibrance` | Couleurs vives sans tout saturer | `pipeline.py` : `_filtres_eq`, `reglages_image`, `crans_couleurs` ; `lumiere.py` : `filtres_utilisateur` ; `tests/test_vibrance.py` |
| B | `grok/n22-b-couleur-nette` | Couleurs nettes, calées sur les contours | `pipeline.py` : `pre_filters` (un bloc nouveau seulement) ; `profiles.py` (un champ) ; `tests/test_couleur_nette.py` |
| C | `grok/n22-c-coupures` | Trouver les vraies coupures du caméscope | `vhs_restore/coupures.py` (nouveau) ; `tests/test_coupures.py` |
| D | `grok/n22-d-scenes` | Corriger chaque scène séparément | `scenes.py` ; `pipeline.py` : l'appel à `scenes.filtres` seulement ; `tests/test_scenes_v2.py` |
| E | `grok/n22-e-son-arrets` | Derniers défauts du son et des arrêts | `pipeline.py` : `_atempo_filters`, `_atempo_chain`, collage des passages (`_export_morceaux`, `_concat_sans_recompression`), `check_fat32` ; `partage.py` (séparation) ; `tools.py` (lancement de FFmpeg, D1) ; `tests/test_bugs_n20_a.py`, `_d.py`, `_e.py` |
| F (si crédits) | `grok/n22-f-recherche-ia` | Recherche seulement : une petite IA de couleurs | `partage-grok/RAPPORT-N22-F-IA-COULEURS.md` seulement, aucun code |
| Chef | `grok/n22-integration` | Intégration | fusion A, B, C, D, E dans cet ordre ; conflits réglés sans rien perdre ; rapport |

`pipeline.py` est partagé : chacun ne touche que ses fonctions, ne déplace pas de code et ne
renomme rien. D a besoin de C : C publie d'abord, **dans son premier commit**, la signature de
`coupures.trouver(...)` (voir C). D travaille avec une liste de coupures donnée à la main dans ses
tests, puis branche le vrai `coupures.trouver` quand C l'a poussé.

## A : couleurs vives sans tout saturer

Aujourd'hui, un cran « Plus vives » (et le conseil `couleurs_auto`) multiplie toute la saturation
par 1,12 (`PAS_COULEURS`), peau comprise. **Choix fait** : les crans passent par le filtre FFmpeg
`vibrance`, qui avive surtout les couleurs ternes et ménage les couleurs déjà vives et la peau. La
saturation de base du profil (×1,04 / ×1,08 / ×1,12) ne change pas.
- Un cran garde à peu près le même effet sur une couleur terne (environ +12 %), moins sur une
  couleur vive. Mesure : trois aplats sur une scène réaliste (terne, vif, peau `0xd2a082`) ;
  saturation et teinte avant et après, pour 1, 2 et 3 crans.
- `vibrance` travaille en RVB. **Piège** : la conversion YUV → RVB → YUV doit garder les mêmes
  couleurs à 0 cran (matrice BT.601 pour une VHS, BT.709 en Full HD, voir `_in_matrix` et
  `post_filters`). Mesure l'écart à 0 cran : au plus 1 niveau. Pas de chemin 8 bits ajouté si la
  chaîne est en 10 bits (`_monter_precision`).
- Les mêmes crans, dans le même ordre, dans l'image de « Lumière et couleurs »
  (`filtres_utilisateur`), dans l'avant / après et dans le film : écart des moyennes de saturation
  au plus 3 niveaux. Plafond inchangé : +3 crans au total, clics et conseil ensemble.
- Coût : au plus +10 % de temps d'export (mesure-le).

## B : couleurs nettes, calées sur les contours

Une VHS enregistre la couleur avec environ quatre fois moins de détail que la luminance : les
couleurs bavent autour des visages et des objets. **Choix fait** : la couleur (U, V) est recalée
sur les contours de la luminance par le filtre FFmpeg `guided` (luminance comme guide), dans
`pre_filters`, après le débruitage. Actif dans « Bien nettoyé » et « Nettoyage au plus fort »,
absent dans « Nettoyage léger » (un champ du profil). **Pas de case nouvelle à l'écran.**
- `guided` prend deux entrées (le signal et le guide) : `split`, `extractplanes`, `mergeplanes`.
  En 4:2:0 la couleur a moitié moins de lignes et de colonnes : passe en 4:4:4 avant, ou ramène le
  guide à la taille de la couleur. Dis lequel et pourquoi.
- Mesure, sur une scène réaliste dont la couleur a été floutée comme une VHS (couleur réduite ×4
  en largeur puis remise à la taille, plus un léger flou) : largeur de la transition de couleur
  (10 % → 90 %) sur un bord net, avant et après. Et **aucune couleur ajoutée** sur un bord gris sur
  gris (U et V restent neutres à 1 niveau près), aucun décalage de position.
- Coût : au plus +30 % de temps d'export en 720 × 576 (mesure-le).

## C : les vraies coupures du caméscope

But : la liste des instants où le caméscope a été arrêté puis relancé (changement de lieu ou de
lumière), et **rien d'autre**. **Signature, à pousser en premier** :
`trouver(info, tools, *, cancel=None, progress=None) -> list[Coupure]`, avec
`Coupure(temps: float, confiance: float)` (temps en secondes de la source).
- Indices possibles : `scdet` de FFmpeg (score de changement de scène), différence d'histogramme
  de couleur, et la signature d'une reprise d'enregistrement VHS (une à trois images perturbées :
  neige, arc-en-ciel, saut de synchro).
- **Pièges à ne pas compter comme coupures** : un panoramique, un zoom, une lampe qu'on allume
  (lumière qui change, même lieu), un flash d'appareil photo (une seule image), la balance des
  blancs du caméscope qui dérive doucement, un fondu au noir.
- Film d'essai réaliste (scènes de `tests/test_couleur_film.py` : pièce, jardin, neige, grain et
  mollesse de VHS) avec 6 vraies coupures et tous ces pièges. Attendu : les 6, à une image près,
  et aucune autre. Jamais une mire seule.
- Lecture rapide : un film d'une heure doit être parcouru en moins de 2 minutes sur ta machine
  (image réduite, `-skip_frame` ou `select`, dis la méthode).

## D : corriger chaque scène séparément

La correction est aujourd'hui la même pour tout le film. Une cassette mélange l'intérieur sous la
lampe et le dehors : un seul réglage est un compromis. **L'ancienne version (`scenes.py`,
`ACTIF = False`) a été coupée** pour trois défauts, à ne pas refaire :
1. de fausses coupures sur de vraies images (C règle ce point) ;
2. chaque coupure traitée comme franche ;
3. une correction par scène en tout ou rien : **la couleur sautait** au milieu d'un plan, et en fin
   de film chez l'utilisateur.

**Choix faits** :
- Les coupures viennent de C. Entre deux coupures : **une seule correction, constante** (dominante,
  lumière, saturation), mesurée sur plusieurs images de la scène avec les mêmes estimateurs que le
  film entier (`probe._gris_probable`, `niveaux_des_moments`, `SATHIGH`). Elle ne change **qu'à
  une coupure**.
- Une scène de moins de 2 s prend la correction de sa voisine. Deux scènes voisines presque
  pareilles gardent la même correction (pas de changement inutile).
- Chaque correction de scène reste dans les plafonds actuels (`safe_gains`, `safe_levels`, +2 crans).
  Coupures peu sûres (confiance faible) : la correction du film entier, comme aujourd'hui.
- Le temps est celui de la source (`origine`), y compris pour un aperçu, une reprise ou un
  passage gardé : un extrait pris au milieu d'une scène a la correction de cette scène.
- `ACTIF` reste `False` par défaut : **Claude l'allumera après l'essai sur les vraies cassettes**.
  Tes tests l'allument eux-mêmes.
- Mesure : la couleur moyenne image par image ne saute jamais à l'intérieur d'une scène (au plus
  2 niveaux d'une image à la suivante) ; aux coupures, la correction change en une image ; l'aperçu
  et le film donnent la même correction au même instant.

## E : derniers défauts du son et des arrêts

Mesure d'abord chaque défaut sur la base actuelle : certains ont pu changer.
1. **A1** (n°20) : les passages enlevés retardaient le son d'environ 3 ms par raccord (12 coupes :
   dernier bip 54 ms trop tard). À corriger s'il dépasse encore 10 ms au dernier bip.
2. **Avance d'atempo** : avec une dérive réglée, le son arrive 15 à 20 ms trop tôt, dans l'aperçu
   comme dans le film (mesuré par Claude). Mesure la constante d'atempo et compense-la. **Piège** :
   un `adelay` placé après le gain dynamique puis recalé perd 2 048 échantillons (`56ca19a`) ; mets
   toute compensation en tête de chaîne, sur un son lu sans saut.
3. **E3** : « Arrêter » pendant la séparation en films efface les films déjà écrits de cette
   séparation ; sinon, le message dit exactement ce qui reste. Jamais « Votre film n'a pas été
   modifié » si un fichier a été écrit.
4. **D2** : type de disque inconnu et film estimé à plus de 4 Go : un **avertissement**, jamais un
   refus (un disque réseau NTFS est courant).
5. **D1** : sous Windows, FFmpeg meurt avec le logiciel (« Job Object » avec
   `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, en `ctypes`, aucune dépendance). Sous Linux, rien ne change.
   Le test D1 de la n°20 marche maintenant (`-re`, `d=30`) : retire son `xfail` seulement s'il passe
   sous Windows. Sinon écris « non lancé (Windows) ».

Un test sonore change de chaîne de filtres : les assertions exactes de `tests/test_son.py` vérifient
la nouvelle chaîne, avec la raison dans le commit.

## F (si les crédits le permettent) : recherche d'une petite IA de couleurs

Rapport seulement, aucun code. Candidats : modèles qui calculent une table de couleurs (3D LUT) par
image, ou une balance des blancs apprise. Pour chacun : licence du code **et des poids** (elle doit
permettre de les distribuer dans un logiciel gratuit), taille, export ONNX existant ou possible,
vitesse sur processeur avec onnxruntime pour une image 720 × 576, et un essai sur les scènes
réalistes de `tests/test_couleur_film.py` (images avant et après dans le rapport, pas dans le
dépôt). Conclusion : utilisable ou non, et pourquoi.

## Tests

- Chaque agent lance seulement ses fichiers, plus : **A** `test_lumiere.py`, `test_couleurs_pales.py`,
  `test_plafonds.py`, `test_pipeline.py` ; **B** `test_pipeline.py`, `test_chroma.py`,
  `test_couleur_film.py` ; **C** rien d'autre ; **D** `test_scenes.py`, `test_reprise.py`,
  `test_calage_apercu_export.py`, `test_couleur_film.py` ; **E** `test_son.py`, `test_montage.py`,
  `test_partage.py`, `test_partage_gui.py`, `test_calage_apercu_export.py`, `test_ia_apercu.py`.
  Pas la suite complète : Claude la lance avant la fusion.
- Pour juger la couleur : **jamais une mire seule** (la mire `testsrc2` trompe les estimateurs).
- Disque : les tests de film long demandent environ 4 Go libres.
- Bac à sable sans FFmpeg ou PySide6 : écris quand même, marque « non lancé ». Claude mesure.

## Règles

- Chaque commit poussé tout de suite, avec `[skip ci]` à la fin du titre. Un point par commit.
- Aucune nouvelle dépendance Python. Aucun test existant affaibli ; un texte d'écran changé :
  l'assertion vérifie le nouveau texte.
- Fenêtre tenue à 1280 × 641 (100, 125, 150 %) : `tests/test_ecran_unique.py` si tu touches à l'écran.
- Jamais de vidéo de famille ni de binaire dans le dépôt.
- Ni fusion dans `ccr-5856e8d6-8xt8uh`, ni pull request. L'utilisateur dira « fusionner ».
- Rapport du chef : `partage-grok/RAPPORT-N22-POUR-CLAUDE.md` sur `grok/n22-integration`. Pour
  chaque point : commit, mesure (avant / après, méthode, précision), test vert ou « non lancé », et
  ce qui reste.
