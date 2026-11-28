# Rapport — couleurs pâlies proposées par l'analyse

Branche `gpt/couleurs-pales`, à partir de `c9730ea` (`origin/ccr-5856e8d6-8xt8uh`).

Tête des changements de code : `61dc4612f91477eb7fadf0d46e9a8020a2d7af39`.
Le rapport lui-même est `403792885d7f792f5bc0e4a70c696d5706ed4f2c`. Le commit qui suit ne fait qu'inscrire ces deux hash dans ce fichier : c'est la tête de la branche.

Quand la cassette a pâli, l'analyse propose d'elle-même des couleurs ravivées, comme elle le fait déjà pour la dominante. Le conseil s'ajoute aux clics « Plus vives » et « Plus pâles ». Il ne les remplace pas. La case « Corriger aussi ces défauts, avec prudence » décochée : aucun effet.

## Commits

| Hash | Titre |
|---|---|
| `34f5455512b0e11c028d9feba7291243c5f643f6` | Couleurs pâlies : mesurer SATAVG et SATHIGH sur les 24 moments du film [skip ci] |
| `498329afd77cf0318dce120f1388e8864f0a5389` | Couleurs pâlies : une cassette pâlie n'est pas une scène pâle [skip ci] |
| `e18d5b0e4c635ee1ae6f21060cac002b306da89f` | Couleurs pâlies : le conseil s'ajoute aux clics, plafond à +3 crans [skip ci] |
| `65ab85e478fdd33c3dc1db5e6c21037038451081` | Couleurs pâlies : au plus deux crans, rien en noir et blanc [skip ci] |
| `e8218c56fff0a663251235af28285dbe1cb1a67e` | Couleurs pâlies : le dire dans les conseils et le résumé [skip ci] |
| `3b44e3285f7e416c43490aa7ae470e89d9a8e09b` | Couleurs pâlies : seuils nommés et commentés en tête de fichier [skip ci] |
| `61dc4612f91477eb7fadf0d46e9a8020a2d7af39` | Couleurs pâlies : la même saturation à l'écran et dans le film [skip ci] |
| `403792885d7f792f5bc0e4a70c696d5706ed4f2c` | Rapport : couleurs pâlies proposées par l'analyse [skip ci] |

Le commit sur la saturation à l'écran est le dernier : il a été poussé juste après celui des seuils. Rien n'est fusionné. Aucune pull request.

## Ce qui a été fait

La saturation est lue pendant les 24 moments déjà utilisés pour la dominante (`SATAVG` et `SATHIGH` dans `_lire_moment`). Pas de lecture en plus. Un film d'une minute ou moins garde la mesure d'un seul moment.

Un moment est pâle si `SATHIGH` (90e centile, les pixels les plus colorés) est sous 22. On ne propose un réglage que si la majorité des moments est pâle. La moitié exacte ne suffit pas. La neige et le ciel gris, avec un vêtement encore vif, restent au-dessus : rien.

Le conseil est le champ `couleurs_auto`, ajouté aux clics dans `reglages_image`. Plafond total : +3 crans. Un cran = +12 % (`PAS_COULEURS`). Au plus +2 crans proposés. Rien pour un noir et blanc, rien pour une photo.

Phrase, dans la liste des conseils et dans le résumé de l'assistant : « Les couleurs de la cassette ont pâli : elles seront ravivées. » Pas de pourcentage.

L'image de « Lumière et couleurs » applique les clics et le conseil en un seul facteur, le même que le film. La base de cette image est filmée sans ces crans.

Les seuils sont en tête de `vhs_restore/probe.py` : `SEUIL_MOMENT_PALE`, `SATHIGH_UN_CRAN`, `SATHIGH_NOIR_ET_BLANC`, `CRANS_COULEURS_MAX`, `CRANS_COULEURS_COURT`.

## Mesures

Scènes de `tests/test_couleur_film.py` (pièce, jardin, grain et mollesse de VHS), plus une neige et un ciel gris avec un vêtement coloré. Jamais une mire seule. `SATHIGH` est stable d'une image à l'autre (pièce : 25 partout, jardin : 40).

La cible est la pièce non délavée (25), la plus terne des scènes saines. On ne pousse pas vers le jardin (40).

« Après » ci-dessous : le seul facteur des crans (`× 1,12` ou `× 1,24`), sans le +8 % du profil « Bien nettoyé, naturel ».

| Cas | SATAVG | SATHIGH | Crans | SATHIGH après | SATAVG après |
|---|---:|---:|---:|---:|---:|
| Pièce | 10,73 | 25 | 0 | 25 | 10,73 |
| Jardin | 32,04 | 40 | 0 | 40 | 32,04 |
| Pièce, `eq=saturation=0.55` | 6,23 | 13 | +2 | 17 | 8,41 |
| Pièce, `eq=saturation=0.70` | 7,73 | 17 | +1 | 19 | 9,36 |
| Jardin, `eq=saturation=0.55` | 18,36 | 23 | 0 | 23 | 18,36 |
| Jardin, `eq=saturation=0.70` | 23,03 | 29 | 0 | 29 | 23,03 |
| Neige, veste rouge | 10,74 | 51 | 0 | 51 | 10,74 |
| Ciel gris, manteau rouge | 8,26 | 34 | 0 | 34 | 8,26 |
| Noir et blanc | 0 | 0 | 0 | 0 | 0 |

Le jardin délavé ne reçoit rien : à 23 et 29, ses pixels les plus colorés sont encore au niveau d'une pièce saine (25), ou au-dessus. Deux crans sur le jardin × 0,55 monteraient à environ 28, au-delà de la pièce qui sert de cible. Le tableau de la demande indiquait +2 puis +1 « ou ton calcul, justifié » : c'est ce calcul.

Film moitié délavé (pièce × 0,55 pendant 45 s, pièce saine pendant 45 s) : 12 moments pâles sur 24. Pas une majorité. Rien. La demande acceptait « rien, ou +1 au plus ».

Film d'une minute ou moins, pièce × 0,55 : `SATHIGH` 13, un seul cran (la prudence). Pièce × 0,70 sur un seul moment : rien, ce peut être une scène.

Deux clics « Plus vives » et deux crans de conseil : 3 crans au total, jamais 4. Facteur `1 + 0,12 × 3 = 1,36`, multiplié par la saturation du profil.

Aplat couleur peau `0xd2a082`, avant et après deux crans : RVB (209, 159, 128), teinte 23,0° ; après, (217, 157, 116), teinte 24,4°. Écart 1,4°. La teinte reste celle de la peau.

« Lumière et couleurs », l'avant / après et le film, jardin, profil « Bien nettoyé, naturel », 2 clics « Plus vives » et 2 crans de conseil (3 au total). Moyenne de saturation (`SATAVG`), même taille d'affichage :

| Sortie | SATAVG |
|---|---:|
| Image de « Lumière et couleurs » (moitié après) | 49,86 |
| Film exporté | 48,69 |
| Avant / après (moitié restaurée) | 48,63 |

Écarts : 1,16, 0,06 et 1,22. Tous ≤ 3.

Sur une pièce × 0,55 de 4 s (donc le cran prudent, +1), profil « Bien nettoyé, naturel » : `SATAVG` 6,23 avant, 9,90 dans le film exporté. Ce 9,90 comprend aussi le +8 % du profil et le débruitage, pas seulement le cran.

## Tests

Chaque fichier avec `timeout 900`, `QT_QPA_PLATFORM=offscreen`, pytest 9.2.0, Python 3.12, PySide6 6.12.0, FFmpeg 6.1.1. Linux, hors écran. Aucun échec.

| Fichier | Résultat | Durée |
|---|---|---|
| `tests/test_couleurs_pales.py` | 11 réussis | 127 s |
| `tests/test_couleur_film.py` | 7 réussis | 62 s |
| `tests/test_conseils.py` | 6 réussis | 5,5 s |
| `tests/test_dominante.py` | 1 réussi | 3,0 s |
| `tests/test_plafonds.py` | 2 réussis | 2,0 s |
| `tests/test_lumiere.py` | 10 réussis | 14 s |
| `tests/test_assistant.py` | 13 réussis | 72 s |
| `tests/test_probe.py` | 12 réussis | 8,9 s |
| `tests/test_ecran_unique.py` | 9 réussis | 12 s |

`tests/test_couleur_film.py` : une ligne d'affectation lit désormais les valeurs en plus renvoyées par `_lire_moment`. L'assertion sur les noirs et les blancs est inchangée.

La suite complète : non lancé. La demande la réserve à Claude avant la fusion.

Sur `c9730ea`, le nouveau fichier ne se collecte pas :

```
ImportError: cannot import name 'cassette_palie' from 'vhs_restore.probe'
1 error in 0.10s
```

Avant le champ séparé, le test du plafond échoue ainsi :

```
TypeError: Settings.__init__() got an unexpected keyword argument 'couleurs_auto'
FAILED tests/test_couleurs_pales.py::test_le_conseil_s_ajoute_aux_clics_sans_les_remplacer
```

Avant la mesure sur les moments :

```
ImportError: cannot import name 'saturations_des_moments' from 'vhs_restore.probe'
```

Fenêtre 1280 × 641. `tests/test_assistant.py` et `tests/test_ecran_unique.py` tiennent à 100, 125 et 150 %, sans défilement horizontal. Avec la phrase affichée (résumé et réglages libres), même contrôle hors écran : 1280 × 641, défilement horizontal à 0 aux trois tailles. Défilement vertical de la zone de l'assistant : 0 dans ce contrôle. Le parcours complet de `test_assistant.py` utilise sa cassette de test, qui n'est pas une cassette pâlie : la phrase n'y apparaît pas.

## Encore ouvert

- Les seuils sont ceux des scènes synthétiques. Ils sont en tête de `probe.py` pour être réglés sur les vraies cassettes. Non testé sur une cassette de la famille : aucune vidéo de famille n'entre dans le dépôt.
- Windows réel : non testé. Les contrôles de fenêtre sont hors écran, sous Linux.
- Le jardin délavé ne reçoit pas les +2 / +1 du tableau indicatif. Voir la justification plus haut.
- La moitié exacte du film : rien, pas +1.
- La teinte de la peau est celle d'un aplat, pas d'un visage filmé.
- Le +8 % du profil « Bien nettoyé, naturel » s'ajoute aux crans, comme avant. Il n'entre pas dans le plafond de 3 crans.
- Suite complète : non lancé.
