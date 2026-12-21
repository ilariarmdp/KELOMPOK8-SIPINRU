"""Test route app.py: panel admin (validasi, user, ruangan, jadwal, laporan)."""
from datetime import datetime, timedelta
from types import SimpleNamespace

import app as sipinru_app
from models import Booking, Room, User, db


def lokasi(respon):
    return respon.headers["Location"].split("?")[0].replace("http://localhost", "")


# =====================================================
# Validasi pengajuan oleh admin
# =====================================================
def test_admin_get_menampilkan_semua_pengajuan(client, pabrik, admin, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin")

    assert halaman().nama == "data_pengajuan.html"
    assert len(halaman().ctx["data"]) == 1


def test_admin_menyetujui_pengajuan(client, pabrik, admin, mhs, ruang, flash):
    b = pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    respon = client.post("/admin", data={"booking_id": b.id, "action": "approve"})

    assert lokasi(respon) == "/admin"
    db.session.refresh(b)
    assert b.status == "approved_admin"
    assert "Validasi berhasil! Pengajuan berhasil disetujui." in flash()


def test_admin_menolak_pengajuan_dengan_alasan(client, pabrik, admin, mhs, ruang, flash):
    b = pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.post("/admin", data={"booking_id": b.id, "action": "reject", "alasan": "Bentrok"})

    db.session.refresh(b)
    assert (b.status, b.alasan_penolakan) == ("rejected", "Bentrok")
    assert "Pengajuan berhasil ditolak." in flash()


def test_admin_menolak_tanpa_alasan_gagal(client, pabrik, admin, mhs, ruang, flash):
    b = pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.post("/admin", data={"booking_id": b.id, "action": "reject", "alasan": " "})

    db.session.refresh(b)
    assert b.status == "pending"
    assert "Alasan penolakan wajib diisi" in flash()


def test_data_pengajuan_dialihkan_ke_admin(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert lokasi(client.get("/data_pengajuan")) == "/admin"


def test_notifikasi_admin(client, pabrik, admin, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin/notifikasi")

    assert halaman().nama == "admin_notifikasi.html"
    assert len(halaman().ctx["bookings"]) == 1


def test_notifikasi_admin_hitung_pending(client, pabrik, admin, mhs, ruang):
    jam = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="pending", mulai=jam)
    pabrik.booking(mhs, ruang, status="approved", mulai=jam + timedelta(days=1))
    pabrik.masuk(client, admin)

    assert client.get("/admin/notifikasi/count").get_json() == {"pending": 1}


# =====================================================
# Data user
# =====================================================
def form_user(**ubah):
    data = {"username": "baru", "email": "Baru@Unjani.ac.id", "role": "user",
            "nama_lengkap": "  Budi Santoso ", "nim_nip": "", "prodi": "",
            "no_hp": "", "password": "abcdef"}
    data.update(ubah)
    return data


def test_data_user_urut_username(client, pabrik, admin, halaman):
    pabrik.user("zaki")
    pabrik.masuk(client, admin)

    client.get("/data_user")

    assert [u.username for u in halaman().ctx["users"]] == ["admin", "zaki"]
    assert halaman().ctx["csrf_form"] is not None


def test_tambah_user_get(client, pabrik, admin, halaman):
    pabrik.masuk(client, admin)

    client.get("/data_user/tambah")

    assert halaman().nama == "user_form.html"
    assert halaman().ctx["mode"] == "tambah"


def test_tambah_user_sukses(client, pabrik, admin, flash):
    pabrik.masuk(client, admin)

    respon = client.post("/data_user/tambah", data=form_user())

    assert lokasi(respon) == "/data_user"
    u = User.query.filter_by(username="baru").one()
    assert u.email == "baru@unjani.ac.id"                    # huruf kecil semua
    assert u.nama_lengkap == "Budi Santoso"
    assert (u.nim_nip, u.prodi, u.no_hp) == (None, None, None)
    assert u.check_password("abcdef")
    assert "User berhasil ditambahkan." in flash()


def test_tambah_user_username_sudah_dipakai(client, pabrik, admin, flash, halaman):
    pabrik.masuk(client, admin)

    client.post("/data_user/tambah", data=form_user(username="admin"))

    assert "Username sudah digunakan." in flash()
    assert halaman().nama == "user_form.html"


def test_tambah_user_email_sudah_dipakai(client, pabrik, admin, flash):
    pabrik.masuk(client, admin)

    client.post("/data_user/tambah", data=form_user(email=admin.email))

    assert "Email sudah digunakan." in flash()


def test_tambah_user_password_terlalu_pendek(client, pabrik, admin, flash):
    pabrik.masuk(client, admin)

    client.post("/data_user/tambah", data=form_user(password="abc"))

    assert "Password minimal 6 karakter." in flash()
    assert User.query.count() == 1


def test_tambah_user_form_tidak_valid(client, pabrik, admin, halaman):
    pabrik.masuk(client, admin)

    client.post("/data_user/tambah", data=form_user(username="ab"))

    assert halaman().nama == "user_form.html"
    assert User.query.count() == 1


def test_edit_user_get_dan_404(client, pabrik, admin, mhs, halaman):
    pabrik.masuk(client, admin)

    assert client.get(f"/data_user/edit/{mhs.id}").status_code == 200
    assert halaman().ctx["mode"] == "edit"
    assert client.get("/data_user/edit/9999").status_code == 404


def test_edit_user_sukses_ganti_data_dan_password(client, pabrik, admin, mhs, flash):
    pabrik.masuk(client, admin)

    respon = client.post(f"/data_user/edit/{mhs.id}", data=form_user(
        username="mhsbaru", email="mhsbaru@unjani.ac.id", role="fakultas",
        nama_lengkap="Nama Baru", nim_nip="123", prodi="TI", no_hp="0812",
        password="passbaru1"))

    assert lokasi(respon) == "/data_user"
    db.session.refresh(mhs)
    assert (mhs.username, mhs.role, mhs.prodi) == ("mhsbaru", "fakultas", "TI")
    assert mhs.check_password("passbaru1")
    assert "Data user berhasil diperbarui." in flash()


def test_edit_user_tanpa_password_tidak_mengubah_password(client, pabrik, admin, mhs):
    pabrik.masuk(client, admin)

    client.post(f"/data_user/edit/{mhs.id}", data=form_user(
        username="mhs", email=mhs.email, password=""))

    db.session.refresh(mhs)
    assert mhs.check_password("rahasia123")


def test_edit_user_username_milik_user_lain(client, pabrik, admin, mhs, flash):
    pabrik.masuk(client, admin)

    client.post(f"/data_user/edit/{mhs.id}", data=form_user(username="admin", email=mhs.email))

    assert "Username sudah digunakan user lain." in flash()


def test_edit_user_email_milik_user_lain(client, pabrik, admin, mhs, flash):
    pabrik.masuk(client, admin)

    client.post(f"/data_user/edit/{mhs.id}", data=form_user(username="mhs", email=admin.email))

    assert "Email sudah digunakan user lain." in flash()


def test_edit_user_password_baru_terlalu_pendek(client, pabrik, admin, mhs, flash):
    pabrik.masuk(client, admin)

    client.post(f"/data_user/edit/{mhs.id}", data=form_user(
        username="mhs", email=mhs.email, password="abc"))

    assert "Password minimal 6 karakter." in flash()


def test_hapus_user_sukses(client, pabrik, admin, mhs, flash):
    pabrik.masuk(client, admin)

    respon = client.post(f"/data_user/hapus/{mhs.id}")

    assert lokasi(respon) == "/data_user"
    assert User.query.filter_by(id=mhs.id).first() is None
    assert "User berhasil dihapus." in flash()


def test_hapus_user_diri_sendiri_ditolak(client, pabrik, admin, flash):
    pabrik.masuk(client, admin)

    client.post(f"/data_user/hapus/{admin.id}")

    assert "Anda tidak dapat menghapus akun sendiri." in flash()
    assert User.query.count() == 1


def test_hapus_user_yang_punya_riwayat_peminjaman_ditolak(client, pabrik, admin, mhs, ruang, flash):
    pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.post(f"/data_user/hapus/{mhs.id}")

    assert any("masih memiliki riwayat peminjaman" in m for m in flash())
    assert User.query.filter_by(id=mhs.id).count() == 1


def test_hapus_admin_lain_saat_masih_ada_admin_selain_dia(client, pabrik, admin, flash):
    admin_lain = pabrik.user("admin2", role="admin")
    pabrik.masuk(client, admin)

    client.post(f"/data_user/hapus/{admin_lain.id}")

    assert "User berhasil dihapus." in flash()


def test_hapus_admin_terakhir_ditolak(client, pabrik, flash, monkeypatch):
    """Pengaman: penghapus bukan admin di database, jadi admin yang dihapus adalah satu-satunya."""
    satu_satunya = pabrik.user("admin", role="admin")
    pelaksana = pabrik.user("pelaksana", role="fakultas")
    pabrik.masuk(client, pelaksana)
    palsu = SimpleNamespace(id=pelaksana.id, role="admin", is_authenticated=True)
    monkeypatch.setattr(sipinru_app, "current_user", palsu)

    client.post(f"/data_user/hapus/{satu_satunya.id}")

    assert "Admin terakhir tidak dapat dihapus." in flash()
    assert User.query.filter_by(id=satu_satunya.id).count() == 1


def test_hapus_user_404(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert client.post("/data_user/hapus/9999").status_code == 404


# =====================================================
# Data ruangan
# =====================================================
def test_data_ruangan_admin_urut_abjad_paham_angka(client, pabrik, admin, halaman):
    for nama in ("Lab 10", "Lab 2", "Aula"):
        pabrik.room(nama)
    pabrik.masuk(client, admin)

    client.get("/data-ruangan")

    assert [r.name for r in halaman().ctx["rooms"]] == ["Aula", "Lab 2", "Lab 10"]


def test_data_ruangan_bukan_admin_ditolak(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    respon = client.get("/data-ruangan")

    assert lokasi(respon) == "/dashboard"
    assert "Akses ditolak. Halaman ini khusus admin." in flash()


def test_hapus_ruangan_sukses(client, pabrik, admin, ruang, flash):
    pabrik.masuk(client, admin)

    respon = client.post(f"/hapus-ruangan/{ruang.id}")

    assert lokasi(respon) == "/data-ruangan"
    assert Room.query.count() == 0
    assert "Ruangan berhasil dihapus" in flash()


def test_hapus_ruangan_yang_punya_peminjaman_ditolak(client, pabrik, admin, mhs, ruang, flash):
    pabrik.booking(mhs, ruang)
    pabrik.masuk(client, admin)

    client.post(f"/hapus-ruangan/{ruang.id}")

    assert any("masih memiliki data peminjaman" in m for m in flash())
    assert Room.query.count() == 1


def test_hapus_ruangan_404(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert client.post("/hapus-ruangan/9999").status_code == 404


def form_ruangan(**ubah):
    data = {"nama_ruangan": "Aula Baru", "kapasitas": "30", "fasilitas": "AC, Proyektor",
            "status": "Bisa Dipakai"}
    data.update(ubah)
    return data


def test_tambah_ruangan_get(client, pabrik, admin, halaman):
    pabrik.masuk(client, admin)

    client.get("/admin/ruangan/tambah")

    assert halaman().nama == "ruangan_edit.html"
    assert halaman().ctx["title"] == "Tambah Ruangan"


def test_tambah_ruangan_sukses(client, pabrik, admin, flash):
    pabrik.masuk(client, admin)

    respon = client.post("/admin/ruangan/tambah", data=form_ruangan())

    assert lokasi(respon) == "/data-ruangan"
    assert Room.query.one().name == "Aula Baru"
    assert "Ruangan berhasil ditambahkan" in flash()


def test_tambah_ruangan_melanggar_aturan_kapasitas_lab(client, pabrik, admin, flash, halaman):
    pabrik.masuk(client, admin)

    client.post("/admin/ruangan/tambah", data=form_ruangan(nama_ruangan="Lab Jaringan", kapasitas="50"))

    assert any("Kapasitas maksimal" in m for m in flash())
    assert halaman().nama == "ruangan_edit.html"
    assert Room.query.count() == 0


def test_tambah_ruangan_form_tidak_valid(client, pabrik, admin, halaman):
    pabrik.masuk(client, admin)

    client.post("/admin/ruangan/tambah", data=form_ruangan(kapasitas="0"))

    assert halaman().nama == "ruangan_edit.html"
    assert Room.query.count() == 0


def test_edit_ruangan_get_mengisi_form_dengan_data_lama(client, pabrik, admin, ruang, halaman):
    pabrik.masuk(client, admin)

    client.get(f"/admin/ruangan/edit/{ruang.id}")

    form = halaman().ctx["form"]
    assert (form.nama_ruangan.data, form.kapasitas.data) == ("Aula", 50)
    assert form.status.data == "Bisa Dipakai"


def test_edit_ruangan_sukses(client, pabrik, admin, ruang, flash):
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/ruangan/edit/{ruang.id}", data=form_ruangan(
        nama_ruangan="Aula Utama", status="Sedang Diperbaiki"))

    assert lokasi(respon) == "/data-ruangan"
    db.session.refresh(ruang)
    assert (ruang.name, ruang.status, ruang.capacity) == ("Aula Utama", "Sedang Diperbaiki", 30)
    assert "Data ruangan berhasil diperbarui." in flash()


def test_edit_ruangan_form_tidak_valid_tidak_menyimpan(client, pabrik, admin, ruang, halaman):
    pabrik.masuk(client, admin)

    client.post(f"/admin/ruangan/edit/{ruang.id}", data=form_ruangan(kapasitas="0"))

    assert halaman().nama == "ruangan_edit.html"
    db.session.refresh(ruang)
    assert ruang.name == "Aula"


def test_edit_ruangan_404(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert client.get("/admin/ruangan/edit/9999").status_code == 404


# =====================================================
# Jadwal ruangan (admin)
# =====================================================
HARI = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")


def payload(ruang, **ubah):
    data = {"room_id": ruang.id, "kegiatan": "Kuliah Dasar", "nama_pengaju": "Dr. Ani",
            "tanggal": HARI, "mulai": "08:00", "selesai": "10:00"}
    data.update(ubah)
    return data


def jam(tanggal, hhmm):
    return datetime.strptime(f"{tanggal} {hhmm}", "%Y-%m-%d %H:%M")


def test_jadwal_admin_dialihkan_ke_halaman_admin(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert lokasi(client.get("/jadwal")) == "/admin/jadwal"


def test_jadwal_mahasiswa_hanya_melihat_yang_disetujui(client, pabrik, mhs, ruang, halaman):
    jadwal = datetime.now() + timedelta(days=1)
    pabrik.booking(mhs, ruang, status="approved", mulai=jadwal)
    pabrik.booking(mhs, ruang, status="pending", mulai=jadwal + timedelta(days=1))
    pabrik.masuk(client, mhs)

    client.get("/jadwal")

    assert halaman().nama == "jadwal.html"
    assert len(halaman().ctx["jadwal"]) == 1


def test_jadwal_admin_hanya_memuat_ruangan_yang_bisa_dipakai(client, pabrik, admin, ruang, halaman):
    pabrik.room("Gudang", status="Tidak Bisa Dipakai")
    pabrik.masuk(client, admin)

    client.get("/admin/jadwal")

    assert halaman().nama == "jadwal_admin.html"
    assert [r.name for r in halaman().ctx["rooms"]] == ["Aula"]


def test_jadwal_tambah_sukses(client, pabrik, admin, ruang):
    pabrik.masuk(client, admin)

    respon = client.post("/admin/jadwal/tambah", json=payload(ruang))

    assert respon.get_json() == {"ok": True, "message": "Jadwal berhasil ditambahkan"}
    b = Booking.query.one()
    assert (b.status, b.is_read, b.user_id) == ("approved", True, admin.id)
    assert b.start_time == jam(HARI, "08:00")


def test_jadwal_tambah_field_kosong_400(client, pabrik, admin, ruang):
    pabrik.masuk(client, admin)

    respon = client.post("/admin/jadwal/tambah", json=payload(ruang, kegiatan=""))

    assert respon.status_code == 400
    assert respon.get_json()["message"] == "Harap isi semua field wajib"


def test_jadwal_tambah_tanpa_body_json_400(client, pabrik, admin):
    pabrik.masuk(client, admin)

    assert client.post("/admin/jadwal/tambah").status_code == 400


def test_jadwal_tambah_bentrok_409(client, pabrik, admin, mhs, ruang):
    pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "09:00"))
    pabrik.masuk(client, admin)

    respon = client.post("/admin/jadwal/tambah", json=payload(ruang))

    assert respon.status_code == 409
    assert "bentrok" in respon.get_json()["message"]


def test_jadwal_tambah_pengajuan_belum_disetujui_tidak_dianggap_bentrok(client, pabrik, admin, mhs, ruang):
    pabrik.booking(mhs, ruang, status="pending", mulai=jam(HARI, "09:00"))
    pabrik.masuk(client, admin)

    assert client.post("/admin/jadwal/tambah", json=payload(ruang)).get_json()["ok"] is True


def test_jadwal_edit_sukses(client, pabrik, admin, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "08:00"))
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/jadwal/{b.id}/edit",
                         json=payload(ruang, kegiatan="Praktikum", mulai="08:30", selesai="10:30"))

    assert respon.get_json() == {"ok": True, "message": "Jadwal berhasil diperbarui"}
    db.session.refresh(b)
    assert b.kegiatan == "Praktikum"
    assert b.start_time == jam(HARI, "08:30")


def test_jadwal_edit_tidak_ditemukan_atau_belum_disetujui_404(client, pabrik, admin, mhs, ruang):
    belum = pabrik.booking(mhs, ruang, status="pending")
    pabrik.masuk(client, admin)

    assert client.post("/admin/jadwal/9999/edit", json=payload(ruang)).status_code == 404
    assert client.post(f"/admin/jadwal/{belum.id}/edit", json=payload(ruang)).status_code == 404


def test_jadwal_edit_data_salah_400(client, pabrik, admin, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "08:00"))
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/jadwal/{b.id}/edit", json=payload(ruang, mulai="11:00", selesai="10:00"))

    assert respon.status_code == 400


def test_jadwal_edit_bentrok_dengan_jadwal_lain_409(client, pabrik, admin, mhs, ruang):
    pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "08:00"))
    kedua = pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "13:00"))
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/jadwal/{kedua.id}/edit", json=payload(ruang, mulai="09:00", selesai="11:00"))

    assert respon.status_code == 409


def test_jadwal_hapus_sukses(client, pabrik, admin, mhs, ruang):
    b = pabrik.booking(mhs, ruang, status="approved", mulai=jam(HARI, "08:00"))
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/jadwal/{b.id}/hapus")

    assert respon.get_json() == {"ok": True, "message": "Jadwal berhasil dihapus"}
    assert Booking.query.count() == 0


def test_jadwal_hapus_tidak_ditemukan_404(client, pabrik, admin, mhs, ruang):
    belum = pabrik.booking(mhs, ruang, status="pending")
    pabrik.masuk(client, admin)

    assert client.post("/admin/jadwal/9999/hapus").status_code == 404
    assert client.post(f"/admin/jadwal/{belum.id}/hapus").status_code == 404


def test_jadwal_hapus_yang_sedang_berlangsung_409(client, pabrik, admin, mhs, ruang):
    sedang = pabrik.booking(mhs, ruang, status="approved",
                            mulai=datetime.now() - timedelta(minutes=30), durasi=2)
    pabrik.masuk(client, admin)

    respon = client.post(f"/admin/jadwal/{sedang.id}/hapus")

    assert respon.status_code == 409
    assert Booking.query.count() == 1


# =====================================================
# Laporan peminjaman (admin)
# =====================================================
def siapkan_laporan(pabrik, mhs, ruang):
    pabrik.booking(mhs, ruang, status="approved", mulai=datetime(2026, 12, 15, 9, 0))
    pabrik.booking(mhs, ruang, status="approved", mulai=datetime(2026, 11, 3, 9, 0))
    pabrik.booking(mhs, ruang, status="pending", mulai=datetime(2026, 12, 20, 9, 0))


def test_laporan_peminjaman_memuat_semua_pengajuan(client, pabrik, admin, mhs, ruang, halaman):
    siapkan_laporan(pabrik, mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/laporan_peminjaman")

    assert halaman().nama == "laporan_peminjaman.html"
    assert len(halaman().ctx["bookings"]) == 3


def test_laporan_admin_tanpa_filter_hanya_yang_disetujui(client, pabrik, admin, mhs, ruang, halaman):
    siapkan_laporan(pabrik, mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin/laporan")

    ctx = halaman().ctx
    assert len(ctx["bookings"]) == 2
    assert ctx["tahun_opsi"] == [datetime.now().year - i for i in range(5)]


def test_laporan_admin_filter_desember(client, pabrik, admin, mhs, ruang, halaman):
    siapkan_laporan(pabrik, mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin/laporan?bulan=12&tahun=2026")

    assert [b.start_time.month for b in halaman().ctx["bookings"]] == [12]


def test_laporan_admin_filter_bulan_biasa(client, pabrik, admin, mhs, ruang, halaman):
    siapkan_laporan(pabrik, mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin/laporan?bulan=11&tahun=2026")

    assert [b.start_time.month for b in halaman().ctx["bookings"]] == [11]


def test_laporan_admin_filter_tidak_valid_diabaikan(client, pabrik, admin, mhs, ruang, halaman):
    siapkan_laporan(pabrik, mhs, ruang)
    pabrik.masuk(client, admin)

    client.get("/admin/laporan?bulan=13&tahun=2026")

    assert len(halaman().ctx["bookings"]) == 2
    assert (halaman().ctx["bulan"], halaman().ctx["tahun"]) == ("", "")
