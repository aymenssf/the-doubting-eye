# The Doubting Eye · Résultats KSDD2

Entraînement Metal sur Apple M4 Pro, 9 époques. Le meilleur modèle selon l’AP image de validation vient de l’époque 5. Les chiffres ci-dessous portent sur les 1 004 images du test officiel, dont 110 défectueuses.

## Décisions

| Politique | Automatiques | Revues | Erreur auto | Défauts acceptés | Taux de fuite | IC exact à 95 % | Deux cibles atteintes |
|---|---:|---:|---:|---:|---:|---:|:---:|
| FP32 brut | 1004 (100.0%) | 0 | 4.68% | 7 / 110 | 6.36% | 2.6% – 12.7% | Non |
| fp32-vision | 971 (96.7%) | 33 | 1.85% | 7 / 110 | 6.36% | 2.6% – 12.7% | Non |
| fp32-fixed | 944 (94.0%) | 60 | 1.91% | 6 / 110 | 5.45% | 2.0% – 11.5% | Non |
| int8-vision | 47 (4.7%) | 957 | 2.13% | 1 / 110 | 0.91% | 0.0% – 5.0% | Oui |
| int8-fixed | 941 (93.7%) | 63 | 1.70% | 5 / 110 | 4.55% | 1.5% – 10.3% | Oui |

La cible prioritaire est de laisser passer au maximum 5 % des surfaces défectueuses. La seconde porte sur les erreurs parmi les décisions automatiques. Les intervalles binomiaux supposent des images indépendantes. Les mesures de la stratégie fixe ne permettent pas de conclure sur l’utilité du LLM hébergé.

### Ce que les taux cachent

Le zoom ne suffit pas à lui seul. En FP32, il corrige quatre propositions et en dégrade vingt-cinq avant le refus. En INT8, il en corrige cinq et en dégrade vingt-six. Le taux de défauts acceptés avec refus reste incertain, avec seulement 110 défauts dans le test.

Le cas INT8 sans zoom montre une instabilité de calibration. Le seuil retenu sur les prédictions hors pli est proche de 0,00615. Sa couverture passe de 24,7 % en calibration à 4,7 % en test après réajustement du calibrateur. Les 47 verdicts automatiques sont tous des PASS. Une faible erreur globale peut donc coexister avec une charge de revue impraticable.

Le taux de 4,55 % en INT8 avec zoom correspond à cinq erreurs. Une erreur de plus aurait dépassé la cible. Aucun seuil n’a été modifié après observation du test.

## Vision avant refus

| Modèle | AP image | mAP50 | mAP50–95 | Dice | IoU | Précision défaut | Rappel défaut | Précision normal | Rappel normal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fp32 | 0.952 | 0.722 | 0.361 | 0.777 | 0.635 | 0.720 | 0.936 | 0.992 | 0.955 |
| int8 | 0.953 | 0.739 | 0.356 | 0.752 | 0.603 | 0.722 | 0.945 | 0.993 | 0.955 |

Matrices de confusion, lignes réelles et colonnes prédites dans l’ordre normal puis défaut. Les boîtes sont dérivées des composantes connexes des masques.

- fp32 `[[854, 40], [7, 103]]`
- int8 `[[854, 40], [6, 104]]`

## Réinspection et calibration

| Variante | Propositions corrigées | Propositions dégradées | Erreurs interceptées | Brier | ECE | Outils en erreur |
|---|---:|---:|---:|---:|---:|---:|
| fp32-vision | 0 | 0 | 61.7% | 0.0180 | 0.0084 | 0 / 1004 |
| fp32-fixed | 4 | 25 | 73.5% | 0.0189 | 0.0103 | 0 / 1176 |
| int8-vision | 0 | 0 | 97.8% | 0.0174 | 0.0148 | 0 / 1004 |
| int8-fixed | 5 | 26 | 76.1% | 0.0191 | 0.0176 | 0 / 1176 |

Les courbes balaient les seuils possibles après les refus techniques et les conflits de vues. Les verdicts déployés ajoutent le contrôle individuel du risque. Les chiffres ci-dessus utilisent les politiques figées sur la calibration.

![Courbes de risque et fiabilité](comparison.png)

## Quantification et performances

| ONNX | Taille | FPS | p50 | p95 | RSS max du processus |
|---|---:|---:|---:|---:|---:|
| fp32 | 49.82 Mo | 20.2 | 49.75 ms | 54.48 ms | 1531 Mo |
| int8 | 12.61 Mo | 83.9 | 11.58 ms | 12.29 ms | 520 Mo |

CPU natif, quatre threads, lot unitaire, 30 passages de chauffe puis 500 mesures par modèle. La mémoire inclut Python et les dépendances.

- int8-vision avec calibration FP32 transférée, 96.8% de couverture et 6 défauts acceptés sur 110.
- int8-fixed avec calibration FP32 transférée, 93.7% de couverture et 5 défauts acceptés sur 110.

API FP32 avec contrôle fixe et MCP local, 50 images de validation après 5 de chauffe. Latence HTTP p50 de 95.0 ms et p95 de 154.2 ms, soit 9.8 images/s. Le traitement inclut le stockage des preuves.

Les [écarts appariés](paired.json) mesurent chaque variante face à la vision FP32 calibrée. Les triplets donnent les centiles 2,5, 50 et 97,5 sur 2 000 rééchantillonnages. Les comparaisons à couverture ou erreur communes sont descriptives.
