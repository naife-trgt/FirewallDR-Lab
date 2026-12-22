# Sınırlılıklar

- Simülasyon, paket ve VM davranışını soyutlar. Gerçek pfSense XML dışa aktarımı ve simülasyonun AES-256-GCM arşivi ayrı biçimlerdir. Gerçek VMware ölçümleri manuel müdahale ve prob aralığının etkisini içerir. DR-02'nin ilk koşusu zaman aşımına uğradı.
- Gerçek lab kayıtlarında doğrulanmış yedek yaşı, yapılandırma kaybı ve algoritma süresi yoktur. Beş dakikalık yedek ve iki dakikalık arşivleme programı nominaldir. Garanti edilen RPO belirlenmemiştir. Simülasyonun başlangıç politikası sabittir.
- Zamanlama tarayıcı oturumu aktifken Streamlit parçası ile çalışır. Süre dolduğunda felaket aktifse bir sonraki sağlıklı kontrolde tek yedek alınır. Oturum kapanınca zamanlama kalıcı olmaz. Geçici dizinler normal oturum temizliğinde kaldırılır. Zorla kapanışta işletim sistemi geçici dizini bırakabilir.
- Yerel mod, tek kullanıcı ve tek yerel sunucu süreci varsayar. Kod bir arşiv erişim yetkisidir. Kodu bilen oturum arşive erişebilir. XML içeriği için ayrıca yedek parolası gerekir. İşletim sistemi hesabı ve arşiv dizini erişim izinleri güven sınırının parçasıdır. Genel ağda yerel modu etkinleştirmeyin.
- Eski simülasyon arşivleri, yerel modda sahiplerinin bildiği 32 haneli arşiv dizini kimliğiyle açılabilir. Arşivler otomatik olarak birleştirilmez. Yeni arşivlerde 64 haneli rastgele kod kullanılır.
- Her arşive 200 kayıt sınırı uygulanır. Uygulama mevcut kayıtları otomatik silmez. Olay belleği son 1000 kaydı, kurtarma tablosu son 200 kurtarmayı ve zamanlayıcı son 100 denemeyi tutar. Sayaçlar tüm oturumu kapsar.
- Dosya kontrolleri bağlantıları ve Windows junction'larını reddeder. Başka bir sürecin yazabildiği arşiv dizinleri desteklenen dağıtım modeli dışındadır.

## Paylaşım kapsamı

Sürüm kontrolüne kaynak, sentetik testler ve teslim belgelerinin eklenmesi amaçlanır. Gerçek yedekler, pfSense yapılandırmaları, VM diskleri ve bellek görüntüleri, ISO dosyaları, kimlik bilgileri, özel anahtarlar, erişim kodları, çalışma zamanı simülasyon arşivleri ve hassas loglar yerel kalır. Ham VMware ölçümleri de yerel kalır. Paylaşım gerekiyorsa ölçümler için ayrıca gözden geçirilmiş ve anonimleştirilmiş bir çıktı hazırlanır.

