"""Unit test: pengajuan peminjaman ruangan (BookingService.ajukan di booking_module.py)."""
from datetime import datetime
from unittest.mock import patch

import pytest

from booking_module import (
    BookingService,
    DokumenWajibError,
    FormatFileError,
    KTMDocument,
)

WAKTU = datetime(2026, 12, 21, 9, 0)


@pytest.fixture
def service():
    return BookingService()


# ---------------- POSITIVE ----------------
def test_ajukan_positive_dengan_surat_izin(service):
    booking = service.ajukan(1, 101, WAKTU, "ktm_cia.jpg", "surat_izin.pdf")

    assert booking.status == "pending"
    assert booking.user_id == 1
    assert booking.room_id == 101
    assert service.daftar_milik_user(1) == [booking]      # tersimpan di service


# ---------------- NEGATIVE ----------------
def test_ajukan_negative_ktm_kosong(service):
    with pytest.raises(DokumenWajibError, match="KTM wajib"):
        service.ajukan(1, 101, WAKTU, "")

    assert service.daftar_milik_user(1) == []             # tidak ada booking tersimpan


def test_ajukan_negative_format_ktm_salah(service):
    with pytest.raises(FormatFileError):
        service.ajukan(1, 101, WAKTU, "ktm.exe")

    assert service.daftar_milik_user(1) == []


def test_ajukan_negative_format_surat_izin_salah(service):
    with pytest.raises(FormatFileError):
        service.ajukan(1, 101, WAKTU, "ktm.jpg", "surat.docx")

    assert service.daftar_milik_user(1) == []


# ---------------- EDGE CASE ----------------
def test_ajukan_edge_surat_izin_opsional(service):
    booking = service.ajukan(1, 101, WAKTU, "ktm.png")            # surat izin tidak diisi
    booking_kosong = service.ajukan(1, 102, WAKTU, "ktm.png", "")  # surat izin string kosong

    assert booking.status == "pending"
    assert booking_kosong.status == "pending"


def test_ajukan_edge_ekstensi_huruf_besar(service):
    booking = service.ajukan(1, 101, WAKTU, "KTM_CIA.JPG")        # ekstensi dicek tanpa peduli huruf besar

    assert booking.status == "pending"


def test_ajukan_edge_ktm_none(service):
    with pytest.raises(DokumenWajibError):
        service.ajukan(1, 101, WAKTU, None)


def test_ajukan_edge_ekstensi_ganda(service):
    with pytest.raises(FormatFileError):
        service.ajukan(1, 101, WAKTU, "ktm.jpg.exe")              # yang dihitung ekstensi terakhir


def test_ajukan_edge_urutan_milik_user_terbaru_dulu(service):
    lama = service.ajukan(1, 101, datetime(2026, 12, 1, 8, 0), "ktm.jpg")
    baru = service.ajukan(1, 102, datetime(2026, 12, 20, 8, 0), "ktm.jpg")
    orang_lain = service.ajukan(2, 103, WAKTU, "ktm.jpg")

    assert service.daftar_milik_user(1) == [baru, lama]
    assert service.daftar_milik_user(2) == [orang_lain]


# ---------------- STUB WAKTU ----------------
@patch("booking_module.datetime")
def test_nama_file_tersimpan_memakai_timestamp(mock_datetime):
    mock_datetime.now.return_value = datetime(2026, 12, 19, 10, 30, 0)   # waktu dibekukan

    nama = KTMDocument("ktm saya.jpg").stored_name()

    assert nama == "KTM_20261219103000_ktm_saya.jpg"