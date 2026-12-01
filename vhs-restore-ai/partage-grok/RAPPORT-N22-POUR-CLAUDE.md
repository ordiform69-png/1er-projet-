# Rapport n°22 (A + B) pour Claude

| Point | État |
|---|---|
| Branche | `grok/n22-integration` (tête finale : voir la fin du rapport) |
| Base | `ccr-5856e8d6-8xt8uh` à `d38e33f` |
| E | déjà fusionné par Claude (`aecc196`, puis `d38e33f`), non réintégré ici |
| A (`grok/n22-a-vibrance`, `b556d4d`) | **accepté par Claude** : écart sur la peau accepté, temps +20 à +27 % accepté pour l'instant |
| B (`grok/n22-b-couleur-nette`, `23326bb`) | **à trancher** (6 points, voir section 6) |
| Fusion dans la base / PR | aucune / aucune. Claude ne fusionne que si le propriétaire écrit « fusionner » |
| Mesures avant / après de A et B | rapportées par les agents A et B, **non refaites par le Chef**. Le Chef n'a refait que les tests et la mesure A+B (section 4) |

## 1. Commits de la branche

| Commit | Contenu |
|---|---|
| `e7f577f` | fusion `--no-ff` de A (7f74fdc, 48353e5, 08754a5, b556d4d) |
| `baaf0b2` | fusion `--no-ff` de B (30d78b8, cf37655, 5c0158b, 23326bb) |
| `ac4c6aa` | test_vibrance : assertions exactes sur la chaîne combinée A+B (raison dans le message) |
| `dbaf86c` | ce rapport |
| dernier commit | inscription de la tête ci-dessous (ne change que ce fichier) |

## 2. Conflits

| Fichier | Conflit git | Règlement |
|---|---|---|
| `pipeline.py` | aucun : A dans `_filtres_eq`, `reglages_image`, ajouts à côté ; B dans `pre_filters` après `hqdn3d` | les deux gardés tels quels (diff de chaque fusion = diff de la branche, vérifié ligne à ligne) |
| `profiles.py`, `lumiere.py`, tests de A et B | aucun | gardés tels quels |
| Code de E dans la base (`_atempo_chain`, `check_fat32`, `_export_morceaux`, `partage.py`, `tools.py`, `gui.py`…) | aucun | intact : A+B ne touchent que `pipeline.py`, `lumiere.py`, `profiles.py` et 5 tests |
| `estimation.py` | — | non touché |
| Chaîne combinée | sémantique : `test_vibrance::test_plus_pales_et_zero_cran_inchanges` comparait la chaîne à 0 cran à la liste d'avant B (1 échec) | `ac4c6aa` : la liste exacte contient le maillon guided de B en entier ; `test_plus_vives…` vérifie en plus l'ordre à 2 crans : `hqdn3d`, maillon guided (B), `lutyuv`, bloc vibrance (A). Rien retiré ni relâché |
| Étiquettes du graphe | `cn*` (B) et `n22vib*` (A) | distinctes : la chaîne passe aussi en `-filter_complex` (section 4) |

## 3. Tests après assemblage (Chef, Linux, FFmpeg 7.1.5, `timeout 900`, un fichier à la fois, 1er déc. 2026 vers 14 h 05-14 h 15, heure de Paris ; 84 Go libres)

| Fichier | Résultat | Remarque |
|---|---|---|
| test_vibrance.py | 10 passés | 1 échec sur `baaf0b2` (chaîne exacte d'avant B), corrigé par `ac4c6aa` |
| test_couleur_nette.py | 7 passés | |
| test_lumiere.py | 10 passés | |
| test_couleurs_pales.py | 12 passés | |
| test_plafonds.py | 2 passés | |
| test_pipeline.py | 19 passés | |
| test_chroma.py | 1 passé | |
| test_couleur_film.py | 7 passés | |
| test_sources.py | 14 passés | |
| test_precision.py | 3 passés, **2 échecs attendus (B)** | `test_image_ordinaire_moyennes_a_un_255_pres` : [0,28 ; 1,10 ; 0,84] > 1,0 (mêmes valeurs que B seul) ; `test_temps_au_plus_25_pourcent` : 1,19 s pour une limite de 0,81 s. Non corrigés |
| test_son.py | 7 passés | E intact |
| test_son_n22.py | 13 passés, 1 ignoré (Windows), **2 échecs instables, hors A+B** | `test_arreter_au_troisieme_film…` et `test_arreter_dit_exactement…` : « DID NOT RAISE Cancelled ». Ils échouent aussi sur la base `d38e33f` et sur `c19c349` (E seul), 1 à 2 fois sur 3. La séparation est une copie sans filtre d'image : course entre « Arrêter » au film 3 et la fin du film. À voir avec E |
| test_ecran_unique, suite complète, Windows / FFmpeg 9.1 gyan.dev | non lancé | hors consigne |

## 4. Mesure A+B ensemble (Chef)

Scène PIECE de `tests/test_couleur_film.py`, mise en 720×576, couleur floutée façon VHS (gblur sigma 4 sur U et V), Bien nettoyé, 8 images ; Y, U, V moyens par aplat (marge 14 px). Précision environ 0,1 niveau.

| Aplat | Saturation 0 → 2 crans, A+B | Même chose sans le maillon de B | Teinte à 2 crans | Écart A+B / sans B (U, V) |
|---|---|---|---|---|
| sol terne | 14,03 → 17,47 (+24,5 %) | +24,5 % | +0,01° | +0,1 / −0,1 |
| bleu vif | +27,1 % | +26,9 % | +0,14° | −0,4 / +0,2 |
| peau | 33,64 → 36,85 (+9,5 %, 0,39× le terne) | +9,4 % | −0,01° | +0,1 / −0,2 |
| vert | +25,0 % | +24,8 % | +0,04° | +0,4 / +0,8 |
| gris, blanc, mur | +31 à +34 % d'une saturation de 2 à 5 | identique | 0,6° au plus | 0,2 au plus |

| Contrôle | Résultat |
|---|---|
| FFmpeg refuse ? | non, en `-vf` comme en `-filter_complex` (écart 0,0 entre les deux) |
| Couleurs aberrantes ? | non : luminance inchangée (même Y à 0,1 près), U 94-158 et V 94-157 (100-155 à 0 cran), A+B à 0,8 niveau au plus de A sans B |
| Remarque | le bleu de PIECE (0x3c5078) est moins vif que celui de test_vibrance : ici il est avivé comme un terne, ce qui est le comportement de vibrance |
| Script et sorties | sur la box du Chef : `/workspace/ctrl-vhs/n22-integration-logs/mesure/` (non versionnés) |

## 5. A (accepté par Claude) : données de l'agent A

Méthode : scène de test_couleur_film en 720×576, grain et flou VHS, Bien nettoyé ; aplats terne 0x6e5a46, vif 0x1e50c8, peau 0xd2a082 ; U et V moyens sur 120×120 et 10 images. Précision environ 0,1 % et 0,05°. FFmpeg 7.1.5 et 9.1 donnent les mêmes chiffres.

| Objectif | Avant | Après | Commit | Test | Reste |
|---|---|---|---|---|---|
| Terne +10 à +14 %/cran | +10,6 / +11,6 / +11,8 % | +12,3 / +12,0 / +11,8 % | 7f74fdc | test_vibrance vert | — |
| Vif ≤ moitié du terne | 1,02-1,18× (KO) | +5,1 % (0,41-0,44×) | 7f74fdc | test_vibrance vert | — |
| Peau ≤ moitié du terne | 1,02-1,14× (KO) | 0,33-0,40× | 7f74fdc | test_vibrance vert | écart huesaturation accepté |
| Teinte de la peau ≤ 2° | −1,54° (1 cran), −0,29° (3 crans) | 0,03° au plus | 7f74fdc | test_vibrance vert | — |
| 0 cran inchangé | — | chaîne identique, 0 niveau | 7f74fdc | test_vibrance vert | — |
| Lumière et couleurs ≤ 3 niveaux (SATAVG) | +1,40 | 0,27 au plus | 48353e5 | test_lumiere, test_vibrance verts | — |
| Bord net | bord élargi de 1,47 à 4,92 px sans correctif | à sa place | 08754a5 | test_vibrance vert | — |
| Full HD au plus fort | teinte terne −3,97° | terne +11,5 à +11,9 %, vif +4,6 %, peau +4,3 %, teinte 0,15° | 7f74fdc | test_vibrance vert | — |
| Export ≤ +10 % | — | mur +30,5 % (1 cran) / +24,7 % (3 crans), CPU +10,3 / +8,5 % ; Full HD mur +12,6 / +10,1 %, CPU +2,1 / +6,0 % ; machine chargée | b556d4d (commentaire) | non lancé (pas de test) | **accepté pour l'instant** (Claude : +20 à +27 %) |

Tests de l'agent A : test_vibrance 10, test_lumiere 10, test_couleurs_pales 12, test_plafonds 2, test_pipeline 19 ; ancien code : test_vibrance 6 échecs, 3 passés.

| Reste selon A |
|---|
| photo.py garde ×1,12 |
| seuils de probe.py (`SATHIGH_UN_CRAN`) prévus pour +12 %/cran |
| source 4:2:2 en Full HD : résolution verticale de couleur perdue quand on avive |
| décalage préexistant de U/V (−1 à −2 niveaux) sur le gris dans lutyuv, légèrement amplifié |
| saturations moyennes (pelouse, ciel) : +10 à +11 %/cran |

## 6. B (à trancher) : données de l'agent B

Méthode : `guided=radius=12:eps=0.0003:mode=fast:sub=3:guidance=on:planes=6` (split, extractplanes, mergeplanes), guide réduit à la taille de la couleur (le 4:4:4 coûte environ 9 fois plus : 75 s contre 8,5 s pour 100 images), masque sobel en quart de résolution avec 2 dilatations (sans lui, visage sur mur de même clarté : 7 → 18-28 px). Actif dans Bien nettoyé et Au plus fort, absent dans Léger ; aucune case à l'écran. Mesure : profil horizontal moyen (environ 60 lignes, 10 images), 9 bords nets (pièce, jardin, neige), 720×576, couleur floutée façon VHS. Précision environ 0,1 px et 0,1 niveau.

| Objectif | Avant | Après | Commit | Test | Reste |
|---|---|---|---|---|---|
| Transition 10-90 % −40 % (paliers 12-20 px) | 6,87 px (pire bord 6,92) | 4,00 px, −42 % (pire bord 4,71, −32 %) | 30d78b8 | test_couleur_nette vert | — |
| Même chose, paliers 20-28 px | 6,97 px (pire bord 7,30) | 5,06 px, **−28 %, NON ATTEINT** (pire bord : neige, anorak, bord droit, U : 8,49 px, +16 %) | 30d78b8 | non lancé | **à trancher** |
| Gris sur gris | 0,61 | 0,90 | 30d78b8 | test_couleur_nette vert | — |
| Position du bord | 1,48 px au plus du bord de l'objet | 0,42 px ; déplacement de 1,14 px au plus par rapport à l'ancien bord de couleur, vers le vrai contour | 30d78b8 | test_couleur_nette vert | **référence à choisir** |
| Halo | 0,25 | 0,97 | 30d78b8 | test_couleur_nette vert | — |
| Aperçu contre film | 1,9 | 2,53 au plus | 30d78b8 | test_couleur_nette vert | — |
| Export ≤ +30 % | 8,36 s (au repos, Équilibré, 576p, 20 s, 5 tours alternés) | 11,00 s, **+32 %, NON ATTEINT de peu** (CPU +21 %) ; 1re mesure +51 % sur machine chargée ; Au plus fort 1080 : +30 % | 30d78b8 | test_precision::test_temps… rouge | **à trancher** |
| Film 720x540 aux pixels non carrés | FFmpeg refusait (« SAR 134:135 does not match 1:1 ») | accepté, image identique | 23326bb | test_sources vert (14) | — |
| Chaînes exactes | — | maillon guided après le débruitage | 5c0158b (hors périmètre, gardé) | test_pipeline, test_sources verts | — |

Pistes de temps essayées par B : le bloc sans guided coûte déjà +34 % en ffmpeg seul ; `-filter_threads` ne change rien (guided sur un cœur) ; sub=3 rayon 9 : −39 à −41 % ; sub=2 rayon 8 : plus cher.

Tests de l'agent B : test_couleur_nette 7 (ancien code : 5 échecs, 2 erreurs), test_pipeline 19, test_chroma 1, test_couleur_film 7 (sur 30d78b8), test_sources 14 (sur 23326bb), test_precision 3 passés et 2 échecs (5 passés sur 2d9e826). Non lancés : Windows / FFmpeg 9.1 gyan.dev, suite complète.

| À trancher par Claude pour B |
|---|
| temps d'export +32 % (limite +30 %) |
| transition −28 % avec des paliers à 20-28 px (pire bord +16 %) |
| `test_precision::test_image_ordinaire_moyennes_a_un_255_pres` : guided pousse U hors plage sur testsrc2, la conversion RGB coupe ; un bornage par xmedian corrige mais fait tomber la largeur à −19 % (rejeté par B) |
| `test_precision::test_temps_au_plus_25_pourcent` (1,27 s pour 0,99 s chez B ; 1,19 s pour 0,81 s chez le Chef) |
| référence pour la position du bord |
| la pellicule et le transfert héritent aussi du recalage |

## 7. E

Déjà fusionné par Claude dans la base (`aecc196`, puis `d38e33f`). Seule remarque : les 2 tests « Arrêter » de test_son_n22 sont instables, y compris sur la base (section 3).

## Tête finale

Tête du code et du rapport : **`dbaf86c`**. Seul le commit qui inscrit cette ligne la suit, et il ne touche que ce fichier ; c'est la tête finale de `grok/n22-integration` (`git log -1 origin/grok/n22-integration`).
