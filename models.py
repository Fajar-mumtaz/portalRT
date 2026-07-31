from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    """Tabel untuk autentikasi login warga dan pengurus"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(20), unique=True, nullable=False) 
    password = db.Column(db.String(128), nullable=False)             
    role = db.Column(db.String(10), nullable=False, default='warga') 
    
    # Kolom Tambahan Baru untuk Reset Password
    reset_token = db.Column(db.String(100), nullable=True)
    
    warga_profil = db.relationship('Warga', backref='akun_user', uselist=False)

class Warga(db.Model):
    """Tabel untuk menyimpan data biometrik lengkap warga"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) 
    nama_lengkap = db.Column(db.String(100), nullable=False)
    no_ktp = db.Column(db.String(16), unique=True, nullable=False)
    no_kk = db.Column(db.String(16), nullable=False)
    no_hp = db.Column(db.String(15), nullable=True)
    no_rumah = db.Column(db.String(10), nullable=False)
    status_tinggal = db.Column(db.String(10), nullable=False) 
    status_warga = db.Column(db.String(10), default='Aktif')   

    # --- FIELD BIODATA TAMBAHAN UPGRADE ---
    tempat_lahir = db.Column(db.String(50), nullable=True)
    tanggal_lahir = db.Column(db.Date, nullable=True)
    jenis_kelamin = db.Column(db.String(15), nullable=True) # 'Laki-laki' / 'Perempuan'
    agama = db.Column(db.String(20), nullable=True)
    pekerjaan = db.Column(db.String(50), nullable=True)
    status_perkawinan = db.Column(db.String(20), nullable=True) # 'Kawin' / 'Belum Kawin'
    golongan_darah = db.Column(db.String(5), nullable=True)


class Pengumuman(db.Model):
    """Tabel untuk papan informasi digital RT"""
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(200), nullable=False)
    konten = db.Column(db.Text, nullable=False)
    tanggal_posting = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False) # Pengurus yang membuat

class Keuangan(db.Model):
    """Tabel untuk keuangan kas RT dan kuitansi warga"""
    id = db.Column(db.Integer, primary_key=True)
    tipe = db.Column(db.String(7), nullable=False) # 'Masuk' atau 'Keluar'
    jumlah = db.Column(db.Integer, nullable=False) 
    keterangan = db.Column(db.String(255), nullable=False) 
    tanggal_transaksi = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    
    # Kolom Tambahan Baru untuk Kuitansi Pintar
    warga_id = db.Column(db.Integer, db.ForeignKey('warga.id'), nullable=True)
    kategori_iuran = db.Column(db.String(20), nullable=True) # 'Bulanan', 'Insidentil', 'Tahunan', atau 'Umum'
    nomor_kuitansi = db.Column(db.String(50), unique=True, nullable=True) # Contoh: KWT-2026-001

    # Relasi ke data warga
    warga = db.relationship('Warga', backref='riwayat_pembayaran')

class SuratPengantar(db.Model):
    """Tabel untuk melacak pengajuan surat pengantar warga"""
    id = db.Column(db.Integer, primary_key=True)
    warga_id = db.Column(db.Integer, db.ForeignKey('warga.id'), nullable=False)
    jenis_surat = db.Column(db.String(50), nullable=False) # 'KTP Baru', 'Kartu Keluarga', 'Surat Nikah', dll
    keperluan = db.Column(db.Text, nullable=False)         # Alasan pembuatan surat
    tanggal_aju = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='Diproses')    # 'Diproses', 'Disetujui', 'Ditolak'
    keterangan_rt = db.Column(db.String(255), nullable=True) # Catatan jika ditolak atau info pengambilan

    # Hubungan balik untuk mengambil data profil warga pengaju
    pengaju = db.relationship('Warga', backref='daftar_surat')
class IuranBulanan(db.Model):
    """Tabel untuk melacak status pembayaran iuran wajib bulanan warga"""
    id = db.Column(db.Integer, primary_key=True)
    warga_id = db.Column(db.Integer, db.ForeignKey('warga.id'), nullable=False)
    bulan_tahun = db.Column(db.String(7), nullable=False)  # Format: "YYYY-MM" (Contoh: "2026-07")
    jumlah_tagihan = db.Column(db.Integer, default=20000) # Nominal iuran RT, misal Rp 20,000
    status_bayar = db.Column(db.String(15), default='Belum Lunas') # 'Lunas' atau 'Belum Lunas'
    tanggal_bayar = db.Column(db.Date, nullable=True)

    # Relasi untuk mempermudah pemanggilan data profil warga
    warga = db.relationship('Warga', backref='data_iuran')
    
class TemplatePesan(db.Model):
    """Tabel untuk menyimpan format teks template WhatsApp"""
    id = db.Column(db.Integer, primary_key=True)
    kunci = db.Column(db.String(30), unique=True, nullable=False) # 'iuran_lunas', 'pengingat_tagihan', 'surat_baru_admin'
    konten_teks = db.Column(db.Text, nullable=False)

class LogNotifikasi(db.Model):
    """Tabel untuk memonitor histori pengiriman pesan WA ke warga"""
    id = db.Column(db.Integer, primary_key=True)
    nomor_tujuan = db.Column(db.String(15), nullable=False)
    nama_penerima = db.Column(db.String(100), nullable=False)
    isi_pesan = db.Column(db.Text, nullable=False)
    tanggal_kirim = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(15), default='Sukses') # 'Sukses' / 'Gagal'
