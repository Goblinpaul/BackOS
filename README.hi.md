<h1 align="center">BackOS</h1>

<p align="center"><b>आपके Mac और Windows PC के लिए एक कीबोर्ड और एक माउस।</b><br>स्क्रीनों के बीच आसानी से जाएँ, Alt-Tab से मशीनों के बीच स्विच करें, फ़ाइलें ले जाएँ और क्लिपबोर्ड साझा करें। मुफ़्त और ओपन सोर्स।</p>

<p align="center">
  <a href="https://github.com/Goblinpaul/BackOS/releases/latest"><img src="https://img.shields.io/github/v/release/Goblinpaul/BackOS" alt="नवीनतम रिलीज़"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0-blue" alt="लाइसेंस: GPL-3.0"></a>
  <img src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-lightgrey" alt="प्लेटफ़ॉर्म: macOS और Windows">
</p>

<p align="center">Toby George Read Kalkman (<a href="https://kalkmancode.co.uk">Kalkman Code</a>) के <a href="https://github.com/kalkman-code/beamer">Beamer</a> का एक सामुदायिक फ़ोर्क, जो उनके काम पर बना है और GPL-3.0 के तहत वापस दिया गया है।<br>BackOS © 2026 GoblinPaul. मूल प्रोजेक्ट के कॉपीराइट नोटिस बरक़रार रखे गए हैं।</p>

[English](README.md) · [Português](README.pt-BR.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Русский](README.ru.md) · **हिन्दी** · [العربية](README.ar.md) · [Türkçe](README.tr.md) · [Bahasa Indonesia](README.id.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png">
    <img src="docs/screenshots/overview-light.png" width="760" alt="Windows पर BackOS: Overview पेज, PC के दाईं ओर जुड़ा हुआ एक Mac">
  </picture>
</p>

## यह कैसे काम करता है

Mac और PC को अगल-बगल रखें। माउस को एक स्क्रीन के किनारे से बाहर ले जाएँ, और पॉइंटर दूसरे कंप्यूटर पर दिखाई देता है।
कीबोर्ड पॉइंटर के साथ चलता है, और कॉपी-पेस्ट दोनों के बीच काम करता है।

## 3 चरणों में शुरू करें

1. [रिलीज़ पेज](https://github.com/Goblinpaul/BackOS/releases/latest) से हर कंप्यूटर के लिए BackOS **डाउनलोड करें** (विवरण नीचे)।
2. **इसे दोनों मशीनों पर खोलें।** दोनों का एक ही लोकल नेटवर्क पर होना ज़रूरी है।
3. **पेयर करें।** PC पर **Pair Nearby…** (या **Enter Code…**) पर क्लिक करें और दोनों स्क्रीनों पर दिखे कोड की पुष्टि करें। हो गया: अब माउस को दूसरी ओर ले जाएँ।

## BackOS, Beamer में क्या जोड़ता है

- **मशीनों के बीच Alt-Tab:** PC पर Alt+Tab दबाकर Mac की कोई विंडो चुनें, वैकल्पिक थंबनेल के साथ।
- **फ़ाइलें:** Explorer में कॉपी करें, दूसरी ओर ले जाएँ और Finder में पेस्ट करें (और उल्टा भी), प्रगति और रद्द करने के विकल्प के साथ।
- **क्लिपबोर्ड इतिहास** दोनों ओर; पासवर्ड मैनेजर से की गई कॉपी को संवेदनशील के रूप में चिह्नित किया जाता है और कभी सहेजा नहीं जाता।
- **एनोटेशन के साथ स्क्रीन कैप्चर** और एक कलर पिकर जो हेक्स मान कॉपी करता है।
- **अधिक समझदार रीकनेक्ट:** एक वॉचर जो दूसरी मशीन का IP बदलने के बाद उसे फिर से ढूँढ लेता है।
- **अंग्रेज़ी, पुर्तगाली (ब्राज़ील) और Beamer की अन्य भाषाओं में इंटरफ़ेस**, जो आपके सिस्टम की भाषा के अनुसार चुना जाता है।

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/alt-tab-dark.png">
    <img src="docs/screenshots/alt-tab-light.png" width="760" alt="मशीनों के बीच Alt-Tab: PC और Mac की विंडो एक ही ग्रिड में, नीचे हाल के कैप्चर">
  </picture>
  <br><sub>Alt+Tab दोनों कंप्यूटरों की विंडो एक ही ग्रिड में दिखाता है, साथ में आपके हाल के स्क्रीन कैप्चर भी।</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/appearance-dark.png">
    <img src="docs/screenshots/appearance-light.png" width="760" alt="Appearance और Language सेटिंग: लाइट, डार्क या सिस्टम थीम, और ऐप की भाषा">
  </picture>
  <br><sub>Windows के अनुसार लाइट या डार्क थीम, और आपकी चुनी हुई भाषा, बिना रीस्टार्ट किए लागू होती है।</sub>
</p>

## BackOS डाउनलोड करें

नवीनतम बिल्ड [रिलीज़ पेज](https://github.com/Goblinpaul/BackOS/releases/latest) से प्राप्त करें।

| प्लेटफ़ॉर्म | फ़ाइल | टिप्पणियाँ |
|---|---|---|
| Windows 10 और 11 | `BackOS-Setup.exe` | कोड-साइन नहीं किया गया: SmartScreen चेतावनी दिखाता है। **More info → Run anyway** चुनें। |
| macOS 13 या उसके बाद | `BackOS.dmg` | नोटराइज़ नहीं किया गया: पहली बार ऐप पर राइट-क्लिक करके **Open** चुनें। फिर पूछे जाने पर Accessibility, Input Monitoring और Screen Recording की अनुमति दें। |

BackOS को दोनों मशीनों पर इंस्टॉल करें, दोनों पर खोलें, और स्क्रीन पर दिखे कोड से पेयर करें।
दोनों मशीनें एक ही लोकल नेटवर्क पर होनी चाहिए। BackOS वही पोर्ट इस्तेमाल करता है जो Beamer करता है (TCP 24820 और
UDP 24821), इसलिए BackOS चलाने से पहले Beamer बंद कर दें।

## ओपन सोर्स

BackOS समुदाय को हमारा वापसी योगदान है। यह Beamer की नींव पर खड़ा है, और हमने जो कुछ भी जोड़ा है
वह उसी GPL-3.0 लाइसेंस के तहत जारी है: उपयोग करने, अध्ययन करने, बदलने और साझा करने के लिए स्वतंत्र। कोई अकाउंट नहीं, कोई
सब्सक्रिप्शन नहीं और कोई ट्रैकिंग नहीं: इंटरनेट पर एकमात्र अनुरोध GitHub पर वैकल्पिक दैनिक अपडेट जाँच है।
बग रिपोर्ट, विचार और pull request का स्वागत है, अंग्रेज़ी या पुर्तगाली में।

---

पूरा दस्तावेज़ अंग्रेज़ी में है: [README.md](README.md) देखें।
