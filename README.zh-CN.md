<h1 align="center">BackOS</h1>

<p align="center"><b>一套键盘和鼠标，同时控制你的 Mac 和 Windows 电脑。</b><br>在屏幕之间自由滑动，用 Alt-Tab 在两台电脑间切换窗口，移动文件并共享剪贴板。免费且开源。</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="最新版本"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="许可证：GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="平台：macOS 和 Windows">
</p>

<p align="center">这是 <a href="https://github.com/kalkman-code/beamer">Beamer</a> 的社区分支。Beamer 由 Toby George Read Kalkman（<a href="https://kalkmancode.co.uk">Kalkman Code</a>）开发；本项目在其成果之上构建，并以 GPL-3.0 回馈社区。<br>BackOS © 2026 GoblinPaul。上游项目的版权声明均予保留。</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="Windows 上的 BackOS：Overview 页面，右侧连接着一台 Mac">
  </picture>
</p>

## 工作原理

把 Mac 和电脑并排摆放。将鼠标移出一块屏幕的边缘，指针就会出现在另一台电脑上。
键盘跟随指针，复制和粘贴也可以在两台电脑之间使用。

## 3 步上手

1. **下载：**在[发布页面](https://github.com/Goblinpaul/BackOS/releases/latest)为每台电脑下载 BackOS（详见下文）。
2. **在两台电脑上都打开它。**两台电脑必须处于同一个局域网。
3. **配对。**在 Windows 电脑上点击 **Pair Nearby…**（或 **Enter Code…**），并确认两块屏幕上显示的代码。完成：现在可以把鼠标移到另一台电脑了。

## BackOS 在 Beamer 之上新增的功能

- **跨电脑 Alt-Tab：**在 Windows 电脑上按 Alt+Tab 即可选择 Mac 的窗口，可选显示缩略图。
- **文件：**在资源管理器中复制，移到另一台电脑，在 Finder 中粘贴（反向亦可），并显示进度、支持取消。
- **剪贴板历史**两端均可用；来自密码管理器的复制内容会被标记为敏感，且绝不保存。
- **带标注的截屏**，以及可复制十六进制值的取色器。
- **更智能的重连：**当另一台电脑的 IP 变化后，由监视程序重新找到它。
- **界面支持英语、巴西葡萄牙语以及 Beamer 的其他语言**，根据系统语言自动选择。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="跨电脑 Alt-Tab：Windows 电脑和 Mac 的窗口显示在同一个网格中，下方是最近的截图">
  </picture>
  <br><sub>Alt+Tab 会把两台电脑的窗口显示在同一个网格中，并附上你最近的截屏。</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Appearance 和 Language 设置：浅色、深色或跟随系统的主题，以及应用语言">
  </picture>
  <br><sub>浅色或深色主题跟随 Windows，语言由你选择，无需重启即可生效。</sub>
</p>

## 下载 BackOS

请从[发布页面](https://github.com/Goblinpaul/BackOS/releases/latest)获取最新版本。

| 平台 | 文件 | 说明 |
|---|---|---|
| Windows 10 和 11 | `BackOS-Setup.exe` | 未进行代码签名：SmartScreen 会显示警告。请选择 **More info → Run anyway**。 |
| macOS 13 或更高版本 | `BackOS.dmg` | 未经公证：首次打开时，请右键点击应用并选择 **Open**。之后在系统提示时授予辅助功能、输入监控和屏幕录制权限。 |

在两台电脑上都安装并打开 BackOS，然后用屏幕上显示的代码进行配对。
两台电脑必须处于同一个局域网。BackOS 使用与 Beamer 相同的端口（TCP 24820 和
UDP 24821），因此运行 BackOS 之前请先退出 Beamer。

## 开源

BackOS 是我们对社区的回馈。它建立在 Beamer 之上，我们新增的所有内容
均以相同的 GPL-3.0 许可证发布：可自由使用、研究、修改和分享。无需账号、无需订阅、
无任何跟踪：唯一的联网请求是在 GitHub 上进行的可选的每日更新检查。
欢迎提交缺陷报告、想法和 pull request，可使用英语或葡萄牙语。

---

完整文档为英文：请参阅 [README.md](README.md)。
