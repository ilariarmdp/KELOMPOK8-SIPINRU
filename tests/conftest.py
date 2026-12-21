"""Fixture bersama untuk test route app.py.

Database sungguhan (MySQL) diganti SQLite di memori SEBELUM app.py diimpor,
jadi test tidak menyentuh data asli. Template diganti tiruan sederhana, tetapi
context processor tetap dijalankan agar ikut teruji.
"""
from datetime import datetime, timedelta

import pytest
from sqlalchemy.pool import StaticPool

import config

# Harus dilakukan sebelum `import app` di mana pun.
config.Config.SQLALCHEMY_DATABASE_URI = "sqlite://"
config.Config.SQLALCHEMY_ENGINE_OPTIONS = {
    "poolclass": StaticPool,
    "connect_args": {"check_same_thread": False},
}

import app as sipinru_app            # noqa: E402
from models import Booking, Room, User, db   # noqa: E402


class Halaman:
    """Hasil render tiruan: menyimpan nama template dan context-nya."""

    def __init__(self, nama, ctx):
        self.nama, self.ctx = nama, ctx


@pytest.fixture
def flask_app(tmp_path, monkeypatch):
    app = sipinru_app.app
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False,
                      UPLOAD_FOLDER=str(tmp_path / "uploads"))
    (tmp_path / "uploads").mkdir()
    (tmp_path / "profil").mkdir()
    monkeypatch.setattr(sipinru_app, "PROFIL_FOLDER", str(tmp_path / "profil"))

    terakhir = {}

    def render_tiruan(nama, **ctx):
        app.update_template_context(ctx)          # jalankan context processor
        terakhir["halaman"] = Halaman(nama, ctx)
        return f"<html>{nama}</html>"

    monkeypatch.setattr(sipinru_app, "render_template", render_tiruan)
    app.terakhir = terakhir

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def halaman(flask_app):
    """Ambil context template yang terakhir dirender."""
    return lambda: flask_app.terakhir["halaman"]


# ---------------- pabrik data ----------------
def buat_user(username="mhs", role="user", password="rahasia123", **extra):
    u = User(username=username, email=f"{username}@unjani.ac.id", role=role, **extra)
    u.set_password(password)
    db.session.add(u)
    db.session.commit()
    return u


def buat_room(name="Aula", status="Bisa Dipakai", capacity=50):
    r = Room(name=name, capacity=capacity, description="Proyektor", status=status)
    db.session.add(r)
    db.session.commit()
    return r


def buat_booking(user, room, status="pending", mulai=None, durasi=2, **extra):
    mulai = mulai or datetime.now() + timedelta(days=3)
    data = dict(user_id=user.id, room_id=room.id, nama_pengaju=user.username,
                kegiatan="Rapat", start_time=mulai,
                end_time=mulai + timedelta(hours=durasi), status=status,
                is_read=False)
    data.update(extra)
    b = Booking(**data)
    db.session.add(b)
    db.session.commit()
    return b


def masuk(client, user):
    with client.session_transaction() as sesi:
        sesi["_user_id"] = str(user.id)
        sesi["_fresh"] = True


@pytest.fixture
def pabrik(flask_app):
    class P:
        user = staticmethod(buat_user)
        room = staticmethod(buat_room)
        booking = staticmethod(buat_booking)
        masuk = staticmethod(masuk)
    return P


@pytest.fixture
def admin(pabrik):
    return pabrik.user("admin", role="admin")


@pytest.fixture
def fakultas(pabrik):
    return pabrik.user("fakultas", role="fakultas")


@pytest.fixture
def mhs(pabrik):
    return pabrik.user("mhs", role="user")


@pytest.fixture
def ruang(pabrik):
    return pabrik.room("Aula")


@pytest.fixture
def flash(client):
    """Daftar pesan flash yang sedang menunggu di sesi."""
    def ambil():
        with client.session_transaction() as sesi:
            return [m for _, m in sesi.get("_flashes", [])]
    return ambil
