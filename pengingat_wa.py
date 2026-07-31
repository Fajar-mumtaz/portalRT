# file: pengingat_wa.py
from app import app
from models import db, IuranBulanan, Warga
from app import kirim_whatsapp_notifikasi
from datetime import datetime

with app.app_context():
    hari_ini = datetime.utcnow().date()
    
    # Validasi Keamanan: Memastikan skrip ini hanya mengeksekusi pengiriman massal jika berjalan di tanggal 15
    if hari_ini.day == 15:
        bulan_sekarang = hari_ini.strftime('%Y-%m')
        
        # Ambil semua warga yang belum bayar iuran bulan ini
        warga_menunggak = IuranBulanan.query.filter_by(bulan_tahun=bulan_sekarang, status_bayar='Belum Lunas').all()
        
        for tagihan in warga_menunggak:
            warga = tagihan.warga
            if warga.no_hp:
                pesan_pengingat = f"Yth. Bapak/Ibu {warga.nama_lengkap} (Rumah {warga.no_rumah}),\n\nMengingatkan kembali untuk iuran RT bulan {bulan_sekarang} sebesar Rp {tagihan.jumlah_tagihan:,} saat ini statusnya *Belum Lunas*.\n\nPembayaran dapat diserahkan ke Bendahara RT. Abaikan jika Anda sudah membayar. Terima kasih."
                kirim_whatsapp_notifikasi(warga.no_hp, pesan_pengingat)
        print("Pengingat rutin tanggal 15 berhasil disebarkan.")
    else:
        print("Hari ini bukan tanggal 15. Skrip otomatis dihentikan.")
