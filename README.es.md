<h1 align="center">BackOS</h1>

<p align="center"><b>Un teclado y un ratón para tu Mac y tu PC con Windows.</b><br>Pasa de una pantalla a otra, cambia de ventana con Alt-Tab entre equipos, mueve archivos y comparte el portapapeles. Gratis y de código abierto.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Última versión"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Licencia: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Plataformas: macOS y Windows">
</p>

<p align="center">Un fork comunitario de <a href="https://github.com/kalkman-code/beamer">Beamer</a>, de Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), construido sobre su trabajo y devuelto bajo la GPL-3.0.<br>BackOS © 2026 GoblinPaul. Se conservan los avisos de copyright del proyecto original.</p>

[English](README.md) · [Português](README.pt-BR.md) · **Español** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS en Windows: la página Overview, con un Mac conectado a la derecha del PC">
  </picture>
</p>

## Cómo funciona

Coloca el Mac y el PC uno al lado del otro. Saca el ratón por el borde de una pantalla y el puntero aparece en el otro ordenador.
El teclado sigue al puntero, y copiar y pegar funciona entre ambos.

## Empieza en 3 pasos

1. **Descarga** BackOS para cada ordenador desde la [página de releases](https://github.com/Goblinpaul/BackOS/releases/latest) (detalles abajo).
2. **Ábrelo en ambos equipos.** Deben estar en la misma red local.
3. **Empareja.** En el PC, haz clic en **Pair Nearby…** (o **Enter Code…**) y confirma el código que aparece en las dos pantallas. Listo: mueve el ratón al otro lado.

## Lo que BackOS añade a Beamer

- **Alt-Tab entre equipos:** pulsa Alt+Tab en el PC para elegir una ventana del Mac, con miniaturas opcionales.
- **Archivos:** copia en el Explorador, mueve al otro lado y pega en el Finder (y al revés), con progreso y cancelación.
- **Historial del portapapeles** en ambos lados; lo que viene de gestores de contraseñas se marca como sensible y nunca se guarda.
- **Captura de pantalla con anotaciones** y un selector de color que copia el valor hexadecimal.
- **Reconexión más inteligente:** un vigilante que vuelve a encontrar el otro equipo cuando cambia su IP.
- **Interfaz en inglés, portugués (Brasil) y los demás idiomas de Beamer**, elegida según el idioma del sistema.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab entre equipos: ventanas del PC y del Mac en una sola cuadrícula, con capturas recientes debajo">
  </picture>
  <br><sub>Alt+Tab muestra las ventanas de ambos ordenadores en una sola cuadrícula, junto con tus capturas de pantalla recientes.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Ajustes de Appearance y Language: tema claro, oscuro o del sistema, e idioma de la aplicación">
  </picture>
  <br><sub>Tema claro u oscuro según Windows, y el idioma que elijas, aplicados sin reiniciar.</sub>
</p>

## Descargar BackOS

Obtén la última versión en la [página de releases](https://github.com/Goblinpaul/BackOS/releases/latest).

| Plataforma | Archivo | Notas |
|---|---|---|
| Windows 10 y 11 | `BackOS-Setup.exe` | Sin firma de código: SmartScreen muestra una advertencia. Elige **More info → Run anyway**. |
| macOS 13 o posterior | `BackOS.dmg` | Sin notarizar: la primera vez, haz clic derecho en la app y elige **Open**. Después concede Accesibilidad, Monitorización de entrada y Grabación de pantalla cuando se te pida. |

Instala BackOS en ambos equipos, ábrelo en los dos y empareja con el código que aparece en pantalla.
Ambos equipos deben estar en la misma red local. BackOS usa los mismos puertos que Beamer (TCP 24820 y
UDP 24821), así que cierra Beamer antes de ejecutar BackOS.

## Código abierto

BackOS es nuestra contribución de vuelta a la comunidad. Se apoya en Beamer, y todo lo que hemos añadido
se publica bajo la misma licencia GPL-3.0: libre para usar, estudiar, modificar y compartir. Sin cuenta, sin
suscripción y sin rastreo: la única petición a internet es una comprobación diaria y opcional de
actualizaciones en GitHub. Se agradecen informes de errores, ideas y pull requests, en inglés o portugués.

---

La documentación completa está en inglés: consulta [README.md](README.md).
