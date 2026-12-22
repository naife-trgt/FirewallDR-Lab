# Mimari

```mermaid
flowchart TB
    UI["Yedi Streamlit sayfası"] --> S["Oturuma özel bağlam"]
    S --> F["Firewall ve kurtarma motoru"]
    S --> M["Sınırlı olay belleği ve JSON dışa aktarma"]
    S --> T["Streamlit fragment zamanlayıcısı"]
    T --> F
    F --> A["Özel yedek arşivi"]
    A --> E["XML, AES-256-GCM, metadata ve SHA256"]
    UI --> L["Salt okunur VMware JSON ve CSV ölçümleri"]
```

| Ağ | Alt ağ | Firewall arayüzü | Uç cihaz |
| --- | --- | --- | --- |
| WAN | 10.10.10.0/24 | 10.10.10.1 | 10.10.10.10 |
| LAN | 192.168.10.0/24 | 192.168.10.1 | 192.168.10.100 |
| DMZ | 192.168.20.0/24 | 192.168.20.1 | 192.168.20.10 |

WAN → DMZ HTTP, erişilebilirlik probudur. UI sayfaları aynı oturum nesnesini kullanır ve DR-03 sonrasında güncel firewall nesnesini kurtarma motorundan alır. Yedekleme ve kurtarma işlemleri oturum kilidi üzerinden eşgüdümlenir.

Yedek yazımı geçici bir dizinde başlar. Şema, boyut ve SHA256 kontrolü tamamlanınca dizin tek adımda yayımlanır. Keşif yalnızca seçili arşivi tarar ve hasarlı kayıtları ayrı döndürür. Kurtarma ve indirme, kontrol edilen veri örneğini kullanır. Şifre çözmede başlık, salt ve nonce GCM ilişkili verisine dahildir. SHA256 dosya bütünlüğü kontrolü sağlar. İçeriğin parola ve GCM etiketi ile doğrulanması şifre çözme sırasında yapılır.

Kurtarma, arşiv kullanıldığında doğrulanmış XML içindeki ağ alanlarını, sekiz kuralın içeriğini ve sırasını denetler. Hizmet denetimi başarılı olunca değişiklik uygulanır. DR-01 WAN arayüzü durumunu değiştirir. DR-02 mevcut firewall nesnesindeki kuralları değiştirir. DR-03 aday firewall nesnesine geçer.

Kesinti, simüle edilen olaydan hizmetin geri açılmasına kadar monoton saatle ölçülür. Doğrulama ölçümü, son hizmet ve kural kontrolünü de içerir. Algoritma süresi, kurtarma çağrısının başından hizmeti geri açan değişikliğin uygulanmasına kadardır. Yedek yaşı, olayın UTC zamanı ile doğrulanmış XML zaman damgası arasındaki farktır. Modelde geri kazanılan durumun başlangıç kural kümesiyle farkı sıfırdır. Aralıklı yapılandırma revizyonları modelde tutulmaz.

VMware sekmesi 5 dakikalık yedeklemeyi ve 2 dakikalık Windows arşivlemesini nominal zamanlama olarak gösterir. Simülasyon sekmesindeki nominal aralık, oturum zamanlayıcısının ayarıdır. Bu periyotlardan garanti edilen bir kurtarma noktası hesaplanmaz. Gerçek VMware veri kaybı ölçümü bulunmadığı için yedek yaşı ve simülasyon kural farkı kendi kapsamlarında gösterilir. [NIST RPO tanımı](https://csrc.nist.gov/glossary/term/recovery_point_objective)

