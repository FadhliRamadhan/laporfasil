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
from django.http import Http404, HttpResponse, JsonResponse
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
    floor_dict = dict(Laporan.FLOOR_CHOICES)
    floor_param = (request.GET.get("floor") or "").strip().upper()
    initial_data = {"lokasi": awal}
    selected_floor_label = ""
    if floor_param in floor_dict:
        initial_data["floor"] = floor_param
        selected_floor_label = floor_dict[floor_param]
    form = LaporanForm(request.POST or None, request.FILES or None, initial=initial_data)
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
        "selected_floor_label": selected_floor_label,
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
        "selected_floor_label": "",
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


FLOOR_DESCRIPTIONS = {
    "D": "Administrasi, Kantin & Fasilitas Umum",
    "1": "Ruang Kuliah & Layanan Mahasiswa",
    "2": "Ruang Kelas & Laboratorium",
    "3": "Laboratorium & Ruang Diskusi",
    "5": "Ruang Kelas & Lab Riset",
    "6": "Ruang Dosen & Administrasi",
    "7": "Ruang Pertemuan & Auditorium",
}


def _filter_laporan_ekspor(request, default_periode="semua"):
    """Filter laporan untuk ekspor berdasarkan periode waktu dan status."""
    periode = (request.GET.get("periode") or default_periode).strip().lower()
    status_filter = (request.GET.get("status") or "").strip().lower()
    dari_str = (request.GET.get("dari") or "").strip()
    sampai_str = (request.GET.get("sampai") or "").strip()

    now = timezone.localtime(timezone.now())
    qs = Laporan.objects.select_related("lokasi", "pelapor", "petugas").prefetch_related("pendukung").order_by("-dibuat")
    periode_label = "Semua Waktu"

    if periode == "bulan_ini":
        awal = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        qs = qs.filter(dibuat__gte=awal)
        periode_label = f"Bulan Ini ({now.strftime('%B %Y')})"
    elif periode == "minggu_ini":
        awal = (now - datetime.timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        qs = qs.filter(dibuat__gte=awal)
        periode_label = "7 Hari Terakhir"
    elif periode == "bulan_lalu":
        awal_bulan_ini = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        akhir_bulan_lalu = awal_bulan_ini - datetime.timedelta(seconds=1)
        awal_bulan_lalu = akhir_bulan_lalu.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        qs = qs.filter(dibuat__gte=awal_bulan_lalu, dibuat__lt=awal_bulan_ini)
        periode_label = f"Bulan Lalu ({awal_bulan_lalu.strftime('%B %Y')})"
    elif periode == "kustom":
        start_d = end_d = None
        try:
            if dari_str:
                start_d = datetime.date.fromisoformat(dari_str)
        except ValueError:
            start_d = None
        try:
            if sampai_str:
                end_d = datetime.date.fromisoformat(sampai_str)
        except ValueError:
            end_d = None
        if start_d:
            qs = qs.filter(dibuat__date__gte=start_d)
        if end_d:
            qs = qs.filter(dibuat__date__lte=end_d)
        if start_d or end_d:
            periode_label = f"{start_d or '...'} s/d {end_d or '...'}"

    status_label = "Semua Status"
    if status_filter and status_filter in dict(Laporan.STATUS):
        qs = qs.filter(status=status_filter)
        status_label = dict(Laporan.STATUS)[status_filter]

    return qs, periode, periode_label, status_label


@staf_only
def ekspor_csv(request):
    qs, periode, _, _ = _filter_laporan_ekspor(request, default_periode="semua")
    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    waktu_str = timezone.localtime(timezone.now()).strftime("%Y%m%d_%H%M")
    suffix = f"_{periode}" if periode and periode != "semua" else ""
    response["Content-Disposition"] = f'attachment; filename="laporfasil{suffix}_{waktu_str}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "ID", "Waktu Lapor", "Judul", "Kategori", "Lokasi", "Gedung", "Lantai",
        "Urgensi", "Status", "Skor Prioritas", "Pelapor", "Anonim", "Pendukung",
        "Target Selesai", "Selesai Pada", "Rating", "Petugas", "Catatan Perbaikan", "Deskripsi"
    ])

    for l in qs:
        l = services.dengan_skor(l)
        writer.writerow([
            l.pk,
            timezone.localtime(l.dibuat).strftime("%Y-%m-%d %H:%M"),
            _sanitize_csv_cell(l.judul),
            _sanitize_csv_cell(l.get_kategori_display()),
            _sanitize_csv_cell(l.lokasi.nama),
            _sanitize_csv_cell(l.lokasi.gedung),
            _sanitize_csv_cell(l.get_floor_display()),
            _sanitize_csv_cell(l.get_urgensi_display()),
            _sanitize_csv_cell(l.get_status_display()),
            l.skor,
            _sanitize_csv_cell(l.pelapor.username),
            "Ya" if l.is_anonim else "Tidak",
            l.pendukung.count(),
            l.target_selesai.strftime("%Y-%m-%d") if l.target_selesai else "-",
            timezone.localtime(l.selesai_pada).strftime("%Y-%m-%d %H:%M") if l.selesai_pada else "-",
            f"{l.rating_perbaikan}/5" if l.rating_perbaikan else "-",
            _sanitize_csv_cell(l.petugas.username if l.petugas else "-"),
            _sanitize_csv_cell(l.catatan_perbaikan.replace("\n", " ") if l.catatan_perbaikan else "-"),
            _sanitize_csv_cell(l.deskripsi.replace("\n", " ")),
        ])
    return response


@staf_only
def ekspor_excel(request):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    qs, periode, periode_label, status_label = _filter_laporan_ekspor(request, default_periode="bulan_ini")
    laporan_rows = [services.dengan_skor(l) for l in qs]

    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap Laporan"

    now_local = timezone.localtime(timezone.now())
    thin_side = Side(border_style="thin", color="D1D5DB")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    title_fill = PatternFill(start_color="0B3B2E", end_color="0B3B2E", fill_type="solid")
    sub_fill = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
    header_fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    status_fills = {
        "dilaporkan": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "diverifikasi": PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid"),
        "dikerjakan": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
        "selesai": PatternFill(start_color="D1FAE5", end_color="D1FAE5", fill_type="solid"),
    }
    status_fonts = {
        "dilaporkan": Font(name="Calibri", size=10, bold=True, color="991B1B"),
        "diverifikasi": Font(name="Calibri", size=10, bold=True, color="1E40AF"),
        "dikerjakan": Font(name="Calibri", size=10, bold=True, color="92400E"),
        "selesai": Font(name="Calibri", size=10, bold=True, color="065F46"),
    }

    headers = [
        "No", "ID", "Waktu Lapor", "Judul Laporan", "Kategori", "Lokasi", "Gedung",
        "Lantai", "Urgensi", "Status", "Skor", "Pelapor", "Dukungan",
        "Target Selesai", "Selesai Pada", "Rating", "Petugas", "Catatan Perbaikan", "Deskripsi"
    ]
    total_cols = len(headers)
    last_col_letter = get_column_letter(total_cols)

    # Row 1: Title Banner
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = "REKAPITULASI LAPORAN FASILITAS & KEBERSIHAN KAMPUS — LAPORFASIL"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    # Row 2: Metadata Subtitle
    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = (
        f"Periode: {periode_label}  |  Filter Status: {status_label}  |  "
        f"Total Data: {len(laporan_rows)} laporan  |  Diekspor: {now_local.strftime('%d %b %Y, %H:%M WIB')}"
    )
    ws["A2"].font = Font(name="Calibri", size=10, italic=True, color="065F46")
    ws["A2"].fill = sub_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    # Row 3: Spacer
    ws.row_dimensions[3].height = 8

    # Row 4: Table Headers
    ws.row_dimensions[4].height = 26
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=text)
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = cell_border

    center_cols = {1, 2, 3, 8, 9, 10, 11, 13, 14, 15, 16}
    wrap_cols = {4, 6, 18, 19}

    for idx, l in enumerate(laporan_rows, start=1):
        row_num = 4 + idx
        row_vals = [
            idx,
            l.pk,
            timezone.localtime(l.dibuat).strftime("%d/%m/%Y %H:%M"),
            _sanitize_csv_cell(l.judul),
            _sanitize_csv_cell(l.get_kategori_display()),
            _sanitize_csv_cell(l.lokasi.nama),
            _sanitize_csv_cell(l.lokasi.gedung),
            _sanitize_csv_cell(l.get_floor_display()),
            _sanitize_csv_cell(l.get_urgensi_display()),
            _sanitize_csv_cell(l.get_status_display()),
            l.skor,
            _sanitize_csv_cell(f"{l.pelapor.username} (Anonim)" if l.is_anonim else l.pelapor.username),
            l.pendukung.count(),
            l.target_selesai.strftime("%d/%m/%Y") if l.target_selesai else "-",
            timezone.localtime(l.selesai_pada).strftime("%d/%m/%Y %H:%M") if l.selesai_pada else "-",
            f"{l.rating_perbaikan}/5" if l.rating_perbaikan else "-",
            _sanitize_csv_cell(l.petugas.username if l.petugas else "-"),
            _sanitize_csv_cell(l.catatan_perbaikan.strip() if l.catatan_perbaikan else "-"),
            _sanitize_csv_cell(l.deskripsi.strip() if l.deskripsi else "-"),
        ]
        ws.row_dimensions[row_num].height = 24
        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = Font(name="Calibri", size=10, color="111827")
            cell.border = cell_border
            if idx % 2 == 0:
                cell.fill = zebra_fill
            cell.alignment = Alignment(
                horizontal="center" if col_idx in center_cols else "left",
                vertical="center",
                wrap_text=col_idx in wrap_cols,
            )
            if col_idx == 10 and l.status in status_fills:
                cell.fill = status_fills[l.status]
                cell.font = status_fonts[l.status]

    # Set clean column widths
    fixed_widths = {
        1: 6, 2: 7, 3: 17, 4: 30, 5: 20, 6: 22, 7: 18,
        8: 15, 9: 11, 10: 14, 11: 8, 12: 18, 13: 10,
        14: 14, 15: 17, 16: 9, 17: 14, 18: 32, 19: 36,
    }
    for col_idx, width in fixed_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{last_col_letter}{max(4, 4 + len(laporan_rows))}"

    # Sheet 2: Ringkasan KPI & Kategori
    ws2 = wb.create_sheet(title="Ringkasan")
    ws2.merge_cells("A1:C1")
    ws2["A1"] = f"RINGKASAN STATISTIK ({periode_label})"
    ws2["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws2["A1"].fill = title_fill
    ws2["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws2.row_dimensions[1].height = 28

    total_n = len(laporan_rows)
    counts_status = {code: sum(1 for r in laporan_rows if r.status == code) for code, _ in Laporan.STATUS}
    rated = [r.rating_perbaikan for r in laporan_rows if r.rating_perbaikan]
    avg_rating = f"{round(sum(rated) / len(rated), 1)}/5 ({len(rated)} ulasan)" if rated else "Belum ada"

    kpi_rows = [
        ("Metrik", "Nilai", "Keterangan"),
        ("Total Laporan", total_n, f"Periode: {periode_label}"),
        ("Status Dilaporkan", counts_status.get("dilaporkan", 0), "Menunggu verifikasi/penanganan"),
        ("Status Diverifikasi", counts_status.get("diverifikasi", 0), "Sudah diverifikasi staf"),
        ("Status Dikerjakan", counts_status.get("dikerjakan", 0), "Sedang dalam perbaikan"),
        ("Status Selesai", counts_status.get("selesai", 0), f"Tingkat selesai: {round(counts_status.get('selesai', 0) * 100 / total_n) if total_n else 0}%"),
        ("Rata-rata Rating Kepuasan", avg_rating, "Penilaian pelapor setelah selesai"),
    ]
    for r_idx, r_data in enumerate(kpi_rows, start=3):
        ws2.row_dimensions[r_idx].height = 22
        for c_idx, val in enumerate(r_data, start=1):
            c = ws2.cell(row=r_idx, column=c_idx, value=val)
            c.border = cell_border
            if r_idx == 3:
                c.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
                c.fill = header_fill
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.font = Font(name="Calibri", size=10, bold=(c_idx == 1), color="111827")
                if r_idx % 2 == 0:
                    c.fill = zebra_fill
                c.alignment = Alignment(horizontal="center" if c_idx == 2 else "left", vertical="center")

    # Category Breakdown Table
    cat_start = len(kpi_rows) + 5
    cat_counts = {}
    for r in laporan_rows:
        lbl = r.get_kategori_display()
        cat_counts[lbl] = cat_counts.get(lbl, 0) + 1
    cat_rows = [("Kategori Masalah", "Jumlah Laporan", "Persentase")] + [
        (k, v, f"{round(v * 100 / total_n, 1) if total_n else 0}%")
        for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])
    ]
    for offset, r_data in enumerate(cat_rows):
        r_idx = cat_start + offset
        ws2.row_dimensions[r_idx].height = 22
        for c_idx, val in enumerate(r_data, start=1):
            c = ws2.cell(row=r_idx, column=c_idx, value=val)
            c.border = cell_border
            if offset == 0:
                c.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
                c.fill = header_fill
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.font = Font(name="Calibri", size=10, color="111827")
                if offset % 2 == 0:
                    c.fill = zebra_fill
                c.alignment = Alignment(horizontal="center" if c_idx in {2, 3} else "left", vertical="center")

    ws2.column_dimensions["A"].width = 30
    ws2.column_dimensions["B"].width = 22
    ws2.column_dimensions["C"].width = 36

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    waktu_str = now_local.strftime("%Y%m%d_%H%M")
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="laporfasil_{periode}_{waktu_str}.xlsx"'
    return response


@staf_only
def qr_daftar(request):
    floors = [
        {
            "code": code,
            "label": label,
            "desc": FLOOR_DESCRIPTIONS.get(code, "Area Gedung Baru Fasilkom UI"),
            "report_url": reverse("buat") + f"?floor={code}",
        }
        for code, label in Laporan.FLOOR_CHOICES
    ]
    return render(request, "qr_daftar.html", {"floors": floors})


def _load_poster_font(size, bold=False):
    from PIL import ImageFont

    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _render_qr_poster_png(url, floor_code, floor_label, floor_desc):
    """Bangun poster QR siap tempel bergaya QRIS menggunakan Pillow."""
    from PIL import Image, ImageDraw

    W, H = 900, 1260
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Subtle geometric watermark lines on bottom-left
    for gx in range(20, 420, 48):
        draw.line([(gx, 760), (gx, 1240)], fill="#F1F5F9", width=2)
    for gy in range(760, 1240, 48):
        draw.line([(20, gy), (420, gy)], fill="#F1F5F9", width=2)

    # Left geometric emerald accent triangle
    draw.polygon([(0, 420), (125, 555), (0, 690)], fill="#059669")
    draw.polygon([(0, 404), (138, 555), (125, 555), (0, 420)], fill="#BEF264")

    # Bottom-right diagonal forest wedge + lime highlight stripe
    draw.polygon([(385, H), (W, 885), (W, H)], fill="#064E3B")
    draw.polygon([(363, H), (W, 863), (W, 885), (385, H)], fill="#BEF264")

    # Fonts
    f_logo = _load_poster_font(28, bold=True)
    f_brand = _load_poster_font(30, bold=True)
    f_brand_sub = _load_poster_font(18, bold=False)
    f_badge = _load_poster_font(18, bold=True)
    f_floor = _load_poster_font(46, bold=True)
    f_desc = _load_poster_font(22, bold=False)
    f_code = _load_poster_font(18, bold=True)
    f_cta_title = _load_poster_font(24, bold=True)
    f_cta_sub = _load_poster_font(18, bold=False)
    f_foot_bold = _load_poster_font(18, bold=True)
    f_foot = _load_poster_font(16, bold=False)
    f_step_head = _load_poster_font(17, bold=True)
    f_step_num = _load_poster_font(20, bold=True)
    f_step_lbl = _load_poster_font(14, bold=True)

    # Top header
    draw.rounded_rectangle([(48, 42), (110, 104)], radius=14, fill="#0B110E")
    draw.text((79, 73), "LF", fill="#BEF264", font=f_logo, anchor="mm")
    draw.text((126, 56), "LaporFasil", fill="#0F172A", font=f_brand, anchor="lm")
    draw.text((126, 89), "Pelaporan Fasilitas Kampus", fill="#475569", font=f_brand_sub, anchor="lm")

    draw.rounded_rectangle([(640, 48), (852, 98)], radius=25, fill="#ECFDF5", outline="#059669", width=2)
    draw.text((746, 73), "FASILKOM UI", fill="#065F46", font=f_badge, anchor="mm")

    draw.line([(48, 128), (W - 48, 128)], fill="#E2E8F0", width=2)

    # Floor title block
    draw.text((W // 2, 178), floor_label.upper(), fill="#0F172A", font=f_floor, anchor="mm")
    draw.text((W // 2, 224), floor_desc, fill="#475569", font=f_desc, anchor="mm")
    draw.text((W // 2, 260), f"AREA: LANTAI-{floor_code}  •  AUTO DENAH AKTIF", fill="#059669", font=f_code, anchor="mm")

    # QR container card
    qr_box_x1, qr_box_y1 = 175, 294
    qr_box_x2, qr_box_y2 = 725, 844
    draw.rounded_rectangle(
        [(qr_box_x1, qr_box_y1), (qr_box_x2, qr_box_y2)],
        radius=24,
        fill="#FFFFFF",
        outline="#CBD5E1",
        width=3,
    )

    qr_obj = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=2,
    )
    qr_obj.add_data(url)
    qr_obj.make(fit=True)
    qr_img = qr_obj.make_image(fill_color="#0F172A", back_color="#FFFFFF").convert("RGB")
    qr_size = 500
    qr_img = qr_img.resize((qr_size, qr_size), Image.NEAREST)
    img.paste(qr_img, ((W - qr_size) // 2, qr_box_y1 + 25))

    # Center CTA text below QR
    draw.text((W // 2, 886), "SATU QR UNTUK LAPOR CEPAT", fill="#0F172A", font=f_cta_title, anchor="mm")
    draw.text((W // 2, 922), "Temukan AC rusak, lampu mati, atau area kotor?", fill="#475569", font=f_cta_sub, anchor="mm")
    draw.text((W // 2, 950), "Scan QR di atas untuk melapor di denah lantai ini", fill="#475569", font=f_cta_sub, anchor="mm")

    # Bottom-left footer metadata
    draw.text((48, 1140), "Gedung Baru Fasilkom UI", fill="#334155", font=f_foot_bold, anchor="lm")
    draw.text((48, 1170), "LaporFasil • Tempel di Dinding Koridor", fill="#64748B", font=f_foot, anchor="lm")
    draw.text((48, 1198), f"Kode Lantai: {floor_code} (Siap Cetak)", fill="#64748B", font=f_foot, anchor="lm")

    # Bottom-right 3 steps inside forest wedge
    draw.text((735, 1086), "Cara Lapor Cepat", fill="#BEF264", font=f_step_head, anchor="mm")
    steps = [
        (625, "1", "Scan QR"),
        (735, "2", "Pilih Denah"),
        (840, "3", "Kirim"),
    ]
    for sx, num, lbl in steps:
        draw.ellipse([(sx - 24, 1114), (sx + 24, 1162)], fill="#FFFFFF", outline="#BEF264", width=3)
        draw.text((sx, 1138), num, fill="#064E3B", font=f_step_num, anchor="mm")
        draw.text((sx, 1188), lbl, fill="#FFFFFF", font=f_step_lbl, anchor="mm")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def qr_lantai(request, floor):
    floor_code = (floor or "").strip().upper()
    floor_dict = dict(Laporan.FLOOR_CHOICES)
    if floor_code not in floor_dict:
        raise Http404("Lantai tidak ditemukan.")
    url = request.build_absolute_uri(reverse("buat")) + f"?floor={floor_code}"
    floor_label = floor_dict[floor_code]
    floor_desc = FLOOR_DESCRIPTIONS.get(floor_code, "Area Gedung Baru Fasilkom UI")
    png_bytes = _render_qr_poster_png(url, floor_code, floor_label, floor_desc)
    return HttpResponse(png_bytes, content_type="image/png")


def qr(request, kode):
    lokasi = get_object_or_404(Lokasi, kode=kode)
    url = request.build_absolute_uri(reverse("buat")) + f"?lokasi={lokasi.kode}"
    buf = io.BytesIO()
    qrcode.make(url).save(buf, format="PNG")
    return HttpResponse(buf.getvalue(), content_type="image/png")


@login_required
def api_notifikasi(request):
    from .context_processors import notifikasi_pengguna

    data = notifikasi_pengguna(request)
    items = [
        {
            "id": f"riwayat-{item['riwayat_id']}" if "riwayat_id" in item else f"laporan-{item['pk']}",
            "pk": item["pk"],
            "judul": item["judul"],
            "pesan": item["pesan"],
            "status": item["status"],
            "status_label": item["status_label"],
            "dibaca": item.get("dibaca", False),
            "url": reverse("detail", args=[item["pk"]]),
            "waktu": timezone.localtime(item["waktu"]).strftime("%d %b %Y, %H:%M"),
        }
        for item in data["notif_items"]
    ]
    return JsonResponse({"count": data["notif_count"], "items": items})


def manifest_json(request):
    manifest = {
        "name": "LaporFasil — Aspirasi & Fasilitas Kampus",
        "short_name": "LaporFasil",
        "description": "Sistem pelaporan fasilitas, kebersihan, dan kenyamanan kampus.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#0A0F0D",
        "theme_color": "#0A0F0D",
        "lang": "id",
        "icons": [
            {
                "src": "/app-icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return JsonResponse(manifest, content_type="application/manifest+json")


def app_icon_svg(request):
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2DD4BF"/>
      <stop offset="100%" stop-color="#BEF264"/>
    </linearGradient>
  </defs>
  <rect width="192" height="192" rx="44" fill="#0A0F0D"/>
  <rect x="12" y="12" width="168" height="168" rx="34" fill="none" stroke="url(#g)" stroke-width="6" opacity="0.5"/>
  <path d="M58 52h22v70h54v20H58V52z" fill="url(#g)"/>
  <circle cx="132" cy="64" r="14" fill="#BEF264"/>
</svg>"""
    return HttpResponse(svg, content_type="image/svg+xml")


def service_worker(request):
    sw_js = """self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('push', (event) => {
  let payload = { title: 'LaporFasil', body: 'Ada pembaruan status laporan fasilitas.', url: '/' };
  try {
    if (event.data) payload = Object.assign(payload, event.data.json());
  } catch (e) {}
  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      icon: '/app-icon.svg',
      badge: '/app-icon.svg',
      vibrate: [180, 80, 180],
      data: { url: payload.url || '/' }
    })
  );
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientsList) => {
      for (const client of clientsList) {
        if (client.url.includes(targetUrl) && 'focus' in client) {
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
    })
  );
});
"""
    resp = HttpResponse(sw_js, content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/"
    return resp


def daftar(request):
    form = UserCreationForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        return redirect("beranda")
    return render(request, "registration/daftar.html", {"form": form})
