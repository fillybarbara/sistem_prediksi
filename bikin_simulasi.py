import pandas as pd
import os

# --- HANYA DATA ANGKATAN BARU ---
files = ['merged_2023.xlsx', 'merged_2024.xlsx'] # Tambahkan file lain jika ada

data_frames = []

print("=== MEMPROSES DATA SIMULASI (MAHASISWA AKTIF) ===")

for file in files:
    if not os.path.exists(file):
        print(f"⚠️ File tidak ditemukan: {file} (Mungkin belum dicopy?)")
        continue
        
    try:
        print(f"📂 Membaca {file}...")
        df = pd.read_excel(file)
        df.columns = df.columns.str.strip().str.lower()
        
        # 1. HITUNG SEMESTER
        def hitung_smt(row):
            try:
                th_akad = str(int(row['tahun_akademik']))
                th_masuk = int(row['tahun_masuk'])
                th_krs = int(th_akad[:4])
                tipe = int(th_akad[-1]) 
                if tipe == 3: return 99
                return (th_krs - th_masuk) * 2 + tipe
            except: return 0

        df['semester_kalkulasi'] = df.apply(hitung_smt, axis=1)
        
        # Filter: Ambil Smt 1-4 saja (agar adil dengan data training)
        df_clean = df[(df['semester_kalkulasi'] >= 1) & (df['semester_kalkulasi'] <= 4)].copy()
        
        # 2. HITUNG IPK
        df_clean['bobot'] = pd.to_numeric(df_clean['bobot'], errors='coerce')
        df_clean['sks'] = pd.to_numeric(df_clean['sks'], errors='coerce')
        df_clean['bobot_x_sks'] = df_clean['bobot'] * df_clean['sks']
        
        def rumus_ip(x):
            tot_sks = x['sks'].sum()
            if tot_sks == 0: return 0
            return x['bobot_x_sks'].sum() / tot_sks

        pivot_ip = df_clean.groupby(['nim', 'semester_kalkulasi']).apply(rumus_ip).unstack(fill_value=0)
        pivot_ip.columns = [f'IPK_SMT{int(c)}' for c in pivot_ip.columns]
        
        # Pastikan kolom 1-4 ada
        for i in range(1, 5):
            if f'IPK_SMT{i}' not in pivot_ip.columns: pivot_ip[f'IPK_SMT{i}'] = 0.0

        # 3. VARIABEL LAIN
        total_sks = df_clean.groupby('nim')['sks'].sum().rename('TOTAL_SKS')
        
        df_clean['gagal'] = df_clean['bobot'] < 2.0
        jml_mengulang = df_clean.groupby('nim')['gagal'].sum().rename('MENGULANG')
        
        static = df.groupby('nim').first()[['jk', 'tahun_masuk']] # Tanpa Tgl Lulus
        
        # 4. GABUNG
        final = pd.concat([static, pivot_ip, total_sks, jml_mengulang], axis=1).fillna(0)
        
        # 5. FORMATTING (SAMA PERSIS DENGAN TRAINING)
        final = final.reset_index().rename(columns={'nim': 'NIM', 'jk': 'JK'})
        
        # JK L/P
        def singkat_jk(teks):
            teks = str(teks).lower()
            return 'P' if 'perempuan' in teks else 'L'
        final['JK'] = final['JK'].apply(singkat_jk)
        
        # Integer
        final[['TOTAL_SKS', 'MENGULANG']] = final[['TOTAL_SKS', 'MENGULANG']].astype(int)
        
        # Rounding
        cols_float = ['IPK_SMT1', 'IPK_SMT2', 'IPK_SMT3', 'IPK_SMT4']
        final[cols_float] = final[cols_float].round(2)
        
        # --- PENTING: TIDAK ADA KOLOM STATUS_KELULUSAN ---
        cols_urutan = ['NIM', 'JK', 'IPK_SMT1', 'IPK_SMT2', 'IPK_SMT3', 'IPK_SMT4', 'TOTAL_SKS', 'MENGULANG']
        final_ready = final[cols_urutan]
        
        data_frames.append(final_ready)
        print(f"✅ {file}: Siap ({len(final_ready)} mhs)")

    except Exception as e:
        print(f"❌ Error {file}: {e}")

if data_frames:
    hasil = pd.concat(data_frames, ignore_index=True)
    hasil.to_csv("data_simulasi.csv", index=False)
    print("\n🎉 DATA SIMULASI SIAP: data_simulasi.csv")
    print(hasil.head())