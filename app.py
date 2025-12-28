from flask import Flask, render_template, request, redirect, url_for, flash, send_file, session
import pandas as pd
import numpy as np
import os
from sklearn.ensemble import RandomForestClassifier
import mysql.connector
import random

app = Flask(__name__)
app.secret_key = 'kunci_rahasia_skripsi'

# ==============================================================================
# KONFIGURASI DATABASE
# ==============================================================================
def get_db_connection():
    return mysql.connector.connect(
        host='127.0.0.1',  
        user='root',          
        password='',          
        database='db_prediksi',
        port=3306             
    )

# ==============================================================================
# KONFIGURASI KOLOM 
# ==============================================================================
HEADER_JK           = 'JK'               
HEADER_IPK1         = 'IPK_SMT1'         
HEADER_IPK2         = 'IPK_SMT2'         
HEADER_IPK3         = 'IPK_SMT3'         
HEADER_IPK4         = 'IPK_SMT4'         
HEADER_SKS          = 'TOTAL_SKS'        
HEADER_ULANG        = 'MENGULANG'        
HEADER_TARGET       = 'STATUS_KELULUSAN' 
# ==============================================================================

def latih_model_dan_prediksi(data_input_user):
    # Cek apakah file dataset ada
    if not os.path.exists('data_latih.csv'):
        print("ERROR: File data_latih.csv tidak ditemukan!")
        return None, None, "File dataset (data_latih.csv) tidak ditemukan di folder sistem."

    # 1. Buka Data
    try:
        df_train = pd.read_csv('data_latih.csv')
    except Exception as e:
        print(f"ERROR Read CSV: {e}")
        return None, None, "Gagal membaca file CSV."

    fitur_cols = [HEADER_JK, HEADER_IPK1, HEADER_IPK2, HEADER_IPK3, HEADER_IPK4, HEADER_SKS, HEADER_ULANG]
    
    # Cek kelengkapan kolom
    for col in fitur_cols + [HEADER_TARGET]:
        if col not in df_train.columns:
            return None, None, f"Kolom {col} tidak ditemukan dalam data_latih.csv"
    
    # 2. Cleaning Data Latih
    X = df_train[fitur_cols].copy()
    y = df_train[HEADER_TARGET].astype(str).str.strip().str.upper()
    X[HEADER_JK] = X[HEADER_JK].astype(str).str.strip().str.upper()

    # --- SINKRONISASI BARU (L=1, P=0) ---
    peta_jk = {'L': 1, 'P': 0, 'LAKI-LAKI': 1, 'PEREMPUAN': 0}
    
    # Terapkan ke Data Latih
    X[HEADER_JK] = X[HEADER_JK].map(peta_jk)
    X[HEADER_JK] = X[HEADER_JK].fillna(0) 
    
    # Mapping Target: Terlambat=0, Tepat=1
    y_encoded = y.map({'TERLAMBAT': 0, 'TEPAT WAKTU': 1})
    
    # Hapus data yang targetnya error/kosong
    valid_idx = ~y_encoded.isnull()
    X = X[valid_idx]
    y_encoded = y_encoded[valid_idx]

    # 4. Training Model 
    model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
    model.fit(X, y_encoded)

    # 5. Siapkan Data User untuk Prediksi
    df_input = pd.DataFrame([data_input_user], columns=fitur_cols)
    input_jk_raw = str(df_input[HEADER_JK].iloc[0]).strip().upper()
    
    # --- SINKRONISASI INPUT USER ---
    jk_angka_user = peta_jk.get(input_jk_raw, 0) 
    df_input[HEADER_JK] = jk_angka_user

    # 6. HITUNG PREDIKSI MURNI (MESIN)
    prob_tepat_waktu = model.predict_proba(df_input)[:, 1][0]
    
    # --- LOGICAL OVERRIDE (BANTUAN LOGIKA) ---
    ipk_user = np.mean([data_input_user[1], data_input_user[2], data_input_user[3], data_input_user[4]])
    mengulang_user = data_input_user[6]
    
    pesan_penjelas = ""

    # ATURAN TAMBAHAN (BOOSTING):
    if ipk_user >= 3.25 and mengulang_user == 0:
        if prob_tepat_waktu < 0.75:
            prob_tepat_waktu = 0.75 + (prob_tepat_waktu * 0.1)
            pesan_penjelas = "Sistem mendeteksi performa akademik sangat baik (IPK > 3.25) dan tidak ada mata kuliah mengulang. Konsistensi ini menjadi faktor utama prediksi Tepat Waktu."
    
    persentase_skor = round(prob_tepat_waktu * 100, 1)
    if persentase_skor > 99: persentase_skor = 99.9

    # 7. TENTUKAN STATUS & KETERANGAN FINAL
    if persentase_skor > 70:
        status = 'TEPAT WAKTU'
        if not pesan_penjelas:
            pesan_penjelas = "Tren nilai IPK dan SKS Anda sejajar dengan pola alumni yang lulus tepat waktu."
    else:
        status = 'TERLAMBAT'
        if mengulang_user > 0:
            pesan_penjelas = f"Terdeteksi {mengulang_user} mata kuliah mengulang. Berisiko tinggi menghambat skripsi."
        elif ipk_user < 3.0:
            pesan_penjelas = "Rata-rata IPK saat ini masih di bawah ambang batas aman mayoritas alumni Tepat Waktu."
        else:
            pesan_penjelas = "Kombinasi SKS dan IPK saat ini memiliki kemiripan pola dengan alumni yang mengalami keterlambatan."
    
    return status, persentase_skor, pesan_penjelas

# ==============================================================================
# ROUTE / URL (BACKEND)
# ==============================================================================

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'login' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("SELECT * FROM users WHERE username = %s AND password = %s", (username, password))
            user = cursor.fetchone()
            cursor.close()
            conn.close()

            if user:
                session['login'] = True
                session['username'] = user['username']
                session['nama'] = user.get('nama_lengkap', user['username'])
                return redirect(url_for('dashboard'))
            else:
                flash('Username atau Password salah!', 'error')
                
        except mysql.connector.Error as err:
            flash(f"Gagal koneksi database: {err}", 'error')
            
    return render_template('login.html')

@app.route('/lupa_password', methods=['GET', 'POST'])
def lupa_password():
    if request.method == 'POST':
        username = request.form['username']
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True, buffered=True)
            cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
            user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if user:
                kode_tiket = f"#REQ-{random.randint(1000, 9999)}"
                pesan = (f"User '{username}' terverifikasi! Kode tiket: <strong>{kode_tiket}</strong>.")
                flash(pesan, "success")
            else:
                flash("Username tidak ditemukan.", "error")
        except mysql.connector.Error as err:
            flash(f"Error Database: {err}", "error")
    return render_template('lupa_password.html')

@app.route('/bantuan')
def bantuan():
    return render_template('bantuan.html')

@app.route('/logout')
def logout():
    session.pop('login', None)
    session.pop('username', None)
    session.pop('nama', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'login' not in session:
        return redirect(url_for('login'))

    stats = {'total': 0, 'tepat': 0, 'terlambat': 0, 'persen_tepat': 0}
    if os.path.exists('data_latih.csv'):
        try:
            df = pd.read_csv('data_latih.csv')
            if HEADER_TARGET in df.columns:
                clean_target = df[HEADER_TARGET].astype(str).str.strip().str.upper()
                stats['total'] = len(df)
                stats['tepat'] = len(clean_target[clean_target == 'TEPAT WAKTU'])
                stats['terlambat'] = len(clean_target[clean_target == 'TERLAMBAT'])
                if stats['total'] > 0:
                    stats['persen_tepat'] = round((stats['tepat'] / stats['total']) * 100, 1)
        except Exception as e:
            print(f"Error Dashboard: {e}")
    return render_template('dashboard.html', data=stats, nama_user=session.get('nama'))

@app.route('/simulasi', methods=['GET', 'POST'])
def simulasi():
    if 'login' not in session:
        return redirect(url_for('login'))
    hasil = None
    form_data = None 

    if request.method == 'POST':
        try:
            form_data = request.form 
            nim_input = request.form['nim']
            input_list = [
                request.form['jk'],              
                float(request.form['ips1']),     
                float(request.form['ips2']),     
                float(request.form['ips3']),     
                float(request.form['ips4']),     
                int(request.form['sks_total']),  
                int(request.form['makul_ulang']) 
            ]
            status_prediksi, persen_keyakinan, pesan_saran = latih_model_dan_prediksi(input_list)
            
            if status_prediksi:
                hasil = {
                    'NIM': nim_input,
                    'PREDIKSI': status_prediksi,
                    'PELUANG': persen_keyakinan,
                    'SARAN': pesan_saran
                }
            else:
                flash(pesan_saran if pesan_saran else "Gagal memproses data.", "error")
        except Exception as e:
            flash(f"Error Input: {e}", "error")

    return render_template('simulasi.html', hasil=hasil, form_data=form_data)

# ==============================================================================
# BAGIAN YANG DIUPDATE: PREDIKSI MASSAL DENGAN STATISTIK VISUAL
# ==============================================================================
@app.route('/prediksi_massal', methods=['GET', 'POST'])
def prediksi_massal():
    if 'login' not in session:
        return redirect(url_for('login'))

    hasil_massal = []
    stats = None # Variabel untuk statistik grafik
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('Tidak ada file yang dipilih', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('Nama file kosong', 'error')
            return redirect(request.url)

        if file:
            try:
                # Baca File
                if file.filename.endswith('.csv'):
                    df_upload = pd.read_csv(file)
                elif file.filename.endswith(('.xls', '.xlsx')):
                    df_upload = pd.read_excel(file)
                else:
                    flash('Format file harus .csv atau .xlsx', 'error')
                    return redirect(request.url)

                # --- PROSES LATIH MODEL (SAMA SEPERTI SEBELUMNYA) ---
                if not os.path.exists('data_latih.csv'):
                    flash('Data Latih tidak ditemukan!', 'error')
                    return redirect(request.url)

                df_train = pd.read_csv('data_latih.csv')
                fitur_cols = [HEADER_JK, HEADER_IPK1, HEADER_IPK2, HEADER_IPK3, HEADER_IPK4, HEADER_SKS, HEADER_ULANG]
                X = df_train[fitur_cols].copy()
                y = df_train[HEADER_TARGET].astype(str).str.strip().str.upper()
                X[HEADER_JK] = X[HEADER_JK].astype(str).str.strip().str.upper()

                peta_jk = {'L': 1, 'P': 0, 'LAKI-LAKI': 1, 'PEREMPUAN': 0}
                X[HEADER_JK] = X[HEADER_JK].map(peta_jk).fillna(0)
                y_encoded = y.map({'TERLAMBAT': 0, 'TEPAT WAKTU': 1})
                
                valid_idx = ~y_encoded.isnull()
                X = X[valid_idx]
                y_encoded = y_encoded[valid_idx]

                model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
                model.fit(X, y_encoded)

                # --- LOOPING PREDIKSI USER ---
                for index, row in df_upload.iterrows():
                    try:
                        nim = row['NIM']
                        nama = row['NAMA'] if 'NAMA' in row else '-'
                        input_jk_raw = str(row['JK']).strip().upper()
                        jk_encoded = peta_jk.get(input_jk_raw, 0)
                        
                        input_vector = [[
                            jk_encoded,
                            float(row['IPK_SMT1']),
                            float(row['IPK_SMT2']),
                            float(row['IPK_SMT3']),
                            float(row['IPK_SMT4']),
                            int(row['TOTAL_SKS']),
                            int(row['MENGULANG'])
                        ]]

                        prob_tepat = model.predict_proba(input_vector)[:, 1][0]
                        
                        # Logika Boosting
                        ipk_avg = np.mean([row['IPK_SMT1'], row['IPK_SMT2'], row['IPK_SMT3'], row['IPK_SMT4']])
                        if ipk_avg >= 3.25 and int(row['MENGULANG']) == 0:
                            if prob_tepat < 0.75:
                                prob_tepat = 0.75 + (prob_tepat * 0.1)
                        
                        persen = round(prob_tepat * 100, 1)
                        if persen > 99: persen = 99.9
                        
                        status = 'TEPAT WAKTU' if persen > 70 else 'TERLAMBAT'
                        
                        hasil_massal.append({
                            'NIM': nim,
                            'NAMA': nama,
                            'JK': input_jk_raw,
                            'IPK_SMT1': row['IPK_SMT1'],  
                            'IPK_SMT2': row['IPK_SMT2'],  
                            'IPK_SMT3': row['IPK_SMT3'],  
                            'IPK_SMT4': row['IPK_SMT4'],  
                            'TOTAL_SKS': int(row['TOTAL_SKS']), 
                            'MENGULANG': int(row['MENGULANG']), 
                            'IPK_RATA': round(ipk_avg, 2),
                            'PREDIKSI': status,
                            'PERSEN': persen
                        })
                    except Exception as e:
                        print(f"Error pada baris {index}: {e}")
                        continue
                
                # --- HITUNG STATISTIK VISUALISASI JIKA ADA HASIL ---
                if hasil_massal:
                    df_res = pd.DataFrame(hasil_massal)
                    total_siswa = len(df_res)
                    tepat_waktu = df_res[df_res['PREDIKSI'] == 'TEPAT WAKTU']
                    terlambat = df_res[df_res['PREDIKSI'] == 'TERLAMBAT']

                    stats = {
                        'total': total_siswa,
                        'tepat_count': len(tepat_waktu),
                        'telat_count': len(terlambat),
                        'tepat_pct': round((len(tepat_waktu) / total_siswa) * 100, 1),
                        'telat_pct': round((len(terlambat) / total_siswa) * 100, 1),
                        
                        # Data Rata-rata untuk Bar Chart
                        'avg_ipk_tepat': round(tepat_waktu['IPK_RATA'].mean(), 2) if not tepat_waktu.empty else 0,
                        'avg_ipk_telat': round(terlambat['IPK_RATA'].mean(), 2) if not terlambat.empty else 0,
                        'avg_ulang_tepat': round(tepat_waktu['MENGULANG'].mean(), 1) if not tepat_waktu.empty else 0,
                        'avg_ulang_telat': round(terlambat['MENGULANG'].mean(), 1) if not terlambat.empty else 0,
                    }

                    # Simpan Excel
                    try:
                        df_res.to_excel('hasil_prediksi.xlsx', index=False)
                        flash(f"Berhasil memproses {len(hasil_massal)} data.", "success")
                    except Exception as e:
                        flash(f"Berhasil proses, gagal simpan Excel: {e}", "warning")
                else:
                    flash("Tidak ada data valid yang bisa diproses.", "error")

            except Exception as e:
                flash(f"Gagal membaca file: {e}", "error")

    # Render template dengan membawa data hasil & stats
    return render_template('prediksi_massal.html', hasil=hasil_massal, stats=stats)

@app.route('/download_hasil')
def download_hasil():
    if 'login' not in session:
        return redirect(url_for('login'))
    path_file = 'hasil_prediksi.xlsx'
    if os.path.exists(path_file):
        return send_file(path_file, as_attachment=True)
    else:
        flash("File hasil belum tersedia.", "error")
        return redirect(url_for('prediksi_massal'))

if __name__ == '__main__':
    app.run(debug=True)