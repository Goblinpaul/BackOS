<h1 align="center">BackOS</h1>

<p align="center"><b>Одна клавиатура и одна мышь для вашего Mac и компьютера с Windows.</b><br>Переходите между экранами, переключайтесь между компьютерами по Alt-Tab, переносите файлы и делитесь буфером обмена. Бесплатно и с открытым исходным кодом.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Последний релиз"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Лицензия: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Платформы: macOS и Windows">
</p>

<p align="center">Форк от сообщества для <a href="https://github.com/kalkman-code/beamer">Beamer</a> Тоби Джорджа Рида Калкмана (<a href="https://kalkmancode.co.uk">Kalkman Code</a>), созданный на основе его работы и возвращённый сообществу под GPL-3.0.<br>BackOS © 2026 GoblinPaul. Уведомления об авторских правах исходного проекта сохранены.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Русский** · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="BackOS в Windows: страница Overview, справа от ПК подключён Mac">
  </picture>
</p>

## Как это работает

Поставьте Mac и ПК рядом. Выведите мышь за край одного экрана, и указатель появится на другом компьютере.
Клавиатура следует за указателем, а копирование и вставка работают между обоими компьютерами.

## Начало работы за 3 шага

1. **Скачайте** BackOS для каждого компьютера на [странице релизов](https://github.com/Goblinpaul/BackOS/releases/latest) (подробности ниже).
2. **Откройте его на обоих компьютерах.** Они должны находиться в одной локальной сети.
3. **Выполните сопряжение.** На ПК нажмите **Pair Nearby…** (или **Enter Code…**) и подтвердите код, показанный на обоих экранах. Готово: переведите мышь на другой компьютер.

## Что BackOS добавляет к Beamer

- **Alt-Tab между компьютерами:** нажмите Alt+Tab на ПК, чтобы выбрать окно Mac, с необязательными миниатюрами.
- **Файлы:** копируйте в Проводнике, переносите на другой компьютер и вставляйте в Finder (и наоборот), с индикатором прогресса и отменой.
- **История буфера обмена** с обеих сторон; то, что скопировано из менеджеров паролей, помечается как конфиденциальное и никогда не сохраняется.
- **Снимок экрана с пометками** и пипетка, копирующая шестнадцатеричное значение цвета.
- **Более умное переподключение:** наблюдатель, который снова находит второй компьютер после смены его IP-адреса.
- **Интерфейс на английском, португальском (Бразилия) и других языках Beamer**; язык выбирается по языку системы.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Alt-Tab между компьютерами: окна ПК и Mac в одной сетке, ниже недавние снимки">
  </picture>
  <br><sub>Alt+Tab показывает окна обоих компьютеров в одной сетке, а также ваши недавние снимки экрана.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Настройки Appearance и Language: светлая, тёмная или системная тема и язык приложения">
  </picture>
  <br><sub>Светлая или тёмная тема в соответствии с Windows и язык на ваш выбор применяются без перезапуска.</sub>
</p>

## Скачать BackOS

Последнюю сборку можно получить на [странице релизов](https://github.com/Goblinpaul/BackOS/releases/latest).

| Платформа | Файл | Примечания |
|---|---|---|
| Windows 10 и 11 | `BackOS-Setup.exe` | Без цифровой подписи кода: SmartScreen показывает предупреждение. Выберите **More info → Run anyway**. |
| macOS 13 или новее | `BackOS.dmg` | Без нотаризации: в первый раз щёлкните приложение правой кнопкой мыши и выберите **Open**. Затем, когда система запросит, предоставьте доступ к универсальному доступу, мониторингу ввода и записи экрана. |

Установите BackOS на обоих компьютерах, откройте его на обоих и выполните сопряжение по коду, показанному на экране.
Оба компьютера должны находиться в одной локальной сети. BackOS использует те же порты, что и Beamer (TCP 24820 и
UDP 24821), поэтому закройте Beamer перед запуском BackOS.

## Открытый исходный код

BackOS — наш вклад, который мы возвращаем сообществу. Он опирается на Beamer, и всё, что мы добавили,
выпускается под той же лицензией GPL-3.0: свободно использовать, изучать, изменять и распространять. Без учётной записи, без
подписки и без отслеживания: единственный запрос в интернет — необязательная ежедневная проверка обновлений на
GitHub. Сообщения об ошибках, идеи и pull request приветствуются на английском или португальском.

---

Полная документация доступна на английском: см. [README.md](README.md).
