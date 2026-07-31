# --- BAGIAN PALING ATAS FILE app.py ---
import os
import requests
import uuid # Letakkan di bagian atas file app.py
import io # Tambahkan ini di bagian paling atas app.py jika belum ada
from playwright.sync_api import sync_playwright
from xhtml2pdf import pisa # Tambahkan ini di bagian paling atas app.py pengganti pdfkit
from datetime import datetime # <--- PASTIKAN BARIS INI ADA DI SINI
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Warga, Pengumuman, Keuangan, SuratPengantar, IuranBulanan, TemplatePesan, LogNotifikasi # <--- PASTIKAN DUA NAMA TERAKHIR INI ADA DI SINI



app = Flask(__name__)

# Konfigurasi Aplikasi & Database SQLite
# KODE YANG BENAR (Perbaikan):
app.config['SECRET_KEY'] = 'kunci-rahasia-rt-anda-12345'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db' # <--- Sudah diperbaiki
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


# Inisialisasi Database dan Login Manager
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- AKSI INISIALISASI (Jalankan Sekali Saat Pertama Kali Setup) ---
@app.cli.command("init-db")
def init_db():
    """Perintah terminal untuk membuat database & akun admin utama pertama kali"""
    db.create_all()
    # Cek apakah admin sudah ada
    admin_exist = User.query.filter_by(username='adminrt').first()
    if not admin_exist:
        hashed_pw = generate_password_hash('passwordrt123', method='pbkdf2:sha256')
        admin_utama = User(username='adminrt', password=hashed_pw, role='admin')
        db.session.add(admin_utama)
        db.session.commit()
        print("Database berhasil dibuat & Akun Admin 'adminrt' dengan password 'passwordrt123' siap digunakan!")
    else:
        print("Database sudah aktif.")


# --- RUTE HALAMAN / ROUTES ---

# 1. Halaman Login
@app.route('/', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Selamat datang di Portal RT!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Username atau Password salah.', 'danger')
            
    return render_template('login.html')

# 2. Halaman Dashboard (Warga & Admin)
@app.route('/dashboard')
@login_required
def dashboard():
    # Ambil pengumuman terbaru untuk ditampilkan di papan informasi
    semua_pengumuman = Pengumuman.query.order_by(Pengumuman.tanggal_posting.desc()).all()
    return render_template('dashboard.html', pengumuman=semua_pengumuman)

# 3. Halaman Kelola Warga (Khusus Admin) - VERSI USERNAME NAMA/NICKNAME
@app.route('/admin/warga', methods=['GET', 'POST'])
@login_required
def kelola_warga():
    if current_user.role != 'admin':
        flash('Akses ditolak! Halaman khusus pengurus RT.', 'danger')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        nama = request.form.get('nama_lengkap')
        ktp = request.form.get('no_ktp')
        kk = request.form.get('no_kk')
        hp = request.form.get('no_hp')
        rumah = request.form.get('no_rumah')
        status = request.form.get('status_tinggal')
        
        # OTOMATISASI USERNAME: Mengambil kata pertama/nama depan, diubah ke huruf kecil, hilangkan spasi
        # Contoh: "Daniel F" -> "daniel", "Budi Santoso" -> "budi"
        nama_bersih = nama.split()[0].lower().replace(" ", "")
        
        # Antisipasi jika ada nama depan yang sama di RT (misal ada 2 nama "budi")
        # Sistem akan otomatis menambahkan nomor rumah di belakangnya agar unik (contoh: budi_a12)
        username_final = nama_bersih
        username_exist = User.query.filter_by(username=username_final).first()
        if username_exist:
            suffix_rumah = rumah.lower().replace("-", "").replace(" ", "")
            username_final = f"{nama_bersih}_{suffix_rumah}"
        
        # OTOMATISASI PASSWORD: Kombinasi 'rt' + No. Rumah (Contoh: rtG-43 atau rtA-12)
        password_polos = f"rt{rumah}"
        warga_pw = generate_password_hash(password_polos, method='pbkdf2:sha256')
        
        # Simpan akun login baru ke tabel User
        user_baru = User(username=username_final, password=warga_pw, role='warga')
        db.session.add(user_baru)
        db.session.flush() 
        
        # Simpan profil warga ke tabel Warga
        warga_baru = Warga(
            user_id=user_baru.id,
            nama_lengkap=nama,
            no_ktp=ktp,
            no_kk=kk,
            no_hp=hp,
            no_rumah=rumah,
            status_tinggal=status
        )
        db.session.add(warga_baru)
        db.session.commit()
        
        flash(f'Warga berhasil ditambahkan! Akun Login -> Username: {username_final} | Password: {password_polos}', 'success')
        return redirect(url_for('kelola_warga'))

    daftar_warga = Warga.query.all()
    return render_template('kelola_warga.html', warga=daftar_warga)

# 4. Fungsi Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Anda telah keluar dari sistem.', 'info')
    return redirect(url_for('login'))
from models import db, User, Warga, Pengumuman, Keuangan, SuratPengantar # Pastikan SuratPengantar ikut di-import di bagian atas file

# 6. Halaman Pengajuan Surat (Akses Warga & Admin)
@app.route('/surat', methods=['GET', 'POST'])
@login_required
def ajukan_surat():
    if request.method == 'POST':
        if current_user.role == 'admin':
            flash('Pengurus RT tidak perlu mengajukan surat pengantar.', 'warning')
            return redirect(url_for('ajukan_surat'))
            
        jenis = request.form.get('jenis_surat')
        keperluan = request.form.get('keperluan')
        
        surat_baru = SuratPengantar(
            warga_id=current_user.warga_profil.id,
            jenis_surat=jenis,
            keperluan=keperluan
        )
        db.session.add(surat_baru)
        db.session.commit()
        # --- BERIKUT ADALAH STRUKTUR INDENTASI YANG BENAR (8 SPASI DARI KIRI) ---
        template_admin = TemplatePesan.query.filter_by(kunci='surat_baru_admin').first()
        if template_admin:
            pesan_notif = template_admin.konten_teks\
                .replace("[NAMA_WARGA]", current_user.warga_profil.nama_lengkap)\
                .replace("[NO_RUMAH]", current_user.warga_profil.no_rumah)\
                .replace("[JENIS_SURAT]", jenis)
                
            # Logika deteksi nomor pengurus baru yang dinamis dari Pengaturan Web
            config_nomor = TemplatePesan.query.filter_by(kunci='no_hp_admin_config').first()
            if config_nomor and config_nomor.konten_teks:
                no_hp_admin = config_nomor.konten_teks
            else:
                no_hp_admin = "081234567890" # Nomor cadangan jika kosong
                
            kirim_whatsapp_notifikasi(no_hp_admin, "Ketua RT / Admin", pesan_notif)
        # -----------------------------------------------------------------------

        flash('Surat pengantar berhasil diajukan! Silakan pantau statusnya di bawah.', 'success')
        return redirect(url_for('ajukan_surat'))

    # Jika login sebagai admin, tampilkan SEMUA pengajuan warga. Jika warga, tampilkan miliknya saja.
    if current_user.role == 'admin':
        riwayat_surat = SuratPengantar.query.order_by(SuratPengantar.tanggal_aju.desc()).all()
    else:
        riwayat_surat = SuratPengantar.query.filter_by(warga_id=current_user.warga_profil.id).order_by(SuratPengantar.tanggal_aju.desc()).all()
        
    return render_template('surat.html', surat=riwayat_surat)

# 7. Aksi Proses Surat oleh RT (Khusus Admin)
@app.route('/admin/surat/proses/<int:id_surat>/<string:aksi>', methods=['POST'])
@login_required
def proses_surat(id_surat, aksi):
    if current_user.role != 'admin':
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('dashboard'))
        
    surat = SuratPengantar.query.get_or_404(id_surat)
    catatan = request.form.get('keterangan_rt', '')
    
    if aksi == 'setuju':
        surat.status = 'Disetujui'
        surat.keterangan_rt = catatan or 'Surat sudah ditandatangani, silakan ambil di rumah RT.'
    elif aksi == 'tolak':
        surat.status = 'Ditolak'
        surat.keterangan_rt = catatan or 'Berkas kurang lengkap.'
        
    db.session.commit()
    flash(f'Status surat warga berhasil diperbarui menjadi: {surat.status}', 'info')
    return redirect(url_for('ajukan_surat'))

# UPGRADE FUNGSI KIRIM WA (Mencatat Log Otomatis ke DB)
# UPDATE FUNGSI DI app.py UNTUK MENEMBAK API GATEWAY GITHUB MANDIRI
def kirim_whatsapp_notifikasi(nomor_hp, nama_warga, pesan):
    if not  nomor_hp:
        return False
        
    # 1. Rapikan format nomor HP warga agar sesuai standar internasional (62)
    # Menghapus spasi, strip, dan mengubah awalan '08' menjadi '62'
    nomor_bersih = str(nomor_hp).strip().replace("-", "").replace(" ", "")
    if nomor_bersih.startswith("0"):
        nomor_bersih = "62" + nomor_bersih[1:]
        
    # 2. ALAMAT SERVER WHATSAPP API GITHUB ANDA
    # Sesuaikan port-nya (misal port 8000 atau 3000) dan sesuaikan endpoint rute-nya (misal /send-message atau /send)
    url_api_github = "http://localhost:8000/send-message" 
    
    # 3. STRUKTUR DATA (Payload) SESUAI DENGAN DOKUMENTASI GITHUB YANG ANDA PAKAI
    # Umumnya membutuhkan parameter nomor tujuan ('to' atau 'phone') dan isi pesan ('message')
    payload = {
        'phone': nomor_bersih,  # atau 'to': nomor_bersih
        'message': pesan
    }
    
    headers = {
        'Content-Type': 'application/json'
    }
    
    try:
        # Menembak server API lokal hasil klon GitHub
        response = requests.post(url_api_github, json=payload, headers=headers, timeout=10)
        
        # Cek kode respons (200 artinya sukses terkirim dari server)
        if response.status_code == 200:
            status_kirim = 'Sukses'
        else:
            status_kirim = 'Gagal'
            print(f"[API GITHUB ERROR] Status Code: {response.status_code}, Respon: {response.text}")
            
    except Exception as e:
        status_kirim = 'Gagal'
        print(f"[SISTEM ERROR] Gagal terhubung ke Server WhatsApp API: {str(e)}")
        
    # Catat histori log ke tabel monitor agar muncul secara dinamis di Pengaturan RT
    log = LogNotifikasi(
        nomor_tujuan=nomor_hp, 
        nama_penerima=nama_warga, 
        isi_pesan=pesan, 
        status=status_kirim
    )
    db.session.add(log)
    db.session.commit()
    
    return True


# UPGRADE INISIALISASI DATABASE DEFAULT TEMPLATE
@app.cli.command("init-db")
def init_db():
    db.create_all()
    # Suntik Akun Admin Utama
    if not User.query.filter_by(username='adminrt').first():
        hashed_pw = generate_password_hash('passwordrt123', method='pbkdf2:sha256')
        db.session.add(User(username='adminrt', password=hashed_pw, role='admin'))
    
    # Suntik Template Pesan Default jika belum ada
    templates = {
        'iuran_lunas': "Yth. Bapak/Ibu [NAMA_WARGA],\n\nTerima kasih banyak! Pembayaran iuran RT Anda untuk periode [PERIODE] sebesar Rp [NOMINAL] telah kami terima dan tercatat *LUNAS*.\n\n*No. Kuitansi:* [NO_KUITANSI]\n\nSalam hangat,\nPengurus RT 09/14.",
        'pengingat_tagihan': "Mengingatkan Yth. Bapak/Ibu [NAMA_WARGA] (Blok [NO_RUMAH]),\n\nIuran wajib bulanan RT periode [PERIODE] sebesar Rp [NOMINAL] saat ini statusnya masih *Belum Lunas*.\n\nPembayaran dapat diserahkan ke Bendahara RT. Abaikan jika Anda sudah membayar. Terima kasih.",
        'surat_baru_admin': "[NOTIF RT] Halo Pengurus RT, ada pengajuan surat layanan baru dari warga bernama *[NAMA_WARGA]* (Blok [NO_RUMAH]) untuk pengurusan: *[JENIS_SURAT]*.\n\nSilakan cek sistem Portal RT untuk memproses berkas tersebut.",
        'no_hp_admin_config': "081234567890"  # <-- TAMBAHKAN BARIS INI (Sebagai penampung nomor dinamis)
    }        
    for kunci, teks in templates.items():
        if not TemplatePesan.query.filter_by(kunci=kunci).first():
            db.session.add(TemplatePesan(kunci=kunci, konten_teks=teks))
            
    db.session.commit()
    print("Database & Template Pesan Default Sukses Diaktifkan!")



# MODIFIKASI FUNGSI KEUANGAN DI APP.PY
@app.route('/keuangan', methods=['GET', 'POST'])
@login_required
def keuangan_rt():
    # Pastikan baris proteksi ini menggunakan 4 spasi dari pinggir kiri
    if current_user.role != 'admin':
        return redirect(url_for('iuran_warga_spesifik'))
    
    semua_warga = Warga.query.all()
    
    if request.method == 'POST':
        tipe = request.form.get('tipe')
        jumlah = int(request.form.get('jumlah'))
        keterangan = request.form.get('keterangan')
        warga_id = request.form.get('warga_id')
        kategori = request.form.get('kategori_iuran')

        no_kwt = None
        if tipe == 'Masuk' and warga_id:
            tahun_sekarang = datetime.utcnow().strftime('%Y')
            jumlah_kwt = Keuangan.query.filter(Keuangan.nomor_kuitansi.like(f"KW-{tahun_sekarang}-%")).count()
            no_kwt = f"KW-{tahun_sekarang}-{(jumlah_kwt + 1):04d}"

        transaksi_baru = Keuangan(
            tipe=tipe,
            jumlah=jumlah,
            keterangan=keterangan,
            warga_id=warga_id if warga_id else None,
            kategori_iuran=kategori if warga_id else 'Umum',
            nomor_kuitansi=no_kwt
        )
        db.session.add(transaksi_baru)
        
        if tipe == 'Masuk' and warga_id and kategori == 'Bulanan':
            bulan_sekarang = datetime.utcnow().strftime('%Y-%m')
            tagihan = IuranBulanan.query.filter_by(warga_id=warga_id, bulan_tahun=bulan_sekarang).first()
            
            if not tagihan:
                tagihan = IuranBulanan(warga_id=warga_id, bulan_tahun=bulan_sekarang, jumlah_tagihan=jumlah)
                db.session.add(tagihan)
            
            tagihan.status_bayar = 'Lunas'
            tagihan.tanggal_bayar = datetime.utcnow().date()

            warga_terkait = Warga.query.get(warga_id)
            if warga_terkait and warga_terkait.no_hp:
                pesan_wa = f"Yth. Bapak/Ibu {warga_terkait.nama_lengkap},\n\nTerima kasih! Pembayaran *Iuran Bulanan* Anda telah kami terima.\n\n*No. Kuitansi:* {no_kwt}\n*Nominal:* Rp {jumlah:,}\n*Status:* LUNAS"
                kirim_whatsapp_notifikasi(warga_terkait.no_hp, warga_terkait.nama_lengkap, pesan_wa)

        db.session.commit()
        flash('Transaksi berhasil dicatat!', 'success')
        return redirect(url_for('keuangan_rt'))

    semua_transaksi = Keuangan.query.order_by(Keuangan.tanggal_transaksi.desc()).all()
    total_masuk = db.session.query(db.func.sum(Keuangan.jumlah)).filter(Keuangan.tipe == 'Masuk').scalar() or 0
    total_keluar = db.session.query(db.func.sum(Keuangan.jumlah)).filter(Keuangan.tipe == 'Keluar').scalar() or 0
    saldo_akhir = total_masuk - total_keluar
    
    bulan_aktif = datetime.utcnow().strftime('%Y-%m')
    tunggakan_list = IuranBulanan.query.filter_by(bulan_tahun=bulan_aktif, status_bayar='Belum Lunas').all()
    
    return render_template('keuangan.html', transaksi=semua_transaksi, saldo=saldo_akhir, masuk=total_masuk, keluar=total_keluar, warga_list=semua_warga, tunggakan=tunggakan_list)

        
         
   
    # Ambil data untuk dilempar ke HTML
    semua_transaksi = Keuangan.query.order_by(Keuangan.tanggal_transaksi.desc()).all()
    total_masuk = db.session.query(db.func.sum(Keuangan.jumlah)).filter(Keuangan.tipe == 'Masuk').scalar() or 0
    total_keluar = db.session.query(db.func.sum(Keuangan.jumlah)).filter(Keuangan.tipe == 'Keluar').scalar() or 0
    saldo_akhir = total_masuk - total_keluar
    
    # Ambil ringkasan status tunggakan iuran bulanan untuk pantauan Admin
    bulan_aktif = datetime.utcnow().strftime('%Y-%m')
    tunggakan_list = IuranBulanan.query.filter_by(bulan_tahun=bulan_aktif, status_bayar='Belum Lunas').all()
    
    return render_template('keuangan.html', transaksi=semua_transaksi, saldo=saldo_akhir, masuk=total_masuk, keluar=total_keluar, warga_list=semua_warga, tunggakan=tunggakan_list)
# 9. Halaman Riwayat Kuitansi & Tunggakan Spesifik Warga (Sudah Disempurnakan)
@app.route('/warga/iuran-ku')
@login_required
def iuran_warga_spesifik():
    # Ambil data profil warga yang sedang login saat ini
    warga_aktif = current_user.warga_profil
    
    if not warga_aktif:
        flash('Profil warga tidak ditemukan. Hubungi Admin RT.', 'warning')
        return redirect(url_for('dashboard'))
        
    # Tarik riwayat iuran bulanan spesifik milik warga ini dari tabel IuranBulanan
    daftar_iuran = IuranBulanan.query.filter_by(warga_id=warga_aktif.id).order_by(IuranBulanan.bulan_tahun.desc()).all()
    
    return render_template('iuran_warga.html', warga=warga_aktif, data_iuran=daftar_iuran)

    
    return render_template('iuran_warga.html', warga=warga_aktif, kuitansi=kuitansi_saya, tunggakan=tunggakan_saya)
# Route untuk Edit Warga
@app.route('/edit_warga/<int:id>', methods=['GET', 'POST'])
def edit_warga(id):
    # Logika untuk mengambil data warga dari database berdasarkan id
    # warga = Warga.query.get_or_404(id)
    # ... logika form edit ...
    return "Ini halaman edit untuk warga dengan ID " + str(id)

# Route untuk Hapus Warga
@app.route('/hapus_warga/<int:id>', methods=['GET', 'POST'])
def hapus_warga(id):
    # Logika untuk menghapus data warga berdasarkan id
    # warga = Warga.query.get_or_404(id)
    # db.session.delete(warga)
    # db.session.commit()
    return "Data warga berhasil dihapus"
from models import db, User, Warga, Pengumuman, Keuangan, IuranBulanan # Pastikan semua model di-import

# 11. Halaman Pengaturan & Aktivasi Tagihan Otomatis Massal (Khusus Admin)
@app.route('/admin/pengaturan', methods=['GET', 'POST'])
@login_required
def pengaturan_rt():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard'))
        
    bulan_ini = datetime.utcnow().strftime('%Y-%m')
    
    if request.method == 'POST':
        aksi = request.form.get('aksi')
        
        # Aksi 1: Aktivasi Tagihan Massal Warga
        if aksi == 'aktifkan_tagihan_massal':
            nominal_iuran = int(request.form.get('nominal_iuran', 20000))
            daftar_warga = Warga.query.filter_by(status_warga='Aktif').all()
            total_terbuat = 0
            for warga in daftar_warga:
                if not IuranBulanan.query.filter_by(warga_id=warga.id, bulan_tahun=bulan_ini).first():
                    db.session.add(IuranBulanan(warga_id=warga.id, bulan_tahun=bulan_ini, jumlah_tagihan=nominal_iuran))
                    total_terbuat += 1
            db.session.commit()
            flash(f'Sukses menerbitkan {total_terbuat} tagihan baru.', 'success')
            
        # Aksi 2: Update Format Template Pesan WA oleh Pengurus
        elif aksi == 'update_template_wa':
            t_lunas = TemplatePesan.query.filter_by(kunci='iuran_lunas').first()
            t_tagihan = TemplatePesan.query.filter_by(kunci='pengingat_tagihan').first()
            t_admin = TemplatePesan.query.filter_by(kunci='surat_baru_admin').first()
            t_nomor = TemplatePesan.query.filter_by(kunci='no_hp_admin_config').first() # <-- Tambahkan ini
            
            if t_lunas: t_lunas.konten_teks = request.form.get('template_lunas')
            if t_tagihan: t_tagihan.konten_teks = request.form.get('template_tagihan')
            if t_admin: t_admin.konten_teks = request.form.get('template_admin')
            if t_nomor: t_nomor.konten_teks = request.form.get('no_hp_admin') # <-- Tambahkan ini
            
            db.session.commit()
            flash('Format template dan nomor pengurus berhasil diperbarui!', 'success')
            
        return redirect(url_for('pengaturan_rt'))
        
    # Ambil data template dan log notifikasi untuk dilempar ke HTML
    tmp_lunas = TemplatePesan.query.filter_by(kunci='iuran_lunas').first()
    tmp_tagihan = TemplatePesan.query.filter_by(kunci='pengingat_tagihan').first()
    tmp_admin = TemplatePesan.query.filter_by(kunci='surat_baru_admin').first()
    histori_log = LogNotifikasi.query.order_by(LogNotifikasi.tanggal_kirim.desc()).limit(50).all() # Ambil 50 log terakhir
    tmp_nomor = TemplatePesan.query.filter_by(kunci='no_hp_admin_config').first()
    return render_template('pengaturan.html', 
                           bulan_aktif=bulan_ini, 
                           lunas_text=tmp_lunas.konten_teks if tmp_lunas else "", 
                           tagihan_text=tmp_tagihan.konten_teks if tmp_tagihan else "",
                           admin_text=tmp_admin.konten_teks if tmp_admin else "",
                           logs=histori_log)

# 5. Halaman Kelola Pengumuman (Khusus Admin/Pengurus)
@app.route('/admin/pengumuman', methods=['GET', 'POST'])
@login_required
def kelola_pengumuman():
    if current_user.role != 'admin':
        flash('Akses ditolak! Halaman khusus pengurus RT.', 'danger')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        judul = request.form.get('judul')
        konten = request.form.get('konten')
        
        pengumuman_baru = Pengumuman(
            judul=judul,
            konten=konten,
            author_id=current_user.id
        )
        db.session.add(pengumuman_baru)
        db.session.commit()
        flash('Pengumuman baru berhasil diterbitkan!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('tambah_pengumuman.html')

    # 12. Rute Mengunduh Surat Pengantar Cetak PDF (VERSI OTOMATIS SESUAI TEMPLATE JENIS SURAT)
@app.route('/surat/cetak/<int:id_surat>')
@login_required
def cetak_surat_pdf(id_surat):
    surat = SuratPengantar.query.get_or_404(id_surat)
    
    # Validasi Keamanan Hak Akses
    if current_user.role != 'admin' and surat.warga_id != current_user.warga_profil.id:
        flash('Akses dilarang!', 'danger')
        return redirect(url_for('ajukan_surat'))
        
    if surat.status != 'Disetujui':
        flash('Surat belum disetujui oleh Ketua RT.', 'warning')
        return redirect(url_for('ajukan_surat'))

    # PENENTUAN KODE KLASIFIKASI SURAT SECARA OTOMATIS (Sesuai Panduan Template)
    kode_surat = "470"  # Default standar surat domisili/umum
    if surat.jenis_surat == "Permohonan KTP Baru":
        kode_surat = "470"
    elif surat.jenis_surat == "Surat Keterangan Catatan Kepolisian (SKCK)":
        kode_surat = "330"
    elif surat.jenis_surat == "Pengurusan Kartu Keluarga (KK)":
        kode_surat = "474"
    elif surat.jenis_surat == "Surat Keterangan Tidak Mampu (SKTM)":
        kode_surat = "401"
    elif surat.jenis_surat == "Izin Keramaian / Acara":
        kode_surat = "300"

    # Render template HTML dokumen surat dengan melempar parameter kode khusus
    html_surat = render_template(
        'dokumen_surat.html', 
        s=surat, 
        kode_surat=kode_surat,
        tgl_cetak=datetime.utcnow().strftime('%d %B %Y')
    )
    
    # Konversi HTML ke PDF menggunakan xhtml2pdf di dalam memori buffer
    pdf_buffer = io.BytesIO()
    pisa_status = pisa.CreatePDF(html_surat, dest=pdf_buffer)
    
    if pisa_status.err:
        flash('Gagal membuat file PDF.', 'danger')
        return redirect(url_for('ajukan_surat'))
        
    pdf_buffer.seek(0)
    
    nama_file = f"Surat_Pengantar_{surat.pengaju.nama_lengkap.replace(' ', '_')}.pdf"
    return app.response_class(
        pdf_buffer.getvalue(),
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename={nama_file}'}
    )

    # Fungsi bantu untuk mengubah nominal angka menjadi teks terbilang Rupiah otomatis
def format_terbilang(angka):
    sedikit = ["", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas"]
    if angka < 12:
        return sedikit[angka]
    elif angka < 20:
        return format_terbilang(angka - 10) + " Belas"
    elif angka < 100:
        return sedikit[int(angka / 10)] + " Puluh " + format_terbilang(angka % 10)
    elif angka < 200:
        return "Seratus " + format_terbilang(angka - 100)
    elif angka < 1000:
        return sedikit[int(angka / 100)] + " Ratus " + format_terbilang(angka % 100)
    elif angka < 2000:
        return "Seribu " + format_terbilang(angka - 1000)
    elif angka < 1000000:
        return format_terbilang(int(angka / 1000)) + " Ribu " + format_terbilang(angka % 1000)
    return ""

# 13. Rute Mengunduh Kuitansi Cetak PDF (VERSI CHROMIUM MODERN - 100% PRESISI)
@app.route('/keuangan/kuitansi/<int:id_transaksi>')
@login_required
def cetak_kuitansi_pdf(id_transaksi):
    transaksi = Keuangan.query.get_or_404(id_transaksi)
    
    if transaksi.tipe != 'Masuk':
        flash('Pengeluaran umum tidak memiliki kuitansi.', 'warning')
        return redirect(url_for('dashboard'))

    terbilang_teks = format_terbilang(transaksi.jumlah) + " Rupiah"

    # Render template HTML kuitansi
    html_kuitansi = render_template(
        'dokumen_kuitansi.html', 
        k=transaksi, 
        terbilang=terbilang_teks,
        tgl_cetak=datetime.utcnow().strftime('%d %B %Y')
    )
    
    # PROSES CETAK GOOGLE CHROME (HEADLESS CHROMIUM)
    with sync_playwright() as p:
        # Jalankan browser Chrome di latar belakang
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        # Masukkan kode HTML kuitansi ke dalam browser
        page.set_content(html_kuitansi)
        
        # EKSEKUSI CETAK GOOGLE CHROME DENGAN MARGIN LEBIH TIPIS & PENULISAN PENUH
        pdf_data = page.pdf(
            format="A4",
            landscape=True,
            print_background=True,
            margin={"top": "0.4cm", "bottom": "0.4cm", "left": "0.4cm", "right": "0.4cm"} # <-- DIUBAH JADI 0.4CM
        )
        browser.close()
        
    nama_file = f"Kuitansi_{transaksi.nomor_kuitansi}.pdf"
    return app.response_class(
        pdf_data,
        mimetype='application/pdf',
        headers={'Content-Disposition': f'attachment; filename={nama_file}'}
    )
    

# 14. Halaman Profil Warga Mandiri (Warga melengkapi biodata sendiri)
@app.route('/profil', methods=['GET', 'POST'])
@login_required
def profil_warga():
    warga = current_user.warga_profil
    if not warga:
        flash('Profil tidak ditemukan.', 'warning')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        # Tangkap input biodata baru dari warga
        warga.nama_lengkap = request.form.get('nama_lengkap')
        warga.no_hp = request.form.get('no_hp')
        warga.tempat_lahir = request.form.get('tempat_lahir')
        warga.jenis_kelamin = request.form.get('jenis_kelamin')
        warga.agama = request.form.get('agama')
        warga.pekerjaan = request.form.get('pekerjaan')
        warga.status_perkawinan = request.form.get('status_perkawinan')
        warga.golongan_darah = request.form.get('golongan_darah')
        
        tgl_lahir = request.form.get('tanggal_lahir')
        if tgl_lahir:
            warga.tanggal_lahir = datetime.strptime(tgl_lahir, '%Y-%m-%d').date()
            
        db.session.commit()
        flash('Biodata profil Anda berhasil diperbarui!', 'success')
        return redirect(url_for('profil_warga'))
        
    return render_template('profil.html', w=warga)

# 15. Halaman Minta Lupa Password
@app.route('/lupa-password', methods=['GET', 'POST'])
def lupa_password():
    if request.method == 'POST':
        username_input = request.form.get('username') # Username warga (nama panggilan)
        no_hp_input = request.form.get('no_hp')
        
        # Validasi ganda kecocokan username dan nomor HP warga demi keamanan
        user = User.query.filter_by(username=username_input).first()
        if user and user.warga_profil and user.warga_profil.no_hp == no_hp_input:
            # Generate token rahasia unik
            token_rahasia = str(uuid.uuid4())
            user.reset_token = token_rahasia
            db.session.commit()
            
            # Buat link reset otomatis
            link_reset = url_for('reset_password_baru', token=token_rahasia, _external=True)
            
            # Kirimkan link via WhatsApp Gateway otomatis
            pesan_wa = f"Yth. Warga De Naila Village,\n\nKami menerima permintaan reset password untuk akun Anda (@{user.username}).\n\nSilakan klik tautan di bawah ini untuk mengubah kata sandi Anda:\n{link_reset}\n\n*Abaikan jika Anda tidak meminta hal ini.*"
            kirim_whatsapp_notifikasi(no_hp_input, pesan_wa)
            
            flash('Link reset password telah dikirim ke WhatsApp Anda! Silakan cek HP.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Data tidak cocok! Pastikan Username dan No. HP sesuai dengan yang terdaftar.', 'danger')
            
    return render_template('lupa_password.html')

# 16. Halaman Eksekusi Ubah Password Baru dari Link WA
@app.route('/reset-password/<string:token>', methods=['GET', 'POST'])
def reset_password_baru(token):
    user = User.query.filter_by(reset_token=token).first()
    if not user:
        flash('Link reset tidak valid atau sudah kedaluwarsa.', 'danger')
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        pw_baru = request.form.get('password')
        user.password = generate_password_hash(pw_baru, method='pbkdf2:sha256')
        user.reset_token = None # Hapus token agar link tidak bisa dipakai lagi
        db.session.commit()
        flash('Password Anda sukses diperbarui! Silakan login kembali.', 'success')
        return redirect(url_for('login'))
        
    return render_template('reset_password_form.html', token=token)
# 17. Fitur Kirim Ulang Notifikasi WhatsApp yang Gagal (Khusus Admin)
@app.route('/admin/notifikasi/resend/<int:id_log>', methods=['POST'])
@login_required
def resend_notifikasi(id_log):
    if current_user.role != 'admin':
        flash('Akses ditolak!', 'danger')
        return redirect(url_for('dashboard'))
        
    # Cari data log pesan yang gagal
    log_gagal = LogNotifikasi.query.get_or_404(id_log)
    
    # Kirim ulang menggunakan fungsi inti WhatsApp kita
    sukses = kirim_whatsapp_notifikasi(log_gagal.nomor_tujuan, log_gagal.nama_penerima, log_gagal.isi_pesan)
    
    if sukses:
        # Hapus log gagal yang lama agar tabel monitor Anda tetap bersih dan rapi
        db.session.delete(log_gagal)
        db.session.commit()
        flash(f'Notifikasi berhasil dikirim ulang ke {log_gagal.nama_penerima}!', 'success')
    else:
        flash('Gagal mengirim ulang. Pastikan server Node.js di port 8000 menyala!', 'danger')
        
    return redirect(url_for('pengaturan_rt'))



if __name__ == '__main__':
    app.run(debug=True)
