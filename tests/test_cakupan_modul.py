"""Test untuk menutup sisa coverage di booking_module dan Fitur_Jadwal_Ruangan.

A. booking_module        : properti filename, __str__, dan blok demo __main__
B. Fitur_Jadwal_Ruangan  : validasi tipe, menu aktor, edit semua field,
                           demo jalankan(), unit test bawaan, dan blok __main__
"""
import io
import runpy
import unittest
from datetime import datetime, time

import pytest

import Fitur_Jadwal_Ruangan as fjr
from booking_module import (
    Booking,
    BookingService,
    KTMDocument,
    SuratIzinDocument,
    UploadedDocument,
)
from Fitur_Jadwal_Ruangan import (
    AdminJadwal,
    AksesDitolakError,
    DataJadwalRuangan,
    DataTidakValidError,
    InMemoryJadwalRepository,
    JadwalRuanganService,
    KategoriKegiatan as K,
    StatusPengaju as S,
    StatusRuang as SR,
    UserJadwal,
)

WAKTU = datetime(2026, 12, 21, 9, 0)


# =====================================================
# A. booking_module
# =====================================================
def test_dokumen_filename_property():
    assert UploadedDocument("laporan.pdf").filename == "laporan.pdf"


def test_dokumen_stored_name_ada_prefix_dan_spasi_diganti():
    nama = KTMDocument("ktm saya.jpg").stored_name()

    assert nama.startswith("KTM_")
    assert nama.endswith("_ktm_saya.jpg")


def test_surat_izin_kosong_tidak_divalidasi():
    SuratIzinDocument(None).validate()          # tidak boleh error


def test_booking_str_memuat_info_utama():
    b = Booking(7, 101, WAKTU, KTMDocument("ktm.jpg"))

    teks = str(b)

    assert f"Booking #{b.id}" in teks
    assert "user=7" in teks and "room=101" in teks
    assert "21-12-2026 09:00" in teks
    assert "status=pending" in teks


def test_booking_getter_room_dan_start_time():
    b = BookingService().ajukan(1, 55, WAKTU, "ktm.jpg")

    assert b.room_id == 55
    assert b.start_time == WAKTU


def test_booking_module_demo_main_berjalan(capsys):
    runpy.run_module("booking_module", run_name="__main__")

    keluar = capsys.readouterr().out
    assert "Peminjaman berhasil diajukan" in keluar
    assert "Upload KTM wajib!" in keluar
    assert "Format file tidak didukung" in keluar
    assert "is_read = True" in keluar


# =====================================================
# B. Fitur_Jadwal_Ruangan
# =====================================================
@pytest.fixture
def admin():
    a = AdminJadwal(1, "Admin", "admin@kampus.ac.id")
    a.login()
    return a


@pytest.fixture
def svc():
    return JadwalRuanganService(InMemoryJadwalRepository())


@pytest.fixture
def jadwal(svc, admin):
    return svc.input_jadwal(admin, "Lab 1", time(8), time(10), K.KULIAH, S.DOSEN)


def test_waktu_bukan_tipe_time_ditolak():
    with pytest.raises(DataTidakValidError, match="datetime.time"):
        DataJadwalRuangan(1, "Lab", "08:00", time(9), K.KULIAH, S.DOSEN)


def test_kategori_tidak_valid_ditolak(jadwal):
    with pytest.raises(DataTidakValidError, match="Kategori"):
        jadwal.kategori_kegiatan = "kuliah"


def test_status_pengaju_tidak_valid_ditolak(jadwal):
    with pytest.raises(DataTidakValidError, match="pengaju"):
        jadwal.status_pengaju = "dosen"


def test_status_ruang_tidak_valid_ditolak(jadwal):
    with pytest.raises(DataTidakValidError, match="Status ruang"):
        jadwal.status_ruang = "tersedia"


def test_nama_ruang_kosong_ditolak(jadwal):
    with pytest.raises(DataTidakValidError, match="Nama ruang"):
        jadwal.nama_ruang = "   "


def test_str_jadwal_memuat_semua_info(jadwal):
    teks = str(jadwal)

    assert "Lab 1" in teks and "08:00-10:00" in teks
    assert "kuliah" in teks and "dosen" in teks and "tersedia" in teks


def test_logout_mengubah_status_login(admin):
    assert admin.sudah_login is True

    admin.logout()

    assert admin.sudah_login is False


def test_aktor_belum_login_ditolak(svc):
    belum = AdminJadwal(9, "Belum", "b@x")

    with pytest.raises(AksesDitolakError, match="login"):
        svc.input_jadwal(belum, "Lab 1", time(8), time(9), K.RAPAT, S.STAFF)


def test_menu_dan_hak_akses_per_peran(admin):
    user = UserJadwal(2, "Budi", "budi@x")

    assert user.boleh_kelola_jadwal is False
    assert admin.boleh_kelola_jadwal is True
    assert "Isi Form Peminjaman" in user.daftar_menu()
    assert "Input Jadwal" in admin.daftar_menu()
    assert "Input Jadwal" not in user.daftar_menu()


def test_edit_semua_field_sekaligus(svc, admin, jadwal):
    svc.edit_jadwal(
        admin, jadwal.id,
        nama_ruang="Lab 2",
        waktu_mulai=time(13), waktu_selesai=time(15),
        kategori_kegiatan=K.SEMINAR,
        status_pengaju=S.MAHASISWA,
        status_ruang=SR.MAINTENANCE,
    )

    assert jadwal.nama_ruang == "Lab 2"
    assert (jadwal.waktu_mulai, jadwal.waktu_selesai) == (time(13), time(15))
    assert jadwal.kategori_kegiatan is K.SEMINAR
    assert jadwal.status_pengaju is S.MAHASISWA
    assert jadwal.status_ruang is SR.MAINTENANCE


def test_lihat_list_tanpa_filter_urut_ruang_lalu_waktu(svc, admin):
    svc.input_jadwal(admin, "B", time(8), time(9), K.RAPAT, S.STAFF)
    svc.input_jadwal(admin, "A", time(10), time(11), K.RAPAT, S.STAFF)
    svc.input_jadwal(admin, "A", time(8), time(9), K.RAPAT, S.STAFF)

    hasil = [(j.nama_ruang, j.waktu_mulai) for j in svc.lihat_list()]

    assert hasil == [("A", time(8)), ("A", time(10)), ("B", time(8))]


def test_demo_jalankan_mencetak_semua_skenario(capsys):
    fjr.jalankan()

    keluar = capsys.readouterr().out
    assert "AdminJadwal ->" in keluar and "UserJadwal ->" in keluar
    assert "JadwalBentrokError" in keluar
    assert "DataTidakValidError" in keluar
    assert "AksesDitolakError" in keluar
    assert "JadwalTidakDitemukanError" in keluar


def test_unit_test_bawaan_modul_lulus_semua():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(fjr.TestJadwal)
    hasil = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)

    assert hasil.testsRun == 6
    assert hasil.wasSuccessful()


def test_fitur_jadwal_main_berjalan(capsys):
    runpy.run_module("Fitur_Jadwal_Ruangan", run_name="__main__")

    assert "Jadwal (dilihat UserJadwal)" in capsys.readouterr().out


def test_kelas_abstrak_tidak_bisa_dibuat_langsung():
    with pytest.raises(TypeError):
        fjr.PenggunaJadwal(1, "X", "x@x")


def test_isi_abstrak_daftar_menu_bisa_dipanggil_lewat_super():
    class Tamu(fjr.PenggunaJadwal):
        @property
        def boleh_kelola_jadwal(self):
            return False

        def daftar_menu(self):
            return super().daftar_menu()      # menjalankan isi method abstrak

    assert Tamu(3, "Tamu", "t@x").daftar_menu() is None
