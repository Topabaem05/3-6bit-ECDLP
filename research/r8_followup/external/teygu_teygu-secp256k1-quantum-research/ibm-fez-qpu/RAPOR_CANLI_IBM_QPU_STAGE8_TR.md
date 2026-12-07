# Canlı IBM Quantum Heron (`ibm_fez`, `156q`) + Apple M4 Pro Metal GPU Deney Raporu

**Tarih (UTC):** `2026-12-06T16:45:26.368929+00:00`  
**Gerçek Kuantum İşlemci:** `ibm_fez` (`156` fiziksel süperiletken kübit)  
**IBM Job ID:** `dcap29saia7s73ernakg`  
**Toplam Canlı QPU Ölçümü:** `65,536` shot (`16` devre × `4,096`) | **Harcanan Kota:** `20s` | **Kalan Kota:** `580s`

---

## 1. Deney 1 — Gerçek QPU Gürültüsünden Saf-`Q` Eliptik Eğri Anahtar Kurtarma ($E(\mathbb{F}_{13}): y^2 = x^3 + 7 \bmod 13$, Asal `N=7`)
Tüm `6` kör hedef (`secrets.SystemRandom` ile karıştırılmış, devreye yalnızca açık anahtar `Q` girer) canlı `ibm_fez` üzerinde koşturuldu:
* **Tek gürültülü QPU ölçümü ortalama başarısı:** **`%22.33`** (ham çıktı ağır donanım gürültüsü gibi görünüyor!)
* **A+B `|111>` Yasaklı Durum Filtresi + PC Kalıntı Birleştirme (`[d]G == Q`):** **`6/6`** (filtresiz: `6/6`)

| Kör # | Açık Anahtar `Q` | Gizli `d` | `CZ` | Elenen `|111>` | Tek Shot | **A+B + PC Sonucu** |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0` | `(8, 8)` | `5` | `191` | `%5.54` | `%0.0` | **`5` (DOĞRU)** |
| `1` | `(7, 5)` | `1` | `191` | `%4.83` | `%35.5` | **`1` (DOĞRU)** |
| `2` | `(11, 8)` | `3` | `191` | `%6.05` | `%45.0` | **`3` (DOĞRU)** |
| `3` | `(7, 8)` | `6` | `191` | `%5.59` | `%16.5` | **`6` (DOĞRU)** |
| `4` | `(8, 5)` | `2` | `191` | `%6.08` | `%37.0` | **`2` (DOĞRU)** |
| `5` | `(11, 5)` | `4` | `191` | `%5.3` | `%0.0` | **`4` (DOĞRU)** |

---

## 2. Deney 2 — TEYGU Stage 8 `Teorem 11` (4-Kapılı Hibrit `UMA/UNMAJ`) vs Standart Kontrollü Cuccaro (Canlı `ibm_fez`)

| Devre | `CZ` Kapısı | Derinlik | **Bhattacharyya Sadakati (`F_B`)** | **`1 - TVD`** | Top-2 Tepe (`İdeal 0.50`) | Temiz `c0==0` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 2-bit Standard Ctrl-Cuccaro | `329` | `1102` | **`0.3312`** | **`0.3384`** | `0.1555` | `%74.54` |
| 2-bit TEYGU Stage 8 Hybrid (Thm 11) | `122` | `386` | **`0.4946`** | **`0.4963`** | `0.1836` | `%79.79` |
| 3-bit Standard Ctrl-Cuccaro | `542` | `1682` | **`0.0901`** | **`0.1104`** | `0.0222` | `%64.7` |
| 3-bit TEYGU Stage 8 Hybrid (Thm 11) | `205` | `603` | **`0.1116`** | **`0.1411`** | `0.0271` | `%55.86` |

---

## 3. Deney 3 — TEYGU Stage 8 `Teorem 9` Gerçek Zamanlı Dinamik Ara-Ölçümlü Hadamard Sıfırlama + `if_else` $Z^m$ Faz Temizleme (Canlı `ibm_fez`)
* **Düzeltmesiz (Ham ara-ölçümlü sıfırlama):** `1/3`
* **Stage 8 `Teorem 9` Gerçek Zamanlı `if_else` $Z^m$ + Kübit Geri Dönüşümü:** **`3/3`** (`12,288` canlı shot'ta tam `du=0`: **`%66.62`**, `|du|<=1`: **`%74.21`**)

| Hedef | Mod | `CZ` / `if_else` | Kazanan `u` | **Hedef Tepe `P(u=s)` (Temiz `s0`)** | Geri Dönüşen `s0==0` |
| :---: | :--- | :---: | :---: | :---: | :---: |
| `s=10` | `Düzeltmesiz (Ham)` | `35` / `0` | `2` (`YANLIŞ`) | **`%6.59`** (`%6.53`) | `%96.53` |
| `s=10` | `Stage 8 Z^m if_else` | `35` / `4` | `10` (`DOĞRU`) | **`%69.31`** (`%71.30`) | `%96.73` |
| `s=6` | `Düzeltmesiz (Ham)` | `35` / `0` | `6` (`DOĞRU`) | **`%7.08`** (`%7.15`) | `%96.61` |
| `s=6` | `Stage 8 Z^m if_else` | `35` / `4` | `6` (`DOĞRU`) | **`%69.78`** (`%71.62`) | `%97.05` |
| `s=8` | `Düzeltmesiz (Ham)` | `25` / `0` | `0` (`YANLIŞ`) | **`%6.79`** (`%6.68`) | `%98.73` |
| `s=8` | `Stage 8 Z^m if_else` | `25` / `4` | `8` (`DOĞRU`) | **`%60.77`** (`%61.37`) | `%98.73` |

---

## 4. Canlı `ibm_fez` Hata Profili -> Apple M4 Pro Metal GPU (`20` Saf Rastgele `256`-Bit `secp256k1` Anahtarı)
Deney 3'te `ibm_fez` üzerinden gerçek süperiletken donanımdan ölçülen `12,288` faz hatası (`du`), `20` saf rastgele `256`-bit `secp256k1` anahtarının Seifert kalıntılarına uygulanıp canlı **Apple M4 Pro Metal GPU**'da tarandı:

| Gerçek `ibm_fez` Hata Rejimi | Ölçüm (`s`) | Tek Başına Babai | **Metal GPU Kurtarma** | **Toplam (`[d]G==Q`)** | Ort. GPU Süresi |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `real_qpu_full_empirical_error_s15` | `15` | `6/20` | **`+13/20`** | **`19/20`** | `34.4 ms` |
| `real_qpu_clean_reset_s0eq0_error_s15` | `15` | `5/20` | **`+13/20`** | **`18/20`** | `97.27 ms` |
| `real_qpu_clean_reset_core_pm3_s14` | `14` | `4/20` | **`+15/20`** | **`19/20`** | `49.51 ms` |
