# ADVERSARY — neredeyiz, ne lazım (Rıdvan için özet)

## Ne yaptım (kod + malzeme)

| Parça | Durum | Nerede |
|---|---|---|
| Tarayıcı (146 subnet, risk skoru) | ✅ canlı zincirden çalışıyor | `adversary/metrics.py`, `chain.py` |
| Saldırı simülatörü (Sybil / kopya / kartel / bedavacı) | ✅ fiyatlıyor, TAO/gün | `adversary/attacks.py` |
| Panel (tek dosya HTML) | ✅ | `web/index.html`, `docs/screenshot.png` |
| Gömülü terminal (tarayıcıda, yerel) | ✅ | `#try` bölümü: scan / attack / show / subnets / fixes |
| Güvenlik sertleştirme | ✅ | CSP, kaçış, hız sınırı, parametre sıkıştırma, 127.0.0.1 varsayılan |
| CLI + CI çıkış kodu | ✅ `exit 1` zayıf mekanizmada | `adversary/cli.py` |
| **İngilizce çıktı** (`--lang en`) | ✅ yeni — jüri Türkçe okuyamaz | `adversary/i18n.py` |
| Testler | ✅ 14 kontrol | `tests/test_all.py` |
| **Demo videosu (2:04, 1080p)** | ✅ yeni | `docs/demo.mp4` |
| **Pitch deck (9 slayt, İngilizce)** | ✅ yeni | `docs/pitch.pptx` |
| **Başvuru formu metni (kopyala-yapıştır)** | ✅ yeni | `docs/SUBMISSION.md` |
| README (İngilizce, demo + kurulum) | ✅ | `README.md` |

## Etkinlik ne istiyor (HackQuest, Track 2)

Teslim listesi 5 madde — 4'ü hazır:

1. **Proje adı + track + açıklama** → `docs/SUBMISSION.md` ✅
2. **Açık kaynak GitHub repo + çalışan prototip** → kod hazır, **ama GitHub'a hiç push edilmemiş** ⚠️
3. **Demo video** → `docs/demo.mp4` ✅ (2 dk, ses yok; istersen seslendirme eklerim)
4. **Testnet kurulumu** → sadece Track 1 için, bize gerekmiyor ✅
5. **Kısa pitch + pazara giriş (GTM)** → `docs/pitch.pptx` + `SUBMISSION.md` ✅

Son tarih **19 Ocak 2027**, kayıt için ~22 gün. Ödül havuzu bu track'te **3.000 $**.

## Senden gereken tek şey

**GitHub token'ı** (klasik PAT, `repo` yetkisi) — repo'yu `github.com/pitsza/adversary`
olarak ben oluşturup push edeyim. Token'ı bana verirsen 2 dakikada biter; vermek istemezsen
GitHub'da kendin boş bir `adversary` repo aç, bana "açtım" de, push komutunu hazırlarım.

## İstersen sıradaki adımlar

- Demo videosuna **İngilizce seslendirme** (senin onayınla, 2 dk)
- Videoyu 60 saniyelik "kısa kesim" hâline getirmek (bazı jüriler kısa istiyor)
- HackQuest hesabına formu doldurup göndermek (hesap girişi sende)
