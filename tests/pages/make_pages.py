#!/usr/bin/env python3
"""Render 5 ORIGINAL Indonesian textbook-style book pages as PNG images.
Content is written by the builder (not copied from any book) so there is
no copyright issue. Each page: title, 3 paragraphs, key-facts box.
Ground truth facts are in manifest.json for scoring extraction."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
PAGES = [
 {
  "id": "fotosintesis", "mapel": "IPA", "judul": "Fotosintesis",
  "paragraf": [
   "Fotosintesis adalah proses tumbuhan hijau mengubah cahaya matahari, air, dan karbon dioksida menjadi makanan dan oksigen. Proses ini berlangsung di dalam daun, tepatnya di bagian yang disebut kloroplas.",
   "Di dalam kloroplas terdapat pigmen hijau bernama klorofil. Klorofil inilah yang menangkap energi cahaya matahari dan memberi warna hijau pada daun. Tanpa klorofil, tumbuhan tidak dapat berfotosintesis.",
   "Hasil fotosintesis berupa glukosa, yaitu gula sederhana yang dipakai tumbuhan sebagai sumber energi dan bahan untuk tumbuh. Oksigen yang dihasilkan dilepas ke udara melalui stomata, yaitu pori-pori kecil di permukaan daun.",
  ],
  "fakta": ["Fotosintesis mengubah cahaya matahari, air, dan karbon dioksida menjadi makanan dan oksigen",
            "Fotosintesis berlangsung di daun, di dalam kloroplas",
            "Klorofil adalah pigmen hijau yang menangkap energi cahaya matahari",
            "Klorofil memberi warna hijau pada daun",
            "Hasil fotosintesis berupa glukosa (gula sederhana)",
            "Glukosa dipakai sebagai sumber energi dan bahan untuk tumbuh",
            "Oksigen dilepas ke udara melalui stomata",
            "Stomata adalah pori-pori kecil di permukaan daun"],
  "rumus": "6CO\u2082 + 6H\u2082O + cahaya \u2192 C\u2086H\u2081\u2082O\u2086 + 6O\u2082",
 },
 {
  "id": "pencernaan", "mapel": "IPA", "judul": "Sistem Pencernaan Manusia",
  "paragraf": [
   "Sistem pencernaan manusia adalah rangkaian organ yang bekerja sama untuk mengubah makanan menjadi zat gizi yang dapat diserap tubuh. Organ-organ itu antara lain mulut, kerongkongan, lambung, usus halus, usus besar, dan anus.",
   "Pencernaan dimulai di mulut. Gigi mengunyah makanan menjadi potongan kecil, sedangkan air liur mengandung enzim amilase yang mulai memecah zat tepung menjadi gula. Dari mulut, makanan didorong ke lambung melalui kerongkongan.",
   "Di lambung, makanan dicerna oleh asam lambung dan enzim pepsin yang memecah protein. Setelah itu makanan masuk ke usus halus, tempat sebagian besar penyerapan zat gizi terjadi dengan bantuan enzim dari pankreas dan cairan empedu dari hati.",
  ],
  "fakta": ["Sistem pencernaan mengubah makanan menjadi zat gizi yang dapat diserap tubuh",
            "Organ pencernaan: mulut, kerongkongan, lambung, usus halus, usus besar, anus",
            "Pencernaan dimulai di mulut",
            "Air liur mengandung enzim amilase yang memecah zat tepung menjadi gula",
            "Asam lambung dan enzim pepsin di lambung memecah protein",
            "Sebagian besar penyerapan zat gizi terjadi di usus halus",
            "Pankreas menghasilkan enzim pencernaan",
            "Hati menghasilkan cairan empedu"],
  "rumus": "",
 },
 {
  "id": "pecahan", "mapel": "Matematika", "judul": "Pecahan Senilai",
  "paragraf": [
   "Pecahan senilai adalah dua pecahan atau lebih yang memiliki nilai yang sama meskipun pembilang dan penyebutnya berbeda. Contohnya, satu per dua sama nilainya dengan dua per empat, karena keduanya menyatakan setengah bagian.",
   "Untuk menemukan pecahan senilai, kalikan atau bagi pembilang dan penyebut dengan bilangan yang sama. Misalnya satu per tiga dikali dua per dua menjadi dua per enam. Pembilang dan penyebut harus dikali atau dibagi dengan bilangan yang sama, jika tidak nilainya berubah.",
   "Pecahan senilai dipakai untuk menyamakan penyebut saat menjumlahkan atau mengurangkan pecahan. Contoh: satu per dua ditambah satu per empat sama dengan dua per empat ditambah satu per empat, yaitu tiga per empat.",
  ],
  "fakta": ["Pecahan senilai memiliki nilai yang sama meskipun pembilang dan penyebut berbeda",
            "1/2 senilai dengan 2/4",
            "Pecahan senilai dicari dengan mengalikan pembilang dan penyebut dengan bilangan yang sama",
            "Pembilang dan penyebut juga bisa dibagi dengan bilangan yang sama",
            "1/3 dikali 2/2 menjadi 2/6",
            "Pecahan senilai dipakai untuk menyamakan penyebut saat menjumlahkan pecahan",
            "1/2 + 1/4 = 3/4",
            "Jika pembilang dan penyebut dikali bilangan berbeda, nilai pecahan berubah"],
  "rumus": "1/2 = 2/4 = 3/6",
 },
 {
  "id": "gaya-gerak", "mapel": "Fisika", "judul": "Gaya dan Gerak",
  "paragraf": [
   "Gaya adalah dorongan atau tarikan yang dapat mengubah gerak suatu benda. Gaya dapat membuat benda yang diam menjadi bergerak, benda yang bergerak menjadi berhenti, atau mengubah arah gerak benda. Satuan gaya adalah newton, disingkat N.",
   "Hukum pertama Newton menyatakan bahwa benda cenderung mempertahankan keadaannya: benda diam tetap diam dan benda bergerak lurus beraturan tetap bergerak, kecuali ada gaya yang bekerja padanya. Sifat ini disebut kelembaman atau inersia.",
   "Gesekan adalah gaya yang melawan arah gerak dan timbul saat dua permukaan bersentuhan. Gesekan membuat benda melambat, misalnya rem sepeda yang menekan roda. Tanpa gesekan, kita tidak dapat berjalan karena kaki akan tergelincir.",
  ],
  "fakta": ["Gaya adalah dorongan atau tarikan yang dapat mengubah gerak benda",
            "Gaya dapat membuat benda diam menjadi bergerak dan sebaliknya",
            "Satuan gaya adalah newton (N)",
            "Hukum pertama Newton: benda mempertahankan keadaannya (kelembaman/inersia)",
            "Benda bergerak lurus beraturan tetap bergerak kecuali ada gaya",
            "Gesekan adalah gaya yang melawan arah gerak",
            "Gesekan timbul saat dua permukaan bersentuhan",
            "Rem sepeda bekerja karena gesekan menekan roda"],
  "rumus": "",
 },
 {
  "id": "siklus-air", "mapel": "IPA", "judul": "Siklus Air",
  "paragraf": [
   "Siklus air adalah perputaran air di bumi yang terjadi terus-menerus. Air dari laut, sungai, dan danau menguap karena panas matahari. Uap air naik ke udara dan mendingin, lalu membentuk awan. Proses ini disebut evaporasi dan kondensasi.",
   "Ketika awan sudah jenuh, air jatuh kembali ke bumi sebagai hujan. Hujan yang jatuh di daratan sebagian meresap ke dalam tanah menjadi air tanah, sebagian lagi mengalir ke sungai dan kembali ke laut. Proses jatuhnya air hujan disebut presipitasi.",
   "Siklus air menjaga ketersediaan air bersih di bumi. Tanpa siklus ini, air akan habis dipakai dan tidak pernah kembali. Tumbuhan juga berperan: air yang diserap akar dilepas lagi ke udara melalui daun, proses ini disebut transpirasi.",
  ],
  "fakta": ["Siklus air adalah perputaran air di bumi yang terjadi terus-menerus",
            "Air menguap karena panas matahari (evaporasi)",
            "Uap air mendingin dan membentuk awan (kondensasi)",
            "Air jatuh sebagai hujan (presipitasi)",
            "Sebagian hujan meresap menjadi air tanah",
            "Sebagian hujan mengalir ke sungai dan kembali ke laut",
            "Tumbuhan melepas air melalui daun (transpirasi)",
            "Siklus air menjaga ketersediaan air bersih di bumi"],
  "rumus": "",
 },
]

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{margin:0;background:#fff;font-family:Georgia,serif;color:#111}
.page{width:860px;padding:56px 64px}
.mapel{font-family:Arial,sans-serif;font-size:15px;letter-spacing:3px;color:#8a6d1b;text-transform:uppercase}
h1{font-size:44px;margin:10px 0 6px}
.rule{height:3px;background:#1f6f3a;width:120px;margin:14px 0 26px}
p{font-size:23px;line-height:1.55;text-align:justify;margin:0 0 20px}
.box{border:2px solid #1f6f3a;border-radius:10px;padding:18px 22px;margin-top:26px;background:#f2f8f3}
.box h2{font-family:Arial,sans-serif;font-size:19px;color:#1f6f3a;margin:0 0 10px}
.box li{font-size:21px;line-height:1.5;margin-bottom:6px}
.rumus{font-family:Arial,sans-serif;font-size:24px;text-align:center;margin-top:24px;color:#333}
.pageno{position:absolute;bottom:28px;right:64px;font-family:Arial;font-size:16px;color:#888}
</style></head><body><div class="page">
<div class="mapel">Buku Paket &middot; @@MAPEL@@</div>
<h1>@@JUDUL@@</h1><div class="rule"></div>
@@PARAS@@
<div class="box"><h2>Hal penting</h2><ul>@@FACTS@@</ul></div>
@@RUMUS@@
<div class="pageno">Bab 3 &middot; halaman 42</div>
</div></body></html>"""

def main():
    for i, pg in enumerate(PAGES):
        paras = "".join("<p>%s</p>" % p for p in pg["paragraf"])
        facts = "".join("<li>%s</li>" % f for f in pg["fakta"][:4])
        rumus = ('<div class="rumus">%s</div>' % pg["rumus"]) if pg["rumus"] else ""
        html = (HTML.replace("@@MAPEL@@", pg["mapel"]).replace("@@JUDUL@@", pg["judul"])
                  .replace("@@PARAS@@", paras).replace("@@FACTS@@", facts)
                  .replace("@@RUMUS@@", rumus))
        with open(os.path.join(HERE, pg["id"] + ".html"), "w") as f:
            f.write(html)
    manifest = [{k: pg[k] for k in ("id", "mapel", "judul", "fakta")} for pg in PAGES]
    with open(os.path.join(HERE, "manifest.json"), "w") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("wrote", len(PAGES), "page HTML + manifest")

if __name__ == "__main__":
    main()
