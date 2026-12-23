# The Doubting Eye

**Inspection visuelle et aide à la décision**

### Découvrir le projet en une minute

Lancez `make console` avec Node 24 et npm, puis ouvrez `console/dist/index.html` et choisissez **FR**. Les polices et les images sont incluses dans ce fichier.

Prenez une décision sur les trois pièces avant de voir la prédiction du modèle. La deuxième montre pourquoi le zoom peut conduire à une revue humaine. Sur la troisième, le masque bleu révèle le défaut manqué. Dans **Expériences**, comparez les méthodes à nombre de revues égal. Les réglages de **Coûts** restent des hypothèses.

[Visite guidée de 40 secondes](reports/tour.mp4) · [Cas de désaccord](reports/conflict.png) · [Aperçu mobile](reports/mobile.png)

### Comment fonctionne l’inspection ?

Sur une image de pièce industrielle, le système localise les anomalies et propose `PASS` ou `FAIL`. Si les vérifications se contredisent, si le risque d’erreur est trop élevé ou si un outil essentiel échoue, il rend `REVIEW` et garde les preuves pour une personne.

[Résultats mesurés](reports/RESULTS.md) · [Dix erreurs en images](reports/failures/README.md) · [Démonstration locale, 2 min](reports/demo.mp4)

Sur les 1 004 images du test, **INT8 avec contrôle fixe** automatise 941 verdicts, en suspend 63 et laisse passer 5 défauts sur 110. Sans contrôle supplémentaire, le modèle INT8 recalibré suspend 957 verdicts. Le [routeur Qwen local](reports/ENGINEERING.md) a été évalué sur la validation. Le fournisseur hébergé reste à évaluer.

## Prise en main

Python 3.12 et uv. Pour repartir d’un clone vierge, exécuter dans cet ordre les commandes ci-dessous. Le téléchargement de données est réservé aux usages autorisés par la licence KSDD2.

```sh
make setup
make data
make test
make train
make export
make bench
make offline SPLIT=val
```

Avec la console déjà construite, l’onglet **API locale** sur le port 8000 permet une véritable inférence. La version autonome rejoue des mesures enregistrées.

L’entraînement choisit Metal si disponible, avec repli CPU. Les résultats d’entraînement sont sous `artifacts/` et les exécutions MLflow sous `mlruns/`. Pour un essai court et isolé, utiliser `make smoke`. Les exports ONNX utilisent le meilleur point de contrôle. Une nouvelle exportation exige une nouvelle calibration.

### Démo sans facturation

Ouvrir trois terminaux à la racine du projet, un pour chaque commande.

```sh
make mcp
make api STRATEGY=fixed
make demo
```

[Démo](http://127.0.0.1:7860) · [API interactive](http://127.0.0.1:8000/docs) · [État des services](http://127.0.0.1:8000/health)

Exemple reproductible sur une image de validation.

```sh
IMG=$(.venv/bin/python -c 'from app.vision.data import rows; print("data/"+rows("val")[0]["file"])')
curl -F "file=@$IMG" http://127.0.0.1:8000/inspect
```

Le serveur conserve les entrées, les masques superposés et le journal dans `artifacts/inspections/<uuid>/`. `GET /inspections/{uuid}` restitue le résultat. Les chemins de preuve sont relatifs à la racine de l’API. Les interfaces sont locales, sans authentification. Ne pas les exposer publiquement. Avec Docker démarré, la commande équivalente est `STRATEGY=fixed docker compose up --build`.

### Revue à l’aveugle

Lancer `make annotate` et ouvrir [la revue locale](http://127.0.0.1:7861). Chaque cas demande un verdict et une justification avant de montrer le suivant. Le travail reprend automatiquement après interruption. Ne pas consulter les manifestes, les masques de test ou les résultats individuels avant d’avoir terminé.

Les 140 sources sont distinctes. Les 120 cas naturels sont équilibrés entre présence et absence de défaut. Les 20 autres reçoivent un flou, une sous-exposition ou une occultation. Le verdict humain reste indépendant du masque de référence. L’interface ne charge aucun modèle. Les réponses sont enregistrées localement dans `data/annotations.json`. Après la dernière réponse, lancer `make evaluate ENGINE=fp32 STRATEGY=fixed SPLIT=cases`. Les deux sous-ensembles ont des métriques séparées.

### Agent hébergé

Configurer localement les variables de `.env.example` dans le terminal, sans versionner de clé. Le client attend un fournisseur HTTPS compatible avec `/chat/completions`, le schéma JSON strict et la température zéro. Pour Docker Compose, placer les variables dans `.env`. En exécution native, utiliser des variables d’environnement exportées.

```sh
make calibrate ENGINE=fp32 STRATEGY=llm
make api ENGINE=fp32 STRATEGY=llm
```

Les appels sont facturables selon le fournisseur. La calibration demande entre 466 et 1 398 appels. Le test complet en demande entre 1 004 et 3 012 par modèle. Lancer les évaluations hébergées uniquement avec un budget adapté. Le LLM reçoit les résumés numériques et les actions disponibles. Les pixels, noms de fichier, annotations et verdicts de référence restent locaux.

Le graphe LangGraph autorise chaque opération au plus une fois. Le zoom recentre la détection sur la zone candidate. Le miroir horizontal vérifie la stabilité spatiale après remise dans le repère d’origine. Le LLM choisit aussi un motif explicatif lié à une observation. Le code vérifie cette affirmation avant de la verbaliser. Les réponses invalides, dépassements de budget ou erreurs MCP forcent une revue. Une calibration absente ou liée à un autre modèle interdit tout verdict automatique.

## Protocole expérimental

- **Données.** Le test officiel conserve 1 004 images. Le reste est divisé par groupes stratifiés avec une graine de 42. On obtient 1 492 exemples d’apprentissage, 373 de validation et 466 de calibration. Les sommes SHA-256 et empreintes de différences de luminance de 256 bits sont contrôlées avant le découpage. Le seuil de proximité est six bits. Cette procédure ne garantit pas l’indépendance des pièces physiques sans identifiant de production.
- **Vision.** U-Net avec encodeur ResNet-18 préentraîné, entrée 224 × 608 sans déformation, perte BCE pondérée et Dice. Les miroirs et variations de luminosité sont réservés à l’apprentissage. Le score image est la moyenne des 16 plus fortes probabilités. Le seuil de 0,5 propose un verdict binaire. Les boîtes sont dérivées des composantes connexes à huit voisins des masques sémantiques. La mAP COCO décrit donc des régions reconstruites.
- **Décision.** La stratégie `vision` garde la première observation. La stratégie `fixed` ajoute un zoom si le score initial atteint 0,10. La stratégie `llm` délègue le choix des contrôles. La moyenne des scores propose le verdict. Si les scores franchissent 0,5 avec une amplitude d’au moins 0,4, le code refuse.
- **Calibration.** Une régression logistique standardisée estime la probabilité de défaut à partir du score moyen, de sa marge, de la surface segmentée initiale, du désaccord et du nombre de contrôles. Le risque du verdict est cette probabilité pour PASS et son complément pour FAIL. Sur cinq plis par groupes, on cherche la couverture maximale avec au plus 5 % de défauts acceptés et 5 % d’erreurs automatisées. Un garde-fou supplémentaire refuse tout risque individuel supérieur ou égal à 50 %. Le champ `oof_coverage` décrit la recherche agrégée avant ce garde-fou. Ces objectifs n’offrent aucune garantie industrielle.
- **Évaluation.** Les mesures hors ligne figent les mêmes règles YAML que le serveur MCP. Le benchmark HTTP teste le serveur réel avec `.venv/bin/python -m eval.live`, ports 8000 et 8100 libres. Les latences du modèle excluent les entrées-sorties et le graphe. Les mesures de bout en bout incluent la sauvegarde des preuves.
- **Quantification.** ONNX opset 17, convolutions INT8 QDQ par canal, 64 exemples d’apprentissage pour les plages d’activation. Les politiques FP32 transférées et les politiques INT8 recalibrées sont évaluées séparément.

Une fois les choix figés, `make offline SPLIT=test` exécute les quatre configurations locales. Pour ajouter la variante hébergée, calibrer puis lancer `make evaluate ENGINE=fp32 STRATEGY=llm SPLIT=test`. Répéter pour INT8, puis `make compare SPLIT=test`. Les courbes, journaux et comparaisons appariées à 2 000 rééchantillonnages sont sous `artifacts/test/`. Ne pas régler de nouveaux seuils sur ce test. Les commandes `.venv/bin/python -m eval.failures` et `.venv/bin/python -m eval.video` reconstruisent la galerie et la vidéo muette avec FFmpeg.

## Données et droits

[Kolektor Surface-Defect Dataset 2](https://www.vicos.si/resources/kolektorsdd2/), Kolektor Group et ViCoS Lab. Jakob Božič, Domen Tabernik et Danijel Skočaj, *Mixed supervision for surface-defect detection: from weakly to fully supervised learning*, Computers in Industry, 2021. Les données, leurs extraits et les visuels adaptés sont sous [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Les masques, boîtes et légendes de présentation ont été ajoutés pour cette étude. Cas de recherche pédagogique, sans homologation industrielle.
