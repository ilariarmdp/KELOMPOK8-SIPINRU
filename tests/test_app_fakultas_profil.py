"""Test route app.py: validasi dan laporan fakultas, ekspor CSV, profil pengguna."""
import csv
import io
import os
from datetime import datetime, timedelta

import app as sipinru_app
from models import db


def lokasi(respon):
    return respon.headers["Location"].split("?")[0].replace("http://localhost", "")


TAHUN = datetime.now().year


# =====================================================
# Validasi oleh fakultas
# =====================================================
def test_validasi_fakultas_menampilkan_antrean(client, pabrik, fakultas, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=jam)
    pabrik.booking(mhs, ruang, status="pending", mulai=jam + timedelta(days=1))
    pabrik.masuk(client, fakultas)

    client.get("/fakultas/validasi")

    assert halaman().nama == "validasi_fakultas.html"
    assert len(halaman().ctx["data"]) == 1


def test_fakultas_menyetujui(client, pabrik, fakultas, mhs, ruang, flash):
    b = pabrik.booking(mhs, ruang, status="approved_admin")
    pabrik.masuk(client, fakultas)

    respon = client.post("/fakultas/validasi", data={"booking_id": b.id, "action": "approve"})

    assert lokasi(respon) == "/fakultas/validasi"
    db.session.refresh(b)
    assert b.status == "approved"
    assert "Validasi berhasil disimpan." in flash()


def test_fakultas_menolak_dengan_alasan(client, pabrik, fakultas, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved_admin")
    pabrik.masuk(client, fakultas)

    client.post("/fakultas/validasi", data={"booking_id": b.id, "action": "reject", "alasan": "Libur"})

    db.session.refresh(b)
    assert (b.status, b.alasan_penolakan) == ("rejected_fakultas", "Libur")


def test_fakultas_validasi_gagal_menampilkan_pesan_error(client, pabrik, fakultas, flash):
    pabrik.masuk(client, fakultas)

    client.post("/fakultas/validasi", data={"booking_id": 9999, "action": "approve"})

    assert "Pengajuan tidak ditemukan." in flash()


def test_validasi_fakultas_bukan_untuk_mahasiswa(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert lokasi(client.get("/fakultas/validasi")) == "/dashboard"


def test_notifikasi_fakultas_memuat_tiga_status(client, pabrik, fakultas, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    for i, status in enumerate(("approved_admin", "approved", "rejected_fakultas", "pending", "rejected")):
        pabrik.booking(mhs, ruang, status=status, mulai=jam + timedelta(days=i))
    pabrik.masuk(client, fakultas)

    client.get("/fakultas/notifikasi")

    assert halaman().nama == "notifications_fakultas.html"
    assert len(halaman().ctx["bookings"]) == 3


# =====================================================
# Laporan fakultas
# =====================================================
def siapkan(pabrik, mhs, ruang):
    lab = pabrik.room("Lab 1")
    pabrik.booking(mhs, ruang, status="approved", mulai=datetime(TAHUN, 12, 1, 9), kegiatan="Seminar")
    pabrik.booking(mhs, ruang, status="approved", mulai=datetime(TAHUN, 3, 5, 9), kegiatan="Rapat")
    pabrik.booking(mhs, lab, status="rejected_fakultas", mulai=datetime(TAHUN, 12, 9, 9),
                   kegiatan="Pelatihan", alasan_penolakan="Libur nasional")
    pabrik.booking(mhs, lab, status="pending", mulai=datetime(TAHUN, 12, 20, 9))
    return lab


def buka(client, query=""):
    return client.get(f"/fakultas/laporan{query}")


def test_laporan_fakultas_semua_periode(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client)

    ctx = halaman().ctx
    assert halaman().nama == "laporan_fakultas.html"
    assert ctx["periode"] == "Semua periode"
    assert len(ctx["data"]) == 3
    assert ctx["stat"] == {"total": 3, "ok": 2, "no": 1, "rate": 67}
    assert ctx["tahun_opsi"] == [TAHUN, TAHUN - 1, TAHUN - 2, TAHUN - 3]


def test_laporan_fakultas_tanpa_data_persentase_nol(client, pabrik, fakultas, halaman):
    pabrik.masuk(client, fakultas)

    buka(client)

    assert halaman().ctx["stat"] == {"total": 0, "ok": 0, "no": 0, "rate": 0}


def test_laporan_fakultas_filter_status(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, "?status=approved")
    assert {b.status for b in halaman().ctx["data"]} == {"approved"}
    assert halaman().ctx["stat"]["total"] == 3          # statistik tetap menghitung semua status

    buka(client, "?status=rejected_fakultas")
    assert [b.kegiatan for b in halaman().ctx["data"]] == ["Pelatihan"]


def test_laporan_fakultas_status_tidak_dikenal_jadi_semua(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, "?status=ngawur")

    assert halaman().ctx["status"] == "all"
    assert len(halaman().ctx["data"]) == 3


def test_laporan_fakultas_periode_tahun_dan_bulan(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, f"?tahun={TAHUN}&bln=12")

    assert halaman().ctx["periode"] == f"Desember {TAHUN}"
    assert len(halaman().ctx["data"]) == 2


def test_laporan_fakultas_periode_hanya_tahun(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, f"?tahun={TAHUN}")

    assert halaman().ctx["periode"] == f"Tahun {TAHUN}"


def test_laporan_fakultas_periode_hanya_bulan(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, "?bln=3")

    assert halaman().ctx["periode"] == "Bulan Maret (semua tahun)"
    assert [b.kegiatan for b in halaman().ctx["data"]] == ["Rapat"]


def test_laporan_fakultas_filter_ruangan(client, pabrik, fakultas, mhs, ruang, halaman):
    lab = siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, f"?ruangan={lab.id}")

    assert [b.kegiatan for b in halaman().ctx["data"]] == ["Pelatihan"]


def test_laporan_fakultas_filter_tidak_valid_dikosongkan(client, pabrik, fakultas, mhs, ruang, halaman):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    buka(client, "?tahun=1900&bln=13&ruangan=9999")

    ctx = halaman().ctx
    assert (ctx["tahun"], ctx["bln"], ctx["ruangan"]) == ("", "", "")
    assert ctx["periode"] == "Semua periode"


def test_ambil_laporan_fakultas_abaikan_angka_yang_rusak(flask_app, pabrik, mhs, ruang):
    siapkan(pabrik, mhs, ruang)

    hasil = sipinru_app.ambil_laporan_fakultas(tahun="abc", bln="xyz", ruangan="qq")

    assert len(hasil) == 3


def test_ekspor_csv(client, pabrik, fakultas, mhs, ruang):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    respon = client.get("/fakultas/laporan/export")

    assert respon.mimetype == "text/csv"
    assert "laporan_peminjaman_" in respon.headers["Content-Disposition"]
    baris = list(csv.reader(io.StringIO(respon.data.decode("utf-8-sig")), delimiter=";"))
    assert baris[0][:4] == ["No", "Nama Pengaju", "Ruangan", "Kegiatan"]
    assert len(baris) == 4                                   # judul + 3 data
    ditolak = next(b for b in baris if b[3] == "Pelatihan")
    assert ditolak[2] == "Lab 1"
    assert ditolak[8:] == ["Ditolak Fakultas", "Libur nasional"]
    disetujui = next(b for b in baris if b[3] == "Seminar")
    assert disetujui[8:] == ["Disetujui", ""]


def test_ekspor_csv_mengikuti_filter(client, pabrik, fakultas, mhs, ruang):
    siapkan(pabrik, mhs, ruang)
    pabrik.masuk(client, fakultas)

    respon = client.get("/fakultas/laporan/export?status=approved&bln=3")

    baris = list(csv.reader(io.StringIO(respon.data.decode("utf-8-sig")), delimiter=";"))
    assert [b[3] for b in baris[1:]] == ["Rapat"]


# =====================================================
# Profil
# =====================================================
def test_profil_ringkasan_mahasiswa(client, pabrik, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved", mulai=jam)
    pabrik.booking(mhs, ruang, status="pending", mulai=jam + timedelta(days=1))
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=jam + timedelta(days=2))
    pabrik.masuk(client, mhs)

    client.get("/profile")

    assert halaman().nama == "profile.html"
    assert halaman().ctx["ringkasan"] == [("Total pengajuan", 3), ("Disetujui", 1), ("Sedang diproses", 2)]


def test_profil_ringkasan_admin(client, pabrik, admin, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="pending", mulai=jam)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=jam + timedelta(days=1))
    pabrik.booking(mhs, ruang, status="rejected", mulai=jam + timedelta(days=2))
    pabrik.masuk(client, admin)

    client.get("/profile")

    assert halaman().ctx["ringkasan"] == [
        ("Perlu divalidasi", 1), ("Diteruskan ke fakultas", 1), ("Ditolak", 1)]


def test_profil_ringkasan_fakultas(client, pabrik, fakultas, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=jam)
    pabrik.booking(mhs, ruang, status="approved", mulai=jam + timedelta(days=1))
    pabrik.booking(mhs, ruang, status="rejected_fakultas", mulai=jam + timedelta(days=2))
    pabrik.masuk(client, fakultas)

    client.get("/profile")

    assert halaman().ctx["ringkasan"] == [
        ("Menunggu validasi", 1), ("Disetujui", 1), ("Ditolak", 1)]


def test_profil_ubah_data_sukses(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    respon = client.post("/profile", data={
        "aksi": "data", "nama_lengkap": " Cia Amelia ", "nim_nip": "1234567890",
        "prodi": "Informatika", "no_hp": "+62 812-3456-7890"})

    assert lokasi(respon) == "/profile"
    db.session.refresh(mhs)
    assert (mhs.nama_lengkap, mhs.nim_nip, mhs.prodi) == ("Cia Amelia", "1234567890", "Informatika")
    assert mhs.no_hp == "+62 812-3456-7890"
    assert "Profil berhasil diperbarui." in flash()


def test_profil_data_opsional_kosong_menjadi_none(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    client.post("/profile", data={"aksi": "data", "nama_lengkap": "Cia", "nim_nip": "",
                                  "prodi": "", "no_hp": ""})

    db.session.refresh(mhs)
    assert (mhs.nim_nip, mhs.prodi, mhs.no_hp) == (None, None, None)


def test_profil_nama_wajib_diisi(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    client.post("/profile", data={"aksi": "data", "nama_lengkap": "  "})

    assert "Nama lengkap wajib diisi." in flash()
    db.session.refresh(mhs)
    assert mhs.nama_lengkap is None


def test_profil_nomor_hp_tidak_valid(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    client.post("/profile", data={"aksi": "data", "nama_lengkap": "Cia", "no_hp": "abc123"})

    assert "Nomor HP tidak valid." in flash()


def kirim_foto(client, isi, nama):
    return client.post("/profile", data={"aksi": "foto", "foto": (io.BytesIO(isi), nama)},
                       content_type="multipart/form-data")


def test_profil_unggah_foto_sukses(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"gambar", "saya.PNG")

    db.session.refresh(mhs)
    assert mhs.foto.startswith(f"u{mhs.id}_") and mhs.foto.endswith(".png")
    assert os.path.isfile(os.path.join(sipinru_app.PROFIL_FOLDER, mhs.foto))
    assert "Foto profil berhasil diperbarui." in flash()


def test_profil_foto_baru_menghapus_foto_lama(client, pabrik, mhs):
    lama = "foto_lama.png"
    with open(os.path.join(sipinru_app.PROFIL_FOLDER, lama), "wb") as f:
        f.write(b"lama")
    mhs.foto = lama
    db.session.commit()
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"baru", "baru.jpg")

    assert not os.path.exists(os.path.join(sipinru_app.PROFIL_FOLDER, lama))
    db.session.refresh(mhs)
    assert mhs.foto != lama


def test_profil_foto_lama_yang_filenya_sudah_hilang_tidak_error(client, pabrik, mhs):
    mhs.foto = "sudah_hilang.png"
    db.session.commit()
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"baru", "baru.webp")

    db.session.refresh(mhs)
    assert mhs.foto.endswith(".webp")


def test_profil_foto_tanpa_file(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    client.post("/profile", data={"aksi": "foto"})

    assert "Pilih file foto terlebih dahulu." in flash()


def test_profil_foto_format_tidak_didukung(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"x", "animasi.gif")

    assert "Format foto harus JPG, PNG, atau WEBP." in flash()


def test_profil_foto_tanpa_ekstensi(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"x", "fototanpaekstensi")

    assert "Format foto harus JPG, PNG, atau WEBP." in flash()


def test_profil_foto_lebih_dari_1mb(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"x" * (sipinru_app.FOTO_MAX + 1), "besar.png")

    assert "Ukuran foto maksimal 1 MB." in flash()
    db.session.refresh(mhs)
    assert mhs.foto is None


def test_profil_foto_tepat_1mb_masih_boleh(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    kirim_foto(client, b"x" * sipinru_app.FOTO_MAX, "pas.png")

    db.session.refresh(mhs)
    assert mhs.foto is not None


def test_profil_hapus_foto(client, pabrik, mhs, flash):
    nama = "akan_dihapus.png"
    with open(os.path.join(sipinru_app.PROFIL_FOLDER, nama), "wb") as f:
        f.write(b"x")
    mhs.foto = nama
    db.session.commit()
    pabrik.masuk(client, mhs)

    respon = client.post("/profile", data={"aksi": "hapus_foto"})

    assert lokasi(respon) == "/profile"
    assert not os.path.exists(os.path.join(sipinru_app.PROFIL_FOLDER, nama))
    db.session.refresh(mhs)
    assert mhs.foto is None
    assert "Foto profil dihapus." in flash()


def test_profil_aksi_tidak_dikenal_menampilkan_halaman(client, pabrik, mhs, halaman):
    pabrik.masuk(client, mhs)

    respon = client.post("/profile", data={"aksi": "entah"})

    assert respon.status_code == 200
    assert halaman().nama == "profile.html"
