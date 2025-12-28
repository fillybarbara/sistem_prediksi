import pandas as pd
import os

# --- SETTING FILE ---
files = [
    'merged_2016.xlsx', 'merged_2017.xlsx', 'merged_2018.xlsx', 
    'merged_2019.xlsx', 'merged_2020.xlsx'
]

data_frames = []

print("=== MULAI PROSES PEMBERSIHAN DATA ===")

for file in files:
    if not os.path.exists(file):
        print(f"❌ File tidak ditemukan: {file}")
        continue
        
    try:
        print(f"📂 Sedang memproses {file}...")
        df = pd.read_excel(file)
        df.columns = df.columns.str.strip().str.lower()
        
        # 1. HITUNG SEMESTER (Logika Ganjil/Genap)
        def hitung_smt(row):
            try:
                th_akad = str(int(row['tahun_akademik']))
                th_masuk = int(row['tahun_masuk'])
                
                th_krs = int(th_akad[:4])
                tipe = int(th_akad[-1]) # 1=Ganjil, 2=Genap
                
                if tipe == 3: return 99 # Skip Semester Pendek
                
                # Rumus Semester
                smt = (th_krs - th_masuk) * 2 + tipe
                return smt
            except:
                return 0

        df['semester_kalkulasi'] = df.apply(hitung_smt, axis=1)
        
        # Filter: Hanya Ambil Data Semester 1 sampai 4
        df_clean = df[(df['semester_kalkulasi'] >= 1) & (df['semester_kalkulasi'] <= 4)].copy()
        
        # 2. HITUNG IPK (Agregasi Nilai)
        df_clean['bobot'] = pd.to_numeric(df_clean['bobot'], errors='coerce')
        df_clean['sks'] = pd.to_numeric(df_clean['sks'], errors='coerce')
        df_clean['bobot_x_sks'] = df_clean['bobot'] * df_clean['sks']
        
        def rumus_ip(x):
            tot_sks = x['sks'].sum()
            if tot_sks == 0: return 0
            return x['bobot_x_sks'].sum() / tot_sks

        # Pivot Table: Baris=NIM, Kolom=Semester, Isi=IPK
        pivot_ip = df_clean.groupby(['nim', 'semester_kalkulasi']).apply(rumus_ip).unstack(fill_value=0)
        pivot_ip.columns = [f'IPK_SMT{int(c)}' for c in pivot_ip.columns]
        
        # Pastikan kolom IPK_SMT1 s.d IPK_SMT4 selalu ada
        for i in range(1, 5):
            if f'IPK_SMT{i}' not in pivot_ip.columns:
                pivot_ip[f'IPK_SMT{i}'] = 0.0

        # 3. HITUNG VARIABEL LAIN
        total_sks = df_clean.groupby('nim')['sks'].sum().rename('TOTAL_SKS')
        
        # Mengulang: Nilai dibawah 2.0 (C)
        df_clean['gagal'] = df_clean['bobot'] < 2.0
        jml_mengulang = df_clean.groupby('nim')['gagal'].sum().rename('MENGULANG')
        
        # Data Statis (JK, Tgl Lulus)
        static = df.groupby('nim').first()[['jk', 'tahun_masuk', 'tanggal_lulus']]
        
        # 4. GABUNG SEMUA
        final = pd.concat([static, pivot_ip, total_sks, jml_mengulang], axis=1).fillna(0)
        
        # 5. LOGIKA STATUS KELULUSAN
        def cek_status(row):
            try:
                # Cek Tanggal Lulus
                if pd.notna(row['tanggal_lulus']) and str(row['tanggal_lulus']) != '0':
                    th_lulus = int(str(row['tanggal_lulus'])[:4])
                    th_masuk = int(row['tahun_masuk'])
                    durasi = th_lulus - th_masuk
                    
                    if durasi <= 4: return 'TEPAT WAKTU'
                    else: return 'TERLAMBAT'
            except:
                pass
            
            # Jika Tgl Lulus Kosong -> Cek keaktifan
            if row['IPK_SMT1'] > 0: return 'TERLAMBAT'
            return 'DROP'

        final['STATUS_KELULUSAN'] = final.apply(cek_status, axis=1)
        final = final[final['STATUS_KELULUSAN'] != 'DROP']
        
        # 6. FINAL FORMATTING (PERBAIKAN UTAMA DISINI)
        final = final.reset_index()
        final = final.rename(columns={'nim': 'NIM', 'jk': 'JK'})
        
        # A. UBAH JK: Laki-Laki -> L, Perempuan -> P
        def singkat_jk(teks):
            teks = str(teks).lower()
            if 'laki' in teks: return 'L'
            elif 'perempuan' in teks: return 'P'
            else: return 'L' # Default jika error
            
        final['JK'] = final['JK'].apply(singkat_jk)
        
        # B. UBAH KE INTEGER (HILANGKAN KOMA .0)
        cols_int = ['TOTAL_SKS', 'MENGULANG']
        final[cols_int] = final[cols_int].astype(int)
        
        # C. BULATKAN IPK (2 Desimal)
        cols_float = ['IPK_SMT1', 'IPK_SMT2', 'IPK_SMT3', 'IPK_SMT4']
        final[cols_float] = final[cols_float].round(2)
        
        # Pilih Urutan Kolom
        urutan = ['NIM', 'JK', 'IPK_SMT1', 'IPK_SMT2', 'IPK_SMT3', 'IPK_SMT4', 'TOTAL_SKS', 'MENGULANG', 'STATUS_KELULUSAN']
        final_ready = final[urutan]
        
        data_frames.append(final_ready)
        print(f"✅ {file}: Sukses ({len(final_ready)} data)")

    except Exception as e:
        print(f"❌ Error {file}: {e}")

# --- SIMPAN CSV ---
if data_frames:
    hasil_akhir = pd.concat(data_frames, ignore_index=True)
    nama_file = "HASIL_AKHIR_RAPIDATA.csv"
    
    hasil_akhir.to_csv(nama_file, index=False)
    
    print("\n" + "="*50)
    print(f"🎉 SELESAI! File tersimpan: {nama_file}")
    print("👉 Cek kolom JK (sudah L/P) dan SKS (sudah angka bulat).")
    print("="*50)
    print(hasil_akhir.head())
else:
    print("Gagal mengolah data.")