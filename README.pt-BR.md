<h1 align="center">BackOS</h1>

<p align="center"><b>Um teclado e um mouse para o seu Mac e o seu PC Windows.</b><br>Deslize entre as telas, use Alt-Tab entre as máquinas, mova arquivos e compartilhe a área de transferência. Gratuito e de código aberto.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Última versão"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Licença: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Plataformas: macOS e Windows">
</p>

<p align="center">Um fork da comunidade do <a href="https://github.com/kalkman-code/beamer">Beamer</a>, de Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), construído sobre o trabalho dele e devolvido sob a GPL-3.0.<br>BackOS © 2026 GoblinPaul. Os avisos de copyright do projeto original foram mantidos.</p>

[English](README.md) · **Português** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS no Windows: a página Visão geral, com um Mac conectado à direita do PC">
  </picture>
</p>

## Como funciona

Coloque o Mac e o PC lado a lado. Tire o mouse pela borda de uma tela e o ponteiro aparece no outro computador.
O teclado acompanha o ponteiro, e copiar e colar funciona entre os dois.

## Comece em 3 passos

1. **Baixe** o BackOS para cada computador na [página de releases](https://github.com/Goblinpaul/BackOS/releases/latest) (detalhes abaixo).
2. **Abra nos dois computadores.** Eles precisam estar na mesma rede local.
3. **Pareie.** No PC, clique em **Parear por Perto…** (ou **Digitar Código…**) e confirme o código mostrado nas duas telas. Pronto: é só mover o mouse para o outro lado.

## O que o BackOS acrescenta ao Beamer

- **Alt-Tab entre máquinas:** pressione Alt+Tab no PC para escolher uma janela do Mac, com miniaturas opcionais.
- **Arquivos:** copie no Explorer, mova para o outro lado e cole no Finder (e vice-versa), com progresso e cancelamento.
- **Histórico da área de transferência** nos dois lados; o que vem de gerenciadores de senhas é marcado como sensível e nunca é guardado.
- **Captura de tela com anotação** e um conta-gotas de cor que copia o valor hexadecimal.
- **Reconexão mais inteligente:** um vigia que reencontra a outra máquina depois que o IP dela muda.
- **Interface em inglês, português (Brasil) e nos outros idiomas do Beamer**, escolhida pelo idioma do sistema.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab entre máquinas: janelas do PC e do Mac em uma só grade, com capturas recentes abaixo">
  </picture>
  <br><sub>O Alt+Tab mostra as janelas dos dois computadores em uma só grade, junto com suas capturas de tela recentes.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Configurações de Aparência e Idioma: tema claro, escuro ou do sistema, e o idioma do aplicativo">
  </picture>
  <br><sub>Tema claro ou escuro seguindo o Windows, e o idioma de sua escolha, aplicados sem reiniciar.</sub>
</p>

## Baixar o BackOS

Pegue a versão mais recente na [página de releases](https://github.com/Goblinpaul/BackOS/releases/latest).

| Plataforma | Arquivo | Observações |
|---|---|---|
| Windows 10 e 11 | `BackOS-Setup.exe` | Sem assinatura de código: o SmartScreen mostra um aviso. Escolha **Mais informações → Executar assim mesmo**. |
| macOS 13 ou posterior | `BackOS.dmg` | Sem notarização: na primeira vez, clique com o botão direito no app e escolha **Abrir**. Depois conceda Acessibilidade, Monitoramento de Entrada e Gravação de Tela quando solicitado. |

Instale o BackOS nas duas máquinas, abra nas duas e pareie com o código mostrado na tela.
As duas máquinas precisam estar na mesma rede local. O BackOS usa as mesmas portas do Beamer (TCP 24820 e
UDP 24821); por isso, feche o Beamer antes de abrir o BackOS.

## Código aberto

O BackOS é a nossa contribuição de volta para a comunidade. Ele se apoia no Beamer, e tudo o que acrescentamos
é publicado sob a mesma licença GPL-3.0: livre para usar, estudar, modificar e compartilhar. Sem conta, sem
assinatura e sem rastreamento: a única requisição à internet é uma verificação diária de atualização no
GitHub, opcional. Relatos de bugs, ideias e pull requests são bem-vindos, em inglês ou português.

---

A documentação completa está em inglês: veja o [README.md](README.md).
