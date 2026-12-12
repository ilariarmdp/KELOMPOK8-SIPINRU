from models import db, Booking


class ValidasiError(Exception):
    """Kesalahan pada proses validasi pengajuan."""


# Status pengajuan yang masih "memegang" ruangan pada waktunya.
# Pengajuan yang ditolak (rejected / rejected_fakultas) tidak dihitung.
STATUS_AKTIF = ('pending', 'approved_admin', 'approved')


def cari_bentrok(room_id, start, end, statuses=STATUS_AKTIF, abaikan_id=None):
    """Kembalikan pengajuan pertama yang bentrok pada ruangan dan waktu yang sama,
    atau None kalau tidak ada. Jam selesai = jam mulai berikutnya dianggap tidak bentrok."""
    q = Booking.query.filter(
        Booking.room_id == room_id,
        Booking.status.in_(statuses),
        Booking.start_time < end,
        Booking.end_time > start,
    )
    if abaikan_id:
        q = q.filter(Booking.id != abaikan_id)
    return q.first()


class ValidasiService:
    """Kelas induk: satu tahap validasi pengajuan."""
    STATUS_MASUK = None         # status yang boleh diproses tahap ini
    STATUS_SETUJU = None        # status hasil jika disetujui
    STATUS_TOLAK = None         # status hasil jika ditolak
    STATUS_CEK_BENTROK = ()     # status lain yang dicek bentrok saat menyetujui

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

        if aksi == 'approve':
            lain = cari_bentrok(booking.room_id, booking.start_time, booking.end_time,
                                self.STATUS_CEK_BENTROK, abaikan_id=booking.id)
            if lain:
                raise ValidasiError(
                    f"Tidak bisa disetujui: bentrok dengan pengajuan \"{lain.kegiatan}\" "
                    f"({lain.start_time.strftime('%d-%m-%Y %H:%M')} - {lain.end_time.strftime('%H:%M')}) "
                    f"di ruangan yang sama."
                )
            booking.set_status(self.STATUS_SETUJU)
        elif aksi == 'reject':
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
    STATUS_MASUK = 'pending'
    STATUS_SETUJU = 'approved_admin'
    STATUS_TOLAK = 'rejected'
    # Admin tidak boleh menyetujui kalau sudah ada yang disetujui admin / fakultas di slot yang sama
    STATUS_CEK_BENTROK = ('approved_admin', 'approved')


class FakultasValidasiService(ValidasiService):
    STATUS_MASUK = 'approved_admin'
    STATUS_SETUJU = 'approved'
    STATUS_TOLAK = 'rejected_fakultas'
    # Fakultas tidak boleh menyetujui kalau slot itu sudah resmi dipakai (approved)
    STATUS_CEK_BENTROK = ('approved',)