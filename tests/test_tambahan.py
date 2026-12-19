"""Test tambahan untuk menaikkan coverage (Modul 7, bagian coverage dan analisis).

Isi:
A. booking_module : validasi admin dan tandai dibaca
B. Fitur_Jadwal_Ruangan : edit, hapus, dan lihat jadwal
C. app.py : _baca_form_jadwal, label_bulan, kunci_abjad
"""
from datetime import datetime, time
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import app as sipinru_app
from booking_module import (
    BookingError,
    BookingService,
    BookingTidakDitemukanError,
    StatusTidakValidError,
)
from Fitur_Jadwal_Ruangan import (
    AdminJadwal,
    DataTidakValidError,
    InMemoryJadwalRepository,
    JadwalBentrokError,
    JadwalRuanganService,
    JadwalTidakDitemukanError,
    KategoriKegiatan as K,
    StatusPengaju as S,
)

WAKTU = datetime(2026, 12, 21, 9, 0)


# =====================================================
# A. booking_module: validasi admin dan tandai dibaca
# =====================================================
@pytest.fixture
def service():
    return BookingService()


@pytest.fixture
def booking(service):
    return service.ajukan(1, 101, WAKTU, "ktm.jpg")


def test_validasi_admin_positive_approve(service, booking):
    hasil = service.validasi_admin(booking.id, "approve")

    assert hasil.status == "approved"


def test_validasi_admin_positive_reject(service, booking):
    hasil = service.validasi_admin(booking.id, "reject")

    assert hasil.status == "rejected"


def test_validasi_admin_negative_sudah_diproses(service, booking):
    service.validasi_admin(booking.id, "approve")

    with pytest.raises(StatusTidakValidError):
        service.validasi_admin(booking.id, "reject")      # sudah bukan pending


def test_validasi_admin_negative_aksi_tidak_dikenal(service, booking):
    with pytest.raises(BookingError, match="Aksi tidak dikenal"):
        service.validasi_admin(booking.id, "hapus")


def test_validasi_admin_edge_id_tidak_ada(service):
    with pytest.raises(BookingTidakDitemukanError):
        service.validasi_admin(99999, "approve")


def test_tandai_dibaca_positive(service, booking):
    service.validasi_admin(booking.id, "approve")          # status berubah -> belum dibaca
    assert booking.is_read is False

    hasil = service.tandai_dibaca(booking.id, user_id=1)

    assert hasil.is_read is True


def test_tandai_dibaca_negative_bukan_milik_user(service, booking):
    with pytest.raises(BookingError, match="bukan milik"):
        service.tandai_dibaca(booking.id, user_id=2)


# =====================================================
# B. Fitur_Jadwal_Ruangan: edit, hapus, lihat jadwal
# =====================================================
@pytest.fixture
def admin():
    a = AdminJadwal(1, "Admin", "admin@kampus.ac.id")
    a.login()
    return a


@pytest.fixture
def jadwal_service():
    return JadwalRuanganService(InMemoryJadwalRepository())


def test_edit_jadwal_positive(jadwal_service, admin):
    j = jadwal_service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)

    jadwal_service.edit_jadwal(admin, j.id, waktu_selesai=time(11))

    assert j.waktu_selesai == time(11)


def test_edit_jadwal_negative_jam_tidak_valid_data_asli_aman(jadwal_service, admin):
    j = jadwal_service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)

    with pytest.raises(DataTidakValidError):
        jadwal_service.edit_jadwal(admin, j.id, waktu_mulai=time(23))

    assert j.waktu_mulai == time(8)                        # data lama tidak rusak


def test_edit_jadwal_edge_bentrok_dengan_jadwal_lain(jadwal_service, admin):
    jadwal_service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)
    kedua = jadwal_service.input_jadwal(admin, "Lab 1", time(10), time(12), K.RAPAT, S.STAFF)

    with pytest.raises(JadwalBentrokError):
        jadwal_service.edit_jadwal(admin, kedua.id, waktu_mulai=time(9))


def test_hapus_jadwal_positive_lalu_hapus_lagi_gagal(jadwal_service, admin):
    j = jadwal_service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)

    jadwal_service.hapus_jadwal(admin, j.id)

    assert jadwal_service.lihat_list() == []
    with pytest.raises(JadwalTidakDitemukanError):
        jadwal_service.hapus_jadwal(admin, j.id)           # sudah tidak ada


def test_lihat_list_edge_filter_nama_ruang(jadwal_service, admin):
    jadwal_service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)
    jadwal_service.input_jadwal(admin, "Lab 2", time(8), time(10), K.KULIAH, S.DOSEN)

    hasil = jadwal_service.lihat_list("  lab 2 ")

    assert [j.nama_ruang for j in hasil] == ["Lab 2"]


# =====================================================
# C. app.py: validasi form jadwal dan fungsi bantu
# =====================================================
FORM_VALID = {
    "room_id": "1", "kegiatan": "Seminar", "nama_pengaju": "Budi",
    "tanggal": "2026-12-21", "mulai": "08:00", "selesai": "10:00",
}
RUANG_OK = SimpleNamespace(id=1, status="Bisa Dipakai")


@patch("app.db")
def test_baca_form_jadwal_positive(mock_db):
    mock_db.session.get.return_value = RUANG_OK            # stub: ruangan ditemukan

    nilai, error = sipinru_app._baca_form_jadwal(FORM_VALID)

    assert error is None
    assert nilai["start"] == datetime(2026, 12, 21, 8, 0)
    assert nilai["end"] == datetime(2026, 12, 21, 10, 0)


@patch("app.db")
def test_baca_form_jadwal_negative_field_kosong(mock_db):
    data = {**FORM_VALID, "kegiatan": ""}

    nilai, error = sipinru_app._baca_form_jadwal(data)

    assert nilai is None
    assert error == "Harap isi semua field wajib"


@patch("app.db")
def test_baca_form_jadwal_negative_jam_terbalik(mock_db):
    mock_db.session.get.return_value = RUANG_OK
    data = {**FORM_VALID, "mulai": "12:00", "selesai": "11:00"}

    nilai, error = sipinru_app._baca_form_jadwal(data)

    assert error == "Jam mulai harus lebih awal dari jam selesai"


@patch("app.db")
def test_baca_form_jadwal_negative_ruangan_tidak_ditemukan(mock_db):
    mock_db.session.get.return_value = None

    nilai, error = sipinru_app._baca_form_jadwal(FORM_VALID)

    assert error == "Ruangan tidak ditemukan"


@patch("app.db")
def test_baca_form_jadwal_edge_ruangan_sedang_diperbaiki(mock_db):
    mock_db.session.get.return_value = SimpleNamespace(id=1, status="Sedang Diperbaiki")

    nilai, error = sipinru_app._baca_form_jadwal(FORM_VALID)

    assert error == "Ruangan sedang tidak bisa dipakai"


@patch("app.db")
def test_baca_form_jadwal_edge_jam_mulai_sama_dengan_selesai(mock_db):
    mock_db.session.get.return_value = RUANG_OK
    data = {**FORM_VALID, "mulai": "09:00", "selesai": "09:00"}

    nilai, error = sipinru_app._baca_form_jadwal(data)

    assert error == "Jam mulai harus lebih awal dari jam selesai"


@pytest.mark.parametrize("ubahan", [{"tanggal": "21-12-2026"}, {"room_id": "abc"}])
@patch("app.db")
def test_baca_form_jadwal_edge_format_salah(mock_db, ubahan):
    nilai, error = sipinru_app._baca_form_jadwal({**FORM_VALID, **ubahan})

    assert error == "Format tanggal, jam, atau ruangan tidak valid"


@patch("app.db")
def test_baca_form_jadwal_edge_kegiatan_dipotong_150_karakter(mock_db):
    mock_db.session.get.return_value = RUANG_OK
    data = {**FORM_VALID, "kegiatan": "k" * 200}

    nilai, error = sipinru_app._baca_form_jadwal(data)

    assert len(nilai["kegiatan"]) == 150


def test_label_bulan_positive():
    assert sipinru_app.label_bulan("2026-12") == "Desember 2026"


@pytest.mark.parametrize("masukan", ["rusak", "2026-13"])
def test_label_bulan_edge_format_salah_dikembalikan_apa_adanya(masukan):
    assert sipinru_app.label_bulan(masukan) == masukan


def test_kunci_abjad_urutan_angka_bukan_teks():
    ruang = [SimpleNamespace(name="Lab 10"), SimpleNamespace(name="Lab 2"), SimpleNamespace(name="Aula")]

    urut = sorted(ruang, key=sipinru_app.kunci_abjad)

    assert [r.name for r in urut] == ["Aula", "Lab 2", "Lab 10"]   # Lab 2 sebelum Lab 10


def test_kunci_abjad_edge_nama_kosong():
    assert sipinru_app.kunci_abjad(SimpleNamespace(name=None)) == [""]