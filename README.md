# LaporFasil

Aplikasi web (Python + Django) untuk melaporkan fasilitas kampus yang rusak, memantau statusnya,
dan membantu staf menentukan prioritas perbaikan.

## Fitur
- Form laporan dengan foto, lokasi (input teks & autocomplete), kategori (input teks & autocomplete), dan urgensi
- Alur status: Dilaporkan, Diverifikasi, Dikerjakan, Selesai (dengan riwayat)
- "Saya juga mengalami" (dukungan) dan peringatan laporan duplikat
- Skor prioritas otomatis (urgensi, jumlah dukungan, lama menunggu, bonus aksesibilitas)
- Kode QR per ruangan: scan membuka form dengan lokasi terisi
- Dashboard staf: ringkasan statistik, filter/pencarian laporan, upload dokumentasi bukti hasil perbaikan (foto & catatan)
- Role: mahasiswa, staf (`is_staff`), admin

## Menjalankan

Pastikan Python sudah terpasang, lalu jalankan perintah dari folder proyek.

### Windows (PowerShell)

```
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed
.venv\Scripts\python.exe manage.py runserver
```

### macOS / Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed
python manage.py runserver
```

Perintah `seed` membuat data contoh dan akun demo. Di Windows, `run.bat` dapat
digunakan untuk menjalankan server setelah virtual environment `.venv` dibuat
dan dependensi terpasang seperti langkah di atas. `run.bat` tidak membuat
virtual environment atau memasang dependensi secara otomatis.

Akun demo:
- **Admin**: `admin` / `admin12345` (Akses penuh & Django admin di `/admin/`)
- **Staf**: `staf` / `staf12345` (Dashboard staf, ubah status, cetak QR, upload perbaikan)
- **Mahasiswa/Umum**: `rani` / `rani12345` (Buat laporan, dukung laporan)

## Tes

Jalankan tes menggunakan Python dari virtual environment yang sudah disiapkan:

### Windows

```
.venv\Scripts\python.exe manage.py test
```

### macOS / Linux

```
python manage.py test
```

## Struktur
- `config/` pengaturan dan URL proyek
- `laporan/models.py` Lokasi, Laporan, RiwayatStatus
- `laporan/services.py` logika bisnis (skor prioritas, duplikat, status)
- `laporan/views.py` tampilan & API (dashboard staf, upload perbaikan, laporan)
- `templates/` halaman HTML responsif
