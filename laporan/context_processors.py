from .models import Laporan, RiwayatStatus


def notifikasi_pengguna(request):
    """Sediakan ringkasan notifikasi status terbaru di navbar untuk pengguna login."""
    if not request.user.is_authenticated:
        return {"notif_items": [], "notif_count": 0}

    if request.user.is_staff:
        pending = (
            Laporan.objects.filter(status="dilaporkan")
            .select_related("lokasi")
            .order_by("-dibuat")[:5]
        )
        items = [
            {
                "pk": l.pk,
                "judul": l.judul,
                "pesan": f"Laporan baru di {l.lokasi.nama}",
                "status": l.status,
                "status_label": l.get_status_display(),
                "waktu": l.dibuat,
            }
            for l in pending
        ]
        total = Laporan.objects.filter(status="dilaporkan").count()
        return {"notif_items": items, "notif_count": total}

    riwayat = (
        RiwayatStatus.objects.filter(laporan__pelapor=request.user)
        .exclude(status="dilaporkan")
        .select_related("laporan", "laporan__lokasi")
        .order_by("-waktu")[:5]
    )
    seen_ids = set(request.session.get("seen_riwayat_ids", []))
    items = [
        {
            "pk": r.laporan.pk,
            "riwayat_id": r.pk,
            "judul": r.laporan.judul,
            "pesan": r.catatan or f"Status diperbarui menjadi {r.get_status_display()}",
            "status": r.status,
            "status_label": r.get_status_display(),
            "waktu": r.waktu,
            "dibaca": r.pk in seen_ids,
        }
        for r in riwayat
    ]
    unread_count = sum(1 for item in items if not item["dibaca"])
    return {"notif_items": items, "notif_count": unread_count}
