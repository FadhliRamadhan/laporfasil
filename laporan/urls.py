from django.urls import path

from . import views

urlpatterns = [
    path("", views.beranda, name="beranda"),
    path("laporan/", views.daftar_laporan, name="daftar_laporan"),
    path("laporan-saya/", views.laporan_saya, name="laporan_saya"),
    path("didukung-saya/", views.didukung_saya, name="didukung_saya"),
    path("mendesak/", views.mendesak, name="mendesak"),
    path("selesai/", views.selesai, name="selesai"),
    path("profil/", views.profil, name="profil"),
    path("profil/edit/", views.edit_profil, name="edit_profil"),
    path("lapor/", views.buat, name="buat"),
    path("laporan/<int:pk>/", views.detail, name="detail"),
    path("laporan/<int:pk>/edit/", views.edit_laporan, name="edit_laporan"),
    path("laporan/<int:pk>/hapus/", views.hapus_laporan, name="hapus_laporan"),
    path("laporan/<int:pk>/nilai-perbaikan/", views.nilai_perbaikan, name="nilai_perbaikan"),
    path("laporan/<int:pk>/dukung/", views.dukung, name="dukung"),
    path("laporan/<int:pk>/komentar/", views.tambah_komentar, name="tambah_komentar"),
    path("laporan/<int:pk>/status/", views.ubah_status, name="ubah_status"),
    path("laporan/<int:pk>/perbaikan/", views.upload_perbaikan, name="upload_perbaikan"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/ekspor-csv/", views.ekspor_csv, name="ekspor_csv"),
    path("dashboard/ekspor-excel/", views.ekspor_excel, name="ekspor_excel"),
    path("dashboard/pengumuman/", views.kelola_pengumuman, name="kelola_pengumuman"),
    path("dashboard/pengumuman/tambah/", views.tambah_pengumuman, name="tambah_pengumuman"),
    path("dashboard/pengumuman/<int:pk>/edit/", views.edit_pengumuman, name="edit_pengumuman"),
    path("dashboard/pengumuman/<int:pk>/hapus/", views.hapus_pengumuman, name="hapus_pengumuman"),
    path("qr/", views.qr_daftar, name="qr_daftar"),
    path("qr/lantai/<str:floor>.png", views.qr_lantai, name="qr_lantai"),
    path("qr/<slug:kode>.png", views.qr, name="qr"),
    path("daftar/", views.daftar, name="daftar"),
]
