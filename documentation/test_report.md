# Teknik denetim ve test raporu

## Bulgular ve değişiklikler

| Önem | Bulgu | Uygulanan değişiklik |
| --- | --- | --- |
| Yüksek | Kurtarma, sıralı başlangıç politikasının tamamını doğrulamadan başarılı olabiliyordu. Bazı başarısızlıklar canlı durumu kısmen değiştirebilirdi. | Aday firewall üzerinde XML, kural içeriği ve sırası, arayüzler ve WAN → DMZ HTTP kontrolü. İşlem sonrası doğrulama başarısız olursa önceki durum geri alınır. |
| Yüksek | Arşiv metadata şeması eksikti. Yol denetimi tüm bileşenleri kapsamıyordu ve okuma doğrulamadan sonra dosyayı yeniden açıyordu. | Kesin ID biçimi, tam metadata doğrulaması, sembolik bağlantı/junction/hardlink denetimi, sınırlı okuma ve doğrulanmış veri örneğinin kurtarma veya indirmede kullanımı. Kayıtlar geçici dizinden tek adımda yayımlanır. |
| Yüksek | Yedek oluşturma koruması arayüz düğmesine dayanıyordu. Birbiriyle çakışan işlemler için ortak eşgüdüm yoktu. | Yedekleme ve olay işlemleri için oturum kilidi, motor düzeyinde olay ve sağlıklı başlangıç kontrolü, arşiv kotası. |
| Orta | Oturum belleği yeniden başlatmada yedek listesini kaybediyordu. | Diskten doğrulanmış keşif, bozuk kayıt listesi, en yeni yedek önce sıralama, geçici arşiv ve erişim koduyla açılan yerel arşiv. |
| Orta | Gerçek deney süreleri arayüze sabit yazılmıştı. RTO ve RPO bileşenleri eksikti. | Özgün VMware JSON ve CSV kaynaklarını eşleştiren okuyucu, eksik veri bildirimi, gerçek arşiv raporu ve ayrı canlı ölçümler. |
| Orta | Trafik sayfası yönlendirmeye bağlanmamıştı. Trafik ve doğrulama sonuçları yeniden çalıştırmada kayboluyordu. | Yedi sayfanın yönlendirmesi, oturumda son sonuçlar, durum renkleri, cihaz ve arayüz adresleri ve olay filtreleri. |
| Orta | Olay belleği ve arşivler büyüyebiliyordu. | Sınırlı olay ve kurtarma geçmişi, tam oturum sayaçları ve isteğe bağlı disk logu boyut sınırı. Simülasyon arayüzü olayları bellekte tutar. |
| Geliştirme | Yedek alma işlemi yalnızca elle başlatılıyordu. | Oturum tabanlı zamanlayıcı, geri sayım, hata ve başarı geçmişi, felakette duraklama ve durdurmada parola referansının temizlenmesi. |

## Değiştirilen kaynak dosyaları

- `simulation/core/backup_engine.py` — Arşiv şeması, bütünlük, kota, güvenli keşif ve yazım.
- `simulation/core/config_serializer.py`, `config_deserializer.py` — UTC anlık görüntü zamanı, katı XML biçimi, ağ ve kural içeriği kontrolü.
- `simulation/core/recovery_engine.py` — Üç senaryo, sıralı politika kontrolü, aday doğrulama, geri alma ve ölçümler.
- `simulation/core/monitoring.py` — Sınırlandırılmış kayıt, güvenli alan seçimi, sayaçlar ve JSON çıktısı.
- `simulation/ui/session_manager.py` — Oturum izolasyonu ve yerel arşiv erişimi.
- `simulation/ui/backup_page.py`, `recovery_page.py`, `traffic_page.py` — Motorların arayüze bağlanması, doğrulama ve test sonuçlarının oturumda tutulması.
- `simulation/ui/results_page.py`, `simulation/app.py` — Kaynak ölçümleri, RTO/RPO, yedi sayfa, topoloji ve filtreler.

## Oluşturulan dosyalar

- `simulation/core/lab_results.py`, `simulation/core/scheduler.py`, `simulation/ui/automation.py` — VMware kaynak okuyucusu, zamanlayıcı ve oturum arayüzü.
- `tests/simulation/conftest.py` ve dokuz yeni `test_*.py` — Sentetik motor testleri, zamanlayıcı ve Streamlit entegrasyonu.
- `README.md`, `requirements.txt`, `requirements-dev.txt`, `.gitignore` ve `documentation/` altındaki beş Markdown belge — Çalıştırma ve akademik teslim.
- `results/simulation/qa/` — Test çıktıları, kapsam, ölçüm kaynağı doğrulaması ve değişiklik öncesi kaynak kopyaları.

## İlk teslim doğrulaması

| Kontrol | Sonuç |
| --- | --- |
| Mevcut firewall paketi | 30 başarılı, 0 başarısız |
| Simülasyon pytest ve Streamlit AppTest | 88 başarılı, 0 başarısız, 1 atlandı |
| Satır kapsamı | %88,21 (1010/1145) |
| Dal kapsamı | %77,33 (266/344) |
| Derleme ve bağımlılıklar | `compileall` ve `pip check` başarılı |
| Yerel Streamlit sunucusu | Loopback sağlık ucu HTTP 200 |
| Temiz Python 3.12 ortamı | Bağımlılık kurulumu, `pip check`, ana paketlerin yüklenmesi ve sekiz başlangıç kuralının oluşturulması başarılı |
| Kaynak ve belge gizli anahtar taraması | Bilinen özel anahtar ve erişim belirteci imzaları için 0 eşleşme |
| Parola ve arşiv güvenliği | Yanlış parola, şifreli bayt değişikliği, bozuk metadata, dosya yolu, oturum izolasyonu ve sentetik parola sızıntısı senaryoları test edildi |
| Gerçek VMware veri okuması | Üç başarılı koşuda JSON ve CSV prob toplamları uyumlu. Özgün arşiv raporunda 10/10 yedek ve 140/140 kontrol doğrulandı. |

Satır kapsamı çalıştırılan ifadelerin kapsamıdır. Dal kapsamı çalıştırılan dal hedeflerinin oranıdır. Ölçümler yalnızca `simulation/` kaynaklarını içerir. Tam dosya bazlı çıktı `results/simulation/qa/coverage.txt`, makine tarafından okunabilir ölçüm `coverage.json` dosyasındadır.

İlk teslimde Windows çalışma alanı sabit bağlantı oluşturma yetkisi vermedi. Proje genelindeki ilk pytest taraması, mevcut LAN ajanının ayrı `FirewallDR_Agent/scripts` düzeninde beklediği `03_backup_validation` modülü bulunmadığı için toplama aşamasında durdu.

## GitHub öncesi son denetim

**Sabit bağlantı vakası.** `tests/simulation/test_backup_engine.py::test_bad_archive_classification[hardlink]`, sentetik bir yedeğin metadata girişine iki dosya adı üzerinden erişilebildiğinde motorun kaydı bozuk saydığını doğrular. Arşiv yolunun altında görünen bir dosya, sabit bağlantı üzerinden arşiv dışında da adı olan aynı dosya nesnesine işaret edebilir. Bu yüzden okuyucu, düzenli dosya olmasının yanında `st_nlink == 1` koşulunu arar. Windows test ortamı bağlantıyı oluştururken izin hatası verdi. Test atlandı ve arşiv kontrolü korundu. [Python dosya durum alanları](https://docs.python.org/tr/3.12/library/os.html#os.stat_result)

**Toplama sınırı.** LAN doğrulama betiği, kurulu ajan modülünü toplama sırasında yüklemeye çalışıyordu. Modül yükleme, betiğin doğrudan çalışma girişine taşındı. Ready Protocol betiğinin arşiv modülü de aynı şekilde çalıştırma anında yükleniyor. Kök dizini sınırlandırılmadan tarayan deneme, iki systemd kimlik bilgisi betiğini toplamaya çalıştı ve arşivdeki aynı adlı LAN test kopyasıyla çakıştı. Bu üç toplama hatası `pytest-unscoped-collection-errors.txt` dosyasında kayıtlıdır. `pytest.ini` gerçek test dizinini tanımlar ve kökten taranan arşiv ile işletim betiği dizinlerini dışarıda tutar. Kökten açık toplama denemesi 89 test buldu.

**RPO denetimi.** Streamlit testi iki sonuç sekmesindeki nominal zamanlama ve garanti açıklamasını denetler. VMware'in 5 ve 2 dakikalık işletim periyotlarından bir kayıp sınırı hesaplanmaz. Simülasyonun oturum yedekleme aralığı, olay anındaki yedek yaşı ve başlangıç kuralı farkı farklı ölçülerdir. [NIST RPO tanımı](https://csrc.nist.gov/glossary/term/recovery_point_objective)

| Son koşu | Sonuç |
| --- | --- |
| Proje genelinde pytest | 89 toplandı, 88 başarılı, 0 başarısız, 1 atlandı. |
| Simülasyon satır ve dal kapsamı | %88,22 (1011/1146) satır, %77,33 (266/344) dal. |
| Ready Protocol | 8 başarılı, 0 başarısız. Özgün girişlerin geçici kopyaları kullanıldı ve kaynakların hash'leri doğrulandı. |
| Linux LAN ajanı | Çalıştırılmadı. Windows ortamında kurulu Linux ajanı yok ve POSIX `0600` izin senaryosu bu ortamı gerektiriyor. |
| Windows arşiv çalıştırıcısı | Çalıştırılmadı. Gerekli laboratuvar görevinin kayıtlı ve devre dışı olduğu doğrulanamadı. Betik ayrıca sabit bağlantı desteği gerektiriyor. |
| Derleme | `python -m compileall -q simulation tests` başarılı. |

Son pytest çıktısı `results/simulation/qa/pytest-project-review.xml`, kapsam `coverage-review.json` ve Ready Protocol özeti `ready-protocol-review.json` dosyasındadır. Ortama bağlı betiklerin komutları ve önkoşulları [kurulum belgesinde](installation.md).

Tarayıcıda gerçek sürenin geçmesini bekleten fragment kontrolü, arşiv koduyla süreç yeniden başlatma ve topolojinin sunum ekranındaki görünümü [demo kılavuzundaki](demo_guide.md) son manuel denetimlerdir. AppTest, süreyi öne çekerek zamanlayıcının başka sayfadayken de çalıştığını doğrular.

## Teknik referanslar

- Zamanlayıcı, aktif oturumlarda periyodik Streamlit fragment çalıştırmasına dayanır. [Streamlit st.fragment](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment)
- Arşiv yolları için Windows junction denetimi Python 3.12 pathlib arayüzünü kullanır. [Python 3.12 pathlib](https://docs.python.org/3.12/library/pathlib.html)

