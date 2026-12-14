<h1 align="center">BackOS</h1>

<p align="center"><b>Eine Tastatur und eine Maus für Ihren Mac und Ihren Windows-PC.</b><br>Wechseln Sie nahtlos zwischen den Bildschirmen, schalten Sie mit Alt-Tab zwischen den Rechnern um, verschieben Sie Dateien und teilen Sie die Zwischenablage. Kostenlos und Open Source.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Neueste Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Lizenz: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Plattformen: macOS und Windows">
</p>

<p align="center">Ein Community-Fork von <a href="https://github.com/kalkman-code/beamer">Beamer</a> von Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), aufgebaut auf seiner Arbeit und unter der GPL-3.0 zurückgegeben.<br>BackOS © 2026 GoblinPaul. Die Copyright-Hinweise des Originalprojekts bleiben erhalten.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · **Deutsch** · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS unter Windows: die Seite Overview, mit einem Mac rechts neben dem PC">
  </picture>
</p>

## So funktioniert es

Stellen Sie Mac und PC nebeneinander. Bewegen Sie die Maus über den Rand eines Bildschirms hinaus, und der Zeiger erscheint auf dem anderen Computer.
Die Tastatur folgt dem Zeiger, und Kopieren und Einfügen funktioniert über beide Rechner hinweg.

## In 3 Schritten loslegen

1. **Laden Sie** BackOS für jeden Computer von der [Releases-Seite](https://github.com/Goblinpaul/BackOS/releases/latest) **herunter** (Details unten).
2. **Öffnen Sie es auf beiden Rechnern.** Sie müssen im selben lokalen Netzwerk sein.
3. **Koppeln Sie sie.** Klicken Sie am PC auf **Pair Nearby…** (oder **Enter Code…**) und bestätigen Sie den Code, der auf beiden Bildschirmen angezeigt wird. Fertig: Bewegen Sie die Maus hinüber.

## Was BackOS zu Beamer hinzufügt

- **Alt-Tab über Rechnergrenzen:** Drücken Sie am PC Alt+Tab, um ein Mac-Fenster auszuwählen, optional mit Vorschaubildern.
- **Dateien:** im Explorer kopieren, hinüberziehen, im Finder einfügen (und umgekehrt), mit Fortschrittsanzeige und Abbruch.
- **Zwischenablage-Verlauf** auf beiden Seiten; Kopien aus Passwortmanagern werden als sensibel markiert und nie gespeichert.
- **Bildschirmaufnahme mit Anmerkungen** und eine Farbauswahl, die den Hex-Wert kopiert.
- **Intelligenteres Wiederverbinden:** eine Überwachung, die den anderen Rechner nach einer IP-Änderung wiederfindet.
- **Oberfläche auf Englisch, Portugiesisch (Brasilien) und in den weiteren Beamer-Sprachen**, gewählt nach Ihrer Systemsprache.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab über Rechnergrenzen: Fenster von PC und Mac in einem Raster, darunter die letzten Aufnahmen">
  </picture>
  <br><sub>Alt+Tab zeigt die Fenster beider Computer in einem Raster, dazu Ihre letzten Bildschirmaufnahmen.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Einstellungen für Appearance und Language: helles, dunkles oder Systemdesign sowie die App-Sprache">
  </picture>
  <br><sub>Helles oder dunkles Design passend zu Windows und die Sprache Ihrer Wahl, ohne Neustart übernommen.</sub>
</p>

## BackOS herunterladen

Holen Sie sich den neuesten Build von der [Releases-Seite](https://github.com/Goblinpaul/BackOS/releases/latest).

| Plattform | Datei | Hinweise |
|---|---|---|
| Windows 10 und 11 | `BackOS-Setup.exe` | Nicht codesigniert: SmartScreen zeigt eine Warnung an. Wählen Sie **More info → Run anyway**. |
| macOS 13 oder neuer | `BackOS.dmg` | Nicht notarisiert: Klicken Sie beim ersten Mal mit der rechten Maustaste auf die App und wählen Sie **Open**. Erteilen Sie danach Bedienungshilfen, Eingabeüberwachung und Bildschirmaufnahme, wenn Sie dazu aufgefordert werden. |

Installieren Sie BackOS auf beiden Rechnern, öffnen Sie es auf beiden und koppeln Sie sie mit dem auf dem Bildschirm angezeigten Code.
Beide Rechner müssen im selben lokalen Netzwerk sein. BackOS verwendet dieselben Ports wie Beamer (TCP 24820 und
UDP 24821); beenden Sie daher Beamer, bevor Sie BackOS starten.

## Open Source

BackOS ist unser Beitrag zurück an die Community. Es baut auf Beamer auf, und alles, was wir hinzugefügt haben,
wird unter derselben GPL-3.0-Lizenz veröffentlicht: frei nutzbar, studierbar, veränderbar und weitergebbar. Kein Konto, kein
Abonnement und kein Tracking: Die einzige Anfrage ins Internet ist eine optionale tägliche Update-Prüfung auf
GitHub. Fehlerberichte, Ideen und Pull Requests sind willkommen, auf Englisch oder Portugiesisch.

---

Die vollständige Dokumentation ist auf Englisch: siehe [README.md](README.md).
