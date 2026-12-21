"""Test route app.py: perintah CLI, autentikasi, dashboard, guard role, lupa/reset password."""
from itsdangerous import SignatureExpired

import app as sipinru_app
from models import Room, User, db


def lokasi(respon):
    """Path tujuan redirect (tanpa host dan query)."""
    return respon.headers["Location"].split("?")[0].replace("http://localhost", "")


# =====================================================
# Perintah CLI
# =====================================================
def test_cli_init_db_membuat_admin_dan_ruangan_contoh(flask_app):
    hasil = flask_app.test_cli_runner().invoke(args=["init-db"])

    assert "Database berhasil diinisialisasi" in hasil.output
    assert User.query.filter_by(username="admin", role="admin").count() == 1
    assert Room.query.count() == 2


def test_cli_init_db_dijalankan_dua_kali_tidak_menggandakan_data(flask_app):
    runner = flask_app.test_cli_runner()
    runner.invoke(args=["init-db"])

    runner.invoke(args=["init-db"])

    assert User.query.filter_by(username="admin").count() == 1
    assert Room.query.count() == 2


def test_cli_create_fakultas_lalu_ulang(flask_app):
    runner = flask_app.test_cli_runner()

    pertama = runner.invoke(args=["create-fakultas"])
    kedua = runner.invoke(args=["create-fakultas"])

    assert "Akun fakultas dibuat" in pertama.output
    assert "sudah ada" in kedua.output
    assert User.query.filter_by(role="fakultas").count() == 1


# =====================================================
# Home dan header cache
# =====================================================
def test_home_belum_login_ke_halaman_login(client):
    assert lokasi(client.get("/")) == "/login"


def test_home_sudah_login_ke_dashboard(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert lokasi(client.get("/")) == "/dashboard"


def test_halaman_setelah_login_tidak_disimpan_di_cache(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    respon = client.get("/dashboard")

    assert "no-store" in respon.headers["Cache-Control"]
    assert respon.headers["Pragma"] == "no-cache"


def test_halaman_login_boleh_di_cache_saat_belum_login(client):
    assert "no-store" not in client.get("/login").headers.get("Cache-Control", "")


# =====================================================
# Register
# =====================================================
def test_register_get_menampilkan_form(client, halaman):
    assert client.get("/register").status_code == 200
    assert halaman().nama == "register.html"


def test_register_sukses_membuat_user_biasa(client, flash):
    respon = client.post("/register", data={
        "username": "baru", "email": "baru@unjani.ac.id", "password": "abcdef"})

    assert lokasi(respon) == "/login"
    assert User.query.filter_by(email="baru@unjani.ac.id").one().role == "user"
    assert "Akun berhasil dibuat! Silakan login." in flash()


def test_register_email_sudah_dipakai(client, flash, mhs):
    respon = client.post("/register", data={
        "username": "lain", "email": mhs.email, "password": "abcdef"})

    assert lokasi(respon) == "/register"
    assert User.query.count() == 1
    assert any("Email sudah digunakan" in m for m in flash())


def test_register_data_tidak_valid_menampilkan_form_lagi(client, halaman):
    client.post("/register", data={"username": "ab", "email": "x", "password": "1"})

    assert halaman().nama == "register.html"
    assert User.query.count() == 0


def test_register_saat_sudah_login_ke_dashboard(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert lokasi(client.get("/register")) == "/dashboard"


# =====================================================
# Login dan logout
# =====================================================
def test_login_get_tanpa_mode_form_disembunyikan(client, halaman):
    client.get("/login")

    assert halaman().ctx["show_form"] is False
    assert halaman().ctx["mode"] == ""


def test_login_get_dengan_mode_valid_menampilkan_form(client, halaman):
    client.get("/login/Admin")

    assert halaman().ctx["show_form"] is True
    assert halaman().ctx["mode"] == "admin"


def test_login_sukses_tanpa_mode(client, flash, mhs):
    respon = client.post("/login", data={"email": mhs.email, "password": "rahasia123"})

    assert lokasi(respon) == "/dashboard"
    assert any("Selamat datang, mhs" in m for m in flash())


def test_login_sukses_dengan_mode_yang_sesuai(client, admin):
    respon = client.post("/login/admin", data={"email": admin.email, "password": "rahasia123"})

    assert lokasi(respon) == "/dashboard"


def test_login_role_tidak_sesuai_mode(client, halaman, flash, mhs):
    respon = client.post("/login/admin", data={"email": mhs.email, "password": "rahasia123"})

    assert respon.status_code == 200
    assert halaman().nama == "login.html"
    assert any("bukan akun admin" in m for m in flash())


def test_login_password_salah(client, flash, mhs):
    client.post("/login", data={"email": mhs.email, "password": "salah"})

    assert any("Email atau password salah" in m for m in flash())


def test_login_form_kosong_tidak_diproses(client, halaman, flash):
    client.post("/login", data={"email": "", "password": ""})

    assert halaman().nama == "login.html"
    assert flash() == []


def test_login_saat_sudah_login_ke_dashboard(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    assert lokasi(client.get("/login")) == "/dashboard"


def test_logout(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    respon = client.get("/logout")

    assert lokasi(respon) == "/login"
    assert "Kamu berhasil logout." in flash()
    assert lokasi(client.get("/dashboard")) == "/login"      # sesi sudah hilang


# =====================================================
# Dashboard per role
# =====================================================
def test_dashboard_admin_memuat_angka_ringkasan(client, pabrik, admin, mhs, ruang, halaman):
    pabrik.booking(mhs, ruang, status="pending")
    pabrik.masuk(client, admin)

    client.get("/dashboard")

    assert halaman().nama == "dashboard_admin.html"
    assert halaman().ctx["pending_count"] == 1
    assert halaman().ctx["user_count"] == 2
    assert halaman().ctx["room_count"] == 1


def test_dashboard_fakultas(client, pabrik, fakultas, halaman):
    pabrik.masuk(client, fakultas)

    client.get("/dashboard")

    assert halaman().nama == "dashboard_fakultas.html"


def test_dashboard_mahasiswa_memuat_daftar_ruangan(client, pabrik, mhs, ruang, halaman):
    pabrik.masuk(client, mhs)

    client.get("/dashboard")

    assert halaman().nama == "dashboard_user.html"
    assert [r.name for r in halaman().ctx["rooms"]] == ["Aula"]


# =====================================================
# Guard role dan handler 403
# =====================================================
def test_halaman_admin_bagi_mahasiswa_dialihkan_dengan_pesan(client, pabrik, mhs, flash):
    pabrik.masuk(client, mhs)

    respon = client.get("/admin")

    assert lokasi(respon) == "/dashboard"
    assert any("Akses ditolak" in m for m in flash())


def test_permintaan_json_ditolak_dengan_json_403(client, pabrik, mhs):
    pabrik.masuk(client, mhs)

    respon = client.post("/admin/jadwal/tambah", json={})

    assert respon.status_code == 403
    assert respon.get_json() == {"ok": False, "message": "Anda tidak memiliki hak akses."}


def test_role_required_tanpa_login_mengarah_ke_login(flask_app):
    @sipinru_app.role_required("admin")
    def rahasia():
        return "isi"

    with flask_app.test_request_context("/apa-saja"):
        respon = rahasia()

    assert respon.status_code == 302
    assert "/login" in respon.headers["Location"]


def test_halaman_butuh_login_dialihkan_ke_login(client):
    respon = client.get("/notifications")

    assert lokasi(respon) == "/login"


# =====================================================
# Lupa dan reset password
# =====================================================
def test_forgot_password_get(client, halaman):
    client.get("/forgot-password")

    assert halaman().nama == "forgot_password.html"


def test_forgot_password_email_terdaftar_mencetak_email_debug(client, mhs, flash, capsys):
    respon = client.post("/forgot-password", data={"email": f"  {mhs.email.upper()} "})

    assert lokasi(respon) == "/login"
    keluar = capsys.readouterr().out
    assert "EMAIL DEBUG" in keluar and "/reset-password/" in keluar
    assert "Jika email terdaftar, tautan reset sudah dikirim." in flash()


def test_forgot_password_email_tidak_terdaftar_tidak_kirim_email(client, flash, capsys):
    respon = client.post("/forgot-password", data={"email": "tidakada@unjani.ac.id"})

    assert lokasi(respon) == "/login"
    assert "EMAIL DEBUG" not in capsys.readouterr().out
    assert "Jika email terdaftar, tautan reset sudah dikirim." in flash()


def token_untuk(user_id):
    return sipinru_app.serializer.dumps({"uid": user_id})


def test_reset_password_get_dengan_token_valid(client, mhs, halaman):
    respon = client.get(f"/reset-password/{token_untuk(mhs.id)}")

    assert respon.status_code == 200
    assert halaman().nama == "reset_password.html"


def test_reset_password_token_rusak(client, flash):
    respon = client.get("/reset-password/tokenngawur")

    assert lokasi(respon) == "/forgot-password"
    assert "Tautan reset tidak valid." in flash()


def test_reset_password_token_kadaluarsa(client, mhs, flash, monkeypatch):
    def kadaluarsa(*a, **k):
        raise SignatureExpired("habis")

    monkeypatch.setattr(sipinru_app.serializer, "loads", kadaluarsa)

    respon = client.get(f"/reset-password/{token_untuk(mhs.id)}")

    assert lokasi(respon) == "/forgot-password"
    assert any("kadaluarsa" in m for m in flash())


def test_reset_password_user_sudah_tidak_ada(client, flash):
    respon = client.get(f"/reset-password/{token_untuk(9999)}")

    assert lokasi(respon) == "/forgot-password"
    assert "Pengguna tidak ditemukan." in flash()


def test_reset_password_terlalu_pendek(client, mhs, flash):
    url = f"/reset-password/{token_untuk(mhs.id)}"

    respon = client.post(url, data={"password": "123", "password_confirm": "123"})

    assert respon.status_code == 302
    assert "Password minimal 6 karakter." in flash()
    assert mhs.check_password("rahasia123")


def test_reset_password_konfirmasi_tidak_cocok(client, mhs, flash):
    url = f"/reset-password/{token_untuk(mhs.id)}"

    client.post(url, data={"password": "baru123", "password_confirm": "beda123"})

    assert "Konfirmasi password tidak cocok." in flash()
    assert mhs.check_password("rahasia123")


def test_reset_password_sukses(client, mhs, flash):
    url = f"/reset-password/{token_untuk(mhs.id)}"

    respon = client.post(url, data={"password": "baru123", "password_confirm": "baru123"})

    assert lokasi(respon) == "/login"
    db.session.refresh(mhs)
    assert mhs.check_password("baru123")
    assert "Password berhasil diubah. Silakan login." in flash()
