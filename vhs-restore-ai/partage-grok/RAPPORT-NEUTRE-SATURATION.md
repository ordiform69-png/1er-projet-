# Rapport : les images tiraient sur le jaune-vert (gris neutre décalé par la saturation)

Branche `grok/neutre-saturation`, depuis `origin/ccr-5856e8d6-8xt8uh` (02de14f). Aucune fusion, aucune PR.
Autorisation du propriétaire : `pipeline.py` modifié pour cette seule correction.

## Cause
- `pipeline._filtres_eq` (lutyuv) appliquait la saturation à U et V avec la droite de la **luminance**
  (`val*ci/4096 + (bi-0.5)*1023/255`, `_expr_lineaire`). Son pivot n'est pas le gris neutre :
  un gris U = V = 128 sortait à ≈ 126,5 (−1,5 niveau sur U **et** sur V), donc moins de bleu et moins de rouge : vert-jaune.
- Dès que la saturation n'est pas 1 : profils « Bien nettoyé, naturel » (1,08) et « Nettoyage au plus fort » (1,12),
  et tout cran « Plus pâles ». Le `eq` d'origine (U = V = 127) avait déjà ce défaut, copié « à 1/255 près » (commit 387ce99).
- Aggravant : les crans « Plus vives » (conseil `couleurs_auto` posé d'office sur une cassette pâlie) amplifient l'écart (+0,8 par cran).
- L'aperçu avant-après et le film utilisent la même chaîne : même défaut des deux côtés.

## Correctif (1 point, `pipeline.py`)
- Nouveau `_expr_chroma(saturation)` : `(val-512)*(ci/4096)+512` (10 bits, neutre 512 ; lutyuv borne à la plage). Même coefficient entier qu'avant.
- Luminance inchangée. Vibrance, `huesaturation`, ordre et nombre des filtres inchangés.

## Commits (tous poussés, [skip ci])
| Commit | Contenu |
|---|---|
| 65d4a98 | `pipeline.py` : saturation autour de 512 ; chaînes exactes mises à jour dans test_lumiere, test_vibrance, test_sources (`test_video_pipeline_unchanged`) |
| aec1555 | test_precision : référence 8 bits = contraste d'eq + saturation exacte autour de 128 (renforcement, mêmes tolérances) |
| fe6375c | nouveau `tests/test_neutre.py` (43 cas) |
| (ce rapport) | `partage-grok/RAPPORT-NEUTRE-SATURATION.md` |

## Tests (timeout 900 chacun, pas la suite complète ; moteur : FFmpeg 7.1.5)
| Fichier | Résultat |
|---|---|
| test_precision | 5 passés |
| test_vibrance | 10 passés |
| test_neutre (nouveau) | 43 passés ; **35 échouent** sur la base 02de14f (vérifié) |
| test_lumiere | 10 passés |
| test_couleurs_pales | 12 passés |
| test_pipeline | 19 passés |
| test_couleur_film | 7 passés |
| test_chroma | 1 passé |
| test_plafonds | 2 passés |
| test_sources::test_video_pipeline_unchanged (hors liste, 1 seul test) | passé |

- `test_temps_au_plus_25_pourcent` (test_precision) est instable par nature (temps) : échec constaté 1 fois sur 2 sur la **base** aussi (0,59 s contre 0,77 s), passe sur la branche.
- Le reste de test_sources et la suite complète : non lancés.

## Mesures avant / après
Gris neutre (U = V = 128) par la vraie chaîne `filter_chain`, FFmpeg 7.1.5.

**A. test_neutre : écart U (= V) en niveaux 8 bits, rampe de gris, avant → après (tolérance 0,6)**
| Profil | 0 cran | Vives +1 / +2 / +3 | Pâles −1 / −2 / −3 |
|---|---|---|---|
| Nettoyage léger | 0 → 0 | 0 → 0 | −1,0 / −1,25 / −0,5 → 0 |
| Bien nettoyé, naturel | −1,75 → 0 | −2,0 / −2,0 / −2,25 → 0 | −1,0 / −1,75 / −1,0 → 0 |
| Nettoyage au plus fort | −1,25 → 0 | −1,5 / −1,75 / −2,0 → 0 | −1,5 / −0,75 / −0,75 → 0 |

Écart « G − (R+B)/2 » correspondant, avant → après : Bien nettoyé +4,75 (0 cran), +5,5 à +6,4 (Vives), +2,5 à +4,75 (Pâles) → **0,00** partout.
(Rampe claire et film sombre à faible contraste : mêmes valeurs ; aucune mesure après ne dépasse 0,00 sur ces clips sans bruit.)

**B. Film sombre synthétique bruité en couleur (moyenne RVB ≈ 57), écart « G − (R+B)/2 », avant → après**
| Profil | 0 | +1 | +2 | +3 | −1 | −2 | −3 |
|---|---|---|---|---|---|---|---|
| Nettoyage léger | 0,0 → 0,0 | 0,1 → 0,1 | 0,0 → 0,0 | 0,0 → 0,0 | 2,9 → 0,4 | 3,9 → 0,4 | 1,9 → 0,5 |
| Bien nettoyé, naturel | 4,8 → 0,8 | 5,6 → 0,8 | 6,3 → 0,9 | 7,2 → 0,9 | 3,4 → 0,8 | 5,0 → 0,8 | 3,6 → 0,8 |
| Nettoyage au plus fort | 4,4 → 0,8 | 5,2 → 0,9 | 5,8 → 0,9 | 6,5 → 0,9 | 4,9 → 0,8 | 2,4 → 0,8 | 2,8 → 0,8 |

- Reste ≤ 0,9 niveau (sur 255) sur ce clip bruité : vient de la netteté `cas` et du débruiteur sur du bruit de couleur (sans bruit : 0,00).
- **Vibrance seule ne décale pas un gris neutre** (0,00 mesuré, 0 à 3 crans, sans bruit) : pas de correction dans `filtres_vibrance`. Elle amplifiait seulement l'écart venu de lutyuv.

## Points ouverts
1. **Aperçu instantané et photos** : corrigé ensuite (voir plus bas). `eq` natif envoyait U = V = 128 vers 127.
2. **`cast_gains`** (`probe.py:565`) : bornes 0,85 à 1,18 par canal. Une dominante mesurée bleu-violet (ex. 125 ; 118 ; 140) donne des gains (1,02 ; 1,08 ; 0,91), donc un tirage jaune-vert. C'est le rôle de la balance : ramener les trois moyennes vers le même niveau, pas un pivot faux. Neutre bruité : gains à ±0,004 près (pas de biais). Sur une vraie cassette : **non lancé**. Non modifié.
3. **FFmpeg 9.1 (gyan.dev, Windows)** : **non lancé** (essais sous FFmpeg 7.0.2-static pour l'aperçu et les photos, 7.1.5 Debian pour le film).
4. **Vrai film du père** : **non lancé**. Tout est mesuré sur clips synthétiques ; à confirmer à l'œil sur ses films sombres.
5. Une cassette déjà passée avec l'ancien code garde son défaut : il faut la restaurer de nouveau.

## Suite : aperçu et photos (eq 8 bits)

Autorisation du propriétaire : `lumiere.py` et `photo.py` (et le petit relais `pipeline.filtres_saturation_8`, pour ne pas dupliquer la formule).

`lumiere.filtres_utilisateur` (« Plus pâles » de l'aperçu instantané) et `photo.py` utilisaient encore le `eq` natif. Un gris U = V = 128 sortait à 127 (moins de bleu et moins de rouge) dès que la saturation n'était pas 1.

**Correctif** (`aa4f734`) : la saturation 8 bits passe par `pipeline.filtres_saturation_8` / `expr_chroma_8` : `(val-128)*(ci/4096)+128` (même coefficient entier qu'`eq`). Contraste et lumière restent dans `eq` avec `saturation=1` (qui ne décale pas U ni V). L'aperçu « Plus vives » continue de passer par `filtres_vibrance` (inchangé). Les photos gardent le facteur de saturation (pas la vibrance du film) : c'était déjà le cas avant.

### Mesures avant / après (rampe de gris, FFmpeg 7.1.5)

Écarts U, V (neutre 128) et « G − (R+B)/2 », en niveaux 8 bits. Avant = même chaîne avec l'ancien `eq` saturé.

**Aperçu instantané** (`lumiere.filtres_utilisateur`, lumière +1, contraste −1) :

| Crans | Avant (eq) | Après |
|---|---|---|
| Plus pâles −3, −2, −1 | U = V = −1,00 ; vert +3,01 | 0,00 |
| 0 cran, Plus vives +1 à +3 | 0,00 | 0,00 |

Sans lumière ni contraste : même chose (« Plus pâles » −1,00 / +3,00 → 0,00 ; « Plus vives » déjà 0,00, car vibrance seule et pas d'`eq`).

**Photos** (`photo.photo_chain`, lumière +1), les 3 profils :

| Profil | Crans | Avant (eq) | Après |
|---|---|---|---|
| Nettoyage léger | Plus pâles −3 à −1 et Plus vives +1 à +3 | U = V = −1,00 ; vert +3,00 | 0,00 |
| Bien nettoyé, naturel | idem | U = V = −1,00 ; vert +3,00 | 0,00 |
| Nettoyage au plus fort | idem | U = V = −1,00 ; vert +3,03 | 0,00 |
| Les 3 profils | 0 cran (lumière +1 seulement) | 0,00 | 0,00 |

Sur les photos, « Plus vives » passait aussi par `eq` (facteur 1,12 par cran) : le biais y était présent, contrairement à l'aperçu film.

**Aperçu contre export** (film, rampe de gris, profils Nettoyage léger et Bien nettoyé, naturel, −3 à +3 crans) : les deux restent à 0,00 (dU = 0, dvert = 0). Un gris reste donc le même des deux côtés. Non mesuré : l'identité pixel à pixel sur une image déjà colorée (8 bits contre 10 bits ; photos : facteur de saturation contre vibrance de l'aperçu).

### Tests (timeout 900 chacun, pas la suite complète ; FFmpeg 7.1.5)

`test_neutre` étendu (`578b704`) : aperçu (avec et sans lumière / contraste) et photos (3 profils), 1 à 3 crans « Plus vives » et « Plus pâles ». 67 cas, tous passés.

| Fichier | Résultat |
|---|---|
| test_neutre | 67 passés |
| test_lumiere | 10 passés |
| test_precision | 5 passés |
| test_vibrance | 10 passés |
| test_couleurs_pales | 12 passés |
| test_pipeline | 19 passés |
| test_photo | 9 passés |
| test_sources::test_video_pipeline_unchanged | 1 passé |

La base `origin/ccr-5856e8d6-8xt8uh` était déjà à `b2b463d` au moment de cette suite (correctif aperçu/photos déjà inclus, plus un commit hors sujet sur les tests Windows). Aucune fusion ni PR de notre part. Comparaison des nouveaux cas `test_neutre` : ils portent sur le correctif `aa4f734` (un gris reste neutre) ; non relancés en échec volontaire sur `09af216`.

### Commits de cette suite
| Commit | Contenu |
|---|---|
| aa4f734 | `lumiere.py`, `photo.py`, `pipeline.filtres_saturation_8` ; chaînes exactes dans test_lumiere et test_vibrance ; premiers cas aperçu/photo dans test_neutre |
| 159de15 | Première mention dans ce rapport |
| 578b704 | test_neutre étendu aux 3 profils photo et à tous les crans |
| (ce complément) | Mesures complètes et table des tests |

## Points encore ouverts
1. ~~Aperçu instantané et photos~~ : corrigé (ci-dessus).
2. **`cast_gains`** (`probe.py:565`) : inchangé. Voir plus haut. Sur une vraie cassette : **non lancé**.
3. **FFmpeg 9.1 (gyan.dev, Windows)** : **non lancé** (mesures sous FFmpeg 7.1.5 Debian).
4. **Vrai film ou vraie photo du père** : **non lancé**.
5. Une cassette ou une photo déjà passée avec l'ancien code garde son défaut : il faut la restaurer de nouveau.
6. **Photos, « Plus vives »** : l'export photo garde le facteur de saturation (1,12 par cran, maintenant autour de 128) ; l'aperçu instantané d'une photo applique `filtres_utilisateur`, donc la vibrance du film. C'était déjà ainsi depuis la n°22 A. Un gris reste neutre des deux côtés ; l'identité des couleurs vives aperçu/export photo n'a pas été mesurée. Non modifié (hors du pivot du gris).
