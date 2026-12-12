document.addEventListener('DOMContentLoaded', function () {
    let currentForm = null;

    const reasonModal = document.getElementById('reasonModal');
    const confirmModal = document.getElementById('confirmModal');

    const reasonInput = document.getElementById('rejectionReason');
    const reasonDescription = document.getElementById('reasonDescription');

    const confirmTitle = document.getElementById('confirmTitle');
    const confirmDescription = document.getElementById('confirmDescription');
    const confirmReject = document.getElementById('confirmReject');

    const submitReason = document.getElementById('submitReason');
    const cancelReason = document.getElementById('cancelReason');
    const cancelConfirm = document.getElementById('cancelConfirm');

    // Tombol Setujui dan Tolak
    document.querySelectorAll('[data-act]').forEach(function (button) {
        button.addEventListener('click', function () {
            const form = button.closest('form');
            const action = button.dataset.act;

            if (!form) return;

            currentForm = form;

            const kegiatan = form.dataset.kegiatan || 'pengajuan ini';
            const pengaju = form.dataset.pengaju || 'pengaju';

            if (action === 'reject') {
                reasonInput.value = '';

                reasonDescription.textContent =
                    `Pengajuan "${kegiatan}" oleh ${pengaju} akan ditolak.`;

                reasonModal.hidden = false;
                reasonInput.focus();

            } else if (action === 'approve') {
                confirmTitle.textContent = 'Setujui pengajuan?';

                confirmDescription.textContent =
                    `Pengajuan "${kegiatan}" akan disetujui.`;

                confirmReject.textContent = 'Ya, lanjutkan';
                confirmReject.dataset.action = 'approve';

                confirmModal.hidden = false;
            }
        });
    });

    // Tombol lanjut setelah mengisi alasan penolakan
    submitReason.addEventListener('click', function () {
        const alasan = reasonInput.value.trim();

        if (!alasan) {
            alert('Alasan penolakan wajib diisi.');
            reasonInput.focus();
            return;
        }

        reasonModal.hidden = true;

        confirmTitle.textContent = 'Tolak pengajuan?';

        confirmDescription.textContent =
            'Pengajuan akan ditolak dan mahasiswa akan diberi tahu.';

        confirmReject.textContent = 'Ya, lanjutkan';
        confirmReject.dataset.action = 'reject';

        confirmModal.hidden = false;
    });

    // Konfirmasi tindakan
    confirmReject.addEventListener('click', function () {
        if (!currentForm) return;

        const action = confirmReject.dataset.action;

        const actionInput = currentForm.querySelector('[name="action"]');
        const alasanInput = currentForm.querySelector('[name="alasan"]');

        if (!actionInput || !alasanInput) {
            alert('Data form tidak ditemukan.');
            return;
        }

        actionInput.value = action;

        if (action === 'reject') {
            const alasan = reasonInput.value.trim();

            if (!alasan) {
                alert('Alasan penolakan wajib diisi.');
                confirmModal.hidden = true;
                reasonModal.hidden = false;
                reasonInput.focus();
                return;
            }

            alasanInput.value = alasan;
        } else {
            alasanInput.value = '';
        }

        currentForm.submit();
    });

    // Tombol batal
    cancelReason.addEventListener('click', function () {
        reasonModal.hidden = true;
        reasonInput.value = '';
        currentForm = null;
    });

    cancelConfirm.addEventListener('click', function () {
        confirmModal.hidden = true;
        currentForm = null;
    });

    // Klik area luar popup
    [reasonModal, confirmModal].forEach(function (modal) {
        modal.addEventListener('click', function (event) {
            if (event.target === modal) {
                modal.hidden = true;
                currentForm = null;
            }
        });
    });

    // Tombol Escape
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            reasonModal.hidden = true;
            confirmModal.hidden = true;
            currentForm = null;
        }
    });
});