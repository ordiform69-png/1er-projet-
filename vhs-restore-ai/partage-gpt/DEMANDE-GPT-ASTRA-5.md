# Demande Astra n°5 : raviver d'office les couleurs d'une cassette pâlie (pour ChatGPT)

Merci pour les n°3 et n°4 : fusionnées (`8f594a5`). Après la fusion, Claude a ajouté le contexte
sonore au profil « Bien nettoyé » (`6707409`) et corrigé un `adelay` qui perdait 2 048 échantillons
quand il venait après le gain dynamique (`56ca19a`) ; ton test `test_calage_ia_comme_export_normal`
l'a trouvé.

## Le besoin

L'utilisateur trouve les couleurs de ses cassettes de caméscope (VHS, années 80-90) **ternes et
fades**, et croyait que l'analyse proposait déjà le bon réglage. Ce n'est pas le cas :
- l'analyse corrige la dominante et la lumière (mesurées sur 24 moments du film depuis cette
  semaine : `probe.lire_moments`, `couleur_du_film`, `niveaux_des_moments`) ;
- elle mesure la saturation (`MediaInfo.saturation`, `saturation_high`, `pale_colors`), mais
  à un seul moment et **sans rien en faire** : seul le +8 % fixe du profil « Bien nettoyé »
  s'applique.

Le père de l'utilisateur (76 ans) ne réglera rien lui-même. **But : quand la cassette a pâli,
l'analyse propose d'elle-même des couleurs ravivées, comme pour la dominante.**

## Base, branche, fichiers

- Base : `origin/ccr-5856e8d6-8xt8uh` au commit `56ca19a` ou plus récent. Branche :
  `gpt/couleurs-pales`. Rapport : `partage-gpt/RAPPORT-GPT-COULEURS-PALES.md`.
- Fichiers : `vhs_restore/probe.py` (mesure), `vhs_restore/advice.py` (conseil),
  `vhs_restore/pipeline.py` (`Settings`, `reglages_image` seulement), `vhs_restore/lumiere.py`
  (si l'image de « Lumière et couleurs » doit en tenir compte), `vhs_restore/assistant.py`
  (résumé). Tests nouveaux : `tests/test_couleurs_pales.py`.

## Déjà tranché

1. **Mesure sur tout le film**, avec les 24 moments déjà lus par `lire_moments`. N'ajoute pas de
   lecture : par exemple, ajoute `SATAVG` / `SATHIGH` au `signalstats` de `_lire_moment`, ou
   calcule la saturation sur l'image réduite. Film d'une minute ou moins : la mesure actuelle
   d'un seul moment, avec plus de prudence.
2. **Une cassette pâlie n'est pas une scène pâle.** Un jour gris, la neige ou un intérieur sombre
   sont pâles naturellement, et ne doivent rien déclencher. Indice conseillé : la saturation des
   pixels **les plus colorés** (`SATHIGH`, ou un haut centile), en médiane sur les moments. Sur une
   bande délavée, même le pull rouge est terne ; dans la neige, le pull rouge reste vif. Ne
   déclencher que si la majorité des moments est pâle.
3. **Le conseil s'ajoute aux clics de l'utilisateur, il ne les remplace jamais.**
   `advice.apply()` fait un `dataclasses.replace` : un conseil `{"couleurs": 2}` effacerait les clics
   « Plus vives » faits à la main. Il faut donc un champ à part dans `Settings` (par exemple
   `couleurs_auto`, en crans), ajouté à `couleurs` dans `reglages_image`, avec un plafond total
   de **+3 crans** (un cran = +12 % de saturation, `PAS_COULEURS`).
4. **Prudence.** Au plus **+2 crans** proposés, calculés pour ramener la saturation des pixels les
   plus colorés vers celle d'une image de caméscope non délavée (mesure-la sur les scènes
   réalistes non délavées). La peau ne doit pas tourner à l'orange : vérifie la teinte d'un aplat
   couleur peau avant et après. Rien pour un noir et blanc (`black_and_white`), rien pour une
   photo (hors sujet ici).
5. **Un conseil en clair**, dans la liste des conseils et dans le résumé de l'assistant, par
   exemple : « Les couleurs de la cassette ont pâli : elles seront ravivées. » Pas de pourcentage.
   La case des conseils décochée = aucun effet (comme les autres conseils).
6. **Ce que l'on voit = ce que l'on aura.** L'image de « Lumière et couleurs », l'avant / après
   et le film doivent montrer la même saturation (écart des moyennes de saturation ≤ 3 niveaux).
7. Les seuils dans des constantes nommées et commentées, en haut du fichier : Claude les
   réglera ensuite sur les vraies cassettes de l'utilisateur.

## Mesures attendues

Scènes réalistes : celles de `tests/test_couleur_film.py` (pièce, jardin, neige, grain et
mollesse de VHS). **Jamais une mire seule.** Pour chaque cas : la saturation mesurée, les crans
proposés, et la saturation après correction.

| Cas | Attendu |
|---|---|
| Pièce et jardin non délavés | rien |
| Les mêmes, délavés (`eq=saturation=0.55`, puis `0.7`) | +2, puis +1 (ou ton calcul, justifié) |
| Neige et ciel gris, non délavés | rien |
| Film moitié délavé, moitié normal | rien, ou +1 au plus (dis pourquoi) |
| Noir et blanc | rien |
| Délavé, plus 2 clics « Plus vives » de l'utilisateur | 3 crans au total, jamais plus |

Et la teinte de l'aplat couleur peau avant et après.

## Tests

- Lance : `tests/test_couleurs_pales.py`, `tests/test_couleur_film.py`, `tests/test_conseils.py`,
  `tests/test_dominante.py`, `tests/test_plafonds.py`, `tests/test_lumiere.py`,
  `tests/test_assistant.py`, `tests/test_probe.py`, `tests/test_ecran_unique.py`.
  Pas la suite complète : Claude la lance avant la fusion.
- Chaque comportement nouveau a un test qui échoue avec l'ancien code : donne la sortie.

## Règles (inchangées)

Un commit par point, poussé tout de suite, `[skip ci]` à la fin du titre. Aucune nouvelle
dépendance. Aucun test affaibli ; un texte d'écran changé → l'assertion vérifie le nouveau texte.
Fenêtre tenue à 1280 × 641 (100, 125, 150 %). Jamais de vidéo de famille dans le dépôt. Ni fusion
ni pull request : l'utilisateur dira « fusionner ». Ce que tu ne peux pas lancer : « non lancé »,
avec la raison.
