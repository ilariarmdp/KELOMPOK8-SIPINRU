"""Cabang validasi_service yang tersentuh lewat database sungguhan (SQLite sementara)."""
from datetime import datetime, timedelta

import pytest

from models import db
from validasi_service import AdminValidasiService, FakultasValidasiService, ValidasiError


def test_proses_pengajuan_yang_bukan_tahap_ini_ditolak(pabrik, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved")

    with pytest.raises(ValidasiError, match="tidak berada pada tahap"):
        AdminValidasiService().proses(b.id, "approve")


def test_setujui_pengajuan_bentrok_dengan_yang_sudah_disetujui(pabrik, mhs, ruang):
    mulai = datetime.now() + timedelta(days=2)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=mulai, kegiatan="Kuliah")
    baru = pabrik.booking(mhs, ruang, status="pending", mulai=mulai + timedelta(minutes=30))

    with pytest.raises(ValidasiError, match="Tidak bisa disetujui: bentrok dengan pengajuan \"Kuliah\""):
        AdminValidasiService().proses(baru.id, "approve")

    db.session.refresh(baru)
    assert baru.status == "pending"


def test_aksi_tidak_dikenal(pabrik, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved_admin")

    with pytest.raises(ValidasiError, match="Aksi tidak dikenal: hapus"):
        FakultasValidasiService().proses(b.id, "hapus")


def test_pengajuan_selesai_tepat_saat_yang_lain_mulai_tidak_bentrok(pabrik, mhs, ruang):
    mulai = datetime.now() + timedelta(days=2)
    pabrik.booking(mhs, ruang, status="approved_admin", mulai=mulai, durasi=2)
    sesudahnya = pabrik.booking(mhs, ruang, status="pending", mulai=mulai + timedelta(hours=2))

    AdminValidasiService().proses(sesudahnya.id, "approve")

    db.session.refresh(sesudahnya)
    assert sesudahnya.status == "approved_admin"
