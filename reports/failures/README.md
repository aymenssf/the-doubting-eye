# Erreurs de la première détection

Cas de test hors revue humaine. De gauche à droite, image brute, annotation, prédiction puis zoom si déclenché. Les causes visuelles restent des hypothèses. Les interventions sont celles du protocole figé avant le test.

Images KSDD2 de Kolektor Group et ViCoS, adaptées avec superpositions. [Source](https://www.vicos.si/resources/kolektorsdd2/) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

## 01 · Défaut manqué · test/20969.png

![Comparaison du cas 1](case-01.png)

Score initial 0.005. Le masque de référence occupe 3390 pixels. La prédiction en recouvre 0. Le score des 16 pixels les plus suspects reste sous 0,50.

Le score initial est inférieur à 0,10. Le contrôle fixe ne déclenche aucun zoom. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **PASS**.

## 02 · Fausse alerte · test/20894.png

![Comparaison du cas 2](case-02.png)

Score initial 0.996. Le modèle segmente 1384 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.970. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 03 · Fausse alerte · test/20444.png

![Comparaison du cas 3](case-03.png)

Score initial 0.993. Le modèle segmente 485 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.235. La politique suspend le verdict et demande une revue humaine. Verdict final **REVIEW**.

## 04 · Fausse alerte · test/20013.png

![Comparaison du cas 4](case-04.png)

Score initial 0.992. Le modèle segmente 610 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.967. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 05 · Fausse alerte · test/20322.png

![Comparaison du cas 5](case-05.png)

Score initial 0.988. Le modèle segmente 138 pixels sur une surface sans annotation de défaut.

Le zoom donne 1.000. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 06 · Fausse alerte · test/20364.png

![Comparaison du cas 6](case-06.png)

Score initial 0.986. Le modèle segmente 473 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.018. La politique suspend le verdict et demande une revue humaine. Verdict final **REVIEW**.

## 07 · Fausse alerte · test/20245.png

![Comparaison du cas 7](case-07.png)

Score initial 0.982. Le modèle segmente 104 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.999. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 08 · Fausse alerte · test/20151.png

![Comparaison du cas 8](case-08.png)

Score initial 0.981. Le modèle segmente 329 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.980. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 09 · Fausse alerte · test/20043.png

![Comparaison du cas 9](case-09.png)

Score initial 0.967. Le modèle segmente 411 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.994. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.

## 10 · Fausse alerte · test/20723.png

![Comparaison du cas 10](case-10.png)

Score initial 0.963. Le modèle segmente 145 pixels sur une surface sans annotation de défaut.

Le zoom donne 0.997. L’erreur subsiste malgré la politique de refus. Aucune correction validée. Verdict final **FAIL**.
