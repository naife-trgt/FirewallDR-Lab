# Demo kılavuzu

1. **Kontrol Paneli** ekranında firewall ve WAN → DMZ HTTP durumunu kontrol edin. **Ağ Mimarisi** ekranında cihaz ve arayüz adreslerini inceleyin.
2. **Trafik Testleri** ekranında WAN → DMZ için TCP 80 ve TCP 22 deneyin. Sağlıklı başlangıçta sırasıyla ALLOW ve DENY beklenir. Başka sayfaya gidip dönerek son sonuçları kontrol edin.
3. **Yedek Yönetimi** ekranında yalnızca demo için kullanılan 16–1024 karakterlik bir parolayla yedek oluşturun. SHA256 ve şifre çözme denetimlerini çalıştırın.
4. Yedek Yönetimi'nde 15 saniyelik otomasyonu başlatın. Kontrol Paneli'ne dönün ve bir kayıt oluşana kadar bekleyin. Bir felaket etkinken geri sayımın duraklatma durumunu, kurtarma sonrası yeniden yedeklemeyi ve otomasyonu durdurma işlemini kontrol edin.
5. **Felaket Kurtarma** ekranında DR-01 sırasında WAN bağlantısının kırmızı olduğuna ve sekiz kuralın korunduğuna bakın. Kurtarmadan sonra WAN yeşil olmalıdır.
6. DR-02 sırasında yedi, DR-03 sırasında sıfır aktif kural beklenir. DR-02'de önce yanlış parolayı deneyin ve olayın aktif kaldığını doğrulayın. İki senaryoyu doğru parola ile kurtarın.
7. **Deney Sonuçları** ekranında VMware sekmesindeki 5 dakikalık yedekleme ve 2 dakikalık arşivleme değerlerini nominal zamanlama olarak gösterin. Garanti edilen RPO belirlenmemiştir. Canlı Simülasyon sekmesinde oturum aralığını, olay anındaki yedek yaşını, başlangıç kuralları farkını ve JSON çıktısını inceleyin. **Sistem Logları** ekranında olay türü, önem, senaryo ve UTC tarih filtrelerini deneyin.
8. Yerel kalıcılık demosunda `FIREWALLDR_STORAGE=local` ile başlatın. Yeni yerel arşiv oluşturun, erişim kodunu güvenli biçimde kaydedip ekrandan gizleyin ve burada bir yedek alın. Sunucuyu yeniden başlattıktan sonra kodla arşivi açın. Yeni bağımsız tarayıcı oturumu, kod girilene kadar kendi geçici arşivini görür.

