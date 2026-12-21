"""Test route app.py: peminjaman, notifikasi, berkas, status ruangan, context processor."""
import io
import os
from datetime import datetime, timedelta
from types import SimpleNamespace

import app as sipinru_app
from models import Booking, db


def lokasi(respon):
    return respon.headers["Location"].split("?")[0].replace("http://localhost", "")


def data_booking(ruang, mulai=None, selesai=None, **ubah):
    mulai = mulai or datetime.now() + timedelta(days=3)
    selesai = selesai or mulai + timedelta(hours=2)
    data = {
        "nama_pengaju": "Cia", "nim_nip": "1234567890", "no_telepon": "08123456",
        "email": "cia@unjani.ac.id", "jenis_kelamin": "Perempuan",
        "status_pengaju": "Mahasiswa", "ruangan": str(ruang.id),
        "kegiatan": "Seminar", "catatan": "-",
        "start_time": mulai.strftime("%Y-%m-%dT%H:%M"),
        "end_time": selesai.strftime("%Y-%m-%dT%H:%M"),
        "ktm": (io.BytesIO(b"isi ktm"), "ktm saya.png"),
    }
    data.update(ubah)
    return data


def kirim(client, data):
    return client.post("/book", data=data, content_type="multipart/form-data")


# =====================================================
# Form peminjaman
# =====================================================
def test_book_get_menampilkan_pilihan_ruangan(client, pabrik, mhs, ruang, halaman):
    pabrik.masuk(client, mhs)

    assert client.get("/book").status_code == 200

    assert halaman().nama == "book_room.html"
    assert halaman().ctx["form"].ruangan.choices == [(ruang.id, "Aula")]


def test_book_sukses_dengan_ktm_dan_surat_izin(client, pabrik, mhs, ruang, flask_app, flash):
    pabrik.masuk(client, mhs)
    data = data_booking(ruang, surat_izin=(io.BytesIO(b"isi surat"), "surat.pdf"))

    respon = kirim(client, data)

    assert lokasi(respon) == "/notifications"
    b = Booking.query.one()
    assert (b.status, b.is_read, b.user_id) == ("pending", False, mhs.id)
    assert "_KTM_ktm_saya.png" in b.ktm
    assert b.surat_izin.endswith("_surat.pdf")
    folder = flask_app.config["UPLOAD_FOLDER"]
    assert os.path.isfile(os.path.join(folder, b.ktm))
    assert os.path.isfile(os.path.join(folder, b.surat_izin))
    assert any("berhasil diajukan" in m for m in flash())


def test_book_sukses_tanpa_surat_izin(client, pabrik, mhs, ruang):
    pabrik.masuk(client, mhs)

    kirim(client, data_booking(ruang))

    assert Booking.query.one().surat_izin is None


def test_book_waktu_sudah_lewat_ditolak(client, pabrik, mhs, ruang, flash, halaman):
    pabrik.masuk(client, mhs)
    lampau = datetime.now() - timedelta(days=1)

    kirim(client, data_booking(ruang, mulai=lampau))

    assert "Tanggal dan waktu sudah terlewat." in flash()
    assert halaman().nama == "book_room.html"
    assert Booking.query.count() == 0


def test_book_selesai_tidak_setelah_mulai_ditolak(client, pabrik, mhs, ruang, flash):
    pabrik.masuk(client, mhs)
    mulai = datetime.now() + timedelta(days=2)

    kirim(client, data_booking(ruang, mulai=mulai, selesai=mulai - timedelta(hours=1)))

    assert "Waktu selesai harus lebih akhir dari waktu mulai." in flash()
    assert Booking.query.count() == 0


def test_book_bentrok_menampilkan_popup(client, pabrik, mhs, ruang, halaman):
    mulai = datetime.now() + timedelta(days=4)
    lain = pabrik.user("lain")
    pabrik.booking(lain, ruang, status="approved", mulai=mulai, kegiatan="Kuliah")
    pabrik.masuk(client, mhs)

    kirim(client, data_booking(ruang, mulai=mulai + timedelta(minutes=30)))

    popup = halaman().ctx["popup_bentrok"]
    assert "Ruangan Aula tidak bisa dipakai" in popup
    assert mulai.strftime("%d-%m-%Y") in popup
    assert Booking.query.count() == 1


def test_book_tanpa_ktm_form_tidak_valid(client, pabrik, mhs, ruang, halaman):
    pabrik.masuk(client, mhs)
    data = data_booking(ruang)
    del data["ktm"]

    kirim(client, data)

    assert halaman().nama == "book_room.html"
    assert Booking.query.count() == 0


def test_book_nim_mahasiswa_harus_10_digit(client, pabrik, mhs, ruang, halaman):
    pabrik.masuk(client, mhs)

    kirim(client, data_booking(ruang, nim_nip="123"))

    assert "tepat 10 digit" in halaman().ctx["form"].nim_nip.errors[0]
    assert Booking.query.count() == 0


def test_book_pengaman_ktm_kosong_setelah_form_lolos(client, pabrik, mhs, ruang, flash, monkeypatch):
    """Cabang pengaman di app.py: form dianggap valid tetapi KTM ternyata kosong."""
    mulai = datetime.now() + timedelta(days=5)

    def kolom(data=None):
        return SimpleNamespace(data=data, choices=None)

    class FormTiruan:
        def __init__(self):
            self.ruangan = kolom(ruang.id)
            self.start_time = kolom(mulai)
            self.end_time = kolom(mulai + timedelta(hours=1))
            self.nama_pengaju = kolom("Cia")
            self.kegiatan = kolom("Rapat")
            self.catatan = kolom("")
            self.surat_izin = kolom(None)
            self.ktm = kolom(None)

        def validate_on_submit(self):
            return True

    monkeypatch.setattr(sipinru_app, "BookingForm", FormTiruan)
    pabrik.masuk(client, mhs)

    respon = client.post("/book")

    assert respon.status_code == 302
    assert "Upload KTM wajib!" in flash()
    assert Booking.query.count() == 0


# =====================================================
# Notifikasi pengguna
# =====================================================
def test_notifikasi_menandai_semua_sudah_dibaca(client, pabrik, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang, status="approved")
    pabrik.booking(mhs, ruang, status="rejected", mulai=datetime.now() + timedelta(days=9))
    pabrik.masuk(client, mhs)

    client.get("/notifications")

    assert halaman().nama == "notifications.html"
    assert len(halaman().ctx["bookings"]) == 2
    assert Booking.query.filter_by(is_read=False).count() == 0


def test_notifikasi_hanya_menampilkan_milik_sendiri(client, pabrik, mhs, ruang, halaman):
    lain = pabrik.user("lain")
    pabrik.booking(lain, ruang)
    pabrik.masuk(client, mhs)

    client.get("/notifications")

    assert halaman().ctx["bookings"] == []
    assert Booking.query.filter_by(is_read=False).count() == 1       # milik orang lain tetap


def test_mark_as_read_milik_sendiri(client, pabrik, mhs, ruang, flash):
    b = pabrik.booking(mhs, ruang, status="approved")
    pabrik.masuk(client, mhs)

    respon = client.get(f"/mark_as_read/{b.id}")

    assert lokasi(respon) == "/notifications"
    db.session.refresh(b)
    assert b.is_read is True
    assert "Notifikasi sudah ditandai sebagai dibaca." in flash()


def test_mark_as_read_milik_orang_lain_diabaikan(client, pabrik, mhs, ruang, flash):
    lain = pabrik.user("lain")
    b = pabrik.booking(lain, ruang, status="approved")
    pabrik.masuk(client, mhs)

    client.get(f"/mark_as_read/{b.id}")

    db.session.refresh(b)
    assert b.is_read is False
    assert flash() == []


def test_mark_as_read_id_tidak_ada(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert lokasi(client.get("/mark_as_read/9999")) == "/notifications"


def test_hitung_notifikasi_hanya_status_penting_dan_belum_dibaca(client, pabrik, mhs, ruang):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved", mulai=jam)
    pabrik.booking(mhs, ruang, status="rejected", mulai=jam + timedelta(days=1))
    pabrik.booking(mhs, ruang, status="pending", mulai=jam + timedelta(days=2))
    pabrik.booking(mhs, ruang, status="approved", is_read=True, mulai=jam + timedelta(days=3))
    pabrik.masuk(client, mhs)

    assert client.get("/notifications/count").get_json() == {"count": 2}


def test_hitung_notifikasi_admin_dan_fakultas_selalu_nol(client, pabrik, admin, fakultas):
    pabrik.masuk(client, admin)
    assert client.get("/notifications/count").get_json() == {"count": 0}

    pabrik.masuk(client, fakultas)
    assert client.get("/notifications/count").get_json() == {"count": 0}


# =====================================================
# Context processor navbar
# =====================================================
def test_navbar_mahasiswa_memuat_notifikasi_belum_dibaca(client, pabrik, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang, status="approved")
    pabrik.masuk(client, mhs)

    client.get("/dashboard")

    assert len(halaman().ctx["nav_notifications"]) == 1


def test_navbar_admin_memuat_jumlah_pending_tanpa_notifikasi_user(client, pabrik, admin, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang, status="pending")
    pabrik.masuk(client, admin)

    client.get("/dashboard")

    assert halaman().ctx["nav_notifications"] == []
    assert halaman().ctx["admin_pending"] == 1


def test_navbar_fakultas_memuat_angka_ringkasan(client, pabrik, fakultas, mhs, ruang, halaman):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=jam)
    pabrik.booking(mhs, ruang, status="approved", mulai=jam + timedelta(days=1))
    pabrik.booking(mhs, ruang, status="rejected_fakultas", mulai=jam + timedelta(days=2))
    pabrik.masuk(client, fakultas)

    client.get("/dashboard")

    ctx = halaman().ctx
    assert (ctx["notif_count"], ctx["approved_count"], ctx["rejected_count"]) == (1, 1, 1)
    assert "admin_pending" not in ctx


def test_navbar_tamu_tidak_memuat_data_user(client, halaman):
    client.get("/login")

    assert halaman().ctx["nav_notifications"] == []
    assert "admin_pending" not in halaman().ctx


# =====================================================
# Status ruangan "sedang dipakai"
# =====================================================
def test_ruangan_user_menandai_ruangan_yang_sedang_dipakai(client, pabrik, mhs, ruang, halaman):
    sekarang = datetime.now()
    pabrik.booking(mhs, ruang, status="approved", mulai=sekarang - timedelta(hours=1), durasi=3)
    pabrik.masuk(client, mhs)

    client.get("/ruangan-user")

    assert halaman().nama == "ruangan_user.html"
    assert list(halaman().ctx["dipakai"]) == [ruang.id]


def test_ruangan_user_abaikan_yang_belum_disetujui_atau_belum_mulai(client, pabrik, mhs, ruang, halaman):
    sekarang = datetime.now()
    pabrik.booking(mhs, ruang, status="pending", mulai=sekarang - timedelta(hours=1), durasi=3)
    pabrik.booking(mhs, ruang, status="approved", mulai=sekarang + timedelta(days=1))
    pabrik.masuk(client, mhs)

    client.get("/ruangan-user")

    assert halaman().ctx["dipakai"] == {}


def test_status_ruangan_json(client, pabrik, mhs, ruang):
    sekarang = datetime.now().replace(microsecond=0)
    b = pabrik.booking(mhs, ruang, status="approved", mulai=sekarang - timedelta(minutes=10),
                       durasi=2, kegiatan="Kuliah Umum")
    pabrik.masuk(client, mhs)

    hasil = client.get("/ruangan-user/status").get_json()

    assert hasil == {str(ruang.id): {"sampai": b.end_time.strftime("%H:%M"),
                                     "kegiatan": "Kuliah Umum"}}


def test_status_ruangan_json_kosong(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert client.get("/ruangan-user/status").get_json() == {}


# =====================================================
# Berkas (KTM dan surat izin)
# =====================================================
def siapkan_berkas(flask_app, pabrik, mhs, ruang):
    nama = "20261221_KTM_ktm.png"
    with open(os.path.join(flask_app.config["UPLOAD_FOLDER"], nama), "wb") as f:
        f.write(b"isi-berkas")
    pabrik.booking(mhs, ruang, ktm=nama)
    return nama


def test_berkas_dibuka_pemiliknya(client, flask_app, pabrik, mhs, ruang):
    nama = siapkan_berkas(flask_app, pabrik, mhs, ruang)
    pabrik.masuk(client, mhs)

    respon = client.get(f"/berkas/{nama}")

    assert respon.status_code == 200
    assert respon.data == b"isi-berkas"
    assert "attachment" not in respon.headers.get("Content-Disposition", "")


def test_berkas_bisa_diunduh(client, flask_app, pabrik, mhs, ruang):
    nama = siapkan_berkas(flask_app, pabrik, mhs, ruang)
    pabrik.masuk(client, mhs)

    respon = client.get(f"/berkas/{nama}?download=1")

    assert "attachment" in respon.headers["Content-Disposition"]


def test_berkas_boleh_dibuka_admin_dan_fakultas(client, flask_app, pabrik, mhs, ruang, admin, fakultas):
    nama = siapkan_berkas(flask_app, pabrik, mhs, ruang)

    for pengguna in (admin, fakultas):
        pabrik.masuk(client, pengguna)
        assert client.get(f"/berkas/{nama}").status_code == 200


def test_berkas_mahasiswa_lain_ditolak(client, flask_app, pabrik, mhs, ruang, flash):
    nama = siapkan_berkas(flask_app, pabrik, mhs, ruang)
    pabrik.masuk(client, pabrik.user("lain"))

    respon = client.get(f"/berkas/{nama}")

    assert respon.status_code == 302
    assert any("Akses ditolak" in m for m in flash())


def test_berkas_tidak_terdaftar_404(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert client.get("/berkas/tidak-ada.png").status_code == 404
