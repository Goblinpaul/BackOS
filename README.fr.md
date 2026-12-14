<h1 align="center">BackOS</h1>

<p align="center"><b>Un clavier et une souris pour votre Mac et votre PC Windows.</b><br>Passez d'un écran à l'autre, basculez entre les machines avec Alt-Tab, déplacez des fichiers et partagez le presse-papiers. Gratuit et open source.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Dernière version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Licence : GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Plateformes : macOS et Windows">
</p>

<p align="center">Un fork communautaire de <a href="https://github.com/kalkman-code/beamer">Beamer</a>, de Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), construit sur son travail et rendu sous GPL-3.0.<br>BackOS © 2026 GoblinPaul. Les mentions de copyright du projet d'origine sont conservées.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · **Français** · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS sous Windows : la page Overview, avec un Mac connecté à droite du PC">
  </picture>
</p>

## Comment ça marche

Placez le Mac et le PC côte à côte. Faites sortir la souris par le bord d'un écran et le pointeur apparaît sur l'autre ordinateur.
Le clavier suit le pointeur, et le copier-coller fonctionne entre les deux.

## Prise en main en 3 étapes

1. **Téléchargez** BackOS pour chaque ordinateur depuis la [page des releases](https://github.com/Goblinpaul/BackOS/releases/latest) (détails ci-dessous).
2. **Ouvrez-le sur les deux machines.** Elles doivent être sur le même réseau local.
3. **Associez-les.** Sur le PC, cliquez sur **Pair Nearby…** (ou **Enter Code…**) et confirmez le code affiché sur les deux écrans. C'est fait : déplacez la souris de l'autre côté.

## Ce que BackOS ajoute à Beamer

- **Alt-Tab entre les machines :** appuyez sur Alt+Tab sur le PC pour choisir une fenêtre du Mac, avec des vignettes en option.
- **Fichiers :** copiez dans l'Explorateur, déplacez de l'autre côté, collez dans le Finder (et inversement), avec progression et annulation.
- **Historique du presse-papiers** des deux côtés ; les copies issues de gestionnaires de mots de passe sont marquées comme sensibles et jamais enregistrées.
- **Capture d'écran avec annotation** et un sélecteur de couleur qui copie la valeur hexadécimale.
- **Reconnexions plus intelligentes :** un observateur qui retrouve l'autre machine après un changement d'adresse IP.
- **Interface en anglais, en portugais (Brésil) et dans les autres langues de Beamer**, choisie selon la langue du système.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab entre les machines : fenêtres du PC et du Mac dans une seule grille, avec les captures récentes en dessous">
  </picture>
  <br><sub>Alt+Tab affiche les fenêtres des deux ordinateurs dans une seule grille, avec vos captures d'écran récentes.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Réglages Appearance et Language : thème clair, sombre ou du système, et langue de l'application">
  </picture>
  <br><sub>Thème clair ou sombre selon Windows, et langue de votre choix, appliqués sans redémarrage.</sub>
</p>

## Télécharger BackOS

Récupérez la dernière version sur la [page des releases](https://github.com/Goblinpaul/BackOS/releases/latest).

| Plateforme | Fichier | Remarques |
|---|---|---|
| Windows 10 et 11 | `BackOS-Setup.exe` | Non signé : SmartScreen affiche un avertissement. Choisissez **More info → Run anyway**. |
| macOS 13 ou version ultérieure | `BackOS.dmg` | Non notarisé : la première fois, faites un clic droit sur l'app et choisissez **Open**. Accordez ensuite Accessibilité, Surveillance de l'entrée et Enregistrement de l'écran lorsque c'est demandé. |

Installez BackOS sur les deux machines, ouvrez-le sur les deux et associez-les avec le code affiché à l'écran.
Les deux machines doivent être sur le même réseau local. BackOS utilise les mêmes ports que Beamer (TCP 24820 et
UDP 24821) : quittez donc Beamer avant de lancer BackOS.

## Open source

BackOS est notre contribution en retour à la communauté. Il repose sur Beamer, et tout ce que nous avons ajouté
est publié sous la même licence GPL-3.0 : libre d'utilisation, d'étude, de modification et de partage. Pas de compte, pas
d'abonnement et aucun suivi : la seule requête vers internet est une vérification quotidienne et facultative des
mises à jour sur GitHub. Les rapports de bugs, idées et pull requests sont les bienvenus, en anglais ou en portugais.

---

La documentation complète est en anglais : voir [README.md](README.md).
