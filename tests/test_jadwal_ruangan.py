"""Unit test: input jadwal ruangan (JadwalRuanganService.input_jadwal di Fitur_Jadwal_Ruangan.py).

Repository diganti stub (MagicMock), jadi tidak ada database yang dipakai.
"""
from datetime import time
from unittest.mock import MagicMock

import pytest

from Fitur_Jadwal_Ruangan import (
    AdminJadwal,
    AksesDitolakError,
    DataJadwalRuangan,
    DataTidakValidError,
    JadwalBentrokError,
    JadwalRepository,
    JadwalRuanganService,
    KategoriKegiatan as K,
    StatusPengaju as S,
    UserJadwal,
)


@pytest.fixture
def repo():
    stub = MagicMock(spec=JadwalRepository)     # pengganti penyimpanan jadwal
    stub.id_berikutnya.return_value = 1
    stub.semua.return_value = []                # awalnya belum ada jadwal
    return stub


@pytest.fixture
def service(repo):
    return JadwalRuanganService(repo)


@pytest.fixture
def admin():
    a = AdminJadwal(1, "Admin", "admin@kampus.ac.id")
    a.login()
    return a


def jadwal_lama():
    """Jadwal yang sudah ada: Lab 1, 08:00-10:00."""
    return DataJadwalRuangan(9, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)


# ---------------- POSITIVE ----------------
def test_input_jadwal_positive(service, repo, admin):
    jadwal = service.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)

    assert jadwal.nama_ruang == "Lab 1"
    assert jadwal.waktu_mulai == time(8)
    assert jadwal.waktu_selesai == time(10)
    repo.simpan.assert_called_once_with(jadwal)   # mock: jadwal disimpan satu kali


# ---------------- NEGATIVE ----------------
def test_input_jadwal_negative_user_biasa_ditolak(service, repo):
    user = UserJadwal(2, "Budi", "budi@kampus.ac.id")
    user.login()

    with pytest.raises(AksesDitolakError):
        service.input_jadwal(user, "Lab 1", time(8), time(10), K.RAPAT, S.MAHASISWA)

    repo.simpan.assert_not_called()


def test_input_jadwal_negative_belum_login(service, repo):
    admin_belum_login = AdminJadwal(1, "Admin", "admin@kampus.ac.id")

    with pytest.raises(AksesDitolakError):
        service.input_jadwal(admin_belum_login, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)

    repo.simpan.assert_not_called()


def test_input_jadwal_negative_jam_terbalik(service, repo, admin):
    with pytest.raises(DataTidakValidError):
        service.input_jadwal(admin, "Lab 1", time(12), time(11), K.RAPAT, S.STAFF)

    repo.simpan.assert_not_called()


def test_input_jadwal_negative_nama_ruang_kosong(service, repo, admin):
    with pytest.raises(DataTidakValidError):
        service.input_jadwal(admin, "   ", time(8), time(10), K.KULIAH, S.DOSEN)

    repo.simpan.assert_not_called()


# ---------------- EDGE CASE ----------------
def test_input_jadwal_edge_jam_mulai_sama_dengan_selesai(service, repo, admin):
    with pytest.raises(DataTidakValidError):
        service.input_jadwal(admin, "Lab 1", time(9), time(9), K.RAPAT, S.STAFF)

    repo.simpan.assert_not_called()


def test_input_jadwal_edge_bentrok(service, repo, admin):
    repo.semua.return_value = [jadwal_lama()]

    with pytest.raises(JadwalBentrokError):
        service.input_jadwal(admin, "Lab 1", time(9), time(11), K.RAPAT, S.STAFF)

    repo.simpan.assert_not_called()


def test_input_jadwal_edge_bentrok_nama_ruang_beda_huruf_dan_spasi(service, repo, admin):
    repo.semua.return_value = [jadwal_lama()]

    with pytest.raises(JadwalBentrokError):
        service.input_jadwal(admin, "  lab 1  ", time(9), time(11), K.RAPAT, S.STAFF)


def test_input_jadwal_edge_jam_berimpitan_tidak_bentrok(service, repo, admin):
    repo.semua.return_value = [jadwal_lama()]     # 08:00-10:00

    jadwal = service.input_jadwal(admin, "Lab 1", time(10), time(12), K.RAPAT, S.STAFF)

    assert jadwal.waktu_mulai == time(10)         # mulai tepat saat jadwal lama selesai
    repo.simpan.assert_called_once_with(jadwal)


def test_input_jadwal_edge_ruangan_lain_jam_sama_tidak_bentrok(service, repo, admin):
    repo.semua.return_value = [jadwal_lama()]

    jadwal = service.input_jadwal(admin, "Lab 2", time(8), time(10), K.KULIAH, S.DOSEN)

    assert jadwal.nama_ruang == "Lab 2"
    repo.simpan.assert_called_once()