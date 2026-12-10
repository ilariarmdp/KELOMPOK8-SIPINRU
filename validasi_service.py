from models import db, Booking

# Status pengajuan
STATUS_PENDING = 'pending'
STATUS_APPROVED_ADMIN = 'approved_admin'
STATUS_APPROVED = 'approved'
STATUS_REJECTED = 'rejected'
STATUS_REJECTED_FAKULTAS = 'rejected_fakultas'

# Aksi dari form validasi
AKSI_SETUJU = 'approve'
AKSI_TOLAK = 'reject'


class ValidasiError(Exception):
    """Kesalahan pada proses validasi pengajuan."""


class ValidasiService:
    """Kelas induk: satu tahap validasi pengajuan."""
    STATUS_MASUK = None    # status yang boleh diproses tahap ini
    STATUS_SETUJU = None   # status hasil jika disetujui
    STATUS_TOLAK = None    # status hasil jika ditolak

    def antrean(self):
        return (Booking.query
                .filter_by(status=self.STATUS_MASUK)
                .order_by(Booking.start_time.asc())
                .all())

    def proses(self, booking_id, aksi, alasan=None):
        booking = db.session.get(Booking, booking_id) if booking_id else None
        if not booking:
            raise ValidasiError("Pengajuan tidak ditemukan.")
        if booking.status != self.STATUS_MASUK:
            raise ValidasiError("Pengajuan ini tidak berada pada tahap validasi Anda.")

        if aksi == AKSI_SETUJU:
            booking.set_status(self.STATUS_SETUJU)
        elif aksi == AKSI_TOLAK:
            alasan = (alasan or '').strip()
            if not alasan:
                raise ValidasiError("Alasan penolakan wajib diisi")
            booking.set_status(self.STATUS_TOLAK)
            booking.alasan_penolakan = alasan
        else:
            raise ValidasiError(f"Aksi tidak dikenal: {aksi}")

        booking.is_read = False  # memicu notifikasi ke mahasiswa
        db.session.commit()
        return booking


class AdminValidasiService(ValidasiService):
    STATUS_MASUK = STATUS_PENDING
    STATUS_SETUJU = STATUS_APPROVED_ADMIN
    STATUS_TOLAK = STATUS_REJECTED


class FakultasValidasiService(ValidasiService):
    STATUS_MASUK = STATUS_APPROVED_ADMIN
    STATUS_SETUJU = STATUS_APPROVED
    STATUS_TOLAK = STATUS_REJECTED_FAKULTAS