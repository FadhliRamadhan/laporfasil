import datetime
from django.core.management.base import BaseCommand
from django.db.models import Count, Q
from django.utils import timezone

from laporan.models import Laporan, Lokasi, Pengumuman


class Command(BaseCommand):
    help = "Menampilkan ringkasan data statistik laporan fasilitas kampus di terminal"

    def add_arguments(self, parser):
        parser.add_argument(
            "--kategori",
            type=str,
            help="Filter berdasarkan kategori spesifik (contoh: ac, kebersihan, listrik)",
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("=== RINGKASAN DATA LAPORFASIL KAMPUS ==="))

        qs = Laporan.objects.all()
        kategori_filter = options.get("kategori")
        if kategori_filter:
            qs = qs.filter(kategori=kategori_filter)
            self.stdout.write(f"Filter Kategori: {kategori_filter}\n")

        total = qs.count()
        selesai = qs.filter(status="selesai").count()
        dikerjakan = qs.filter(status="dikerjakan").count()
        diverifikasi = qs.filter(status="diverifikasi").count()
        dilaporkan = qs.filter(status="dilaporkan").count()

        persentase = round((selesai / total * 100), 1) if total > 0 else 0.0

        self.stdout.write(f"Total Laporan Masuk    : {total}")
        self.stdout.write(self.style.SUCCESS(f"Selesai Ditangani      : {selesai} ({persentase}%)"))
        self.stdout.write(self.style.WARNING(f"Sedang Dikerjakan      : {dikerjakan}"))
        self.stdout.write(f"Diverifikasi Petugas   : {diverifikasi}")
        self.stdout.write(self.style.ERROR(f"Menunggu Penanganan    : {dilaporkan}"))

        self.stdout.write("\n" + self.style.MIGRATE_LABEL("--- Rekapitulasi Berdasarkan Gedung / Lokasi ---"))
        lokasi_stats = (
            qs.values("lokasi__gedung")
            .annotate(jumlah=Count("id"))
            .order_by("-jumlah")
        )

        for item in lokasi_stats:
            gedung = item["lokasi__gedung"] or "Tanpa Gedung"
            jumlah = item["jumlah"]
            self.stdout.write(f"- {gedung:25}: {jumlah} laporan")

        pengumuman_aktif = Pengumuman.objects.filter(aktif=True).count()
        self.stdout.write(f"\nPengumuman Pemeliharaan Aktif: {pengumuman_aktif}")
        self.stdout.write(self.style.SUCCESS("\nLaporan ringkasan selesai dihasilkan."))
