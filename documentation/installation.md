# Kurulum

Projede Python 3.12 ve `.venv` kullanılır. Ayrı bir temiz ortam kurmak için proje kökünde aşağıdaki komutları çalıştırın.

```powershell
py -3.12 -m venv .venv-clean
.\.venv-clean\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-clean\Scripts\python.exe -m streamlit run simulation/app.py
```

Mevcut ortam için başlatma komutu aşağıdadır. Varsayılan adres `127.0.0.1`, port `8501` değerindedir.

```powershell
.\.venv\Scripts\python.exe -m streamlit run simulation/app.py
```

## Test ve kapsam

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q -rs
.\.venv\Scripts\python.exe -m pytest tests/simulation/test_firewall_engine.py -q
.\.venv\Scripts\python.exe -m pytest tests/simulation -q --junitxml=results/simulation/qa/pytest-simulation.xml
.\.venv\Scripts\python.exe -m pytest tests/simulation --cov=simulation --cov-branch --cov-report=term-missing --cov-report=json:results/simulation/qa/coverage.json
.\.venv\Scripts\python.exe -m compileall -q simulation tests/simulation
```

Simülasyon testleri geçici sentetik arşivler kullanır. `pytest.ini` test keşfini `tests/` dizinine yönlendirir. Kök dizin açıkça verildiğinde de arşiv, teslim çıktıları ve işletim betiği dizinleri taranmaz. Laboratuvar betikleri bağımlılıklarını yalnızca doğrudan çalıştırıldıklarında yükler. Aşağıdaki doğrulamaların sonuçları proje geneli pytest sayısına dahil edilmez.

### Sabit bağlantı testi

```powershell
.\.venv\Scripts\python.exe -m pytest -q -rs 'tests/simulation/test_backup_engine.py::test_bad_archive_classification[hardlink]'
```

Bu test için pytest geçici dizininin bulunduğu dosya sisteminde aynı birim içinde sabit bağlantı oluşturma izni gerekir. İzin hatasında pytest atlama nedenini gösterir.

### LAN ajanı doğrulaması

Linux LAN ajanında, proje kopyasının kökünden çalıştırın.

```bash
python3 tests/lan_agent/test_backup_validation.py
```

Betik, `~/FirewallDR_Agent/scripts/03_backup_validation.py` içindeki kurulu doğrulayıcıyı, `~/FirewallDR_Agent/backups` içindeki orijinal şifreli örneği ve `~/FirewallDR_Agent/logs` içindeki örneğe ait özgün metadata dosyasını bekler. Örnek kimliği `20261218_172937_323691` değeridir. POSIX dosya izinleri gerekir, çünkü senaryolar arasında `0600` izin doğrulaması bulunur. Betik vakaları geçici kopyalarda yürütür ve `~/FirewallDR_Agent/logs` altında yeni `validation_tests_*.json` üretir.

### Windows Ready Protocol doğrulaması

```powershell
.\.venv\Scripts\python.exe tests/storage/test_ready_protocol.py
```

`backups/automated_transfer` altında aynı örneğe ait özgün şifreli XML, metadata JSON ve `.ready` işareti gerekir. Betik kaynakları kopyalayıp vakaları geçici dizinlerde yürütür, giriş ve arşiv dosyalarının bütünlüğünü kontrol eder ve `logs/archive` dizinine yeni `ready_protocol_tests_*.json` yazar. Teslim denetiminde betik, arşiv modülü ve özgün üç giriş dosyası geçici bir proje düzenine kopyalanarak çalıştırıldı. Ham sonuçlar geçici dizinde kaldı.

### Windows arşiv çalıştırıcısı doğrulaması

```powershell
Get-ScheduledTask -TaskName FirewallDR-SecureArchive | Select-Object TaskName, State
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File tests/storage/test_archive_runner.ps1
```

İkinci komut için Windows laboratuvarındaki `FirewallDR-SecureArchive` görevinin kayıtlı ve **Disabled** durumda olması gerekir. Betik, çalıştırıcı kaynak hash'ini denetler ve geçici test dizini ile temel Python yürütülebilir dosyası arasında aynı birimde sabit bağlantı oluşturur. Geçici kopyada çıkış kodlarını sınar, gerçek arşiv dizinlerini kontrol eder ve `logs/scheduler` altında yeni `runner_tests_*.json` üretir.

