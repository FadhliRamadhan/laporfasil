from django import forms
from django.contrib.auth import get_user_model
from django.utils.text import slugify

from .models import Komentar, Laporan, Lokasi, Pengumuman

MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def _validasi_ukuran_foto(file_obj):
    if file_obj and getattr(file_obj, "size", 0) > MAX_UPLOAD_SIZE_BYTES:
        raise forms.ValidationError("Ukuran foto maksimal 5 MB. Silakan kompres atau pilih foto lain.")
    return file_obj


def validasi_foto_upload(file_obj):
    """Validasi bahwa file upload adalah gambar valid dan berukuran <= 5 MB."""
    if not file_obj:
        return None
    _validasi_ukuran_foto(file_obj)
    return forms.ImageField().clean(file_obj)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ["first_name", "last_name", "email"]
        labels = {
            "first_name": "Nama Depan",
            "last_name": "Nama Belakang",
            "email": "Alamat Email",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"placeholder": "Masukkan nama depan"}),
            "last_name": forms.TextInput(attrs={"placeholder": "Masukkan nama belakang"}),
            "email": forms.EmailInput(attrs={"placeholder": "nama@kampus.ac.id"}),
        }


class LaporanForm(forms.ModelForm):
    floor = forms.ChoiceField(
        choices=Laporan.FLOOR_CHOICES,
        label="Lantai",
        initial="D",
        required=False,
    )
    lokasi = forms.CharField(
        label="Lokasi",
        widget=forms.TextInput(attrs={
            "placeholder": "Ketik lokasi ruangan / fasilitas (contoh: Ruang 2101, Gedung Fasilkom)",
            "list": "daftar-lokasi",
            "autocomplete": "off",
        }),
        help_text="Ketik nama lokasi atau pilih dari saran yang muncul saat Anda mengetik."
    )
    kategori = forms.CharField(
        label="Kategori",
        widget=forms.TextInput(attrs={
            "placeholder": "Ketik kategori (contoh: Kebersihan/Sampah, AC, Listrik, Toilet, Keamanan, Furnitur...)",
            "list": "daftar-kategori",
            "autocomplete": "off",
        }),
        help_text="Ketik kategori masalah (kerusakan, kebersihan, keamanan, dsb) atau pilih dari saran."
    )
    is_anonim = forms.BooleanField(
        label="Laporkan secara anonim (Nama Anda dirahasiakan dari publik)",
        required=False,
        help_text="Centang jika Anda ingin nama Anda disamarkan sebagai 'Warga Kampus (Anonim)'."
    )

    class Meta:
        model = Laporan
        fields = [
            "lokasi", "kategori", "judul", "deskripsi", "foto", "urgensi",
            "is_anonim", "floor", "map_x", "map_y",
        ]
        widgets = {
            "deskripsi": forms.Textarea(attrs={"rows": 3}),
            "map_x": forms.HiddenInput(),
            "map_y": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        initial = kwargs.get("initial", {})
        if "lokasi" in initial and isinstance(initial["lokasi"], Lokasi):
            initial["lokasi"] = str(initial["lokasi"])
        elif kwargs.get("instance") and getattr(kwargs["instance"], "lokasi", None):
            initial["lokasi"] = str(kwargs["instance"].lokasi)

        if "kategori" in initial:
            dict_kat = dict(Laporan.KATEGORI)
            initial["kategori"] = dict_kat.get(initial["kategori"], initial["kategori"])
        elif kwargs.get("instance") and getattr(kwargs["instance"], "kategori", None):
            kat_val = kwargs["instance"].kategori
            dict_kat = dict(Laporan.KATEGORI)
            initial["kategori"] = dict_kat.get(kat_val, kat_val)

        super().__init__(*args, **kwargs)

    def clean_kategori(self):
        val = self.cleaned_data.get("kategori", "").strip()
        if not val:
            raise forms.ValidationError("Kategori wajib diisi.")

        val_lower = val.lower()

        mapping = {
            # Kebersihan & Sanitasi
            "kebersihan": "kebersihan",
            "kebersihan & sampah": "kebersihan",
            "sampah": "kebersihan",
            "kotor": "kebersihan",
            "debu": "kebersihan",
            "bau": "kebersihan",
            "tumpahan": "kebersihan",
            "sapu": "kebersihan",
            # AC & Sirkulasi
            "ac": "ac",
            "pendingin": "ac",
            "ac dan pendingin": "ac",
            "panas": "ac",
            "ventilasi": "ac",
            # Listrik & Lampu
            "listrik": "listrik",
            "listrik & lampu": "listrik",
            "lampu": "listrik",
            "mati lampu": "listrik",
            "colokan": "listrik",
            "stopkontak": "listrik",
            "saklar": "listrik",
            # Air & Toilet
            "air": "air",
            "air & toilet": "air",
            "toilet": "air",
            "air dan toilet": "air",
            "wastafel": "air",
            "keran": "air",
            "kran": "air",
            "bocor": "air",
            "kloset": "air",
            # Furnitur & Sarana
            "sarana": "sarana",
            "furnitur": "sarana",
            "furnitur & sarana": "sarana",
            "kursi": "sarana",
            "meja": "sarana",
            "papan tulis": "sarana",
            "proyektor": "sarana",
            "pintu": "sarana",
            "jendela": "sarana",
            "kaca": "sarana",
            # Keamanan & Bahaya
            "keamanan": "keamanan",
            "keamanan & bahaya": "keamanan",
            "bahaya": "keamanan",
            "licin": "keamanan",
            "lantai licin": "keamanan",
            "kabel bahaya": "keamanan",
            "gelap": "keamanan",
            "kunci": "keamanan",
            # Aksesibilitas
            "aksesibilitas": "aksesibilitas",
            "lift": "aksesibilitas",
            "ramp": "aksesibilitas",
            "disabilitas": "aksesibilitas",
            "kursi roda": "aksesibilitas",
            # Lainnya
            "lainnya": "lainnya",
        }

        if val_lower in mapping:
            return mapping[val_lower]

        for code, label in Laporan.KATEGORI:
            if val_lower == code.lower() or val_lower == label.lower():
                return code

        slug = slugify(val)[:50]
        return slug if slug else "lainnya"

    def clean_lokasi(self):
        val = self.cleaned_data.get("lokasi", "").strip()
        if not val:
            raise forms.ValidationError("Lokasi wajib diisi.")

        # Cari lokasi yang sudah ada (cocokkan string, nama, atau kode)
        for l in Lokasi.objects.all():
            if val.lower() == str(l).lower() or val.lower() == l.nama.lower() or val.lower() == l.kode.lower():
                return l

        # Jika mengetik lokasi baru yang belum terdaftar, buat otomatis
        if "," in val:
            parts = [p.strip() for p in val.split(",", 1)]
            nama = parts[0]
            gedung = parts[1] if parts[1] else "Kampus"
        else:
            nama = val
            gedung = "Kampus"

        base_slug = slugify(nama)[:40] or "lokasi"
        slug = base_slug
        counter = 1
        while Lokasi.objects.filter(kode=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        return Lokasi.objects.create(kode=slug, nama=nama, gedung=gedung)

    def clean_floor(self):
        return self.cleaned_data.get("floor") or "D"

    def clean_foto(self):
        return _validasi_ukuran_foto(self.cleaned_data.get("foto"))

    def clean(self):
        cleaned_data = super().clean()
        map_x = cleaned_data.get("map_x")
        map_y = cleaned_data.get("map_y")
        if (map_x is None) != (map_y is None):
            raise forms.ValidationError("Pilih titik lokasi pada denah atau kosongkan pin.")
        if map_x is not None and not 0 <= map_x <= 100:
            raise forms.ValidationError("Posisi pin horizontal harus berada di antara 0 dan 100.")
        if map_y is not None and not 0 <= map_y <= 100:
            raise forms.ValidationError("Posisi pin vertikal harus berada di antara 0 dan 100.")
        return cleaned_data


class PerbaikanForm(forms.ModelForm):
    target_selesai = forms.DateField(
        label="Target Selesai Perbaikan (Opsional)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "input-field"})
    )

    class Meta:
        model = Laporan
        fields = ["status", "target_selesai", "foto_perbaikan", "catatan_perbaikan"]
        widgets = {
            "status": forms.Select(attrs={"class": "input-field"}),
            "foto_perbaikan": forms.ClearableFileInput(attrs={"class": "input-field", "accept": "image/*"}),
            "catatan_perbaikan": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Jelaskan tindakan yang sudah dilakukan, suku cadang yang diganti, atau kondisi terkini fasilitas...",
                "class": "input-field"
            }),
        }
        labels = {
            "status": "Status Penanganan",
            "foto_perbaikan": "Upload Foto Hasil Perbaikan",
            "catatan_perbaikan": "Catatan / Tindakan Petugas",
            "target_selesai": "Target Selesai",
        }

    def clean_foto_perbaikan(self):
        return _validasi_ukuran_foto(self.cleaned_data.get("foto_perbaikan"))


class RatingPerbaikanForm(forms.ModelForm):
    class Meta:
        model = Laporan
        fields = ["rating_perbaikan"]
        widgets = {
            "rating_perbaikan": forms.RadioSelect,
        }


class KomentarForm(forms.ModelForm):
    class Meta:
        model = Komentar
        fields = ["isi"]
        widgets = {
            "isi": forms.Textarea(attrs={
                "rows": 3,
                "placeholder": "Tulis tanggapan atau informasi tambahan mengenai fasilitas / kebersihan area ini...",
            })
        }
        labels = {"isi": "Tulis Tanggapan / Update Lapangan"}


class PengumumanForm(forms.ModelForm):
    class Meta:
        model = Pengumuman
        fields = ["judul", "isi", "tipe", "aktif"]
        widgets = {
            "judul": forms.TextInput(attrs={"placeholder": "Contoh: Pembersihan Berkala Tandon Air & AC Lantai 2"}),
            "isi": forms.Textarea(attrs={"rows": 3, "placeholder": "Rincian informasi untuk warga kampus..."}),
        }
