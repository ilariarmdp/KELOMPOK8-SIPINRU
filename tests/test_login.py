"""Unit test: login (authenticate_user di app.py).

Query ke tabel user diganti mock, tapi objek User-nya asli
supaya pengecekan hash password tetap benar-benar dijalankan.
"""
from unittest.mock import patch

import pytest

import app as sipinru_app
from models import User


@pytest.fixture
def user_asli():
    user = User(username="cia", email="cia@unjani.ac.id", role="user")
    user.set_password("Rahasia123")
    return user


def atur_query(mock_user_cls, hasil):
    """Atur supaya User.query.filter_by(...).first() mengembalikan `hasil`."""
    mock_user_cls.query.filter_by.return_value.first.return_value = hasil


# ---------------- POSITIVE ----------------
@patch("app.User")
def test_login_positive(mock_user_cls, user_asli):
    atur_query(mock_user_cls, user_asli)

    hasil = sipinru_app.authenticate_user("cia@unjani.ac.id", "Rahasia123")

    assert hasil is user_asli
    mock_user_cls.query.filter_by.assert_called_once_with(email="cia@unjani.ac.id")


# ---------------- NEGATIVE ----------------
@patch("app.User")
def test_login_negative_password_salah(mock_user_cls, user_asli):
    atur_query(mock_user_cls, user_asli)

    assert sipinru_app.authenticate_user("cia@unjani.ac.id", "salah") is None


@patch("app.User")
def test_login_negative_email_tidak_terdaftar(mock_user_cls):
    atur_query(mock_user_cls, None)

    assert sipinru_app.authenticate_user("tidakada@unjani.ac.id", "Rahasia123") is None


# ---------------- EDGE CASE ----------------
@patch("app.User")
def test_login_edge_password_kosong(mock_user_cls, user_asli):
    atur_query(mock_user_cls, user_asli)

    assert sipinru_app.authenticate_user("cia@unjani.ac.id", "") is None


@patch("app.User")
def test_login_edge_password_beda_huruf_besar_kecil(mock_user_cls, user_asli):
    atur_query(mock_user_cls, user_asli)

    assert sipinru_app.authenticate_user("cia@unjani.ac.id", "rahasia123") is None


@patch("app.User")
def test_login_edge_email_kosong(mock_user_cls):
    atur_query(mock_user_cls, None)

    assert sipinru_app.authenticate_user("", "Rahasia123") is None