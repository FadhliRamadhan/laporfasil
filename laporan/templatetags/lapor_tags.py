from django import template
from django.utils import timezone
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name="waktu_lalu")
def waktu_lalu(value):
    """
    Menghitung selisih waktu relatif dalam bahasa Indonesia bersahabat civitas.
    Contoh: '5 menit lalu', '2 jam lalu', '3 hari lalu'.
    """
    if not value:
        return ""
    sekarang = timezone.now()
    selisih = sekarang - value

    detik = int(selisih.total_seconds())
    if detik < 60:
        return "Baru saja"
    menit = detik // 60
    if menit < 60:
        return f"{menit} menit lalu"
    jam = menit // 60
    if jam < 24:
        return f"{jam} jam lalu"
    hari = jam // 24
    if hari < 7:
        return f"{hari} hari lalu"
    minggu = hari // 7
    if minggu < 4:
        return f"{minggu} minggu lalu"
    bulan = hari // 30
    if bulan < 12:
        return f"{bulan} bulan lalu"
    tahun = hari // 365
    return f"{tahun} tahun lalu"


@register.filter(name="badge_status")
def badge_status(status):
    """
    Merender pill badge HTML sesuai status laporan.
    """
    peta_status = {
        "dilaporkan": ("s-dilaporkan", "Dilaporkan"),
        "diverifikasi": ("s-diverifikasi", "Diverifikasi"),
        "dikerjakan": ("s-dikerjakan", "Sedang Dikerjakan"),
        "selesai": ("s-selesai", "Selesai"),
    }
    css_class, label = peta_status.get(status, ("s-dilaporkan", status.title()))
    html = f'<span class="pill {css_class}">{label}</span>'
    return mark_safe(html)


@register.filter(name="badge_urgensi")
def badge_urgensi(urgensi):
    """
    Merender label tingkat urgensi laporan kampus.
    """
    peta_urgensi = {
        1: ("rgba(16, 185, 129, 0.15)", "#10B981", "Urgensi Rendah"),
        2: ("rgba(245, 158, 11, 0.15)", "#F59E0B", "Urgensi Sedang"),
        3: ("rgba(239, 68, 68, 0.15)", "#EF4444", "Urgensi Tinggi"),
    }
    bg, fg, label = peta_urgensi.get(urgensi, ("rgba(148, 163, 184, 0.15)", "#94A3B8", "Normal"))
    html = (
        f'<span style="background:{bg}; color:{fg}; border:1px solid {fg}40; '
        f'padding:2px 8px; border-radius:9999px; font-size:11px; font-weight:700;">'
        f'{label}</span>'
    )
    return mark_safe(html)


@register.simple_tag
def persentase_penyelesaian(selesai, total):
    """
    Menghitung persentase penyelesaian laporan fasilitas kampus.
    """
    if not total or total <= 0:
        return "0%"
    persen = round((selesai / total) * 100, 1)
    return f"{persen}%"


@register.filter(name="pelapor_untuk")
def pelapor_untuk(laporan, user):
    """Menampilkan nama pelapor sesuai hak akses (staf tetap melihat username pelapor anonim)."""
    if not laporan:
        return ""
    return laporan.pelapor_display(user)
