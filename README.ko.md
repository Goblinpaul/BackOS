<h1 align="center">BackOS</h1>

<p align="center"><b>Mac과 Windows PC를 하나의 키보드와 마우스로.</b><br>화면 사이를 매끄럽게 넘나들고, Alt-Tab으로 기기 간에 전환하고, 파일을 옮기고, 클립보드를 공유하세요. 무료 오픈 소스입니다.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="최신 릴리스"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="라이선스: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="플랫폼: macOS 및 Windows">
</p>

<p align="center">Toby George Read Kalkman(<a href="https://kalkmancode.co.uk">Kalkman Code</a>)의 <a href="https://github.com/kalkman-code/beamer">Beamer</a>를 바탕으로 한 커뮤니티 포크이며, 그의 작업 위에 만들어 GPL-3.0으로 되돌려 드립니다.<br>BackOS © 2026 GoblinPaul. 원본(upstream)의 저작권 고지는 그대로 유지됩니다.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어** · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="Windows의 BackOS: PC 오른쪽에 Mac이 연결된 Overview 페이지">
  </picture>
</p>

## 작동 방식

Mac과 PC를 나란히 두세요. 마우스를 한쪽 화면의 가장자리 밖으로 움직이면 포인터가 다른 컴퓨터에 나타납니다.
키보드는 포인터를 따라가며, 복사와 붙여넣기도 두 컴퓨터 사이에서 동작합니다.

## 3단계로 시작하기

1. [릴리스 페이지](https://github.com/Goblinpaul/BackOS/releases/latest)에서 각 컴퓨터용 BackOS를 **다운로드**합니다(자세한 내용은 아래 참고).
2. **두 기기에서 모두 실행합니다.** 같은 로컬 네트워크에 있어야 합니다.
3. **페어링합니다.** PC에서 **Pair Nearby…**(또는 **Enter Code…**)를 클릭하고 두 화면에 표시된 코드를 확인하세요. 끝났습니다. 이제 마우스를 건너편으로 움직여 보세요.

## BackOS가 Beamer에 더한 것

- **기기 간 Alt-Tab:** PC에서 Alt+Tab을 눌러 Mac 창을 선택합니다. 미리보기 썸네일은 선택 사항입니다.
- **파일:** 탐색기에서 복사해 반대편으로 옮기고 Finder에 붙여넣습니다(반대도 가능). 진행률 표시와 취소를 지원합니다.
- **클립보드 기록**을 양쪽에서 사용할 수 있으며, 비밀번호 관리자에서 복사한 내용은 민감 정보로 표시되어 저장되지 않습니다.
- **주석을 달 수 있는 화면 캡처**와 16진수 값을 복사해 주는 색상 추출기.
- **더 똑똑한 재연결:** 상대 기기의 IP가 바뀐 뒤에도 감시 기능이 다시 찾아냅니다.
- **영어, 포르투갈어(브라질), 그리고 Beamer의 다른 언어로 제공되는 인터페이스**로, 시스템 언어에 맞춰 선택됩니다.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="기기 간 Alt-Tab: PC와 Mac의 창을 하나의 격자에 표시하고 아래에 최근 캡처를 보여 주는 화면">
  </picture>
  <br><sub>Alt+Tab은 두 컴퓨터의 창을 하나의 격자에 보여 주고, 최근 화면 캡처도 함께 표시합니다.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Appearance 및 Language 설정: 라이트, 다크 또는 시스템 테마와 앱 언어">
  </picture>
  <br><sub>Windows에 맞춘 라이트 또는 다크 테마와 원하는 언어를 재시작 없이 적용합니다.</sub>
</p>

## BackOS 다운로드

[릴리스 페이지](https://github.com/Goblinpaul/BackOS/releases/latest)에서 최신 빌드를 받으세요.

| 플랫폼 | 파일 | 참고 |
|---|---|---|
| Windows 10 및 11 | `BackOS-Setup.exe` | 코드 서명되지 않음: SmartScreen이 경고를 표시합니다. **More info → Run anyway**를 선택하세요. |
| macOS 13 이상 | `BackOS.dmg` | 공증되지 않음: 처음에는 앱을 마우스 오른쪽 버튼으로 클릭해 **Open**을 선택하세요. 그다음 요청이 나오면 손쉬운 사용, 입력 모니터링, 화면 기록 권한을 허용하세요. |

두 기기에 모두 BackOS를 설치하고 실행한 뒤, 화면에 표시된 코드로 페어링하세요.
두 기기는 같은 로컬 네트워크에 있어야 합니다. BackOS는 Beamer와 같은 포트(TCP 24820 및
UDP 24821)를 사용하므로, BackOS를 실행하기 전에 Beamer를 종료하세요.

## 오픈 소스

BackOS는 커뮤니티에 되돌려 드리는 우리의 기여입니다. Beamer를 바탕으로 하며, 우리가 추가한 모든 것은
같은 GPL-3.0 라이선스로 공개됩니다. 자유롭게 사용하고, 연구하고, 수정하고, 공유할 수 있습니다. 계정도,
구독도, 추적도 없습니다. 인터넷으로 보내는 요청은 GitHub에서의 선택적인 하루 한 번의 업데이트 확인뿐입니다.
버그 제보, 아이디어, 풀 리퀘스트는 영어 또는 포르투갈어로 환영합니다.

---

전체 문서는 영어로 제공됩니다. [README.md](README.md)를 참고하세요.
