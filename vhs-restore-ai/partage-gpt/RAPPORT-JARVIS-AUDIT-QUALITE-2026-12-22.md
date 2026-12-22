# VHS Restore AI — audit qualité et correction P0 (22 décembre 2026)

## 1. Version et périmètre

Dépôt `ordiform69-png/1er-projet-`, dossier `vhs-restore-ai/`. La branche par défaut, `ccr-3a2da90d-9th5tm` (b035954), concerne un autre projet. Base de livraison choisie : `ccr-5856e8d6-8xt8uh`, commit complet `b2b463dd285d9151a9f9dfa7135b19ebaa869ba6` (4 décembre). La branche `grok/neutre-saturation` (18b3c14, 7 décembre) est strictement en avance de deux commits : 578b704 élargit test_neutre et 18b3c14 complète le rapport, sans différence dans le code de production. La base b2b463d contient déjà le correctif aa4f734. Reprendre ces deux commits de tests/rapport séparément si nécessaire, sans écraser les travaux présents.

Historique et contenu : gpt/timeline-retouches (c753474), gpt/ia-apercu (8507071), gpt/couleurs-pales (eaedd4f), grok/n22-e-son-arrets (c19c349) ont respectivement 0 commit propre par rapport à la base (141, 42, 28, 19 commits en retard), et 8a998a3 est ancêtre. Correctifs retrouvés : d8a3e8d (paquets IA), 6707409 (contexte de volume), 7fd6e78 (calage propre au film), 5341bf5 (AAC fast), cae95a9 (dérive rééchantillonnée), 3bb72af (un seul AAC après raccords), 65d4a98 et aa4f734 (pivot neutre), 1b59d56 (vibrance A). Lire DECISIONS.md, partage-gpt/RAPPORT-GPT-IA-APERCU.md et RAPPORT-GPT-COULEURS-PALES.md, partage-grok/RAPPORT-N20-A.md et RAPPORT-NEUTRE-SATURATION.md.

grok/n22-integration (b0593c1) diverge : 13 commits propres à la base, 10 propres à cette branche. Elle comporte le filtre guided B (chroma recalée sur luminance), test et rapports, absent de la base. À l'inverse elle manque le pivot neutre ultérieur et les fixes/contrôles Windows de b2b463d. La branche grok/n22-b-couleur-nette possède 4 commits spécifiques. DECISIONS.md indique le choix explicite de ne fusionner que A : B mesuré à +53 % de temps, halos et bord parfois aggravé. Ne pas réintégrer B sans nouvelle preuve et validation.

Branche dédiée : `jarvis/audit-qualite-2026-12-22` ; correctif publié `049b9a906a1899cef25922c478090df9a82472a8`. Arbre Git distant identique au code testé localement (6c7d6c1c207c4b2f1fd39ea87b247d8b97ee5f17). Aucun merge ni PR, CI non déclenchée volontairement ([skip ci]), aucun film personnel consulté ou modifié. Les PC Windows étaient hors ligne ; version installée non vérifiée.

## 2. P0 : correction confirmée du son

Quand un utilisateur écarte le début d'un film, bornes_a_exporter transmet start + duration à pipeline.export. Sur une seule plage gardée, _export ne prenait pas le chemin de recalage absolu (contrairement à l'aperçu et aux morceaux de reprise). Le son redémarrait avec une dérive relative au début de la plage plutôt qu'au film. Cas réel potentiellement très audible après une coupe tardive.

Le test de non-régression appelle le parcours de sélection d'une plage, make_preview, puis export, et décode les bips/éclairs aux mêmes instants. Avec décalage -40 ms, dérive -400 ms/min, coupe 40–46 s :

| Instant source | Aperçu | Export avant | Export après |
|---|---:|---:|---:|
| 41,1 s | +213,6 ms | −53,2 ms | +213,6 ms |
| 43,1 s | +226,9 ms | −39,9 ms | +226,9 ms |
| 45,1 s | +240,2 ms | −26,5 ms | +240,2 ms |

Écart maximal 266,75 ms → 0 ms. Le signe opposé (+400 ms/min) est également testé après correction : −333,7 / −347,0 / −360,4 ms dans les deux fichiers. Ces valeurs sont les corrections relatives aux repères synthétiques, pas un jugement sur la synchro d'un vrai film. Tolérance de test : 10 ms.

Modification ciblée : pipeline.py _export, active la même chauffe sonore et l'origine absolue que dans make_preview pour une coupe initiale avec dérive, son audible, pas de changement de cadence et pas de chemin de morceaux/reprise. Le test ajouté est dans tests/test_calage_apercu_export.py. Limites : autres chemins (pellicule, IA neuronale réelle, réparation de bande ou poussières) à vérifier séparément ; le seuil de 1 ms/min de l'aperçu reste inchangé. Pas de changement des filtres audio, des originaux, des réglages utilisateur ou du format de sortie.

### Mesure indépendante longue

Film synthétique 780 s, 128×96, 25 i/s, 78 éclairs et bips, audio volontairement retardé via horloge à +190 ms/min et offset. Réglages : profil fidele, -40 ms, dérive +190 ms/min, cadence progressive, export normal sans découpage de reprise. Après correction manuelle, les 78 repères sont retrouvés ; pire écart bip/éclair 0,167 ms selon la méthode FFmpeg. Début 1,04 s, milieu 391,04 s et fin 771,04 s (clés de mesure arrondies 1,0/391,0/771,0) : environ +0,1 ms dans le film. Aperçu versus export : 0,00 / −0,354 / −0,333 ms. FFmpeg a décodé intégralement le MP4 sans erreur. Preuve synthétique, pas une mesure de la cassette ayant historiquement 2,5 s de retard. La reprise par parties est neutralisée pour cette mesure isolée, pas dans le logiciel.

## 3. Audit des axes

- **Son/synchro** : réglages locaux au film et suppression des anciennes QSettings vérifiés via test_assistant ; dérive rééchantillonnée et raccords déjà intégrés ; défaut de coupe initiale corrigé ci-dessus. Nettoyage afftdn et garde NaN présents ; DeepFilterNet absent sur cette machine. Ni voix réelle ni ambiance réelle écoutées : naturalité NON validée.
- **Aperçu/export** : d8a3e8d corrige l'image dupliquée aux limites, test_ia_apercu::test_ia_garde_chaque_image_des_paquets code les 131 numéros d'image, trois paquets 60/60/11 ; l'agrandisseur de test est FFmpeg ×4, non le réseau neuronal. Les rapports historiques documentent les niveaux sonores avec contexte. Le GUI annonce DeepFilterNet en erreur/refus et le choix d'un aperçu sans IA, mais l'absence pure du binaire DeepFilterNet est intentionnellement silencieuse (test_repli_visible_dans_apercu_et_bilan, cas absent) ; et un aperçu où l'IA est abandonnée garde l'option IA cochée pour l'export. Le statut n'est donc pas une garantie d'identité du traitement final. Prévoir un récapitulatif des traitements réellement appliqués et une validation avant divergence.
- **Image** : un défaut supplémentaire reproduit par analyze + advise sur de vrais fichiers FFV1 synthétiques. Mire gris à deux niveaux, 8 et 10 bits, même luminance nominale : délavée 60–170 (8 bits) → conseil levels ; 240–680 (10 bits) → aucun conseil. Sombre 20–100 / 80–400 → aucun conseil ; équilibrée 20–225 / 80–900 → aucun conseil. Cause : signalstats travaille en profondeur native tandis que advice.py compare aux seuils 8 bits. Non corrigé dans ce lot. Les crans manuels et le test de gris neutre sont présents. Les conseils image/son sont regroupés et la case est cochée à l'issue de l'analyse ; le contrôle individuel n'est pas garanti. Le naturel des carnations et détails réels d'ombre et hautes lumières reste à vérifier visuellement.
- **Windows** : constante AAC = -c:a aac -aac_coder fast dans tools.py utilisée par la fabrication ; test du bip+silence et test de l'utilisation de la constante passés sous FFmpeg Linux 7.1.6. Le blocage exact de FFmpeg 9.1 Windows nécessite le test sur son binaire. Qt utilise un FFmpeg distinct pour l'interface, pas celui de l'export. MP4 long décodé complètement ici. Pas d'installateur fabriqué.
- **Performance** : le chemin standard encode avec libx264 (CPU) ; Real-ESRGAN ncnn-vulkan prévoit le GPU via Vulkan, DeepFilterNet est un outil séparé CPU. Aucune mesure sur RX 6700 XT : ne pas extrapoler depuis la machine Linux. Le test de géométrie Qt offscreen à 1280×641 et 150 % reproduit les dimensions logiques du père mais ne remplace pas un essai sur son Windows.

## 4. Tests de cette session

Python 3.12.16 ; FFmpeg 7.1.6 sous Linux ; PySide6 (offscreen), NumPy ajouté après une erreur de collection (manquait dans requirements-dev). Ni Real-ESRGAN neuronal ni DeepFilterNet disponibles. Les tests de substitution ne prétendent pas évaluer la qualité IA.

- Reproduction volontaire du test de coupe : **1 échec attendu** avant patch ; **1 succès** au premier passage après patch ; les deux signes réussissent ensuite dans le lot ciblé.
- Lot ciblé (test de coupe paramétré, test_aac_ffmpeg9, test_coupes_bords, test_petite_derive_est_corrigee) : **18 passés** en 111,41 s.
- Lot supplémentaire (test_le_son_n_est_plus_garde_d_un_film_a_l_autre, test_parcours_complet_d_un_film, test_tous_les_volets_a_1280_641, test_neutre, test_conseils) : **58 passés** en 149,83 s, après installation NumPy, aucun échec ni saut.
- Suite complète du dépôt NON certifiée.
- Résultats des lots IA/son/image complémentaires : Lot élargi démarré avant le patch, interrompu volontairement (code 130) pour borner cette première session et les ressources consommées : progression pytest de 29 points (29 succès), 2 sauts (test Windows Job Object réel et DeepFilterNet réel indisponible), pas de F avant interruption. Les autres cas ne sont pas déclarés passés. La première série incluait les deux tests historiques de calage, n°22 son/raccords, les alertes et la non-duplication d'image avec agrandisseur de substitution. Lot image supplémentaire interrompu après 4 succès (chaîne sans réglage, aperçu rapide et deux sens de luminosité) ; crans des scènes réalistes, peau et saturation aperçu/film non conclus dans ce lot. Les deux suites interrompues ne sont pas certifiées intégralement. Le total de 76 succès correspond uniquement aux deux lots terminés (plus les mesures Ad hoc).

## 5. Consignes Codex autonomes, par impact (base : jarvis/audit-qualite-2026-12-22, correctif 049b9a9 + rapport)

1. P0 **Fidélité audio/IA et branches d'export**. pipeline.py, gui.py, test_ia_apercu.py, test_calage_apercu_export.py, test_reprise.py. Ajouter une preuve de parité du calage après coupe à l'échelle de 13 min avec signes ±, reprise et chemins IA/pellicule ; seuil de succès ≤10 ms aux trois positions sur les chemins applicables, aucune image dupliquée, audio jusqu'à la fin. Identifier explicitement ce qui est incompatible au lieu d'appliquer silencieusement un réglage. Sur le réel, écouter des voix/ambiance au début/milieu/fin, sans modifier l'original.
2. P0 **Validation des moteurs**. pipeline.essayer_ia, _try_deepfilter, make_preview, GUI _preview_done et start_export. Afficher moteur réellement utilisé, y compris DeepFilterNet absent et repli ; si paramètres effectifs diffèrent de l'aperçu accepté, demander un nouveau contrôle avant l'export. Tests outil absent/refusé/en erreur, IA refusée à l'aperçu, succès réel si installé ; aucun changement silencieux. Ne pas étiqueter le substitut FFmpeg comme réseau neuronal.
3. P1 **Analyse image 8/10 bits et suggestions**. probe.py _lire_moment, analyze, parse_signals, advice.py, test_conseils/test_couleurs_pales. Reproduire les six mires ci-dessus, normaliser les niveaux/saturation au même domaine avec tests courts et longs, sans changer idet/YDIF involontairement. Choix de correction identique à rendu nominal identique ; scène sombre volontaire et scène équilibrée sans contraste automatique. Ajouter mire vert/magenta minoritaire dans couleur_du_film, garde de hautes lumières/ombres, suggestion de luminosité distincte et désactivable, sans réintroduire de coupe chromatique automatique. Sur peau réelle, pas de conclusion sans comparaison.
4. P1 **Recette Windows sur la machine cible**. VHSRestoreAI.py, tools.py, pipeline.py, installer et tests/test_aac_ffmpeg9.py. Exécuter avec FFmpeg Windows 9.1 et configuration Core i7/32 Go/RX 6700 XT ; mesurer début/milieu/fin, durée audio, FFmpeg décodage complet et temps normal vs IA sur même extrait. Critères : pas de blocage AAC, zéro erreur de décodage, audio jusqu'à la fin, matériel détecté et utilisé identifié, pas de résultat prétendu si un moteur manque.
5. P1 **Ergonomie et livraison**. gui.py/assistant.py, tests/test_ecran_unique.py, test_ecrans.py, test_senior.py. Écran 1920×1080, mise à l'échelle 150 % ; faire choisir film, écouter et comparer, modifier/désactiver conseil puis exporter ; boutons visibles et texte entier, chemin final explicite et facile à ouvrir, aucune surprise entre validation/export. Exécuter suite complète et CI Windows avant de fabriquer un nouvel installateur. Le père doit réussir le parcours sur place.

## Annexe : reproduction de la mesure de 13 min

Exécuter depuis vhs-restore-ai avec PYTHONPATH incluant . et tests ; nécessite FFmpeg et les dépendances de test. Script utilisé (aucun fichier permanent de film) :

```python
import os, tempfile, subprocess
from pathlib import Path
from vhs_restore import pipeline, reprise
from vhs_restore.probe import analyze
from vhs_restore.profiles import PROFILES
from vhs_restore.tools import detect_tools
from test_calage_apercu_export import _ecarts
tools=detect_tools()
ff=tools.ffmpeg.path
with tempfile.TemporaryDirectory() as t:
    p=Path(t); os.environ["LOCALAPPDATA"]=str(p/"local")
    src=p/"repere13min.mkv"
    subprocess.run([ff,"-v","error","-y","-f","lavfi","-i","color=c=0x202020:s=128x96:r=25:d=780,drawbox=c=white:t=fill:enable='between(mod(t,10),1.039,1.041)'","-f","lavfi","-i","aevalsrc='0.7*sin(2*PI*2000*t)*between(mod(t*(1-190/60000)-0.04,10),1.04,1.07)':s=48000:d=780","-c:v","libx264","-preset","ultrafast","-c:a","pcm_s16le",str(src)],check=True)
    info=analyze(src,tools)
    s=pipeline.Settings(PROFILES["fidele"],audio_offset_ms=-40.0,audio_drift_ms_per_min=190.0,preset="ultrafast",scan="progressive")
    reprise.SEUIL=1e12
    out=pipeline.export(info,s,p/"export.mp4",tools)
    all=_ecarts(out)
    print("full count",len(all),"first/middle/last",[(k,round(v,1)) for k,v in all.items() if k in (1.0,391.0,771.0)],flush=True)
    if all:
        keys=list(all); print("begin/middle/end",[(k,round(all[k],1)) for k in (keys[0],keys[len(keys)//2],keys[-1])], "max abs",max(abs(v) for v in all.values()),flush=True)
    for start in (0.,390.,770.):
        preview=pipeline.make_preview(info,s,tools,p/f"ap{start}",start=start,duration=8)
        ap=_ecarts(preview.restored,decalage=start)
        print("preview",start,ap,"export matching", {k:all.get(k) for k in ap},flush=True)
    subprocess.run([ff,"-v","error","-i",str(out),"-f","null","-"],check=True)
    print("decodage complet OK",flush=True)

```
