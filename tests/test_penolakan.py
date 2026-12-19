"""Unit test: penolakan pengajuan (ValidasiService.proses dengan aksi 'reject').

Database tidak dipakai. Objek `db` di validasi_service diganti mock,
jadi test cuma menguji logika validasinya.
"""
from unittest.mock import patch

import pytest

from models import Booking
from validasi_service import (
    AdminValidasiService,
    FakultasValidasiService,
    ValidasiError,
)


def buat_booking(status="pending"):
    return Booking(user_id=1, room_id=1, kegiatan="Rapat BEM", status=status, is_read=True)


# ---------------- POSITIVE ----------------
@patch("validasi_service.db")
def test_tolak_admin_positive(mock_db):
    booking = buat_booking("pending")
    mock_db.session.get.return_value = booking   # stub: booking ditemukan

    hasil = AdminValidasiService().proses(1, "reject", "Ruangan dipakai kegiatan fakultas")

    assert hasil.status == "rejected"
    assert hasil.alasan_penolakan == "Ruangan dipakai kegiatan fakultas"
    assert hasil.is_read is False                 # memicu notifikasi ke mahasiswa
    mock_db.session.commit.assert_called_once()   # mock: perubahan disimpan sekali


@patch("validasi_service.db")
def test_tolak_fakultas_positive(mock_db):
    booking = buat_booking("approved_admin")
    mock_db.session.get.return_value = booking

    hasil = FakultasValidasiService().proses(1, "reject", "Bentrok dengan acara dekanat")

    assert hasil.status == "rejected_fakultas"
    mock_db.session.commit.assert_called_once()


# ---------------- NEGATIVE ----------------
@patch("validasi_service.db")
def test_tolak_negative_booking_tidak_ditemukan(mock_db):
    mock_db.session.get.return_value = None

    with pytest.raises(ValidasiError, match="tidak ditemukan"):
        AdminValidasiService().proses(99, "reject", "Alasan apa saja")

    mock_db.session.commit.assert_not_called()


@patch("validasi_service.db")
def test_tolak_negative_status_bukan_tahap_admin(mock_db):
    mock_db.session.get.return_value = buat_booking("approved")   # sudah selesai diproses

    with pytest.raises(ValidasiError, match="tidak berada pada tahap"):
        AdminValidasiService().proses(1, "reject", "Alasan apa saja")

    mock_db.session.commit.assert_not_called()


@patch("validasi_service.db")
def test_tolak_negative_aksi_tidak_dikenal(mock_db):
    mock_db.session.get.return_value = buat_booking("pending")

    with pytest.raises(ValidasiError, match="Aksi tidak dikenal"):
        AdminValidasiService().proses(1, "hapus", "Alasan apa saja")


# ---------------- EDGE CASE ----------------
@pytest.mark.parametrize("alasan", ["", "   ", None])
@patch("validasi_service.db")
def test_tolak_edge_alasan_kosong(mock_db, alasan):
    booking = buat_booking("pending")
    mock_db.session.get.return_value = booking

    with pytest.raises(ValidasiError, match="Alasan penolakan wajib diisi"):
        AdminValidasiService().proses(1, "reject", alasan)

    assert booking.status == "pending"            # status tidak berubah
    mock_db.session.commit.assert_not_called()


@patch("validasi_service.db")
def test_tolak_edge_alasan_satu_karakter(mock_db):
    mock_db.session.get.return_value = buat_booking("pending")

    hasil = AdminValidasiService().proses(1, "reject", "x")

    assert hasil.alasan_penolakan == "x"          # batas terkecil yang masih valid


@patch("validasi_service.db")
def test_tolak_edge_spasi_di_pinggir_dipangkas(mock_db):
    mock_db.session.get.return_value = buat_booking("pending")

    hasil = AdminValidasiService().proses(1, "reject", "  Bentrok jadwal  ")

    assert hasil.alasan_penolakan == "Bentrok jadwal"


@pytest.mark.parametrize("booking_id", [None, 0])
@patch("validasi_service.db")
def test_tolak_edge_id_kosong_tidak_query_database(mock_db, booking_id):
    with pytest.raises(ValidasiError, match="tidak ditemukan"):
        AdminValidasiService().proses(booking_id, "reject", "Alasan")

    mock_db.session.get.assert_not_called()