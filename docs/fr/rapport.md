# Rapport de la version v3

> **Mise à jour du 27/12/2026.** La version publiée est maintenant la v4 : 67,3 tok/s sur les 3 demandes courtes (v3 : 64,2) et 57,7 sur 12 demandes plus longues, avec la même qualité. Les mesures de la v4 sont en tête de [results.md](../results.md). Ce rapport décrit la v3.

23/12/2026. Qwen4-35B-A3B, UD-IQ2_XS (2 bits), sur deux RX 580 de 8 Go, Windows 10. Un seul PC : Xeon E5-2690 v4, 16 Go de RAM sur un seul canal, SSD SATA, une carte en PCIe x16 et l'autre en x4.

Les mesures brutes sont dans [results/](../../results/), avec le protocole dans [results.md](../results.md), en anglais.

## 1. Vitesse

En jetons par seconde, à température 0. Deux réglages diffèrent dans le serveur. Sans prédiction, l'officiel a un contexte de 8 192 jetons et v3 de 32 768. Avec prédiction, v3 utilise en plus sa liste courte de mots, qui fait partie de son gain.

| Essai | Officiel | Officiel, file graphique | v3 |
|---|---|---|---|
| Lecture, `llama-bench` | 147,2 | 157,5 | 297,6 |
| Écriture, `llama-bench` | 8,4 | 12,6 (10,7 à 13,7) | 39,8 |
| Serveur, 3 demandes, sans prédiction | 7,5 | 15,9 (14,4 à 17,4) | 41,3 |
| Serveur, 3 demandes, avec prédiction | 11,1 | 20,1 (19,2 à 20,9) | 64,2 |

La version officielle possède une option éteinte par défaut, `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`. Notre modification l'active toute seule sur ces cartes. La bonne comparaison est donc la deuxième colonne : **v3 écrit environ 3 fois plus vite** (de 2,6 à 3,2 fois selon l'essai) et lit 1,9 fois plus vite.

Sur des textes qui n'ont pas servi aux réglages :

- **30 minutes, 12 demandes de 512 jetons : 55,4**, de 43 à 71 selon le texte ;
- **avec les réglages habituels d'une discussion : 53,0.**

## 2. Contextes remplis

| Profil | Jetons lus | Attente | Écriture |
|---|---|---|---|
| FAST | 7 376 | 30 s | 45,2 tok/s |
| QUALITY | 15 076 | 61 s | 35,1 tok/s |
| BALANCED | 30 477 | 94 s | 35,5 tok/s |

Deux codes étaient cachés dans chaque texte : ils ont été retrouvés à chaque fois. Un seul passage par profil.

## 3. Langues

Même question dans chaque langue, en jetons par seconde :

| | Français | Anglais | Allemand | Espagnol | Russe | Chinois | Arabe |
|---|---|---|---|---|---|---|---|
| FAST (liste courte de mots) | 46,9 | 49,8 | 42,3 | 45,2 | 29,3 | 26,3 | 26,6 |
| MULTILINGUAL (tous les mots) | 44,5 | 47,0 | 42,6 | 47,3 | 47,3 | 43,4 | 42,7 |

## 4. D'où vient le gain

| Étape | tok/s |
|---|---|
| Officiel, réglages par défaut (`llama-bench`) | 8,4 |
| File graphique, indexeur sur carte, cartes gardées éveillées, noyaux MoE ajustés (`llama-bench`) | 29,5 |
| Module de prédiction (serveur, comme les lignes suivantes) | 34,1 |
| Attentes inutiles retirées | 45,2 |
| Fusions et liste courte de mots | 52,6 |
| Poids réordonnés pour ces cartes | 61,7 |
| Version finale v3 | 64,2 |

Le cache de noyaux sur disque ramène aussi la première réponse d'environ 11 s à 3,5 s.

## 5. Qualité

- **Perplexité :** 4,4963, contre 4,4953 pour la version officielle. L'écart est plus petit que l'erreur de mesure.
- **Mot le plus probable :** le même dans 99,5 % des cas.
- **Nos 61 questions vérifiées automatiquement :** 50 réussies avec la prédiction, 49 sans. Ces scores comptent une seconde chance : les réponses fausses et coupées par la limite de longueur ont été redemandées avec une limite trois fois plus grande. Avant cela, le score avec prédiction était de 43. La version officielle n'a pas passé ces questions : il n'y a donc pas de comparaison directe.

Les résultats ne sont pas identiques au bit près à ceux de la version officielle, car les additions sont faites dans un autre ordre.

Le modèle compressé à 2 bits **se trompe sur des faits**. Pendant l'essai de 30 minutes, il a inventé des noms d'oiseaux (« Buse de choc », « Faucon percnoptère »). Vérifiez les informations importantes.

## 6. Stabilité et chaleur

- 30 minutes sans arrêt : 185 réponses, 94 720 jetons, les mêmes textes à chaque tour, aucun incident du pilote dans le journal de Windows.
- 77 °C au plus sur la carte la plus chaude, avec 3 pauses d'une seconde.
- 214 W en moyenne pour les deux puces ensemble, sans compter le reste des cartes et du PC.
- Plus de 2 700 tests de calcul comparés au processeur, sur les deux cartes, sans échec. Une série a été coupée par la limite de temps.

## 7. Les deux cartes en même temps

Dans v3, les cartes travaillent chacune leur tour. Un prototype les fait travailler ensemble : +6 % sur 12 textes, avec les mêmes jetons. Il n'est pas dans le serveur, et la chaleur l'arrête en moins de 4 minutes de charge continue. Détails : [two-gpu-prototype.md](../two-gpu-prototype.md), en anglais.

Les essais ratés sont dans [what-did-not-work.md](../what-did-not-work.md) et le fonctionnement dans [how-it-works.md](../how-it-works.md), en anglais.
