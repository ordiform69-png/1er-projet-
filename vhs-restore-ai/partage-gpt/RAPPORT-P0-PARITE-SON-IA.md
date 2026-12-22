# VHS Restore AI — fidélité de l’aperçu à l’export

Dépôt ordiform69-png/1er-projet-, branche astra/parite-son-ia-20261222. Base a741d7b, correctif 049b9a9 vérifié dans l’historique. Changements 2450fe9 puis 244671e. Aucun fichier client utilisé, aucune fusion, aucun installateur.

## Défauts et corrections

* 25 → 24 i/s après coupe à 10 s sur la mire +190. Avant, 18 480 images et 74 repères sur 77, 770 s. Après, 19 250 images et 77 repères, 802,083 s. Un passage de 8 s pris à 390 s gardait 192 images, le bip était à plus de 600 ms de l’éclair. Après correction, 200 images et même écart de +10,209 ms dans les deux extraits. La durée est calculée en temps de sortie, le saut audio en temps source et la chauffe retirée après changement de vitesse.
* 25 → 30 i/s sur AVI de 8 s. Le test supplémentaire a révélé 199 images sur 200. Base de temps réglée à la cadence de sortie avant numérotation des images. 200 sur 200 aux deux cadences.
* Avant, le test d’interface attendait le silence pour un binaire DeepFilterNet absent. L’aperçu affiche maintenant le motif et le moteur effectif. Un refus de l’agrandissement reste valable, y compris si la case IA reste cochée. La restauration vidéo individuelle vérifie à nouveau la source et les moteurs avant livraison. Un changement impose de conserver le traitement vu s’il reste possible, de refaire l’aperçu ou d’annuler. Une panne de débruitage attendu interrompt l’export. Les parties de reprise tiennent compte de la signature audio. La validation correspond à la décision de lancer la restauration après aperçu, sans clic de confirmation supplémentaire. Le parcours classique sans IA reste utilisable directement. Les lots automatiques et photos ne sont pas couverts par ce contrat.
* La signature vérifie chemin, date et taille des fichiers source, ainsi que l’identité des exécutables IA utilisés. Ce n’est pas une comparaison octet par octet des poids neuronaux. Une panne pendant un export contrôlé peut imposer de refaire l’aperçu même si elle provient du disque.

## Mesures

Mire Jarvis de 780 s, 128×96, 25 i/s, son 48 kHz, décalage −40 ms. Fenêtres à 10, 390, 770 s source. Les trois colonnes en ms donnent (bip − éclair) aperçu moins (bip − éclair) export. La dernière indique le plus grand écart absolu bip/éclair dans les trois positions de l’export. Le seuil de 10 ms s’applique à la différence entre les deux fichiers. Les repères de la pellicule peuvent être légèrement décalés ensemble avec atempo. Unité des durées en secondes.

| Chemin | Dérive ms/min | Début | Milieu | Fin | Repères | Images | Durée vidéo | Durée son | Max. absolu export ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| film | 190 | 0.000 | -4.228 | 8.250 | 77 | 19250 | 802.083333 | 802.083000 | 14.437 |
| continu | 190 | 0.000 | -0.729 | -0.687 | 77 | 19250 | 770.000000 | 770.000000 | 0.479 |
| raccord | 190 | 0.750 | -0.375 | -0.396 | 75 | 18750 | 750.000000 | 750.000000 | 0.292 |
| reprise | 190 | 0.750 | 0.021 | 0.271 | 77 | 19250 | 770.000000 | 770.000000 | 0.479 |
| ia | 190 | 0.000 | 0.000 | 0.000 | 1 | 250 | 10.000000 | 10.000000 | 0.458 |
| film | -190 | 0.000 | -1.624 | 5.604 | 77 | 19250 | 802.083333 | 802.083000 | 11.063 |
| continu | -190 | 0.000 | 0.646 | 0.937 | 77 | 19250 | 770.000000 | 770.000000 | 0.458 |
| raccord | -190 | -0.583 | -0.042 | 0.271 | 75 | 18750 | 749.978984 | 750.000000 | 0.271 |
| reprise | -190 | -0.583 | 0.062 | 0.937 | 77 | 19250 | 769.978984 | 770.000000 | 0.458 |
| ia | -190 | 0.000 | 0.000 | 0.000 | 1 | 250 | 10.000000 | 10.000000 | 0.479 |

Continu, raccord et reprise à 25 i/s. Film à 24 i/s. Coupe initiale de 10 s, raccord avec suppression supplémentaire de 200 à 220 s. Pour la reprise, seul le seuil du test est abaissé à 100 s afin de provoquer une interruption avant la seconde partie, puis la réutilisation de la première. IA = trois exports de 10 s, chacun avec 250 images et un repère, FFmpeg ×4 en substitution de Real-ESRGAN, résolution de test 96. L’aperçu couvre 8 s par position. Aucun réseau neuronal testé par ce substitut. Chaque export est décodé intégralement avec ffmpeg -xerror. La tolérance de fin de piste est une image. Avec une dérive négative, le son peut dépasser la vidéo de 21 ms au raccord ou à la reprise. La mire contient des silences, sa durée de piste et le dernier bip ne prouvent pas la naturalité de la dernière voix.

## Reproduction sous Linux

Python 3.12.16, FFmpeg 7.1.6, Qt hors écran. Depuis vhs-restore-ai, installer les dépendances de développement et NumPy. Le lanceur local de FFmpeg emploie -cpucount 2 pour limiter le parallélisme. Les mires ont été réutilisées entre les passes. Les tests les régénèrent par défaut.

```sh
export QT_QPA_PLATFORM=offscreen
python -m pytest -q tests/test_parite_moteurs.py tests/test_ia_apercu.py tests/test_calage_apercu_export.py tests/test_aac_ffmpeg9.py tests/test_reprise.py
VHS_PARITE_LONGUE=1 python -m pytest -s -q tests/test_parite_longue.py
python -m pytest -q tests/test_bugs_n20_a.py::test_film_long_bip_et_repere_a_20ms
python -m pytest -q
```

Utiliser un dossier temporaire avec suffisamment d’espace libre pour le scénario d’une heure (TMPDIR). Les lots ont été exécutés à différentes étapes. Ne pas additionner leurs totaux.

## Résultats de la session

- Lot ciblé initial, 55 réussites et un saut (DeepFilterNet réel absent). Inclut les tests de calage court à 5 ms, de volume à moins de 1 dB, de 131 images numérotées en paquets 60/60/11 avec substitut, de reprise et d’AAC. Les seuils de volume ne couvrent que les fenêtres testées.
- 10 scénarios longs réussis, deux signes et cinq chemins. Les deux scénarios à 24 i/s ont aussi été relancés sur 244671e et réussissent avec les mêmes mesures.
- 24 tests complémentaires réussis, dont 22 contrôles des moteurs et 2 de cadence. Reproduction avec python -m pytest -q tests/test_parite_moteurs.py tests/test_calage_apercu_export.py -k 'parite_moteurs or pellicule'.
- 4 tests Qt relancés sur 244671e et réussis (absence, refus, erreur DeepFilterNet et aperçu sans agrandissement). Commande python -m pytest -q tests/test_ia_apercu.py -k "repli_visible or sans_ia_annonce".
- Suite générale démarrée avant les derniers ajouts, 660 scénarios collectés. Interrompue après 76 scénarios (72 succès, 3 échecs attendus, 1 échec à la position du film de 60 min). Refus pour espace insuffisant reproduit dans /tmp. Le test d’une heure relancé sur un volume plus grand réussit, y compris le critère du bip à 3 590 s à 20 ms près. La suite intégrale reste non certifiée.
- FFmpeg Linux et Qt offscreen. Pas de test Windows, aucun véritable Real-ESRGAN ni DeepFilterNet disponible. Aucune écoute de film personnel, naturalité des voix et des ambiances non validée.

## Contrôle restant sur copie autorisée

Choisir une copie avec dialogue et bruits ambiants au début, au milieu et à la fin. Pour chaque position, écouter au même volume l’original, l’aperçu puis le passage correspondant du MP4 décodé en tenant compte des coupes. Noter les moteurs réellement affichés, les attaques de mots, consonnes, synchronisation des lèvres, souffle, bruit de fond et éventuelles coupures. Contrôler aussi les raccords et la dernière phrase. Répéter avec les vrais moteurs, puis rendre l’un d’eux indisponible sur un environnement de test et vérifier qu’aucun changement de traitement non accepté ne parvient au fichier final. Ne livrer qu’après écoute et vérification visuelle.
