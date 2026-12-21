"""Unit test: persetujuan pengajuan (ValidasiService.proses dengan aksi 'approve'),
pengecekan bentrok saat menyetujui (cari_bentrok), dan antrean().

Database tidak dipakai. `db`, `Booking`, dan `cari_bentrok` di validasi_service
diganti mock/stub, jadi test cuma menguji logika alur validasinya.
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from models import Booking
from validasi_service import (
    AdminValidasiService,
    FakultasValidasiService,
    ValidasiError,
    cari_bentrok,
)

MULAI = datetime(2026, 12, 21, 8, 0)
SELESAI = datetime(2026, 12, 21, 10, 0)


def buat_booking(status="pending"):
    return Booking(id=5, user_id=1, room_id=2, kegiatan="Rapat BEM",
                   start_time=MULAI, end_time=SELESAI, status=status, is_read=True)


class KolomPalsu:
    """Pengganti kolom Booking: operator perbandingan dibiarkan lolos tanpa database."""
    def __eq__(self, other): return True
    def __ne__(self, other): return True
    def __lt__(self, other): return True
    def __gt__(self, other): return True
    __hash__ = object.__hash__
    def in_(self, nilai): return True
    def asc(self): return True


@pytest.fixture
def booking_palsu():
    """Class Booking tiruan, `query`-nya mock supaya tidak menyentuh database."""
    class BookingPalsu:
        id = room_id = status = start_time = end_time = KolomPalsu()
        query = MagicMock()

    with patch("validasi_service.Booking", BookingPalsu):
        yield BookingPalsu


# =====================================================
# proses() aksi approve
# =====================================================
# ---------------- POSITIVE ----------------
@patch("validasi_service.cari_bentrok", return_value=None)
@patch("validasi_service.db")
def test_setuju_admin_positive(mock_db, mock_cari):
    booking = buat_booking("pending")
    mock_db.session.get.return_value = booking

    hasil = AdminValidasiService().proses(5, "approve")

    assert hasil.status == "approved_admin"       # diteruskan ke fakultas
    assert hasil.alasan_penolakan is None
    assert hasil.is_read is False                 # memicu notifikasi ke mahasiswa
    mock_db.session.commit.assert_called_once()   # mock: perubahan disimpan sekali
    mock_cari.assert_called_once_with(2, MULAI, SELESAI, ("approved_admin", "approved"), abaikan_id=5)


@patch("validasi_service.cari_bentrok", return_value=None)
@patch("validasi_service.db")
def test_setuju_fakultas_positive(mock_db, mock_cari):
    mock_db.session.get.return_value = buat_booking("approved_admin")

    hasil = FakultasValidasiService().proses(5, "approve")

    assert hasil.status == "approved"             # persetujuan final
    mock_db.session.commit.assert_called_once()
    mock_cari.assert_called_once_with(2, MULAI, SELESAI, ("approved",), abaikan_id=5)


# ---------------- NEGATIVE ----------------
@patch("validasi_service.cari_bentrok")
@patch("validasi_service.db")
def test_setuju_negative_bentrok_ditolak(mock_db, mock_cari):
    booking = buat_booking("pending")
    mock_db.session.get.return_value = booking
    mock_cari.return_value = SimpleNamespace(
        kegiatan="Seminar", start_time=datetime(2026, 12, 21, 9, 0), end_time=datetime(2026, 12, 21, 11, 0))

    with pytest.raises(ValidasiError, match="bentrok dengan pengajuan"):
        AdminValidasiService().proses(5, "approve")

    assert booking.status == "pending"            # status tidak berubah
    mock_db.session.commit.assert_not_called()


@patch("validasi_service.db")
def test_setuju_negative_booking_tidak_ditemukan(mock_db):
    mock_db.session.get.return_value = None

    with pytest.raises(ValidasiError, match="tidak ditemukan"):
        AdminValidasiService().proses(99, "approve")

    mock_db.session.commit.assert_not_called()


@patch("validasi_service.cari_bentrok")
@patch("validasi_service.db")
def test_setuju_negative_fakultas_sebelum_admin(mock_db, mock_cari):
    booking = buat_booking("pending")             # belum disetujui admin
    mock_db.session.get.return_value = booking

    with pytest.raises(ValidasiError, match="tidak berada pada tahap"):
        FakultasValidasiService().proses(5, "approve")

    assert booking.status == "pending"
    mock_cari.assert_not_called()                 # bentrok tidak dicek kalau tahapnya salah
    mock_db.session.commit.assert_not_called()


@patch("validasi_service.cari_bentrok")
@patch("validasi_service.db")
def test_setuju_negative_admin_menyetujui_dua_kali(mock_db, mock_cari):
    mock_db.session.get.return_value = buat_booking("approved_admin")   # sudah lewat tahap admin

    with pytest.raises(ValidasiError, match="tidak berada pada tahap"):
        AdminValidasiService().proses(5, "approve")

    mock_db.session.commit.assert_not_called()


# ---------------- EDGE CASE ----------------
@patch("validasi_service.cari_bentrok", return_value=None)
@patch("validasi_service.db")
def test_setuju_edge_alasan_diabaikan(mock_db, mock_cari):
    mock_db.session.get.return_value = buat_booking("pending")

    hasil = AdminValidasiService().proses(5, "approve", "alasan yang tidak perlu")

    assert hasil.status == "approved_admin"
    assert hasil.alasan_penolakan is None         # alasan hanya dipakai untuk penolakan


@patch("validasi_service.cari_bentrok", return_value=None)
@patch("validasi_service.db")
def test_setuju_edge_alur_lengkap_admin_lalu_fakultas(mock_db, mock_cari):
    booking = buat_booking("pending")
    mock_db.session.get.return_value = booking

    AdminValidasiService().proses(5, "approve")
    assert booking.status == "approved_admin"

    FakultasValidasiService().proses(5, "approve")
    assert booking.status == "approved"
    assert mock_db.session.commit.call_count == 2  # satu commit per tahap


@pytest.mark.parametrize("booking_id", [None, 0])
@patch("validasi_service.db")
def test_setuju_edge_id_kosong_tidak_query_database(mock_db, booking_id):
    with pytest.raises(ValidasiError, match="tidak ditemukan"):
        AdminValidasiService().proses(booking_id, "approve")

    mock_db.session.get.assert_not_called()


# =====================================================
# cari_bentrok()
# =====================================================
def test_cari_bentrok_positive_ada_yang_bentrok(booking_palsu):
    lain = SimpleNamespace(kegiatan="Seminar")
    booking_palsu.query.filter.return_value.first.return_value = lain

    hasil = cari_bentrok(2, MULAI, SELESAI)

    assert hasil is lain
    booking_palsu.query.filter.assert_called_once()


def test_cari_bentrok_negative_tidak_ada_bentrok(booking_palsu):
    booking_palsu.query.filter.return_value.first.return_value = None

    assert cari_bentrok(2, MULAI, SELESAI) is None


def test_cari_bentrok_edge_abaikan_id_menambah_filter(booking_palsu):
    booking_palsu.query.filter.return_value.filter.return_value.first.return_value = None

    hasil = cari_bentrok(2, MULAI, SELESAI, abaikan_id=5)

    assert hasil is None
    booking_palsu.query.filter.return_value.filter.assert_called_once()   # pengajuan sendiri dikecualikan


def test_cari_bentrok_edge_tanpa_abaikan_id_satu_filter(booking_palsu):
    booking_palsu.query.filter.return_value.first.return_value = None

    cari_bentrok(2, MULAI, SELESAI, abaikan_id=None)

    booking_palsu.query.filter.return_value.filter.assert_not_called()


# =====================================================
# antrean()
# =====================================================
@patch("validasi_service.Booking")
def test_antrean_positive_hanya_status_tahap_sendiri(mock_booking_cls):
    antrean_palsu = [buat_booking("pending"), buat_booking("pending")]
    mock_booking_cls.query.filter_by.return_value.order_by.return_value.all.return_value = antrean_palsu

    hasil = AdminValidasiService().antrean()

    assert hasil == antrean_palsu
    mock_booking_cls.query.filter_by.assert_called_once_with(status="pending")   # mock: filter sesuai tahap


@patch("validasi_service.Booking")
def test_antrean_positive_fakultas_memakai_status_approved_admin(mock_booking_cls):
    mock_booking_cls.query.filter_by.return_value.order_by.return_value.all.return_value = []

    FakultasValidasiService().antrean()

    mock_booking_cls.query.filter_by.assert_called_once_with(status="approved_admin")


@patch("validasi_service.Booking")
def test_antrean_edge_kosong(mock_booking_cls):
    mock_booking_cls.query.filter_by.return_value.order_by.return_value.all.return_value = []

    assert AdminValidasiService().antrean() == []