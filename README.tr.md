<h1 align="center">BackOS</h1>

<p align="center"><b>Mac'iniz ve Windows bilgisayarınız için tek klavye, tek fare.</b><br>Ekranlar arasında kayarak geçin, Alt-Tab ile makineler arasında geçiş yapın, dosya taşıyın ve panoyu paylaşın. Ücretsiz ve açık kaynak.</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="Son sürüm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="Lisans: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="Platformlar: macOS ve Windows">
</p>

<p align="center">Toby George Read Kalkman'ın (<a href="https://kalkmancode.co.uk">Kalkman Code</a>) <a href="https://github.com/kalkman-code/beamer">Beamer</a> projesinin topluluk fork'u; onun çalışmasının üzerine kuruldu ve GPL-3.0 altında topluluğa geri verildi.<br>BackOS © 2026 GoblinPaul. Üst projenin telif hakkı bildirimleri korunmuştur.</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · [हिन्दी](README.hi.md) · [العربية](README.ar.md) · **Türkçe** · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="Windows'ta BackOS: Overview sayfası, bilgisayarın sağında bağlı bir Mac">
  </picture>
</p>

## Nasıl çalışır

Mac'i ve bilgisayarı yan yana koyun. Fareyi bir ekranın kenarından dışarı taşırın, imleç diğer bilgisayarda belirir.
Klavye imleci takip eder; kopyalama ve yapıştırma da ikisi arasında çalışır.

## 3 adımda başlayın

1. Her bilgisayar için BackOS'u [sürümler sayfasından](https://github.com/Goblinpaul/BackOS/releases/latest) **indirin** (ayrıntılar aşağıda).
2. **İki makinede de açın.** İkisi de aynı yerel ağda olmalıdır.
3. **Eşleştirin.** Bilgisayarda **Pair Nearby…** (veya **Enter Code…**) düğmesine tıklayın ve iki ekranda görünen kodu onaylayın. Bu kadar: fareyi karşıya taşıyın.

## BackOS'un Beamer'a kattıkları

- **Makineler arası Alt-Tab:** Mac penceresi seçmek için bilgisayarda Alt+Tab'a basın; küçük resimler isteğe bağlıdır.
- **Dosyalar:** Gezgin'de kopyalayın, karşıya taşıyın, Finder'da yapıştırın (ve tersi); ilerleme göstergesi ve iptal imkânıyla.
- **Pano geçmişi** iki tarafta da var; parola yöneticilerinden gelen kopyalar hassas olarak işaretlenir ve asla saklanmaz.
- **Not eklenebilen ekran görüntüsü** ve onaltılık değeri kopyalayan bir renk seçici.
- **Daha akıllı yeniden bağlanma:** diğer makinenin IP'si değiştikten sonra onu yeniden bulan bir izleyici.
- **İngilizce, Portekizce (Brezilya) ve Beamer'ın diğer dillerinde arayüz**; sistem dilinize göre seçilir.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="Makineler arası Alt-Tab: bilgisayar ve Mac pencereleri tek bir ızgarada, altta son ekran görüntüleri">
  </picture>
  <br><sub>Alt+Tab, iki bilgisayarın pencerelerini tek bir ızgarada ve son ekran görüntülerinizle birlikte gösterir.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Appearance ve Language ayarları: açık, koyu veya sistem teması ve uygulama dili">
  </picture>
  <br><sub>Windows'u izleyen açık veya koyu tema ve seçtiğiniz dil, yeniden başlatmadan uygulanır.</sub>
</p>

## BackOS'u indirin

En son sürümü [sürümler sayfasından](https://github.com/Goblinpaul/BackOS/releases/latest) alın.

| Platform | Dosya | Notlar |
|---|---|---|
| Windows 10 ve 11 | `BackOS-Setup.exe` | Kod imzalı değil: SmartScreen bir uyarı gösterir. **More info → Run anyway** seçeneğini seçin. |
| macOS 13 veya üzeri | `BackOS.dmg` | Noter onaylı (notarised) değil: ilk seferde uygulamaya sağ tıklayıp **Open** seçin. Ardından istendiğinde Erişilebilirlik, Girdi İzleme ve Ekran Kaydı izinlerini verin. |

BackOS'u iki makineye de kurun, ikisinde de açın ve ekranda görünen kodla eşleştirin.
İki makine de aynı yerel ağda olmalıdır. BackOS, Beamer ile aynı bağlantı noktalarını kullanır (TCP 24820 ve
UDP 24821); bu yüzden BackOS'u çalıştırmadan önce Beamer'dan çıkın.

## Açık kaynak

BackOS, topluluğa geri katkımızdır. Beamer'ın üzerine kuruludur ve eklediğimiz her şey
aynı GPL-3.0 lisansıyla yayımlanır: kullanması, incelemesi, değiştirmesi ve paylaşması serbest. Hesap yok, abonelik
yok, izleme yok: internete giden tek istek, GitHub'da isteğe bağlı günlük güncelleme denetimidir.
Hata bildirimleri, fikirler ve pull request'ler İngilizce veya Portekizce olarak memnuniyetle karşılanır.

---

Tam belgelendirme İngilizcedir: [README.md](README.md) dosyasına bakın.
