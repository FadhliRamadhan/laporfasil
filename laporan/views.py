import csv
import datetime
import io
import os
import uuid

import qrcode
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files import File
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import services
from .forms import (
    MAX_UPLOAD_SIZE_BYTES,
    KomentarForm,
    LaporanForm,
    PengumumanForm,
    PerbaikanForm,
    ProfileForm,
    RatingPerbaikanForm,
    validasi_foto_upload,
)
from .models import Komentar, Laporan, Lokasi, Pengumuman

staf_only = user_passes_test(lambda u: u.is_staff, login_url="login")


def _safe_next_url(request, fallback_url=None):
    """Kembalikan URL redirect hanya jika berada pada host yang aman."""
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return fallback_url


def _sanitize_csv_cell(value):
    """Cegah CSV formula injection pada sel teks yang diawali karakter formula."""
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def _daftar_kategori_filter():
    bawaan = list(Laporan.KATEGORI)
    kode_bawaan = {kode for kode, _ in bawaan}
    kustom = (
        Laporan.objects.exclude(kategori__in=kode_bawaan)
        .values_list("kategori", flat=True)
        .distinct()
        .order_by("kategori")
    )
    for kode in kustom:
        if kode:
            bawaan.append((kode, kode.replace("-", " ").title()))
    return bawaan


def _hapus_foto_sementara(request):
    temp_name = request.session.pop("pending_lapor_foto", None)
    if temp_name and default_storage.exists(temp_name):
        default_storage.delete(temp_name)


def _ambil_laporan_data(request, mode="semua"):
    tab = request.GET.get("tab") or mode
    kategori = request.GET.get("kategori", "")
    status_filter = request.GET.get("status", "")
    sort = request.GET.get("sort", "prioritas")
    q = request.GET.get("q", "").strip()

    qs = Laporan.objects.select_related("lokasi", "pelapor", "petugas").prefetch_related("pendukung", "komentar")

    # Tab Filter
    if tab == "saya" and request.user.is_authenticated:
        qs = qs.filter(pelapor=request.user)
    elif tab == "didukung" and request.user.is_authenticated:
        qs = qs.filter(pendukung=request.user)
    elif tab == "mendesak":
        qs = qs.exclude(status="selesai")
    elif tab == "selesai":
        qs = qs.filter(status="selesai")

    # Kategori Filter
    if kategori:
        qs = qs.filter(kategori=kategori)

    # Status Filter
    if status_filter:
        qs = qs.filter(status=status_filter)

    # Pencarian Kata Kunci
    if q:
        qs = qs.filter(
            Q(judul__icontains=q) |
            Q(deskripsi__icontains=q) |
            Q(lokasi__nama__icontains=q) |
            Q(lokasi__gedung__icontains=q)
        )

    laporan_list = [services.dengan_skor(l) for l in qs]

    # Pengurutan
    if sort == "terbaru":
        laporan_list.sort(key=lambda l: l.dibuat, reverse=True)
    elif sort == "populer":
        laporan_list.sort(key=lambda l: l.pendukung.count(), reverse=True)
    else:  # prioritas
        if tab == "mendesak":
            laporan_list.sort(key=lambda l: l.skor, reverse=True)
        else:
            laporan_list.sort(key=lambda l: (1 if l.status == "selesai" else 0, -l.skor))

    awal_bulan = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    pengumuman_list = Pengumuman.objects.filter(aktif=True)[:3]

    # User statistics (Personal Dashboard overview)
    user_stats = {}
    if request.user.is_authenticated:
        user_laporan = Laporan.objects.filter(pelapor=request.user)
        user_stats = {
            "total": user_laporan.count(),
            "proses": user_laporan.exclude(status="selesai").count(),
            "selesai": user_laporan.filter(status="selesai").count(),
            "didukung": request.user.dukungan.count(),
        }

    # Campus statistics overview
    semua_laporan_count = Laporan.objects.count()
    aktif_count = Laporan.objects.exclude(status="selesai").count()
    selesai_bulan = Laporan.objects.filter(
        status="selesai", riwayat__status="selesai", riwayat__waktu__gte=awal_bulan
    ).distinct().count()

    supported_ids = set(request.user.dukungan.values_list("id", flat=True)) if request.user.is_authenticated else set()
    map_reports = [
        {
            "floor": l.floor,
            "x": float(l.map_x),
            "y": float(l.map_y),
            "judul": l.judul,
            "lokasi": str(l.lokasi),
            "status": l.get_status_display(),
            "url": reverse("detail", args=[l.pk]),
        }
        for l in laporan_list
        if l.map_x is not None and l.map_y is not None
    ]
    total_hasil = len(laporan_list)
    paginator = Paginator(laporan_list, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return {
        "laporan_list": page_obj.object_list,
        "page_obj": page_obj,
        "total_hasil": total_hasil,
        "map_reports": map_reports,
        "floor_choices": Laporan.FLOOR_CHOICES,
        "tab": tab,
        "mode": mode,
        "show_banner": mode == "semua" and tab == "semua",
        "kategori": kategori,
        "status_filter": status_filter,
        "sort": sort,
        "q": q,
        "kategori_list": _daftar_kategori_filter(),
        "status_list": Laporan.STATUS,
        "pengumuman_list": pengumuman_list,
        "user_stats": user_stats,
        "aktif": aktif_count,
        "selesai_bulan": selesai_bulan,
        "total_kampus": semua_laporan_count,
        "supported_ids": supported_ids,
    }


def beranda(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("dashboard")
    context = _ambil_laporan_data(request, mode="semua")
    context["is_beranda"] = True

    selesai_qs = Laporan.objects.filter(status="selesai").select_related("lokasi").order_by("-selesai_pada", "-dibuat")
    total_semua = context["total_kampus"]
    total_selesai = selesai_qs.count()
    rating_agg = selesai_qs.filter(rating_perbaikan__isnull=False).aggregate(
        avg=Avg("rating_perbaikan"), cnt=Count("rating_perbaikan")
    )
    context["recent_selesai"] = selesai_qs[:4]
    context["kinerja_kampus"] = {
        "avg_rating": round(rating_agg["avg"], 1) if rating_agg["avg"] else None,
        "rating_count": rating_agg["cnt"] or 0,
        "total_selesai": total_selesai,
        "persen_selesai": round(total_selesai * 100 / total_semua) if total_semua else 0,
    }
    return render(request, "beranda.html", context)


def daftar_laporan(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("dashboard")
    context = _ambil_laporan_data(request, mode="semua")
    context["show_banner"] = False
    context["is_beranda"] = False
    return render(request, "beranda.html", context)


@login_required
def laporan_saya(request):
    if request.user.is_staff:
        return redirect("dashboard")
    context = _ambil_laporan_data(request, mode="saya")
    return render(request, "beranda.html", context)


@login_required
def didukung_saya(request):
    context = _ambil_laporan_data(request, mode="didukung")
    return render(request, "beranda.html", context)


def mendesak(request):
    return render(request, "beranda.html", _ambil_laporan_data(request, mode="mendesak"))


def selesai(request):
    return render(request, "beranda.html", _ambil_laporan_data(request, mode="selesai"))


@login_required
def profil(request):
    if request.user.is_staff:
        semua_db = Laporan.objects.all()
        ditangani_qs = Laporan.objects.filter(petugas=request.user).select_related("lokasi").order_by("-selesai_pada", "-dibuat")
        recent_laporan = [services.dengan_skor(laporan) for laporan in ditangani_qs[:5]]
        return render(request, "profil.html", {
            "total_laporan": semua_db.count(),
            "total_proses": semua_db.filter(status__in=["dilaporkan", "diverifikasi", "dikerjakan"]).count(),
            "total_selesai": semua_db.filter(status="selesai").count(),
            "total_didukung": ditangani_qs.count(),
            "recent_laporan": recent_laporan,
        })
    user_laporan = Laporan.objects.filter(pelapor=request.user).order_by("-dibuat")
    recent_laporan = [services.dengan_skor(laporan) for laporan in user_laporan[:5]]
    return render(request, "profil.html", {
        "total_laporan": user_laporan.count(),
        "total_proses": user_laporan.exclude(status="selesai").count(),
        "total_selesai": user_laporan.filter(status="selesai").count(),
        "total_didukung": request.user.dukungan.count(),
        "recent_laporan": recent_laporan,
    })


@login_required
def edit_profil(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profil Anda berhasil diperbarui.")
        return redirect("profil")
    return render(request, "profil_edit.html", {"form": form})


@login_required
def buat(request):
    awal = Lokasi.objects.filter(kode=request.GET.get("lokasi")).first()
    form = LaporanForm(request.POST or None, request.FILES or None, initial={"lokasi": awal})
    duplikat = []
    pending_foto_name = ""
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        duplikat = services.cari_duplikat(data["lokasi"], data["kategori"])
        if not duplikat or request.POST.get("tetap_kirim"):
            laporan = form.save(commit=False)
            laporan.pelapor = request.user
            temp_name = request.session.pop("pending_lapor_foto", None)
            if not laporan.foto and temp_name and default_storage.exists(temp_name):
                with default_storage.open(temp_name, "rb") as temp_file:
                    laporan.foto.save(os.path.basename(temp_name), File(temp_file), save=False)
                default_storage.delete(temp_name)
            elif temp_name and default_storage.exists(temp_name):
                default_storage.delete(temp_name)
            laporan.save()
            services.catat_status(laporan, "dilaporkan", request.user)
            messages.success(request, "Laporan terkirim.")
            return redirect("detail", pk=laporan.pk)

        uploaded = request.FILES.get("foto")
        if uploaded:
            _hapus_foto_sementara(request)
            safe_name = os.path.basename(uploaded.name)
            saved_path = default_storage.save(f"temp_lapor/{uuid.uuid4().hex}_{safe_name}", uploaded)
            request.session["pending_lapor_foto"] = saved_path
            pending_foto_name = safe_name
        elif request.session.get("pending_lapor_foto"):
            pending_foto_name = os.path.basename(request.session["pending_lapor_foto"]).split("_", 1)[-1]
    elif request.method == "GET":
        _hapus_foto_sementara(request)

    return render(request, "lapor_form.html", {
        "form": form,
        "duplikat": duplikat,
        "pending_foto_name": pending_foto_name,
        "semua_lokasi": Lokasi.objects.all(),
        "semua_kategori": Laporan.KATEGORI,
        "floor_choices": Laporan.FLOOR_CHOICES,
    })


def detail(request, pk):
    laporan = services.dengan_skor(
        get_object_or_404(Laporan.objects.select_related("lokasi", "pelapor", "petugas"), pk=pk))
    riwayat_qs = laporan.riwayat.select_related("oleh")
    if request.user.is_authenticated and request.user.pk == laporan.pelapor_id:
        seen_ids = list(request.session.get("seen_riwayat_ids", []))
        seen_set = set(seen_ids)
        baru = [r.pk for r in riwayat_qs if r.status != "dilaporkan" and r.pk not in seen_set]
        if baru:
            request.session["seen_riwayat_ids"] = (seen_ids + baru)[-100:]
    return render(request, "detail.html", {
        "l": laporan,
        "riwayat": riwayat_qs,
        "komentar_list": laporan.komentar.select_related("penulis"),
        "komentar_form": KomentarForm(),
        "mendukung": request.user.is_authenticated and laporan.pendukung.filter(pk=request.user.pk).exists(),
        "status_list": Laporan.STATUS,
        "rating_form": (
            RatingPerbaikanForm(instance=laporan)
            if request.user.is_authenticated and request.user.pk == laporan.pelapor_id
            else None
        ),
    })


@login_required
@require_POST
def nilai_perbaikan(request, pk):
    laporan = get_object_or_404(Laporan, pk=pk)
    if laporan.pelapor_id != request.user.pk:
        raise PermissionDenied
    if laporan.status != "selesai":
        messages.error(request, "Penilaian hanya tersedia setelah laporan selesai diperbaiki.")
        return redirect("detail", pk=pk)

    form = RatingPerbaikanForm(request.POST, instance=laporan)
    if form.is_valid():
        form.save()
        messages.success(request, "Terima kasih, penilaian perbaikan Anda berhasil disimpan.")
    else:
        messages.error(request, "Pilih nilai antara 1 sampai 5 bintang.")
    return redirect("detail", pk=pk)


@login_required
@require_POST
def tambah_komentar(request, pk):
    laporan = get_object_or_404(Laporan, pk=pk)
    isi = request.POST.get("isi", "").strip()
    if isi:
        Komentar.objects.create(laporan=laporan, penulis=request.user, isi=isi)
        messages.success(request, "Tanggapan Anda berhasil ditambahkan.")
    return redirect("detail", pk=pk)


@login_required
def edit_laporan(request, pk):
    laporan = get_object_or_404(Laporan.objects.select_related("lokasi"), pk=pk)
    if laporan.pelapor_id != request.user.pk:
        raise PermissionDenied
    if laporan.status != "dilaporkan":
        messages.error(request, "Laporan hanya dapat diedit selama statusnya masih 'Dilaporkan'.")
        return redirect("detail", pk=pk)

    form = LaporanForm(request.POST or None, request.FILES or None, instance=laporan)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Perubahan laporan Anda berhasil disimpan.")
        return redirect("detail", pk=laporan.pk)

    return render(request, "lapor_form.html", {
        "form": form,
        "edit_mode": True,
        "laporan": laporan,
        "duplikat": [],
        "pending_foto_name": "",
        "semua_lokasi": Lokasi.objects.all(),
        "semua_kategori": Laporan.KATEGORI,
        "floor_choices": Laporan.FLOOR_CHOICES,
    })


@login_required
@require_POST
def hapus_laporan(request, pk):
    laporan = get_object_or_404(Laporan, pk=pk)
    if laporan.pelapor_id != request.user.pk:
        raise PermissionDenied
    if laporan.status != "dilaporkan":
        messages.error(request, "Laporan yang sudah diproses staf tidak dapat dibatalkan.")
        return redirect("detail", pk=pk)

    judul = laporan.judul
    laporan.delete()
    messages.info(request, f"Laporan '{judul}' telah dibatalkan dan dihapus.")
    return redirect("laporan_saya")


@login_required
@require_POST
def dukung(request, pk):
    laporan = get_object_or_404(Laporan, pk=pk)
    if laporan.pendukung.filter(pk=request.user.pk).exists():
        laporan.pendukung.remove(request.user)
        supported = False
        pesan = f"Dukungan untuk '{laporan.judul}' dibatalkan."
    else:
        laporan.pendukung.add(request.user)
        supported = True
        pesan = f"Dukungan Anda untuk '{laporan.judul}' telah dicatat!"

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({
            "supported": supported,
            "count": laporan.pendukung.count(),
            "skor": services.skor_prioritas(laporan),
            "message": pesan,
        })

    if supported:
        messages.success(request, pesan)
    else:
        messages.info(request, pesan)
    return redirect(_safe_next_url(request, reverse("detail", args=[pk])))


@staf_only
@require_POST
def ubah_status(request, pk):
    laporan = get_object_or_404(Laporan, pk=pk)
    status = request.POST.get("status")
    catatan = request.POST.get("catatan_perbaikan", "").strip()
    target_selesai_val = request.POST.get("target_selesai")
    target_selesai = None
    if target_selesai_val:
        try:
            target_selesai = datetime.date.fromisoformat(target_selesai_val)
        except (ValueError, TypeError):
            pass
    foto = request.FILES.get("foto_perbaikan")
    if foto:
        try:
            foto = validasi_foto_upload(foto)
        except ValidationError as exc:
            messages.error(request, exc.messages[0] if exc.messages else "File foto perbaikan tidak valid.")
            return redirect(_safe_next_url(request, reverse("detail", args=[pk])))
    if status in dict(Laporan.STATUS):
        services.catat_status(laporan, status, request.user, catatan=catatan, foto_perbaikan=foto, target_selesai=target_selesai)
        status_label = dict(Laporan.STATUS).get(status)
        pesan = f"Status laporan '{laporan.judul}' diperbarui ke '{status_label}'."
        if foto:
            pesan += " Foto hasil perbaikan berhasil diunggah."
        messages.success(request, pesan)
    return redirect(_safe_next_url(request, reverse("detail", args=[pk])))


@staf_only
def upload_perbaikan(request, pk):
    laporan = services.dengan_skor(get_object_or_404(Laporan.objects.select_related("lokasi", "pelapor"), pk=pk))
    if request.method == "POST":
        form = PerbaikanForm(request.POST, request.FILES, instance=laporan)
        if form.is_valid():
            laporan = form.save(commit=False)
            status = form.cleaned_data["status"]
            catatan = form.cleaned_data["catatan_perbaikan"]
            target = form.cleaned_data.get("target_selesai")
            foto = form.cleaned_data.get("foto_perbaikan")
            services.catat_status(laporan, status, request.user, catatan=catatan, foto_perbaikan=foto, target_selesai=target)
            messages.success(request, f"Hasil perbaikan laporan '{laporan.judul}' berhasil disimpan.")
            return redirect("dashboard")
    else:
        form = PerbaikanForm(instance=laporan)
    return render(request, "upload_perbaikan.html", {"laporan": laporan, "form": form})


@staf_only
def dashboard(request):
    status_filter = request.GET.get("status", "")
    kategori_filter = request.GET.get("kategori", "")
    urgensi_filter = request.GET.get("urgensi", "")
    q = request.GET.get("q", "").strip()

    qs = Laporan.objects.select_related("lokasi", "pelapor", "petugas")

    if status_filter:
        qs = qs.filter(status=status_filter)
    if kategori_filter:
        qs = qs.filter(kategori=kategori_filter)
    if urgensi_filter:
        try:
            qs = qs.filter(urgensi=int(urgensi_filter))
        except ValueError:
            pass
    if q:
        qs = qs.filter(
            Q(judul__icontains=q) |
            Q(deskripsi__icontains=q) |
            Q(lokasi__nama__icontains=q) |
            Q(lokasi__gedung__icontains=q)
        )

    laporan_list = [services.dengan_skor(l) for l in qs]
    # Urutkan: laporan yang belum selesai berdasarkan skor prioritas tertinggi, kemudian yang sudah selesai
    laporan_list.sort(key=lambda l: (1 if l.status == "selesai" else 0, -l.skor))
    total_hasil = len(laporan_list)
    paginator = Paginator(laporan_list, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    semua_db = Laporan.objects.all()
    aktif_qs = semua_db.exclude(status="selesai")
    selesai_qs = semua_db.filter(status="selesai")

    aktif_n = aktif_qs.count()
    selesai_n = selesai_qs.count()
    dilaporkan_n = semua_db.filter(status="dilaporkan").count()
    diverifikasi_n = semua_db.filter(status="diverifikasi").count()
    dikerjakan_n = semua_db.filter(status="dikerjakan").count()

    per_lokasi = list(Lokasi.objects.annotate(
        n=Count("laporan", filter=~Q(laporan__status="selesai"))).filter(n__gt=0).order_by("-n")[:5])
    maks = per_lokasi[0].n if per_lokasi else 1
    for x in per_lokasi:
        x.persen = round(x.n * 100 / maks)

    mendesak_n = sum(1 for l in [services.dengan_skor(x) for x in aktif_qs] if l.skor >= 80)
    rata = services.rata_rata_hari(selesai_qs)
    rating_agg = selesai_qs.filter(rating_perbaikan__isnull=False).aggregate(
        avg=Avg("rating_perbaikan"), cnt=Count("id")
    )
    rata_rating = round(rating_agg["avg"], 1) if rating_agg["avg"] is not None else None
    rating_count = rating_agg["cnt"] or 0
    map_reports = [
        {
            "floor": l.floor,
            "x": float(l.map_x),
            "y": float(l.map_y),
            "judul": l.judul,
            "lokasi": str(l.lokasi),
            "status": l.get_status_display(),
            "url": reverse("detail", args=[l.pk]),
        }
        for l in laporan_list
        if l.map_x is not None and l.map_y is not None
    ]

    galeri_selesai = Laporan.objects.filter(status="selesai", foto_perbaikan__isnull=False).exclude(foto_perbaikan="").select_related("lokasi", "petugas")[:6]
    if not galeri_selesai.exists():
        galeri_selesai = Laporan.objects.filter(status="selesai").select_related("lokasi", "petugas")[:6]

    return render(request, "dashboard.html", {
        "laporan_list": page_obj.object_list,
        "page_obj": page_obj,
        "total_hasil": total_hasil,
        "total_n": semua_db.count(),
        "aktif_n": aktif_n,
        "selesai_n": selesai_n,
        "dilaporkan_n": dilaporkan_n,
        "diverifikasi_n": diverifikasi_n,
        "dikerjakan_n": dikerjakan_n,
        "mendesak_n": mendesak_n,
        "rata": rata,
        "rata_rating": rata_rating,
        "rating_count": rating_count,
        "per_lokasi": per_lokasi,
        "prioritas": [l for l in laporan_list if l.status != "selesai"][:5],
        "status_list": Laporan.STATUS,
        "kategori_list": _daftar_kategori_filter(),
        "urgensi_list": Laporan.URGENSI,
        "status_filter": status_filter,
        "kategori_filter": kategori_filter,
        "urgensi_filter": urgensi_filter,
        "q": q,
        "map_reports": map_reports,
        "floor_choices": Laporan.FLOOR_CHOICES,
        "galeri_selesai": galeri_selesai,
        "pengumuman_list": Pengumuman.objects.all()[:5],
        "pengumuman_form": PengumumanForm(),
    })


@staf_only
@require_POST
def tambah_pengumuman(request):
    form = PengumumanForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "Pengumuman pemeliharaan / informasi kampus berhasil dipublikasikan.")
    return redirect("dashboard")


@staf_only
def kelola_pengumuman(request):
    form = PengumumanForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Pengumuman berhasil dipublikasikan.")
        return redirect("kelola_pengumuman")
    return render(request, "kelola_pengumuman.html", {
        "form": form,
        "pengumuman_list": Pengumuman.objects.all(),
        "edit_mode": False,
        "target_pengumuman": None,
    })


@staf_only
def edit_pengumuman(request, pk):
    pengumuman = get_object_or_404(Pengumuman, pk=pk)
    form = PengumumanForm(
        request.POST if request.method == "POST" else None,
        instance=pengumuman,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Pengumuman berhasil diperbarui.")
        return redirect("kelola_pengumuman")
    return render(request, "kelola_pengumuman.html", {
        "form": form,
        "pengumuman_list": Pengumuman.objects.all(),
        "edit_mode": True,
        "target_pengumuman": pengumuman,
    })


@staf_only
@require_POST
def hapus_pengumuman(request, pk):
    pengumuman = get_object_or_404(Pengumuman, pk=pk)
    pengumuman.delete()
    messages.success(request, "Pengumuman berhasil dihapus.")
    return redirect("kelola_pengumuman")


@staf_only
def ekspor_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    waktu_str = timezone.now().strftime("%Y%m%d_%H%M")
    response["Content-Disposition"] = f'attachment; filename="laporfasil_{waktu_str}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "ID", "Waktu Lapor", "Judul", "Kategori", "Lokasi", "Gedung",
        "Urgensi", "Status", "Skor Prioritas", "Pelapor", "Anonim", "Pendukung",
        "Target Selesai", "Selesai Pada", "Petugas", "Catatan Perbaikan", "Deskripsi"
    ])

    for l in Laporan.objects.select_related("lokasi", "pelapor", "petugas").order_by("-dibuat"):
        l = services.dengan_skor(l)
        writer.writerow([
            l.pk,
            l.dibuat.strftime("%Y-%m-%d %H:%M"),
            _sanitize_csv_cell(l.judul),
            _sanitize_csv_cell(l.get_kategori_display()),
            _sanitize_csv_cell(l.lokasi.nama),
            _sanitize_csv_cell(l.lokasi.gedung),
            _sanitize_csv_cell(l.get_urgensi_display()),
            _sanitize_csv_cell(l.get_status_display()),
            l.skor,
            _sanitize_csv_cell(l.pelapor.username),
            "Ya" if l.is_anonim else "Tidak",
            l.pendukung.count(),
            l.target_selesai.strftime("%Y-%m-%d") if l.target_selesai else "-",
            l.selesai_pada.strftime("%Y-%m-%d %H:%M") if l.selesai_pada else "-",
            _sanitize_csv_cell(l.petugas.username if l.petugas else "-"),
            _sanitize_csv_cell(l.catatan_perbaikan.replace("\n", " ") if l.catatan_perbaikan else "-"),
            _sanitize_csv_cell(l.deskripsi.replace("\n", " ")),
        ])
    return response


@staf_only
def qr_daftar(request):
    return render(request, "qr_daftar.html", {"lokasi": Lokasi.objects.all()})


def qr(request, kode):
    lokasi = get_object_or_404(Lokasi, kode=kode)
    url = request.build_absolute_uri(reverse("buat")) + f"?lokasi={lokasi.kode}"
    buf = io.BytesIO()
    qrcode.make(url).save(buf, format="PNG")
    return HttpResponse(buf.getvalue(), content_type="image/png")


def daftar(request):
    form = UserCreationForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        return redirect("beranda")
    return render(request, "registration/daftar.html", {"form": form})
