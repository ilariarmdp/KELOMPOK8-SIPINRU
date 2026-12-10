
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed

from wtforms import (
    StringField,
    SelectField,
    TextAreaField,
    SubmitField,
    IntegerField,
    PasswordField
)

from wtforms.validators import (
    DataRequired, Email, Length, ValidationError,
    Regexp, NumberRange
)
from wtforms.fields import DateTimeLocalField


# =========================
# AUTH
# =========================
class RegisterForm(FlaskForm):
    username = StringField(
        'Username',
        validators=[DataRequired(), Length(min=3)]
    )
    email = StringField(
        'Email',
        validators=[DataRequired(), Email()]
    )
    password = StringField(
        'Password',
        validators=[DataRequired(), Length(min=6)]
    )
    submit = SubmitField('Daftar')


class LoginForm(FlaskForm):
    email = StringField(
        'Email',
        validators=[DataRequired(), Email()]
    )
    password = StringField(
        'Password',
        validators=[DataRequired()]
    )
    submit = SubmitField('Login')


# =========================
# BOOKING
# =========================
ALLOWED_FILE_EXTENSIONS = ['jpg', 'png', 'pdf']


class BookingForm(FlaskForm):
    nama_pengaju = StringField(
        'Nama Pengaju',
        validators=[DataRequired()]
    )

    nim_nip = StringField(
        'NIM / NIP',
        validators=[
            DataRequired(),
            Regexp(r'^[0-9]+$', message='NIM/NIP harus berupa angka.')
        ]
    )

    no_telepon = StringField(
        'No Telepon',
        validators=[
            DataRequired(),
            Regexp(r'^[0-9]+$', message='Nomor telepon harus berupa angka.')
        ]
    )

    email = StringField(
        'Email',
        validators=[DataRequired(), Email()]
    )

    jenis_kelamin = SelectField(
        'Jenis Kelamin',
        choices=[
            ('Laki-laki', 'Laki-laki'),
            ('Perempuan', 'Perempuan')
        ],
        validators=[DataRequired()]
    )

    status_pengaju = SelectField(
        'Status Pengaju',
        choices=[
            ('Mahasiswa', 'Mahasiswa'),
            ('Dosen', 'Dosen'),
            ('Staff', 'Staff')
        ],
        validators=[DataRequired()]
    )

    ruangan = SelectField(
        'Ruangan',
        coerce=int,
        validators=[DataRequired()]
    )

    kegiatan = StringField(
        'Kegiatan',
        validators=[DataRequired()]
    )

    start_time = DateTimeLocalField(
        'Waktu Mulai',
        format='%Y-%m-%dT%H:%M',
        validators=[DataRequired()]
    )

    end_time = DateTimeLocalField(
        'Waktu Selesai',
        format='%Y-%m-%dT%H:%M',
        validators=[DataRequired()]
    )

    catatan = TextAreaField('Catatan Tambahan')

    surat_izin = FileField(
        'Surat Izin (Opsional)',
        validators=[FileAllowed(ALLOWED_FILE_EXTENSIONS)]
    )

    ktm = FileField(
        'Upload KTM',
        validators=[
            DataRequired(),
            FileAllowed(ALLOWED_FILE_EXTENSIONS)
        ]
    )

    submit = SubmitField('Ajukan Peminjaman')

    def validate_nim_nip(self, field):
        if self.status_pengaju.data == 'Mahasiswa':
            nim = (field.data or '').strip()

            if not nim.isdigit() or len(nim) != 10:
                raise ValidationError(
                    'NIM mahasiswa harus terdiri dari tepat 10 digit angka.'
                )


# =========================
# RUANGAN (ADMIN)
# =========================
class RuanganForm(FlaskForm):
    nama_ruangan = StringField(
        'Nama Ruangan',
        validators=[DataRequired()]
    )

    kapasitas = IntegerField(
        'Kapasitas',
        validators=[
            DataRequired(),
            NumberRange(
                min=1,
                message='Kapasitas harus berupa angka minimal 1.'
            )
        ]
    )

    fasilitas = TextAreaField(
        'Fasilitas',
        validators=[DataRequired()]
    )

    status = SelectField(
        'Status Ruangan',
        choices=[
            ('Bisa Dipakai', 'Bisa Dipakai'),
            ('Tidak Bisa Dipakai', 'Tidak Bisa Dipakai'),
            ('Sedang Diperbaiki', 'Sedang Diperbaiki')
        ],
        validators=[DataRequired()]
    )

    submit = SubmitField('Simpan')


# =========================
# USER (ADMIN)
# =========================
class AdminUserForm(FlaskForm):
    username = StringField(
        'Username',
        validators=[
            DataRequired(),
            Length(min=3, max=150)
        ]
    )

    email = StringField(
        'Email',
        validators=[
            DataRequired(),
            Email(),
            Length(max=150)
        ]
    )

    role = SelectField(
        'Role',
        choices=[
            ('user', 'Mahasiswa'),
            ('fakultas', 'Fakultas'),
            ('admin', 'Admin')
        ],
        validators=[DataRequired()]
    )

    nama_lengkap = StringField(
        'Nama Lengkap',
        validators=[Length(max=150)]
    )

    nim_nip = StringField(
        'NIM / NIP',
        validators=[Length(max=50)]
    )

    prodi = StringField(
        'Program Studi',
        validators=[Length(max=100)]
    )

    no_hp = StringField(
        'Nomor HP',
        validators=[Length(max=20)]
    )

    password = PasswordField(
        'Password',
        validators=[Length(max=128)]
    )
