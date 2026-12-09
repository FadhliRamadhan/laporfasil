from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from . import services
from .models import Laporan, Lokasi, RiwayatStatus


class LaporanTests(TestCase):
    def setUp(self):
        self.lokasi = Lokasi.objects.create(kode="r2101", nama="Ruang 2101", gedung="Fasilkom")
        self.mhs = User.objects.create_user("rani", password="x12345678")
        self.staf = User.objects.create_user("staf", password="x12345678", is_staff=True)

    def buat(self, **kw):
        data = dict(pelapor=self.mhs, lokasi=self.lokasi, kategori="ac", judul="AC mati",
                    deskripsi="d", urgensi=2)
        data.update(kw)
        return Laporan.objects.create(**data)

    def test_skor_naik_dengan_dukungan(self):
        laporan = self.buat()
        awal = services.skor_prioritas(laporan)
        laporan.pendukung.add(self.staf)
        self.assertGreater(services.skor_prioritas(laporan), awal)

    def test_duplikat_terdeteksi(self):
        self.buat()
        self.assertEqual(len(services.cari_duplikat(self.lokasi, "ac")), 1)

    def test_dashboard_khusus_staf(self):
        self.client.login(username="rani", password="x12345678")
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.client.login(username="staf", password="x12345678")
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_ubah_status_mencatat_riwayat(self):
        laporan = self.buat()
        self.client.login(username="staf", password="x12345678")
        self.client.post(reverse("ubah_status", args=[laporan.pk]), {
            "status": "selesai",
            "catatan_perbaikan": "Selesai diperbaiki oleh teknisi",
        })
        laporan.refresh_from_db()
        self.assertEqual(laporan.status, "selesai")
        self.assertEqual(laporan.catatan_perbaikan, "Selesai diperbaiki oleh teknisi")
        self.assertEqual(laporan.riwayat.count(), 1)
        self.assertEqual(laporan.riwayat.first().catatan, "Selesai diperbaiki oleh teknisi")

    def test_pelapor_dapat_menilai_dan_memperbarui_perbaikan_selesai(self):
        laporan = self.buat(status="selesai")
        self.client.login(username="rani", password="x12345678")
        halaman = self.client.get(reverse("detail", args=[laporan.pk]))
        self.assertContains(halaman, "Penilaian Kinerja Perbaikan")
        self.assertContains(halaman, 'name="rating_perbaikan"')

        response = self.client.post(reverse("nilai_perbaikan", args=[laporan.pk]), {
            "rating_perbaikan": "5",
        })
        self.assertRedirects(response, reverse("detail", args=[laporan.pk]))
        laporan.refresh_from_db()
        self.assertEqual(laporan.rating_perbaikan, 5)
        self.assertContains(self.client.get(reverse("detail", args=[laporan.pk])), "5 dari 5 bintang")

        self.client.post(reverse("nilai_perbaikan", args=[laporan.pk]), {
            "rating_perbaikan": "3",
        })
        laporan.refresh_from_db()
        self.assertEqual(laporan.rating_perbaikan, 3)

    def test_rating_hanya_bisa_dikirim_pelapor_untuk_laporan_selesai(self):
        laporan = self.buat()
        self.client.login(username="rani", password="x12345678")
        response = self.client.post(reverse("nilai_perbaikan", args=[laporan.pk]), {
            "rating_perbaikan": "5",
        })
        self.assertRedirects(response, reverse("detail", args=[laporan.pk]))
        laporan.refresh_from_db()
        self.assertIsNone(laporan.rating_perbaikan)

        laporan.status = "selesai"
        laporan.save(update_fields=["status"])
        pengguna_lain = User.objects.create_user("budi", password="x12345678")
        self.client.force_login(pengguna_lain)
        response = self.client.post(reverse("nilai_perbaikan", args=[laporan.pk]), {
            "rating_perbaikan": "5",
        })
        self.assertEqual(response.status_code, 403)
        laporan.refresh_from_db()
        self.assertIsNone(laporan.rating_perbaikan)

    def test_dashboard_filter_dan_pencarian(self):
        self.buat(judul="AC Ruang 2101 Bocor")
        self.client.login(username="staf", password="x12345678")
        resp = self.client.get(reverse("dashboard"), {"q": "2101"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "AC Ruang 2101 Bocor")

    def test_dashboard_staf_menampilkan_denah_laporan(self):
        self.buat(judul="AC lantai dua", floor="2", map_x="40", map_y="60")
        self.buat(judul="Lampu tanpa pin")
        self.client.login(username="staf", password="x12345678")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, 'id="staff-issues-map"')
        self.assertContains(response, "floor-plans.js")
        self.assertEqual(
            [(report["judul"], report["floor"]) for report in response.context["map_reports"]],
            [("AC lantai dua", "2")],
        )

    def test_upload_perbaikan_view(self):
        laporan = self.buat()
        # Mahasiswa dilarang (redirect ke login)
        self.client.login(username="rani", password="x12345678")
        self.assertEqual(self.client.get(reverse("upload_perbaikan", args=[laporan.pk])).status_code, 302)
        # Staf diizinkan
        self.client.login(username="staf", password="x12345678")
        self.assertEqual(self.client.get(reverse("upload_perbaikan", args=[laporan.pk])).status_code, 200)

    def test_buat_laporan_ketik_lokasi(self):
        self.client.login(username="rani", password="x12345678")
        # 1. Ketik lokasi baru
        resp = self.client.post(reverse("buat"), {
            "lokasi": "Ruang Rapat Dekanat, Gedung A",
            "kategori": "listrik",
            "judul": "Lampu kedip-kedip",
            "deskripsi": "Lampu di ruang rapat berkedip terus",
            "urgensi": 2,
        })
        self.assertEqual(resp.status_code, 302)
        laporan_baru = Laporan.objects.get(judul="Lampu kedip-kedip")
        self.assertEqual(laporan_baru.lokasi.nama, "Ruang Rapat Dekanat")
        self.assertEqual(laporan_baru.lokasi.gedung, "Gedung A")

        # 2. Ketik lokasi lama yang sudah ada
        resp2 = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "air",
            "judul": "Bocor di ruang 2101",
            "deskripsi": "Ada rembesan air",
            "urgensi": 1,
        })
        self.assertEqual(resp2.status_code, 302)
        laporan_lama = Laporan.objects.get(judul="Bocor di ruang 2101")
        self.assertEqual(laporan_lama.lokasi, self.lokasi)

    def test_buat_laporan_dengan_pin_peta(self):
        self.client.login(username="rani", password="x12345678")
        form_response = self.client.get(reverse("buat"))
        self.assertContains(form_response, 'id="report-location-map"')
        self.assertContains(form_response, "floor-plans.js")
        response = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "listrik",
            "judul": "Lampu rusak dengan pin",
            "deskripsi": "Lampu mati.",
            "urgensi": 2,
            "floor": "D",
            "map_x": "50.500",
            "map_y": "20.250",
        })
        self.assertEqual(response.status_code, 302)
        laporan = Laporan.objects.get(judul="Lampu rusak dengan pin")
        self.assertEqual(laporan.floor, "D")
        self.assertEqual(float(laporan.map_x), 50.5)
        self.assertEqual(float(laporan.map_y), 20.25)

        invalid_response = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "listrik",
            "judul": "Pin tidak lengkap",
            "deskripsi": "Koordinat tidak lengkap.",
            "urgensi": 2,
            "floor": "D",
            "map_x": "50.500",
        })
        self.assertEqual(invalid_response.status_code, 200)
        self.assertFalse(Laporan.objects.filter(judul="Pin tidak lengkap").exists())

        out_of_bounds_response = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "listrik",
            "judul": "Pin di luar batas",
            "deskripsi": "Koordinat di luar rentang.",
            "urgensi": 2,
            "floor": "D",
            "map_x": "101",
            "map_y": "50",
        })
        self.assertEqual(out_of_bounds_response.status_code, 200)
        self.assertFalse(Laporan.objects.filter(judul="Pin di luar batas").exists())

        removed_floor_response = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "listrik",
            "judul": "Laporan lantai yang dihapus",
            "deskripsi": "Lantai ini tidak lagi tersedia.",
            "urgensi": 2,
            "floor": "4",
        })
        self.assertEqual(removed_floor_response.status_code, 200)
        self.assertFalse(Laporan.objects.filter(judul="Laporan lantai yang dihapus").exists())

    def test_peta_hanya_mengirim_laporan_berkoordinat(self):
        self.buat(judul="Tanpa pin")
        self.buat(judul="Dengan pin", floor="2", map_x="40", map_y="60")
        response = self.client.get(reverse("daftar_laporan"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="issues-map"')
        self.assertContains(response, "floor-plans.js")
        self.assertEqual(
            [(report["judul"], report["floor"]) for report in response.context["map_reports"]],
            [("Dengan pin", "2")],
        )
        self.assertEqual(
            [floor for floor, _ in response.context["floor_choices"]],
            ["D", "1", "2", "3", "5", "6", "7"],
        )
        self.assertNotContains(response, 'data-floor="4"')

    def test_buat_laporan_ketik_kategori(self):
        self.client.login(username="rani", password="x12345678")
        # 1. Ketik teks label kategori (misal: "AC dan pendingin")
        self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "AC dan pendingin",
            "judul": "Filter AC Kotor",
            "deskripsi": "Filter perlu dibersihkan",
            "urgensi": 1,
        })
        lap = Laporan.objects.get(judul="Filter AC Kotor")
        self.assertEqual(lap.kategori, "ac")

        # 2. Ketik sinonim / kata kunci umum (misal: "Toilet")
        self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "Toilet",
            "judul": "Kloset Rusak",
            "deskripsi": "Kloset mampet",
            "urgensi": 2,
        })
        lap2 = Laporan.objects.get(judul="Kloset Rusak")
        self.assertEqual(lap2.kategori, "air")

        # 3. Ketik kategori baru (kustom)
        self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "Jaringan Internet",
            "judul": "Wifi Lemah",
            "deskripsi": "Koneksi sering putus",
            "urgensi": 2,
        })
        lap3 = Laporan.objects.get(judul="Wifi Lemah")
        self.assertEqual(lap3.kategori, "jaringan-internet")

    def test_laporan_anonim_dan_kebersihan(self):
        self.client.login(username="rani", password="x12345678")
        resp = self.client.post(reverse("buat"), {
            "lokasi": "Kantin Kampus",
            "kategori": "Kebersihan & Sampah",
            "judul": "Sampah meluber di dekat wastafel",
            "deskripsi": "Banyak sisa makanan berceceran",
            "urgensi": 3,
            "is_anonim": "on",
        })
        self.assertEqual(resp.status_code, 302)
        lap = Laporan.objects.get(judul="Sampah meluber di dekat wastafel")
        self.assertEqual(lap.kategori, "kebersihan")
        self.assertTrue(lap.is_anonim)
        # Tampilan untuk publik adalah anonim
        self.assertEqual(lap.pelapor_display(), "Warga Kampus (Anonim)")
        # Tampilan untuk staf menampilkan username pelapor
        self.assertIn("rani", lap.pelapor_display(self.staf))

    def test_tambah_komentar(self):
        laporan = self.buat()
        self.client.login(username="rani", password="x12345678")
        resp = self.client.post(reverse("tambah_komentar", args=[laporan.pk]), {
            "isi": "Sudah mulai ditangani oleh staf tadi siang."
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(laporan.komentar.count(), 1)
        self.assertEqual(laporan.komentar.first().isi, "Sudah mulai ditangani oleh staf tadi siang.")

    def test_ekspor_csv_khusus_staf(self):
        self.buat()
        # Mahasiswa dilarang
        self.client.login(username="rani", password="x12345678")
        self.assertEqual(self.client.get(reverse("ekspor_csv")).status_code, 302)
        # Staf diizinkan dan menerima file CSV
        self.client.login(username="staf", password="x12345678")
        resp = self.client.get(reverse("ekspor_csv"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("attachment", resp["Content-Disposition"])

    def test_halaman_halaman_khusus(self):
        # 1. Halaman publik mendesak & selesai
        resp_mendesak = self.client.get(reverse("mendesak"))
        self.assertEqual(resp_mendesak.status_code, 200)

        resp_selesai = self.client.get(reverse("selesai"))
        self.assertEqual(resp_selesai.status_code, 200)

        # 2. Halaman butuh login (laporan-saya, didukung-saya, profil)
        self.assertEqual(self.client.get(reverse("laporan_saya")).status_code, 302)
        self.assertEqual(self.client.get(reverse("didukung_saya")).status_code, 302)
        self.assertEqual(self.client.get(reverse("profil")).status_code, 302)

        # 3. Setelah login (mahasiswa)
        self.client.login(username="rani", password="x12345678")
        self.assertEqual(self.client.get(reverse("laporan_saya")).status_code, 200)
        self.assertEqual(self.client.get(reverse("didukung_saya")).status_code, 200)
        self.assertEqual(self.client.get(reverse("profil")).status_code, 200)

    def test_staf_langsung_ke_dashboard(self):
        # 1. Staf login dan diarahkan langsung ke dashboard
        resp_login = self.client.post(reverse("login"), {
            "username": "staf",
            "password": "x12345678"
        })
        self.assertRedirects(resp_login, reverse("dashboard"))

        # 2. Staf membuka beranda ('/') langsung diarahkan ke dashboard
        resp_beranda = self.client.get(reverse("beranda"))
        self.assertRedirects(resp_beranda, reverse("dashboard"))

        # 3. Staf dapat membuka halaman profil untuk mengatur preferensi tema, suara, & notifikasi HP
        resp_profil = self.client.get(reverse("profil"))
        self.assertEqual(resp_profil.status_code, 200)
        self.assertContains(resp_profil, "Preferensi Tampilan, Suara")

        # 4. Staf membuka laporan-saya langsung diarahkan ke dashboard
        resp_saya = self.client.get(reverse("laporan_saya"))
        self.assertRedirects(resp_saya, reverse("dashboard"))

        # 5. Staf selalu diarahkan ke dashboard kerja, tidak ada feed yang menduplikasi dashboard
        resp_publik = self.client.get(reverse("beranda"), {"publik": "1"})
        self.assertRedirects(resp_publik, reverse("dashboard"))

    def test_kelola_pengumuman_pemeliharaan(self):
        from .models import Pengumuman

        # 1. Mahasiswa tidak boleh mengakses halaman pemeliharaan
        self.client.login(username="rani", password="x12345678")
        self.assertEqual(self.client.get(reverse("kelola_pengumuman")).status_code, 302)

        # 2. Staf dapat membuka halaman pemeliharaan
        self.client.login(username="staf", password="x12345678")
        resp = self.client.get(reverse("kelola_pengumuman"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Publikasi Info Pemeliharaan")

        # 3. Staf menerbitkan info baru
        resp_post = self.client.post(reverse("kelola_pengumuman"), {
            "judul": "Pemadaman Listrik Sementara Gedung Fasilkom",
            "tipe": "pemeliharaan",
            "isi": "Pemeliharaan panel daya listrik utama pada hari Sabtu pukul 09.00-12.00.",
            "aktif": "on",
        })
        self.assertRedirects(resp_post, reverse("kelola_pengumuman"))
        p = Pengumuman.objects.get(judul="Pemadaman Listrik Sementara Gedung Fasilkom")
        self.assertEqual(p.tipe, "pemeliharaan")
        self.assertTrue(p.aktif)

        # 4. Staf mengedit info tersebut
        resp_edit_get = self.client.get(reverse("edit_pengumuman", args=[p.pk]))
        self.assertEqual(resp_edit_get.status_code, 200)
        self.assertContains(resp_edit_get, "Edit Info Pemeliharaan")

        resp_edit_post = self.client.post(reverse("edit_pengumuman", args=[p.pk]), {
            "judul": "Pemadaman Listrik Diundur ke Minggu",
            "tipe": "darurat",
            "isi": "Jadwal dialihkan ke hari Minggu pukul 13.00-15.00 WIB.",
            "aktif": "on",
        })
        self.assertRedirects(resp_edit_post, reverse("kelola_pengumuman"))
        p.refresh_from_db()
        self.assertEqual(p.judul, "Pemadaman Listrik Diundur ke Minggu")
        self.assertEqual(p.tipe, "darurat")

        # 5. Staf menghapus info pemeliharaan
        resp_hapus = self.client.post(reverse("hapus_pengumuman", args=[p.pk]))
        self.assertRedirects(resp_hapus, reverse("kelola_pengumuman"))
        self.assertFalse(Pengumuman.objects.filter(pk=p.pk).exists())

    def test_lapor_template_tags(self):
        from datetime import timedelta
        from django.utils import timezone
        from laporan.templatetags.lapor_tags import (
            badge_status,
            badge_urgensi,
            persentase_penyelesaian,
            waktu_lalu,
        )

        now = timezone.now()
        self.assertEqual(waktu_lalu(now - timedelta(seconds=10)), "Baru saja")
        self.assertEqual(waktu_lalu(now - timedelta(minutes=5)), "5 menit lalu")
        self.assertEqual(waktu_lalu(now - timedelta(hours=3)), "3 jam lalu")
        self.assertEqual(waktu_lalu(now - timedelta(days=2)), "2 hari lalu")

        self.assertIn("s-selesai", badge_status("selesai"))
        self.assertIn("s-dikerjakan", badge_status("dikerjakan"))
        self.assertIn("Urgensi Tinggi", badge_urgensi(3))
        self.assertEqual(persentase_penyelesaian(7, 10), "70.0%")
        self.assertEqual(persentase_penyelesaian(0, 0), "0%")

    def test_management_command_ringkasan(self):
        import io
        from django.core.management import call_command

        out = io.StringIO()
        call_command("ringkasan_laporan", stdout=out)
        output = out.getvalue()
        self.assertIn("RINGKASAN DATA LAPORFASIL KAMPUS", output)
        self.assertIn("Total Laporan Masuk", output)

    def test_validasi_ukuran_foto_maksimal(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from laporan.forms import LaporanForm

        big_file = SimpleUploadedFile("besar.jpg", b"x" * (5 * 1024 * 1024 + 10), content_type="image/jpeg")
        form = LaporanForm(
            data={
                "lokasi": "Ruang 2101",
                "kategori": "AC",
                "judul": "AC mati total",
                "deskripsi": "Tidak menyala sejak pagi",
                "urgensi": 2,
                "floor": "D",
            },
            files={"foto": big_file},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("foto", form.errors)

    def test_pagination_daftar_laporan(self):
        for i in range(12):
            Laporan.objects.create(
                lokasi=self.lokasi,
                kategori="sarana",
                judul=f"Laporan uji pagination #{i + 1}",
                pelapor=self.mhs,
            )
        resp1 = self.client.get(reverse("daftar_laporan"))
        self.assertEqual(resp1.status_code, 200)
        self.assertContains(resp1, "Daftar Aspirasi & Laporan Kampus (12)")
        self.assertEqual(len(resp1.context["laporan_list"]), 10)
        self.assertEqual(resp1.context["page_obj"].paginator.num_pages, 2)

        resp2 = self.client.get(reverse("daftar_laporan"), {"page": 2})
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(len(resp2.context["laporan_list"]), 2)

    def test_notifikasi_status_pengguna(self):
        laporan = Laporan.objects.create(
            lokasi=self.lokasi, kategori="listrik", judul="Lampu berkedip", pelapor=self.mhs
        )
        RiwayatStatus.objects.create(
            laporan=laporan, status="dikerjakan", catatan="Teknisi sedang menuju lokasi"
        )
        self.client.force_login(self.mhs)
        resp = self.client.get(reverse("beranda"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["notif_count"], 1)
        self.assertEqual(resp.context["notif_items"][0]["judul"], "Lampu berkedip")

    def test_ubah_status_menolak_foto_terlalu_besar(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        laporan = self.buat()
        self.client.force_login(self.staf)
        big_file = SimpleUploadedFile("besar.jpg", b"x" * (5 * 1024 * 1024 + 10), content_type="image/jpeg")
        resp = self.client.post(
            reverse("ubah_status", args=[laporan.pk]),
            {"status": "selesai", "foto_perbaikan": big_file},
        )
        self.assertEqual(resp.status_code, 302)
        laporan.refresh_from_db()
        self.assertEqual(laporan.status, "dilaporkan")

    def test_open_redirect_ditolak_di_dukung_dan_ubah_status(self):
        laporan = self.buat()
        self.client.force_login(self.mhs)
        resp_dukung = self.client.post(
            reverse("dukung", args=[laporan.pk]),
            {"next": "https://evil.example.com/phish"},
        )
        self.assertRedirects(resp_dukung, reverse("detail", args=[laporan.pk]))

        self.client.force_login(self.staf)
        resp_status = self.client.post(
            reverse("ubah_status", args=[laporan.pk]),
            {"status": "diverifikasi", "next": "//evil.example/phishing"},
        )
        self.assertRedirects(resp_status, reverse("detail", args=[laporan.pk]))

    def test_ekspor_csv_sanitasi_formula(self):
        Laporan.objects.create(
            lokasi=self.lokasi,
            kategori="sarana",
            judul="=SUM(A1:A2)",
            deskripsi="+cmd|' /C calc'!A0",
            pelapor=self.mhs,
        )
        self.client.force_login(self.staf)
        resp = self.client.get(reverse("ekspor_csv"))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8-sig")
        self.assertIn("'=SUM(A1:A2)", body)
        self.assertIn("'+cmd|' /C calc'!A0", body)

    def test_notifikasi_ditandai_dibaca_saat_buka_detail(self):
        from .models import RiwayatStatus

        laporan = Laporan.objects.create(
            lokasi=self.lokasi, kategori="listrik", judul="Stopkontak rusak", pelapor=self.mhs
        )
        RiwayatStatus.objects.create(
            laporan=laporan, status="dikerjakan", catatan="Sedang dicek"
        )
        self.client.force_login(self.mhs)
        resp_before = self.client.get(reverse("beranda"))
        self.assertEqual(resp_before.context["notif_count"], 1)

        self.client.get(reverse("detail", args=[laporan.pk]))
        resp_after = self.client.get(reverse("beranda"))
        self.assertEqual(resp_after.context["notif_count"], 0)
        self.assertTrue(resp_after.context["notif_items"][0]["dibaca"])

    def test_pelapor_anonim_tampil_untuk_staf_di_detail_dan_dashboard(self):
        laporan = self.buat(judul="Pintu rusak rahasia", is_anonim=True)

        resp_publik = self.client.get(reverse("detail", args=[laporan.pk]))
        self.assertContains(resp_publik, "Warga Kampus (Anonim)")
        self.assertNotContains(resp_publik, "rani (Anonim)")

        self.client.force_login(self.staf)
        resp_staf_detail = self.client.get(reverse("detail", args=[laporan.pk]))
        self.assertContains(resp_staf_detail, "rani (Anonim)")

        resp_staf_dash = self.client.get(reverse("dashboard"))
        self.assertContains(resp_staf_dash, "rani (Anonim)")
        self.assertContains(resp_staf_dash, reverse("qr_daftar"))

    def test_kategori_kustom_muncul_di_filter(self):
        self.buat(kategori="jaringan-internet", judul="WiFi putus")
        resp = self.client.get(reverse("daftar_laporan"))
        kode_list = [kode for kode, _ in resp.context["kategori_list"]]
        self.assertIn("jaringan-internet", kode_list)

    def test_foto_tetap_tersimpan_saat_lewati_peringatan_duplikat(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.buat(kategori="ac", judul="AC bocor lama")
        self.client.force_login(self.mhs)
        tiny_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
            b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        foto = SimpleUploadedFile("bukti.png", tiny_png, content_type="image/png")
        resp_dup = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "AC",
            "judul": "AC bocor baru",
            "deskripsi": "Menetes lagi",
            "urgensi": 2,
            "floor": "D",
            "foto": foto,
        })
        self.assertEqual(resp_dup.status_code, 200)
        self.assertContains(resp_dup, "bukti.png")

        resp_confirm = self.client.post(reverse("buat"), {
            "lokasi": "Ruang 2101",
            "kategori": "AC",
            "judul": "AC bocor baru",
            "deskripsi": "Menetes lagi",
            "urgensi": 2,
            "floor": "D",
            "tetap_kirim": "1",
        })
        self.assertEqual(resp_confirm.status_code, 302)
        lap = Laporan.objects.get(judul="AC bocor baru")
        self.assertTrue(bool(lap.foto))
        if lap.foto:
            lap.foto.delete(save=False)

    def test_dashboard_menampilkan_rata_rating(self):
        self.buat(status="selesai", rating_perbaikan=5)
        self.buat(status="selesai", rating_perbaikan=4)
        self.client.force_login(self.staf)
        resp = self.client.get(reverse("dashboard"))
        self.assertEqual(resp.context["rata_rating"], 4.5)
        self.assertEqual(resp.context["rating_count"], 2)
        self.assertContains(resp, "Rating: 4,5/5 (2 ulasan)")

    def test_pelapor_edit_dan_hapus_laporan_saat_dilaporkan(self):
        laporan = self.buat(judul="Proyektor redup", status="dilaporkan")
        lain = User.objects.create_user("budi", password="x12345678")

        # User lain dilarang edit/hapus
        self.client.force_login(lain)
        self.assertEqual(self.client.get(reverse("edit_laporan", args=[laporan.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("hapus_laporan", args=[laporan.pk])).status_code, 403)

        # Pelapor dapat mengedit saat status masih 'dilaporkan'
        self.client.force_login(self.mhs)
        resp_get = self.client.get(reverse("edit_laporan", args=[laporan.pk]))
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Edit Laporan Kampus")

        resp_post = self.client.post(reverse("edit_laporan", args=[laporan.pk]), {
            "lokasi": "Ruang 2101",
            "kategori": "sarana",
            "judul": "Proyektor mati total",
            "deskripsi": "Sudah tidak menyala",
            "urgensi": 3,
            "floor": "2",
        })
        self.assertRedirects(resp_post, reverse("detail", args=[laporan.pk]))
        laporan.refresh_from_db()
        self.assertEqual(laporan.judul, "Proyektor mati total")
        self.assertEqual(laporan.urgensi, 3)

        # Jika sudah diproses staf, tidak bisa diedit maupun dihapus
        laporan.status = "dikerjakan"
        laporan.save(update_fields=["status"])
        resp_locked_edit = self.client.get(reverse("edit_laporan", args=[laporan.pk]))
        self.assertRedirects(resp_locked_edit, reverse("detail", args=[laporan.pk]))
        resp_locked_del = self.client.post(reverse("hapus_laporan", args=[laporan.pk]))
        self.assertRedirects(resp_locked_del, reverse("detail", args=[laporan.pk]))
        self.assertTrue(Laporan.objects.filter(pk=laporan.pk).exists())

        # Kembalikan ke dilaporkan -> pelapor bisa membatalkan/menghapus
        laporan.status = "dilaporkan"
        laporan.save(update_fields=["status"])
        resp_del = self.client.post(reverse("hapus_laporan", args=[laporan.pk]))
        self.assertRedirects(resp_del, reverse("laporan_saya"))
        self.assertFalse(Laporan.objects.filter(pk=laporan.pk).exists())

    def test_dukung_ajax_mengembalikan_json(self):
        laporan = self.buat(judul="Keran patah")
        self.client.force_login(self.mhs)

        resp1 = self.client.post(
            reverse("dukung", args=[laporan.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp1.status_code, 200)
        data1 = resp1.json()
        self.assertTrue(data1["supported"])
        self.assertEqual(data1["count"], 1)
        self.assertGreaterEqual(data1["skor"], 45)

        resp2 = self.client.post(
            reverse("dukung", args=[laporan.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertFalse(data2["supported"])
        self.assertEqual(data2["count"], 0)

    def test_ekspor_excel_berformat_dan_filter_periode(self):
        import io
        from openpyxl import load_workbook

        self.buat(judul="AC bocor di lantai 2", status="dilaporkan")
        self.buat(judul="Lampu koridor selesai", status="selesai")

        # Mahasiswa dilarang ekspor
        self.client.force_login(self.mhs)
        self.assertEqual(self.client.get(reverse("ekspor_excel")).status_code, 302)

        # Staf mendapat file .xlsx dengan 2 sheet & filter status
        self.client.force_login(self.staf)
        resp = self.client.get(reverse("ekspor_excel"), {"periode": "bulan_ini", "status": "dilaporkan"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", resp["Content-Type"])
        self.assertIn(".xlsx", resp["Content-Disposition"])

        wb = load_workbook(io.BytesIO(resp.content))
        self.assertEqual(wb.sheetnames, ["Rekap Laporan", "Ringkasan"])
        ws = wb["Rekap Laporan"]
        self.assertEqual(ws["D5"].value, "AC bocor di lantai 2")
        self.assertIsNone(ws["D6"].value)

    def test_qr_per_lantai_dan_prefill_form(self):
        self.client.force_login(self.staf)
        resp_list = self.client.get(reverse("qr_daftar"))
        self.assertEqual(resp_list.status_code, 200)
        self.assertEqual(len(resp_list.context["floors"]), len(Laporan.FLOOR_CHOICES))
        self.assertContains(resp_list, "Lantai Dasar (D)")
        self.assertContains(resp_list, "Lantai 2")

        # QR lantai valid mengembalikan PNG, lantai tidak valid (4) mengembalikan 404
        resp_png = self.client.get(reverse("qr_lantai", args=["2"]))
        self.assertEqual(resp_png.status_code, 200)
        self.assertEqual(resp_png["Content-Type"], "image/png")
        self.assertEqual(self.client.get(reverse("qr_lantai", args=["4"])).status_code, 404)

        # Membuka form dengan ?floor=2 langsung memilih Lantai 2
        self.client.force_login(self.mhs)
        resp_form = self.client.get(reverse("buat"), {"floor": "2"})
        self.assertEqual(resp_form.status_code, 200)
        self.assertEqual(resp_form.context["form"].initial.get("floor"), "2")
        self.assertEqual(resp_form.context["selected_floor_label"], "Lantai 2")
        self.assertContains(resp_form, "Denah Lantai 2 siap digunakan")

    def test_pwa_dan_api_notifikasi_perangkat(self):
        # Manifest, icon, dan service worker tersedia publik
        resp_manifest = self.client.get(reverse("manifest_json"))
        self.assertEqual(resp_manifest.status_code, 200)
        self.assertEqual(resp_manifest.json()["short_name"], "LaporFasil")

        resp_sw = self.client.get(reverse("service_worker"))
        self.assertEqual(resp_sw.status_code, 200)
        self.assertEqual(resp_sw["Service-Worker-Allowed"], "/")

        resp_icon = self.client.get(reverse("app_icon_svg"))
        self.assertEqual(resp_icon.status_code, 200)

        # API notifikasi butuh login dan mengembalikan JSON item notifikasi
        self.assertEqual(self.client.get(reverse("api_notifikasi")).status_code, 302)
        self.buat(judul="Keran rusak lantai 1", status="dilaporkan")
        self.client.force_login(self.staf)
        resp_api = self.client.get(reverse("api_notifikasi"))
        self.assertEqual(resp_api.status_code, 200)
        payload = resp_api.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["items"][0]["judul"], "Keran rusak lantai 1")
