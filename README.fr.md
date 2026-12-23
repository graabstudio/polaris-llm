# Qwen4-35B sur deux RX 580 : environ 3 fois plus rapide dans llama.cpp

[English version](README.md)

Une modification de [llama.cpp](https://github.com/ggml-org/llama.cpp) (b13638) qui accélère son calcul Vulkan sur nos deux RX 580 de 8 Go, d'anciennes cartes AMD de la famille Polaris. Qwen4-35B-A3B, compressé à 2 bits, écrit à environ **55 jetons par seconde** sous Windows 10. Un jeton est un mot ou un morceau de mot.

> [!NOTE]
> La version publiée ici, v3, a été mesurée sur **un seul PC**, avec **un seul modèle**. Le code a été écrit et testé par une IA (Claude), pilotée par une personne. Ce projet n'est lié ni à AMD, ni à Qwen, ni à llama.cpp. Si vous avez une carte Polaris, vos mesures sont les bienvenues, bonnes ou mauvaises.

## Résultats

En jetons par seconde, même modèle, température 0 :

| Essai | Officiel b13638 | Officiel, file graphique activée | Cette modification |
|---|---|---|---|
| Écriture, `llama-bench` | 8,4 | 12,6 | **39,8** |
| Lecture, `llama-bench` | 147 | 157 | **298** |
| Écriture dans le serveur, 3 demandes courtes, module de prédiction | 11,1 | 20,1 | **64,2** |

La colonne du milieu est la version officielle avec `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`, une option éteinte par défaut. **Si vous cherchez seulement un gain facile, activez-la : cette modification n'est pas nécessaire pour cela.**

Le module de prédiction est un petit module en plus qui devine les mots suivants. Le modèle les vérifie ensuite : le texte reste donc le sien. Dans la dernière ligne, cette modification utilise aussi une liste courte de mots pour ce module, que la version officielle n'a pas.

Les trois demandes courtes ont aussi servi pendant les réglages. Sur 12 autres demandes, pendant 30 minutes, la moyenne est de **55 jetons par seconde**, de 43 à 71 selon le texte. Avec les réglages habituels d'une discussion, et non à température 0, elle est de 53.

La qualité n'a pas changé dans nos essais : perplexité de 4,4963, contre 4,4953 pour la version officielle.

Le détail est dans le [rapport en français](docs/fr/rapport.md). Le protocole, les autres essais et les fichiers bruts sont dans [docs/results.md](docs/results.md), en anglais.

## Limites

- **Les longues conversations sont plus lentes :** 45 tok/s après 7 400 jetons, 35 après 15 000.
- **Le modèle à 2 bits invente des faits.** Cela vient de sa compression, pas de cette modification. Vérifiez ce qui compte.
- **La chaleur.** Notre carte la plus chaude a atteint 77 °C en charge continue. Le lanceur fait une pause à 77 °C et s'arrête à 80 °C. Il ne lit que la température de la puce, pas celle de la mémoire ni de l'alimentation de la carte.
- **Les cartes sont pleines :** le modèle prend environ 7 des 8 Go de chacune. Fermez d'abord les jeux et les autres programmes qui les utilisent.
- **Non essayé :** d'autres cartes, Linux, et d'autres modèles avec v3. Il existe seulement des [essais anciens](docs/what-did-not-work.md) avec Qwen3.5-4B.

## S'en servir

Il faut :

- Windows 10 ou 11, et deux cartes Polaris de 8 Go (RX 470, 480, 570 ou 580 ; seule la RX 580 a été essayée) ;
- un processeur avec AVX2 (Intel depuis 2013, AMD Ryzen) et 16 Go de RAM ;
- 30 Go libres sur un SSD. Le premier fichier du modèle (13 Go) va dans les cartes. Le second (11,5 Go) est une table que llama.cpp lit sur le disque quand il en a besoin. Nous n'avons pas essayé de disque dur ;
- Python 3.11 ou plus récent.

Mettez le dossier dans un chemin court, par exemple `C:\polaris`.

1. **Compiler.** Installez git, CMake, Ninja et le [SDK Vulkan](https://vulkan.lunarg.com/), et extrayez [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) quelque part. Puis :

   ```bat
   set LLVM_MINGW=C:\llvm-mingw
   build.bat
   ```

   Ce fichier télécharge llama.cpp b13638, applique la modification et compile. Aucun programme tout prêt n'est fourni.

2. **Télécharger le modèle** (26 Go, depuis [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)) :

   ```bat
   python scripts\download_models.py
   ```

3. **Démarrer** l'un de ces fichiers et attendre « Ready » :

   | Fichier | Pour quoi | Vitesse d'écriture |
   |---|---|---|
   | `START_FAST.bat` | français, anglais, code, JSON | environ 55 tok/s |
   | `START_MULTILINGUAL.bat` | autres langues | 43 à 47 tok/s |
   | `START_QUALITY.bat` | le modèle réfléchit avant de répondre | même moteur que FAST |
   | `START_BALANCED.bat` | longs documents, jusqu'à 32 768 jetons | 41 tok/s, 35 quand il est plein |

   Discussion sur `http://127.0.0.1:8080`. Pour un programme compatible OpenAI : `http://127.0.0.1:8080/v1`. Le serveur n'est joignable que depuis ce PC, et il refuse les demandes venant d'autres pages web.

**Plus de deux cartes ou puces graphiques ?** Les profils utilisent les appareils Vulkan 0 et 1. Si le PC a aussi une puce graphique intégrée ou une troisième carte, cherchez les numéros des deux cartes avec `vulkaninfo --summary`, puis tapez par exemple `set GGML_VK_VISIBLE_DEVICES=1,2` avant de démarrer.

Pour prendre la modification seule : [patches/polaris-v3-b13638.patch](patches/polaris-v3-b13638.patch). Le fonctionnement et les principaux réglages sont dans [docs/how-it-works.md](docs/how-it-works.md), en anglais. Les scripts affichent leurs messages en anglais ; les questions de `questions.py` sont en français.

## Crédits et licence

Licence MIT, voir [LICENSE](LICENSE). Ce travail repose sur llama.cpp et sur des idées et du code d'autres personnes : voir [CREDITS.md](CREDITS.md).
