<h1 align="center">BackOS</h1>

<p align="center"><b>Una tastiera e un mouse per il tuo Mac e il tuo PC Windows.</b><br>Passa da uno schermo all'altro, cambia finestra tra i computer con Alt-Tab, sposta file e condividi gli appunti. Gratuito e open source.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Ultima versione"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Licenza: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Piattaforme: macOS e Windows">
</p>

<p align="center">Un fork della community di <a href="https://github.com/kalkman-code/beamer">Beamer</a>, di Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), costruito sul suo lavoro e restituito sotto GPL-3.0.<br>BackOS © 2026 GoblinPaul. Gli avvisi di copyright del progetto originale sono mantenuti.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Italiano** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS su Windows: la pagina Overview, con un Mac collegato a destra del PC">
  </picture>
</p>

## Come funziona

Metti il Mac e il PC uno accanto all'altro. Porta il mouse oltre il bordo di uno schermo e il puntatore compare sull'altro computer.
La tastiera segue il puntatore, e copia e incolla funziona tra i due.

## Inizia in 3 passaggi

1. **Scarica** BackOS per ciascun computer dalla [pagina delle release](https://github.com/Goblinpaul/BackOS/releases/latest) (dettagli sotto).
2. **Aprilo su entrambe le macchine.** Devono essere sulla stessa rete locale.
3. **Associale.** Sul PC, fai clic su **Pair Nearby…** (oppure **Enter Code…**) e conferma il codice mostrato su entrambi gli schermi. Fatto: sposta il mouse dall'altra parte.

## Cosa aggiunge BackOS a Beamer

- **Alt-Tab tra le macchine:** premi Alt+Tab sul PC per scegliere una finestra del Mac, con miniature opzionali.
- **File:** copia in Esplora file, sposta dall'altra parte, incolla nel Finder (e viceversa), con avanzamento e annullamento.
- **Cronologia degli appunti** su entrambi i lati; le copie provenienti dai gestori di password sono contrassegnate come sensibili e mai salvate.
- **Cattura dello schermo con annotazioni** e un selettore colore che copia il valore esadecimale.
- **Riconnessioni più intelligenti:** un controllo che ritrova l'altra macchina dopo il cambio del suo IP.
- **Interfaccia in inglese, portoghese (Brasile) e nelle altre lingue di Beamer**, scelta in base alla lingua del sistema.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab tra le macchine: finestre del PC e del Mac in un'unica griglia, con le catture recenti sotto">
  </picture>
  <br><sub>Alt+Tab mostra le finestre di entrambi i computer in un'unica griglia, insieme alle tue catture dello schermo recenti.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Impostazioni Appearance e Language: tema chiaro, scuro o di sistema, e lingua dell'app">
  </picture>
  <br><sub>Tema chiaro o scuro in base a Windows, e la lingua che preferisci, applicati senza riavviare.</sub>
</p>

## Scarica BackOS

Ottieni l'ultima build dalla [pagina delle release](https://github.com/Goblinpaul/BackOS/releases/latest).

| Piattaforma | File | Note |
|---|---|---|
| Windows 10 e 11 | `BackOS-Setup.exe` | Non firmato: SmartScreen mostra un avviso. Scegli **More info → Run anyway**. |
| macOS 13 o successivo | `BackOS.dmg` | Non notarizzato: la prima volta, fai clic destro sull'app e scegli **Open**. Poi concedi Accessibilità, Monitoraggio input e Registrazione schermo quando richiesto. |

Installa BackOS su entrambe le macchine, aprilo su entrambe e associale con il codice mostrato a schermo.
Entrambe le macchine devono essere sulla stessa rete locale. BackOS usa le stesse porte di Beamer (TCP 24820 e
UDP 24821), quindi chiudi Beamer prima di avviare BackOS.

## Open source

BackOS è il nostro contributo restituito alla community. Si basa su Beamer, e tutto ciò che abbiamo aggiunto
è rilasciato con la stessa licenza GPL-3.0: libero da usare, studiare, modificare e condividere. Nessun account, nessun
abbonamento e nessun tracciamento: l'unica richiesta a internet è un controllo giornaliero e facoltativo degli
aggiornamenti su GitHub. Segnalazioni di bug, idee e pull request sono benvenute, in inglese o portoghese.

---

La documentazione completa è in inglese: vedi [README.md](README.md).
