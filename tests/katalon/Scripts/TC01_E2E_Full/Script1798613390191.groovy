import static com.kms.katalon.core.testobject.ObjectRepository.findTestObject
import com.kms.katalon.core.webui.keyword.WebUiBuiltInKeywords as WebUI
import org.openqa.selenium.Keys as Keys

// Tanggal dipilih otomatis, jadi nggak perlu diganti manual tiap Run
def acak = 60 + new Random().nextInt(600)
def hari = java.time.LocalDate.now().plusDays(acak)
def kegiatan = 'E2E Full ' + acak
def tanggal = hari.toString()
def tanggalTeks = hari.format(java.time.format.DateTimeFormatter.ofPattern('d MMMM yyyy', new Locale('id', 'ID')))

def web = 'https://sipinru.web.id'

def login = { role, email, pass ->
    WebUI.navigateToUrl(web + '/login/' + role)
    WebUI.setText(findTestObject('Page_Login/input_emailcontoh.ac.id'), email)
    WebUI.setText(findTestObject('Page_Login/input_Password'), pass)
    WebUI.sendKeys(findTestObject('Page_Login/input_Password'), Keys.chord(Keys.ENTER))
    WebUI.delay(3)
}

def logout = {
    WebUI.navigateToUrl(web + '/logout')
    WebUI.delay(2)
}

// Klik Setujui HANYA pada kartu pengajuan kita
def setujui = {
    def js = '''
        var nama = arguments[0];
        var tombol = document.querySelectorAll('button');
        for (var i = 0; i < tombol.length; i++) {
            if (tombol[i].textContent.indexOf('Setujui') < 0) continue;
            var kartu = tombol[i];
            while (kartu && kartu.textContent.indexOf('KTM') < 0) kartu = kartu.parentElement;
            if (kartu && kartu !== document.body && kartu.textContent.indexOf(nama) >= 0) {
                tombol[i].click();
                return true;
            }
        }
        return false;
    '''
    WebUI.verifyEqual(WebUI.executeJavaScript(js, [kegiatan]), true)
    WebUI.delay(2)
}

WebUI.openBrowser('')

// USER: ajukan peminjaman
login('user', 'user@unjani.ac.id', 'ISI_PASSWORD')
WebUI.navigateToUrl(web + '/book')
WebUI.setText(findTestObject('Page_Peminjaman Ruangan/input_Masukkan nama lengkap'), 'Amahihu')
WebUI.setText(findTestObject('Page_Peminjaman Ruangan/input_Masukkan nomor telepon aktif'), '080000000000')
WebUI.setText(findTestObject('Page_Peminjaman Ruangan/input_Masukkan email aktif'), 'amahihu@gmail.com')
WebUI.setText(findTestObject('Page_Peminjaman Ruangan/input_Masukkan NIM atau NIP'), '2450231006')
WebUI.selectOptionByValue(findTestObject('Page_Peminjaman Ruangan/select_Jenis Kelamin _'), 'Perempuan', false)
WebUI.selectOptionByValue(findTestObject('Page_Peminjaman Ruangan/select_Ruangan _'), '21', false)
WebUI.setText(findTestObject('Page_Peminjaman Ruangan/input_Tuliskan nama kegiatan'), kegiatan)
WebUI.uploadFile(findTestObject('Page_Peminjaman Ruangan/input_Upload KTM _'), 'C:/Users/Amaa/OneDrive/Pictures/Swirling Pink Sky Over Tuscan Village.png')
WebUI.executeJavaScript("document.querySelectorAll('input[type=datetime-local]')[0].value='" + tanggal + "T13:00'", null)
WebUI.executeJavaScript("document.querySelectorAll('input[type=datetime-local]')[1].value='" + tanggal + "T14:00'", null)
WebUI.click(findTestObject('Page_Peminjaman Ruangan/button_Ajukan Peminjaman'))
WebUI.delay(5)
WebUI.verifyTextPresent('Peminjaman berhasil diajukan', false)
logout()

// ADMIN: setujui
login('admin', 'admin@unjani.ac.id', 'ISI_PASSWORD')
WebUI.navigateToUrl(web + '/admin')
WebUI.delay(3)
setujui()
WebUI.click(findTestObject('Page_Validasi Data Pengajuan/button_fkvConfirm'))
WebUI.delay(4)
logout()

// FAKULTAS: setujui
login('fakultas', 'fakultas@unjani.ac.id', 'ISI_PASSWORD')
WebUI.navigateToUrl(web + '/fakultas/validasi')
WebUI.delay(3)
setujui()
WebUI.click(findTestObject('Page_Validasi Fakultas/button_confirmReject'))
WebUI.delay(4)
logout()

// USER: cek status akhir
login('user', 'user@unjani.ac.id', 'ISI_PASSWORD')
WebUI.navigateToUrl(web + '/notifications')
WebUI.delay(4)
def cek = '''
    var tgl = arguments[0];
    var semua = document.querySelectorAll('div');
    for (var i = 0; i < semua.length; i++) {
        var t = semua[i].textContent;
        if (t.indexOf(tgl) >= 0 && t.indexOf('Pengajuan') >= 0 && t.length < 400
            && t.indexOf('admin prodi dan fakultas') >= 0) return true;
    }
    return false;
'''
WebUI.verifyEqual(WebUI.executeJavaScript(cek, [tanggalTeks]), true)
WebUI.takeScreenshot('D:/status_akhir.png')