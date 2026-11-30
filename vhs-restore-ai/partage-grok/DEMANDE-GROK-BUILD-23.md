# Demande n°23 : corriger chaque scène séparément (pour le chef des bots)

**À NE PAS LANCER MAINTENANT.** Claude la lancera quand :
1. la n°22 (couleurs vives, couleurs nettes, son) sera fusionnée ;
2. l'utilisateur aura donné ses chiffres sur ses vraies cassettes (indice de couleur, clics
   « Plus vives ») ;
3. Claude aura de quoi vérifier une correction par scène sur ces cassettes.

Elle sera alors mise à jour (base, commit, constats nouveaux) avant d'être transmise.

## Pourquoi

Une cassette de caméscope mélange l'intérieur sous la lampe et le dehors en plein jour. Une seule
correction pour tout le film (aujourd'hui) ne peut pas être juste partout. **L'ancienne correction
par scène (`scenes.py`, `ACTIF = False`) a été coupée** pour trois défauts à ne pas refaire :
1. de fausses coupures sur de vraies images ;
2. chaque coupure traitée comme franche ;
3. une correction en tout ou rien : **la couleur sautait** au milieu d'un plan, et en fin de film
   chez l'utilisateur.

| Agent | Branche | Objectif | Fichiers |
|---|---|---|---|
| C | `grok/n23-c-coupures` | Trouver les vraies coupures du caméscope, et rien d'autre | `vhs_restore/coupures.py` (nouveau) ; `tests/test_coupures.py` |
| D | `grok/n23-d-scenes` | Une correction juste par scène, sans aucun saut au milieu d'un plan | `scenes.py` ; `pipeline.py` : l'appel à `scenes.filtres` seulement ; `tests/test_scenes_v2.py` |
| F (si crédits) | `grok/n23-f-recherche-ia` | Recherche : une petite IA de couleurs utilisable ? | `partage-grok/RAPPORT-N23-F-IA-COULEURS.md` seulement, aucun code |
| Chef | `grok/n23-integration` | Assembler C puis D | rapport `partage-grok/RAPPORT-N23-POUR-CLAUDE.md` |

## C : les vraies coupures du caméscope

**Signature, à pousser dans le premier commit** (D en dépend) :
`trouver(info, tools, *, cancel=None, progress=None) -> list[Coupure]`, avec
`Coupure(temps: float, confiance: float)`, le temps en secondes de la source.

Indices possibles : `scdet` de FFmpeg, différence d'histogramme de couleur, signature d'une reprise
d'enregistrement VHS (une à trois images de neige, d'arc-en-ciel ou de saut de synchro).

**Objectifs chiffrés** (film réaliste : 6 vraies coupures, plus ces pièges : un panoramique, un
zoom, une lampe qu'on allume, un flash d'une image, la balance des blancs qui dérive doucement, un
fondu au noir) :

| Mesure | Objectif |
|---|---|
| Vraies coupures trouvées | les 6, à une image près |
| Fausses coupures | aucune |
| Durée pour un film d'une heure | moins de 2 minutes (image réduite ; dis la méthode) |

## D : une correction juste par scène

**Méthode imposée** :
- Les coupures viennent de C. Entre deux coupures : **une seule correction, constante**
  (dominante, lumière, saturation), mesurée sur plusieurs images de la scène avec les estimateurs
  du film entier (`probe._gris_probable`, `niveaux_des_moments`, `SATHIGH`). Elle ne change **qu'à
  une coupure**.
- Une scène de moins de 2 s prend la correction de sa voisine. Deux scènes voisines presque
  pareilles gardent la même correction.
- Plafonds actuels pour chaque scène (`safe_gains`, `safe_levels`, +2 crans). Coupures peu sûres :
  la correction du film entier, comme aujourd'hui.
- Le temps est celui de la source (`origine`), y compris pour un aperçu, une reprise ou un passage
  gardé.
- `ACTIF` reste `False` par défaut : Claude l'allumera après l'essai sur les vraies cassettes. Les
  tests l'allument eux-mêmes.

**Objectifs chiffrés** :

| Mesure | Objectif |
|---|---|
| Couleur moyenne d'une image à la suivante, à l'intérieur d'une scène | 2 niveaux au plus |
| Changement de correction à une coupure | en une image |
| Aperçu et film, même instant | même correction, à 3 niveaux près |
| Film « intérieur sous la lampe puis dehors » | chaque scène plus proche du neutre qu'avec la correction unique |

## F : recherche d'une petite IA de couleurs

Rapport seulement, aucun code. Candidats : modèles qui calculent une table de couleurs (3D LUT)
par image, ou une balance des blancs apprise. Pour chacun : licence du code **et des poids** (elle
doit permettre de les distribuer dans un logiciel gratuit), taille, export ONNX existant ou
possible, vitesse sur processeur avec onnxruntime en 720 × 576, essai sur les scènes de
`tests/test_couleur_film.py`. Conclusion : utilisable ou non, et pourquoi.

## Règles

Celles de la n°22 : un commit par point, poussé tout de suite avec `[skip ci]` ; seulement les
tests cités (plus `test_scenes.py`, `test_reprise.py`, `test_calage_apercu_export.py`,
`test_couleur_film.py` pour D) ; jamais une mire seule pour juger la couleur ; aucune dépendance
nouvelle ; aucun test affaibli ; ni fusion ni pull request ; « non lancé » avec la raison.
