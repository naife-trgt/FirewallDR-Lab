# FirewallDR Lab

FirewallDR Lab, bir güvenlik duvarı yapılandırmasının arşivlenmesini ve hizmet kesintisinden sonra geri yüklenmesini gösteren bir üniversite laboratuvarı projesidir. Projede VMware ve pfSense üzerinde tamamlanmış gerçek deneyler ile Python ve Streamlit üzerinde çalışan etkileşimli bir simülasyon bulunur.

## Başlatma

Python 3.12 ve proje kökündeki mevcut PowerShell ortamı ile uygulamayı açın.

```powershell
.\.venv\Scripts\python.exe -m streamlit run simulation/app.py
```

Varsayılan geçici arşiv her tarayıcı oturumuna özeldir. Tek kullanıcılı yerel kalıcı arşivi kullanmak için sunucuyu aşağıdaki gibi başlatın. Yedek Yönetimi sayfasında bir erişim kodu oluşturup güvenli biçimde saklayın. Sonraki oturumda aynı kodu girin.

```powershell
$env:FIREWALLDR_STORAGE = "local"
.\.venv\Scripts\python.exe -m streamlit run simulation/app.py
```

## Mimari ve deneyler

Simülasyon WAN, LAN ve DMZ ağlarının IPv4 trafiğini sekiz sıralı kural, yönetim erişimi ve varsayılan DENY ile değerlendirir. XML anlık görüntüleri, Python `cryptography` kütüphanesinin AES-256-GCM uygulaması ve PBKDF2-HMAC-SHA256 ile şifrelenir. Gerçek deneylerde şifreli yapılandırma dışa aktarımını pfSense sağlamıştır. İki arşiv biçimi birbirinden bağımsızdır.

| Senaryo | Kurtarma yöntemi | VMware gözlenen kesinti (sn) | VMware doğrulamaya kadar (sn) |
| --- | --- | ---: | ---: |
| DR-01 | WAN arayüzünü etkinleştir | 49.200938 | 51.142807 |
| DR-02 | Silinen kuralı şifreli XML ile geri yükle | 108.341059 | 110.334916 |
| DR-03 | Yeni firewall'a şifreli XML ile yapılandırmayı yükle | 765.996995 | 767.926987 |

Süreler `results/metrics` dizinindeki başarılı VMware koşularına aittir. DR-02 ilk denemede zaman aşımına uğradı ve başarıyla tekrarlandı. Deney Sonuçları, VMware ölçümlerini canlı simülasyon ölçümlerinden ayrı gösterir. Gerçek düzenin 5 dakikalık yedekleme ve 2 dakikalık Windows arşivleme periyotları nominal işletim zamanlamasıdır. Gerçekleşen veri kaybı ölçülmemiştir ve garanti edilen RPO belirlenmemiştir. Özgün ölçüm dosyaları eksikse arayüz uyarı gösterir.

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs
```

Proje geneli pytest koşusu sentetik simülasyon testlerini çalıştırır. LAN ajanı ve Windows depolama doğrulamaları, kendi ortamlarında doğrudan çalıştırılan laboratuvar betikleridir. Komutlar ve önkoşullar [kurulum belgesinde](documentation/installation.md).

## Teslim belgeleri

- [Mimari](documentation/architecture.md)
- [Kurulum ve test komutları](documentation/installation.md)
- [Demo kılavuzu](documentation/demo_guide.md)
- [Denetim ve test raporu](documentation/test_report.md)
- [Sınırlılıklar ve paylaşım kapsamı](documentation/limitations.md)


## Yayimlanan deney verileri

GitHub deposundaki deney dosyalari, gercek VMware olcumlerinin
hassas alanlari cikartilmis paylasim kopyalaridir.
Olcum sureleri, prob sayilari ve butunluk kontrol sonuclari korunmustur.
Orijinal deney kayitlari yerel laboratuvarda saklanmaktadir.

## Canli Uygulama

FirewallDR Lab uygulamasini herhangi bir kurulum yapmadan
tarayiciniz uzerinden kullanabilirsiniz.

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://firewalldr-lab.streamlit.app/)

https://firewalldr-lab.streamlit.app/
