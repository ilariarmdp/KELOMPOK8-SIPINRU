"""Unit test: ekspor laporan peminjaman fakultas (route /fakultas/laporan/export di app.py).

Database tidak dipakai:
- db.session.get (dipakai Flask-Login untuk memuat user) diganti stub
- ambil_laporan_fakultas (query laporan) diganti mock yang mengembalikan data palsu
"""
import csv
import io
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import app as sipinru_app
from models import User

URL = "/fakultas/laporan/export"


def buat_client(role):
    """Client yang sudah login sebagai user dengan role tertentu (tanpa database)."""
    sipinru_app.app.config["TESTING"] = True
    user = User(id=1, username=role, email=f"{role}@unjani.ac.id", role=role)
    patcher = patch.object(sipinru_app.db.session, "get", return_value=user)
    patcher.start()
    client = sipinru_app.app.test_client()
    with client.session_transaction() as sess:
        sess["_user_id"] = "1"
        sess["_fresh"] = True
    return client, patcher


@pytest.fixture
def client_fakultas():
    client, patcher = buat_client("fakultas")
    yield client
    patcher.stop()


@pytest.fixture
def client_mahasiswa():
    client, patcher = buat_client("user")
    yield client
    patcher.stop()


def booking_palsu(status="approved", ruangan="Lab 1", catatan="Bawa proyektor", alasan=None):
    return SimpleNamespace(
        nama_pengaju="Budi",
        room=SimpleNamespace(name=ruangan) if ruangan else None,
        kegiatan="Seminar",
        start_time=datetime(2026, 12, 1, 8, 0),
        end_time=datetime(2026, 12, 1, 10, 30),
        catatan=catatan,
        status=status,
        alasan_penolakan=alasan,
    )


def baca_csv(respon):
    teks = respon.data.decode("utf-8-sig")        # buang BOM di awal file
    return list(csv.reader(io.StringIO(teks), delimiter=";"))


# ---------------- POSITIVE ----------------
@patch("app.ambil_laporan_fakultas")
def test_ekspor_positive(mock_ambil, client_fakultas):
    mock_ambil.return_value = [
        booking_palsu("approved"),
        booking_palsu("rejected_fakultas", alasan="Bentrok dengan acara dekanat"),
    ]

    respon = client_fakultas.get(URL)
    baris = baca_csv(respon)

    assert respon.status_code == 200
    assert "text/csv" in respon.content_type
    assert "attachment; filename=laporan_peminjaman_" in respon.headers["Content-Disposition"]
    assert baris[0][:3] == ["No", "Nama Pengaju", "Ruangan"]
    assert baris[1] == ["1", "Budi", "Lab 1", "Seminar", "01-12-2026",
                        "08:00", "10:30", "Bawa proyektor", "Disetujui", ""]
    assert baris[2][8] == "Ditolak Fakultas"
    assert baris[2][9] == "Bentrok dengan acara dekanat"


@patch("app.ambil_laporan_fakultas")
def test_ekspor_positive_filter_diteruskan_ke_query(mock_ambil, client_fakultas):
    mock_ambil.return_value = []

    client_fakultas.get(URL + "?tahun=2026&bln=12&status=approved&ruangan=1")

    mock_ambil.assert_called_once_with("2026", "12", "approved", "1")   # mock: filter sampai ke query


# ---------------- NEGATIVE ----------------
@patch("app.ambil_laporan_fakultas")
def test_ekspor_negative_belum_login(mock_ambil):
    sipinru_app.app.config["TESTING"] = True
    client = sipinru_app.app.test_client()

    respon = client.get(URL)

    assert respon.status_code == 302                     # diarahkan ke halaman login
    assert "/login" in respon.headers["Location"]
    mock_ambil.assert_not_called()


@patch("app.ambil_laporan_fakultas")
def test_ekspor_negative_role_bukan_fakultas(mock_ambil, client_mahasiswa):
    respon = client_mahasiswa.get(URL)

    assert respon.status_code == 302                     # ditolak lalu diarahkan ke dashboard
    assert "/dashboard" in respon.headers["Location"]
    mock_ambil.assert_not_called()


# ---------------- EDGE CASE ----------------
@patch("app.ambil_laporan_fakultas")
def test_ekspor_edge_data_kosong_hanya_header(mock_ambil, client_fakultas):
    mock_ambil.return_value = []

    baris = baca_csv(client_fakultas.get(URL))

    assert len(baris) == 1
    assert baris[0][-1] == "Alasan Penolakan"


@patch("app.ambil_laporan_fakultas")
def test_ekspor_edge_ruangan_dan_catatan_kosong(mock_ambil, client_fakultas):
    mock_ambil.return_value = [booking_palsu(ruangan=None, catatan=None)]

    baris = baca_csv(client_fakultas.get(URL))

    assert baris[1][2] == "-"          # ruangan tidak ada -> tanda strip
    assert baris[1][7] == ""           # catatan kosong -> string kosong


@patch("app.ambil_laporan_fakultas")
def test_ekspor_edge_alasan_hanya_untuk_ditolak_fakultas(mock_ambil, client_fakultas):
    mock_ambil.return_value = [booking_palsu("approved", alasan="sisa alasan lama")]

    baris = baca_csv(client_fakultas.get(URL))

    assert baris[1][9] == ""           # yang disetujui tidak menampilkan alasan