import os
import re
from datetime import datetime
from functools import wraps

import click
from flask import Flask, render_template, redirect, url_for, flash, request, abort, send_from_directory
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_migrate import Migrate
from flask import jsonify   # tambahkan ke baris import flask yang sudah ada
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.utils import secure_filename

from config import Config
from forms import (
    RegisterForm,
    LoginForm,
    BookingForm,
    RuanganForm,
    AdminUserForm
)
from models import db, User, Room, Booking
from ruangan_service import RuanganService, RuanganError
from validasi_service import AdminValidasiService, FakultasValidasiService, ValidasiError, cari_bentrok


VALID_LOGIN_MODES = {"admin", "user", "fakultas"}
FLASH_SUCCESS = "success"
FLASH_DANGER = "danger"

#Inisialisasi Aplikasi
app = Flask(__name__)
app.config.from_object(Config)

#Inisialisasi Database & Migrate
db.init_app(app)
migrate = Migrate(app, db)
ruangan_service = RuanganService()
admin_validasi = AdminValidasiService()
fakultas_validasi = FakultasValidasiService()

# Konstanta Status Booking
STATUS_PENDING = 'pending'
STATUS_APPROVED = 'approved'
STATUS_REJECTED = 'rejected'

# Status yang memicu bulatan merah notifikasi di sisi user:
# disetujui admin DAN fakultas, atau ditolak (admin / fakultas).
STATUS_NOTIF_USER = ['approved', 'rejected', 'rejected_fakultas']

#Login Manager
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = "Silakan login terlebih dahulu untuk mengakses halaman ini."
login_manager.login_message_category = "warning"

#Folder Upload
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
PROFIL_FOLDER = os.path.join(UPLOAD_FOLDER, 'profil')
os.makedirs(PROFIL_FOLDER, exist_ok=True)
FOTO_EXT = {'jpg', 'jpeg', 'png', 'webp'}
FOTO_MAX = 1 * 1024 * 1024  # 1 MB

#Serializer Token Reset Password
serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])

def send_email_dummy(to_email: str, subject: str, body: str):
    """Simulasi pengiriman email (debug)."""
    print("=== EMAIL DEBUG ===")
    print("To:", to_email)
    print("Subject:", subject)
    print("Body:", body)
    print("===================")

#Fungsi Login Manager
@login_manager.user_loader
def load_user(user_id):
    # PERBAIKAN: Hindari Query.get() yang deprecated
    return db.session.get(User, int(user_id))

#Helper: Guard role
def role_required(role_name):
    """Gunakan @role_required('admin') untuk membatasi akses per role."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if getattr(current_user, "role", None) != role_name:
                abort(403)  # 403 Forbidden
            return fn(*args, **kwargs)
        return wrapper
    return deco

# Optional: agar UX lebih baik
@app.errorhandler(403)
def forbidden(_e):
    # [BARU] permintaan JSON (tambah/edit/hapus jadwal) dijawab JSON, bukan redirect HTML
    if request.is_json:
        return jsonify(ok=False, message="Anda tidak memiliki hak akses."), 403
    flash("Akses ditolak. Kamu tidak memiliki izin ke halaman tersebut.", "danger")
    return redirect(url_for('dashboard'))

# Halaman setelah login jangan disimpan di cache browser, supaya bulatan merah
# notifikasi selalu terbaru saat user menekan tombol Back atau pindah halaman.
@app.after_request
def no_cache_halaman_login(response):
    if current_user.is_authenticated and response.mimetype == 'text/html':
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
    return response

#Helper: daftar ruangan urut abjad (paham angka: "Lab 2" sebelum "Lab 10")
def kunci_abjad(room):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', room.name or '')]


def semua_ruangan():
    return sorted(Room.query.all(), key=kunci_abjad)


#Command Init DB
@app.cli.command("init-db")
def init_db():
    with app.app_context():
        db.create_all()

        # Admin default
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', email='admin@unjani.ac.id', role='admin')
            admin.set_password('admin123')
            db.session.add(admin)
            click.echo("Admin default dibuat (username: admin, password: admin123)")

        # Ruangan contoh
        if not Room.query.first():
            db.session.add(Room(name='Lab Komputer 1', description='Lab untuk studi komputer', capacity=30))
            db.session.add(Room(name='Ruang Studi 1', description='Ruang diskusi mahasiswa', capacity=20))
            click.echo("Ruangan contoh dibuat")

        db.session.commit()
        click.echo("Database berhasil diinisialisasi!")


@app.cli.command("create-fakultas")
def create_fakultas():
    if User.query.filter_by(username='fakultas').first():
        click.echo("Akun fakultas sudah ada.")
        return
    u = User(username='fakultas', email='fakultas@unjani.ac.id', role='fakultas')
    u.set_password('fakultas123')
    db.session.add(u)
    db.session.commit()
    click.echo("Akun fakultas dibuat (fakultas@unjani.ac.id / fakultas123)")


#ROUTES / RUTE WEB

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

#REGISTER
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash("Email sudah digunakan. Silakan gunakan email lain!", "warning")
            return redirect(url_for('register'))

        user = User(username=form.username.data, email=form.email.data, role='user')
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Akun berhasil dibuat! Silakan login.", "success")
        return redirect(url_for('login'))

    return render_template('register.html', form=form, title="Daftar Akun")

def redirect_to_dashboard():
    return redirect(url_for('dashboard'))


def authenticate_user(email, password):
    """Kembalikan user jika email dan password cocok, selain itu None."""
    user = User.query.filter_by(email=email).first()
    if user and user.check_password(password):
        return user
    return None

# LOGIN (support mode admin/user/fakultas untuk menampilkan form langsung)
@app.route('/login', defaults={'mode': None}, methods=['GET', 'POST'])
@app.route('/login/<mode>', methods=['GET', 'POST'])
def login(mode):
    if current_user.is_authenticated:
        return redirect_to_dashboard()

    login_mode = (mode or "").lower()
    is_valid_mode = login_mode in VALID_LOGIN_MODES

    form = LoginForm()
    if request.method == 'POST' and form.validate_on_submit():
        user = authenticate_user(form.email.data, form.password.data)
        if user and is_valid_mode and user.role != login_mode:
            flash(f"Akun ini bukan akun {login_mode}. Gunakan tombol login yang sesuai.", FLASH_DANGER)
        elif user:
            login_user(user)
            flash(f"Selamat datang, {user.username}!", FLASH_SUCCESS)
            return redirect_to_dashboard()
        else:
            flash('Email atau password salah. Mohon coba lagi', FLASH_DANGER)

    return render_template('login.html', form=form, title="Login", show_form=is_valid_mode, mode=login_mode)

#LOGOUT
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Kamu berhasil logout.', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        return render_template(
            'dashboard_admin.html',
            pending_count=Booking.query.filter_by(status='pending').count(),
            user_count=User.query.count(),
            room_count=Room.query.count(),
        )
    if current_user.role == 'fakultas':
        return render_template('dashboard_fakultas.html')
    rooms = Room.query.all()
    return render_template('dashboard_user.html', rooms=rooms)

#PEMINJAMAN RUANGAN (untuk user)
@app.route('/book', methods=['GET', 'POST'])
@login_required
def book_room():
    form = BookingForm()

    # UPDATE pilihan dropdown ruangan
    form.ruangan.choices = [(r.id, r.name) for r in semua_ruangan()]

    if form.validate_on_submit():
        # Pengajuan dengan waktu mulai yang sudah lewat tidak boleh disimpan.
        if form.start_time.data <= datetime.now():
            flash("Tanggal dan waktu sudah terlewat.", "danger")
            return render_template('book_room.html', form=form, title="Peminjaman Ruangan")

        # Waktu selesai harus setelah waktu mulai
        if form.end_time.data <= form.start_time.data:
            flash("Waktu selesai harus lebih akhir dari waktu mulai.", "danger")
            return render_template('book_room.html', form=form, title="Peminjaman Ruangan")

        # Ruangan tidak boleh bentrok dengan pengajuan lain yang masih aktif.
        # Pesan dikirim ke template sebagai popup X merah (_popup_bentrok.html).
        bentrok = cari_bentrok(form.ruangan.data, form.start_time.data, form.end_time.data)
        if bentrok:
            pesan = (
                f"Ruangan {bentrok.room.name} tidak bisa dipakai karena sedang dipakai pada "
                f"{bentrok.start_time.strftime('%d-%m-%Y')} pukul "
                f"{bentrok.start_time.strftime('%H:%M')} - {bentrok.end_time.strftime('%H:%M')}. "
                f"Silakan pilih jam atau ruangan lain."
            )
            return render_template('book_room.html', form=form, title="Peminjaman Ruangan",
                                   popup_bentrok=pesan)

        booking = Booking(
            user_id=current_user.id,
            room_id=form.ruangan.data,
            nama_pengaju=form.nama_pengaju.data,
            kegiatan=form.kegiatan.data,
            start_time=form.start_time.data,
            end_time=form.end_time.data,
            catatan=form.catatan.data,
            status='pending',
            is_read=False
        )


        # Upload surat izin (opsional)
        if form.surat_izin.data:
            file = form.surat_izin.data
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            filename = f"{timestamp}_{filename}"

            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            booking.surat_izin = filename

        # Upload KTM (WAJIB)
        if form.ktm.data:
            file = form.ktm.data
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            filename = f"{timestamp}_KTM_{filename}"

            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            booking.ktm = filename
        else:
            flash("Upload KTM wajib!", "danger")
            return redirect(request.url)

        # 🔴 INI YANG KRUSIAL
        db.session.add(booking)
        db.session.commit()

        flash('Peminjaman berhasil diajukan! Tunggu konfirmasi admin.', 'success')
        return redirect(url_for('notifications'))

    return render_template('book_room.html', form=form, title="Peminjaman Ruangan")

#NOTIFIKASI (khusus user)
@app.route('/notifications')
@login_required
def notifications():
    bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.start_time.desc()).all()

    # Tandai semua notifikasi sudah dibaca saat halaman dibuka,
    # supaya bulatan merah di lonceng hilang.
    Booking.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()

    return render_template('notifications.html', bookings=bookings, title="Notifikasi")

@app.route('/mark_as_read/<int:booking_id>')
@login_required
def mark_as_read(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking and booking.user_id == current_user.id:
        booking.is_read = True
        db.session.commit()
        flash("Notifikasi sudah ditandai sebagai dibaca.", "info")
    return redirect(url_for('notifications'))

# Jumlah notifikasi baru (disetujui admin DAN fakultas, atau ditolak; belum dibaca).
# Dipakai JavaScript untuk memperbarui bulatan merah tanpa reload halaman.
@app.route('/notifications/count')
@login_required
def notifications_count():
    if current_user.role in ('admin', 'fakultas'):
        return jsonify(count=0)
    n = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.is_read == False,
        Booking.status.in_(STATUS_NOTIF_USER)
    ).count()
    return jsonify(count=n)

#PANEL ADMIN / DATA PENGAJUAN
@app.route('/admin', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def admin():
    if request.method == 'POST':
        try:
            booking = admin_validasi.proses(
                request.form.get('booking_id', type=int),
                request.form.get('action'),
                request.form.get('alasan')
            )

            if request.form.get('action') == 'approve':
                flash(
                    'Validasi berhasil! Pengajuan berhasil disetujui.',
                    'success'
                )
            else:
                flash(
                    'Pengajuan berhasil ditolak.',
                    'success'
                )

        except ValidasiError as e:
            db.session.rollback()
            flash(str(e), 'danger')

        return redirect(url_for('admin'))

    bookings = Booking.query.order_by(
        Booking.start_time.desc()
    ).all()

    return render_template(
        'data_pengajuan.html',
        data=bookings,
        title="Validasi Data Pengajuan"
    )

#Alias URL khusus data pengajuan
@app.route('/data_pengajuan')
@login_required
@role_required('admin')
def data_pengajuan():
    return redirect(url_for('admin'))


# =========================
# DATA USER (KHUSUS ADMIN)
# =========================

@app.route('/data_user')
@login_required
@role_required('admin')
def data_user():
    users = User.query.order_by(User.username.asc()).all()

    return render_template(
        'data_user.html',
        users=users,
        csrf_form=AdminUserForm(),
        title='Data User'
    )


# =========================
# TAMBAH USER
# =========================

@app.route('/data_user/tambah', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def tambah_user():
    form = AdminUserForm()

    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        password = form.password.data or ''

        if User.query.filter_by(username=username).first():
            flash('Username sudah digunakan.', 'danger')

        elif User.query.filter_by(email=email).first():
            flash('Email sudah digunakan.', 'danger')

        elif len(password) < 6:
            flash('Password minimal 6 karakter.', 'danger')

        else:
            user = User(
                username=username,
                email=email,
                role=form.role.data,
                nama_lengkap=form.nama_lengkap.data.strip() or None,
                nim_nip=form.nim_nip.data.strip() or None,
                prodi=form.prodi.data.strip() or None,
                no_hp=form.no_hp.data.strip() or None
            )

            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            flash('User berhasil ditambahkan.', 'success')
            return redirect(url_for('data_user'))

    return render_template(
        'user_form.html',
        form=form,
        mode='tambah',
        title='Tambah User'
    )


# =========================
# EDIT USER
# =========================

@app.route('/data_user/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_user(id):
    user = User.query.get_or_404(id)
    form = AdminUserForm(obj=user)

    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()

        username_exists = User.query.filter(
            User.username == username,
            User.id != user.id
        ).first()

        email_exists = User.query.filter(
            User.email == email,
            User.id != user.id
        ).first()

        if username_exists:
            flash('Username sudah digunakan user lain.', 'danger')

        elif email_exists:
            flash('Email sudah digunakan user lain.', 'danger')

        else:
            password = form.password.data or ''

            if password and len(password) < 6:
                flash('Password minimal 6 karakter.', 'danger')

            else:
                user.username = username
                user.email = email
                user.role = form.role.data
                user.nama_lengkap = form.nama_lengkap.data.strip() or None
                user.nim_nip = form.nim_nip.data.strip() or None
                user.prodi = form.prodi.data.strip() or None
                user.no_hp = form.no_hp.data.strip() or None

                if password:
                    user.set_password(password)

                db.session.commit()

                flash('Data user berhasil diperbarui.', 'success')
                return redirect(url_for('data_user'))

    return render_template(
        'user_form.html',
        form=form,
        mode='edit',
        title='Edit User'
    )


# =========================
# HAPUS USER
# =========================

@app.route('/data_user/hapus/<int:id>', methods=['POST'])
@login_required
@role_required('admin')
def hapus_user(id):
    user = User.query.get_or_404(id)

    if user.id == current_user.id:
        flash('Anda tidak dapat menghapus akun sendiri.', 'danger')
        return redirect(url_for('data_user'))

    if user.role == 'admin':
        jumlah_admin = User.query.filter_by(role='admin').count()

        if jumlah_admin <= 1:
            flash('Admin terakhir tidak dapat dihapus.', 'danger')
            return redirect(url_for('data_user'))

    if user.bookings:
        flash(
            'User tidak dapat dihapus karena masih memiliki riwayat peminjaman.',
            'danger'
        )
        return redirect(url_for('data_user'))

    db.session.delete(user)
    db.session.commit()

    flash('User berhasil dihapus.', 'success')
    return redirect(url_for('data_user'))

#DATA & JADWAL RUANGAN
@app.route('/data-ruangan')
@login_required
def data_ruangan():
    if current_user.role != 'admin':
        flash("Akses ditolak. Halaman ini khusus admin.", "danger")
        return redirect(url_for('dashboard'))
    
    rooms = semua_ruangan()
    return render_template('data_ruangan.html', rooms=rooms)

#STATUS RUANGAN "SEDANG DIPAKAI"
def ruangan_sedang_dipakai():
    """{room_id: booking} untuk peminjaman yang sudah disetujui dan sedang berlangsung sekarang."""
    sekarang = datetime.now()
    aktif = Booking.query.filter(
        Booking.status == 'approved',
        Booking.start_time <= sekarang,
        Booking.end_time >= sekarang
    ).all()
    return {b.room_id: b for b in aktif}


#DATA RUANGAN (untuk user, read only)
@app.route('/ruangan-user')
@login_required
def ruangan_user():
    rooms = semua_ruangan()
    return render_template('ruangan_user.html', rooms=rooms, title="Data Ruangan",
                           dipakai=ruangan_sedang_dipakai())


@app.route('/ruangan-user/status')
@login_required
def ruangan_user_status():
    return jsonify({
        str(room_id): {'sampai': b.end_time.strftime('%H:%M'), 'kegiatan': b.kegiatan}
        for room_id, b in ruangan_sedang_dipakai().items()
    })

@app.route('/laporan_peminjaman')
@login_required
@role_required('admin')
def laporan_peminjaman():
    bookings = Booking.query.order_by(Booking.start_time.desc()).all()
    return render_template('laporan_peminjaman.html', bookings=bookings, title="Laporan Peminjaman")

#NOTIFIKASI NAVBAR
@app.context_processor
def inject_notifications():
    # Admin & fakultas: tidak perlu notifikasi user
    if current_user.is_authenticated and getattr(current_user, "role", "") not in ('admin', 'fakultas'):
        # Bulatan merah di lonceng untuk pengajuan yang sudah disetujui admin DAN
        # fakultas (status 'approved') atau ditolak (admin / fakultas), dan belum dibaca.
        notifications = Booking.query.filter(
            Booking.user_id == current_user.id,
            Booking.is_read == False,
            Booking.status.in_(STATUS_NOTIF_USER)
        ).order_by(Booking.start_time.desc()).all()
        return dict(nav_notifications=notifications)
    return dict(nav_notifications=[])

#DATA RINGKASAN & BADGE (khusus fakultas)
@app.context_processor
def inject_fakultas_counts():
    if current_user.is_authenticated and getattr(current_user, "role", "") == 'fakultas':
        pending = Booking.query.filter_by(status='approved_admin').count()
        approved = Booking.query.filter_by(status='approved').count()
        rejected = Booking.query.filter_by(status='rejected_fakultas').count()
        return dict(pending_count=pending, notif_count=pending,
                    approved_count=approved, rejected_count=rejected)
    return {}

@app.context_processor
def inject_admin_pending():
    # jumlah pengajuan menunggu, tersedia di semua template untuk admin
    if current_user.is_authenticated and current_user.role == 'admin':
        return {'admin_pending': Booking.query.filter_by(status='pending').count()}
    return {}

@app.route('/admin/notifikasi')
@login_required
@role_required('admin')
def admin_notifikasi():
    bookings = Booking.query.order_by(Booking.id.desc()).all()
    return render_template('admin_notifikasi.html', bookings=bookings, title='Notifikasi')

@app.route('/admin/notifikasi/count')
@login_required
@role_required('admin')
def admin_notifikasi_count():
    return jsonify(pending=Booking.query.filter_by(status='pending').count())

#FORGOT PASSWORD
@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        user = User.query.filter_by(email=email).first()

        if user:
            token = serializer.dumps({'uid': user.id})
            reset_url = url_for('reset_password', token=token, _external=True)
            subject = "Reset Password SIPINRU"
            body = f"Halo,\n\nKlik tautan berikut untuk mengatur ulang password (berlaku 30 menit):\n{reset_url}\n\nAbaikan jika kamu tidak meminta reset."
            send_email_dummy(email, subject, body)

        flash('Jika email terdaftar, tautan reset sudah dikirim.', 'info')
        return redirect(url_for('login'))

    return render_template('forgot_password.html', title='Lupa Password')

#RESET PASSWORD
@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        data = serializer.loads(token, max_age=1800)
        uid = data.get('uid')
    except SignatureExpired:
        flash('Tautan reset kadaluarsa. Silakan minta ulang.', 'warning')
        return redirect(url_for('forgot_password'))
    except BadSignature:
        flash('Tautan reset tidak valid.', 'danger')
        return redirect(url_for('forgot_password'))

    user = db.session.get(User, uid)
    if not user:
        flash('Pengguna tidak ditemukan.', 'danger')
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        pwd1 = request.form.get('password') or ''
        pwd2 = request.form.get('password_confirm') or ''
        if len(pwd1) < 6:
            flash('Password minimal 6 karakter.', 'warning')
            return redirect(request.url)
        if pwd1 != pwd2:
            flash('Konfirmasi password tidak cocok.', 'warning')
            return redirect(request.url)

        user.set_password(pwd1)
        db.session.commit()
        flash('Password berhasil diubah. Silakan login.', 'success')
        return redirect(url_for('login'))

    return render_template('reset_password.html', title='Atur Ulang Password')

@app.route('/jadwal')
@login_required
def jadwal():
    # [BARU] admin selalu diarahkan ke halaman jadwal admin (ada tambah/edit/hapus)
    if current_user.role == 'admin':
        return redirect(url_for('jadwal_admin'))
    jadwal = (
        Booking.query
        .filter(Booking.status == 'approved')
        .order_by(Booking.start_time.asc())
        .all()
    )

    return render_template(
        'jadwal.html',
        jadwal=jadwal
    )

# =========================
# JADWAL RUANGAN (ADMIN)
# [DIUBAH] sekarang merender jadwal_admin.html dan mengirim daftar ruangan aktif
# =========================
@app.route('/admin/jadwal')
@login_required
@role_required('admin')
def jadwal_admin():
    jadwal = (
        Booking.query
        .filter_by(status='approved')
        .order_by(Booking.start_time.asc())
        .all()
    )

    # Mengambil semua ruangan yang statusnya bisa dipakai
    rooms = [
        r for r in semua_ruangan()
        if r.status == 'Bisa Dipakai'
    ]

    return render_template(
        'jadwal_admin.html',
        jadwal=jadwal,
        rooms=rooms,
        title='Jadwal Ruangan'
    )


# [BARU] ---- TAMBAH / EDIT / HAPUS JADWAL (admin) ----
def _baca_form_jadwal(data):
    """Validasi input form jadwal. Return (nilai, pesan_error)."""
    kegiatan = (data.get('kegiatan') or '').strip()
    host = (data.get('nama_pengaju') or '').strip()
    tanggal = (data.get('tanggal') or '').strip()
    mulai = (data.get('mulai') or '').strip()
    selesai = (data.get('selesai') or '').strip()
    room_id = data.get('room_id')

    if not (room_id and kegiatan and host and tanggal and mulai and selesai):
        return None, 'Harap isi semua field wajib'
    try:
        start = datetime.strptime(f'{tanggal} {mulai}', '%Y-%m-%d %H:%M')
        end = datetime.strptime(f'{tanggal} {selesai}', '%Y-%m-%d %H:%M')
        room = db.session.get(Room, int(room_id))
    except (ValueError, TypeError):
        return None, 'Format tanggal, jam, atau ruangan tidak valid'
    if not room:
        return None, 'Ruangan tidak ditemukan'
    if room.status != 'Bisa Dipakai':
        return None, 'Ruangan sedang tidak bisa dipakai'
    if start >= end:
        return None, 'Jam mulai harus lebih awal dari jam selesai'
    return dict(room=room, kegiatan=kegiatan[:150], host=host[:150],
                start=start, end=end), None


def _jadwal_bentrok(room_id, start, end, abaikan_id=None):
    q = Booking.query.filter(Booking.room_id == room_id,
                             Booking.status == 'approved',
                             Booking.start_time < end,
                             Booking.end_time > start)
    if abaikan_id:
        q = q.filter(Booking.id != abaikan_id)
    return q.first() is not None


@app.route('/admin/jadwal/tambah', methods=['POST'])
@login_required
@role_required('admin')
def jadwal_tambah():
    v, err = _baca_form_jadwal(request.get_json(silent=True) or {})
    if err:
        return jsonify(ok=False, message=err), 400
    if _jadwal_bentrok(v['room'].id, v['start'], v['end']):
        return jsonify(ok=False, message='Jadwal bentrok dengan jadwal yang sudah ada'), 409
    db.session.add(Booking(user_id=current_user.id, room_id=v['room'].id,
                           nama_pengaju=v['host'], kegiatan=v['kegiatan'],
                           start_time=v['start'], end_time=v['end'],
                           status='approved', is_read=True))
    db.session.commit()
    return jsonify(ok=True, message='Jadwal berhasil ditambahkan')


@app.route('/admin/jadwal/<int:jid>/edit', methods=['POST'])
@login_required
@role_required('admin')
def jadwal_edit(jid):
    b = db.session.get(Booking, jid)
    if not b or b.status != 'approved':
        return jsonify(ok=False, message='Jadwal tidak ditemukan'), 404
    v, err = _baca_form_jadwal(request.get_json(silent=True) or {})
    if err:
        return jsonify(ok=False, message=err), 400
    if _jadwal_bentrok(v['room'].id, v['start'], v['end'], abaikan_id=jid):
        return jsonify(ok=False, message='Jadwal bentrok dengan jadwal yang sudah ada'), 409
    b.room_id, b.kegiatan, b.nama_pengaju = v['room'].id, v['kegiatan'], v['host']
    b.start_time, b.end_time = v['start'], v['end']
    db.session.commit()
    return jsonify(ok=True, message='Jadwal berhasil diperbarui')


@app.route('/admin/jadwal/<int:jid>/hapus', methods=['POST'])
@login_required
@role_required('admin')
def jadwal_hapus(jid):
    b = db.session.get(Booking, jid)
    if not b or b.status != 'approved':
        return jsonify(ok=False, message='Jadwal tidak ditemukan'), 404
    if b.start_time <= datetime.now() <= b.end_time:   # sedang berlangsung = peminjaman aktif
        return jsonify(ok=False,
                       message='Jadwal tidak dapat dihapus karena terkait peminjaman aktif'), 409
    db.session.delete(b)
    db.session.commit()
    return jsonify(ok=True, message='Jadwal berhasil dihapus')


# =========================
# LAPORAN PEMINJAMAN
# =========================
@app.route('/admin/laporan')
@login_required
@role_required('admin')
def laporan_admin():
    # Mengambil seluruh peminjaman yang sudah disetujui
    query = Booking.query.filter_by(status='approved')

    # Mengambil pilihan bulan dan tahun dari dropdown
    bulan = request.args.get('bulan', '')
    tahun = request.args.get('tahun', '')

    # Menyediakan pilihan 5 tahun terakhir, termasuk tahun sekarang.
    # Pilihan tahun tetap muncul meskipun belum ada data peminjaman pada tahun tersebut.
    tahun_sekarang = datetime.now().year
    tahun_opsi = [
        tahun_sekarang - i
        for i in range(5)
    ]

    # Filter berdasarkan bulan dan tahun
    if bulan and tahun:
        try:
            bulan_int = int(bulan)
            tahun_int = int(tahun)

            awal = datetime(tahun_int, bulan_int, 1)

            if bulan_int == 12:
                akhir = datetime(tahun_int + 1, 1, 1)
            else:
                akhir = datetime(tahun_int, bulan_int + 1, 1)

            query = query.filter(
                Booking.start_time >= awal,
                Booking.start_time < akhir
            )

        except ValueError:
            bulan = ''
            tahun = ''

    bookings = query.order_by(
        Booking.start_time.desc()
    ).all()

    return render_template(
        'laporan_peminjaman.html',
        bookings=bookings,
        bulan=bulan,
        tahun=tahun,
        tahun_opsi=tahun_opsi,
        title="Laporan Peminjaman"
    )

@app.route('/hapus-ruangan/<int:id>', methods=['POST'])
@login_required
@role_required('admin')
def hapus_ruangan(id):
    room = Room.query.get_or_404(id)

    if room.bookings:
        flash('Ruangan tidak bisa dihapus karena masih memiliki data peminjaman.', 'danger')
        return redirect(url_for('data_ruangan'))

    db.session.delete(room)
    db.session.commit()
    flash('Ruangan berhasil dihapus', 'success')
    return redirect(url_for('data_ruangan'))

@app.route('/admin/ruangan/tambah', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def tambah_ruangan():
    form = RuanganForm()

    if form.validate_on_submit():
        try:
            ruangan_service.tambah_ruangan(
                nama=form.nama_ruangan.data,
                kapasitas=form.kapasitas.data,
                fasilitas=form.fasilitas.data,
                status=form.status.data
            )
            flash('Ruangan berhasil ditambahkan', 'success')
            return redirect(url_for('data_ruangan'))
        except RuanganError as e:
            flash(str(e), 'danger')

    return render_template('ruangan_edit.html', form=form, title="Tambah Ruangan")

# =========================
# EDIT RUANGAN
# =========================

@app.route('/admin/ruangan/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_ruangan(id):
    room = Room.query.get_or_404(id)

    form = RuanganForm()

    # Mengisi form dengan data ruangan yang sudah tersimpan
    if request.method == 'GET':
        form.nama_ruangan.data = room.name
        form.kapasitas.data = room.capacity
        form.fasilitas.data = room.description
        form.status.data = room.status

    if form.validate_on_submit():
        room.name = form.nama_ruangan.data
        room.capacity = form.kapasitas.data
        room.description = form.fasilitas.data
        room.status = form.status.data

        db.session.commit()

        flash('Data ruangan berhasil diperbarui.', 'success')
        return redirect(url_for('data_ruangan'))

    return render_template(
        'ruangan_edit.html',
        form=form,
        title='Edit Ruangan'
    )

# =========================
# FAKULTAS
# =========================
@app.route('/fakultas/validasi', methods=['GET', 'POST'])
@login_required
@role_required('fakultas')
def fakultas_validasi_page():
    if request.method == 'POST':
        try:
            fakultas_validasi.proses(request.form.get('booking_id', type=int),
                                     request.form.get('action'),
                                     request.form.get('alasan'))
            flash("Validasi berhasil disimpan.", "success")
        except ValidasiError as e:
            db.session.rollback()
            flash(str(e), 'danger')
        return redirect(url_for('fakultas_validasi_page'))

    return render_template('validasi_fakultas.html',
                           data=fakultas_validasi.antrean(),
                           title="Validasi Fakultas")


@app.route('/fakultas/notifikasi')
@login_required
@role_required('fakultas')
def fakultas_notifikasi():
    bookings = (Booking.query
                .filter(Booking.status.in_(['approved_admin', 'approved', 'rejected_fakultas']))
                .order_by(Booking.start_time.desc())
                .all())
    return render_template('notifications_fakultas.html',
                           bookings=bookings, title="Notifikasi Fakultas")

# =========================
# BERKAS (KTM & SURAT IZIN): buka / unduh
# =========================
@app.route('/berkas/<path:filename>')
@login_required
def berkas(filename):
    safe_name = secure_filename(filename)
    booking = Booking.query.filter(
        (Booking.ktm == safe_name) | (Booking.surat_izin == safe_name)
    ).first_or_404()

    # admin & fakultas boleh semua; mahasiswa hanya berkas miliknya
    if current_user.role not in ('admin', 'fakultas') and booking.user_id != current_user.id:
        abort(403)

    unduh = request.args.get('download') == '1'
    return send_from_directory(app.config['UPLOAD_FOLDER'], safe_name, as_attachment=unduh)


# =========================
# PROFIL (semua role)
# =========================
def hitung_ringkasan(user):
    """Tiga angka ringkas di kartu profil, berbeda tiap role."""
    if user.role == 'admin':
        return [
            ('Perlu divalidasi', Booking.query.filter_by(status='pending').count()),
            ('Diteruskan ke fakultas', Booking.query.filter(
                Booking.status.in_(['approved_admin', 'approved', 'rejected_fakultas'])).count()),
            ('Ditolak', Booking.query.filter_by(status='rejected').count()),
        ]
    if user.role == 'fakultas':
        return [
            ('Menunggu validasi', Booking.query.filter_by(status='approved_admin').count()),
            ('Disetujui', Booking.query.filter_by(status='approved').count()),
            ('Ditolak', Booking.query.filter_by(status='rejected_fakultas').count()),
        ]
    mine = Booking.query.filter_by(user_id=user.id)
    return [
        ('Total pengajuan', mine.count()),
        ('Disetujui', mine.filter_by(status='approved').count()),
        ('Sedang diproses', mine.filter(Booking.status.in_(['pending', 'approved_admin'])).count()),
    ]


def hapus_file_foto(user):
    if user.foto:
        lama = os.path.join(PROFIL_FOLDER, user.foto)
        if os.path.isfile(lama):
            os.remove(lama)


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = db.session.get(User, current_user.id)

    if request.method == 'POST':
        aksi = request.form.get('aksi')

        if aksi == 'data':
            nama = (request.form.get('nama_lengkap') or '').strip()
            hp = (request.form.get('no_hp') or '').strip()
            if not nama:
                flash('Nama lengkap wajib diisi.', 'danger')
            elif hp and not re.fullmatch(r'[0-9+\-\s]{8,20}', hp):
                flash('Nomor HP tidak valid.', 'danger')
            else:
                user.nama_lengkap = nama[:150]
                user.nim_nip = (request.form.get('nim_nip') or '').strip()[:50] or None
                user.prodi = (request.form.get('prodi') or '').strip()[:100] or None
                user.no_hp = hp or None
                db.session.commit()
                flash('Profil berhasil diperbarui.', 'success')
            return redirect(url_for('profile'))

        if aksi == 'foto':
            file = request.files.get('foto')
            if not file or not file.filename:
                flash('Pilih file foto terlebih dahulu.', 'danger')
            else:
                ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
                file.seek(0, os.SEEK_END)
                ukuran = file.tell()
                file.seek(0)
                if ext not in FOTO_EXT:
                    flash('Format foto harus JPG, PNG, atau WEBP.', 'danger')
                elif ukuran > FOTO_MAX:
                    flash('Ukuran foto maksimal 1 MB.', 'danger')
                else:
                    nama_file = f"u{user.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.{ext}"
                    file.save(os.path.join(PROFIL_FOLDER, nama_file))
                    hapus_file_foto(user)
                    user.foto = nama_file
                    db.session.commit()
                    flash('Foto profil berhasil diperbarui.', 'success')
            return redirect(url_for('profile'))

        if aksi == 'hapus_foto':
            hapus_file_foto(user)
            user.foto = None
            db.session.commit()
            flash('Foto profil dihapus.', 'info')
            return redirect(url_for('profile'))

    return render_template('profile.html', user=user,
                           ringkasan=hitung_ringkasan(user), title="Profil Saya")

# =========================
# LAPORAN PEMINJAMAN (FAKULTAS)
# =========================
NAMA_BULAN = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
              'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']


def label_bulan(ym):
    try:
        tahun, bln = ym.split('-')
        return f"{NAMA_BULAN[int(bln) - 1]} {tahun}"
    except (ValueError, IndexError):
        return ym


def ambil_laporan_fakultas(bulan='', status='all'):
    """Pengajuan yang sudah diputuskan fakultas, bisa difilter bulan & status."""
    statuses = [status] if status in ('approved', 'rejected_fakultas') else ['approved', 'rejected_fakultas']
    q = Booking.query.filter(Booking.status.in_(statuses))
    if bulan:
        try:
            tahun, bln = [int(x) for x in bulan.split('-')]
            awal = datetime(tahun, bln, 1)
            akhir = datetime(tahun + 1, 1, 1) if bln == 12 else datetime(tahun, bln + 1, 1)
            q = q.filter(Booking.start_time >= awal, Booking.start_time < akhir)
        except ValueError:
            pass
    return q.order_by(Booking.start_time.desc()).all()


@app.route('/fakultas/laporan')
@login_required
@role_required('fakultas')
def fakultas_laporan():

    status = request.args.get('status', 'all')

    if status not in ('approved', 'rejected_fakultas'):
        status = 'all'

    # Pilihan bulan
    bulan = request.args.get('bulan', '')

    # Pilihan tahun: 2026 sampai 2022
    tahun = request.args.get('tahun', '')

    tahun_opsi = list(range(2026, 2021, -1))

    # Validasi bulan
    if bulan:
        try:
            bulan_int = int(bulan)
            if bulan_int < 1 or bulan_int > 12:
                bulan = ''
        except ValueError:
            bulan = ''

    # Validasi tahun
    if tahun:
        try:
            tahun_int = int(tahun)
            if tahun_int not in tahun_opsi:
                tahun = ''
        except ValueError:
            tahun = ''

    # Mengambil data laporan
    query = Booking.query.filter(
        Booking.status.in_(['approved', 'rejected_fakultas'])
    )

    # Filter bulan dan tahun
    if bulan and tahun:
        bulan_int = int(bulan)
        tahun_int = int(tahun)

        awal = datetime(tahun_int, bulan_int, 1)

        if bulan_int == 12:
            akhir = datetime(tahun_int + 1, 1, 1)
        else:
            akhir = datetime(tahun_int, bulan_int + 1, 1)

        query = query.filter(
            Booking.start_time >= awal,
            Booking.start_time < akhir
        )

    elif tahun:
        tahun_int = int(tahun)

        awal = datetime(tahun_int, 1, 1)
        akhir = datetime(tahun_int + 1, 1, 1)

        query = query.filter(
            Booking.start_time >= awal,
            Booking.start_time < akhir
        )

    elif bulan:
        query = query.filter(
            db.extract('month', Booking.start_time) == int(bulan)
        )

    semua_data = query.order_by(
        Booking.start_time.desc()
    ).all()

    # Filter status
    data = [
        b for b in semua_data
        if status == 'all' or b.status == status
    ]

    # Ringkasan
    total = len(semua_data)

    n_ok = sum(
        1 for b in semua_data
        if b.status == 'approved'
    )

    stat = {
        'total': total,
        'ok': n_ok,
        'no': total - n_ok,
        'rate': round(n_ok * 100 / total) if total else 0
    }

    # Label periode
    nama_bulan = NAMA_BULAN[int(bulan) - 1] if bulan else ''

    if bulan and tahun:
        periode = f"{nama_bulan} {tahun}"
    elif tahun:
        periode = tahun
    elif bulan:
        periode = nama_bulan
    else:
        periode = 'Semua periode'

    return render_template(
        'laporan_fakultas.html',
        data=data,
        stat=stat,
        status=status,
        bulan=bulan,
        tahun=tahun,
        tahun_opsi=tahun_opsi,
        periode=periode,
        dicetak=datetime.now().strftime('%d-%m-%Y %H:%M'),
        title="Laporan Peminjaman"
    )


@app.route('/fakultas/laporan/export')
@login_required
@role_required('fakultas')
def fakultas_laporan_export():
    import csv, io
    from flask import Response

    data = ambil_laporan_fakultas(request.args.get('bulan', ''), request.args.get('status', 'all'))
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    w.writerow(['No', 'Nama Pengaju', 'Ruangan', 'Kegiatan', 'Tanggal',
                'Jam Mulai', 'Jam Selesai', 'Catatan', 'Status', 'Alasan Penolakan'])
    for i, b in enumerate(data, 1):
        catatan = getattr(b, 'catatan', None) or getattr(b, 'notes', None) or ''
        alasan = (b.alasan_penolakan or '') if b.status == 'rejected_fakultas' else ''
        w.writerow([i, b.nama_pengaju, b.room.name if b.room else '-', b.kegiatan,
                    b.start_time.strftime('%d-%m-%Y'), b.start_time.strftime('%H:%M'),
                    b.end_time.strftime('%H:%M'), catatan,
                    'Disetujui' if b.status == 'approved' else 'Ditolak Fakultas',
                    alasan])

        data = ambil_laporan_fakultas(
        request.args.get('bulan', ''),
        request.args.get('status', 'all')
    )

    if not data:
        flash('Tidak ada data yang harus dicetak.', 'warning')
        return redirect(url_for(
            'fakultas_laporan',
            bulan=request.args.get('bulan', ''),
            status=request.args.get('status', 'all')
        ))

    nama = f"laporan_peminjaman_{datetime.now().strftime('%Y%m%d')}.csv"
    return Response('\ufeff' + buf.getvalue(), mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename={nama}'})




# RUN APP
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)