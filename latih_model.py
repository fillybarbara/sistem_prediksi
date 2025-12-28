import pandas as pd
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# ==========================================================
# KONFIGURASI
# ==========================================================
NAMA_FILE = 'data_latih.csv'       
KOLOM_TARGET = 'STATUS_KELULUSAN'  
FITUR = ['JK', 'IPK_SMT1', 'IPK_SMT2', 'IPK_SMT3', 'IPK_SMT4', 'TOTAL_SKS', 'MENGULANG']
# ==========================================================

print(f"--- MULAI PROSES SESUAI METODOLOGI BAB 3 ---\n")

# [IMPLEMENTASI 3.4.1: Tahap Pra-pemrosesan Data]
print(f"1. [Bab 3.4.1] Membaca & Pra-pemrosesan Data...")
try:
    df = pd.read_csv(NAMA_FILE)
    
    # a. Data Cleaning
    df.dropna(inplace=True) 

    # --- REVISI: DATA TRANSFORMATION (0 dan 1) ---
    print("   - Data Transformation: Mengubah JK menjadi angka (L=1, P=0)...")
    
    # Mapping agar mesin mengerti (Layar tetap huruf, mesin baca angka)
    # Saya tambahkan variasi jaga-jaga jika datanya 'Laki-laki' atau 'Perempuan'
    peta_jk = {'L': 1, 'P': 0, 'Laki-laki': 1, 'Perempuan': 0}
    
    # Terapkan perubahan
    df['JK'] = df['JK'].map(peta_jk)
    
    # Handle jika ada data yang tidak dikenal (misal typo), ubah jadi 0
    df['JK'] = df['JK'].fillna(0)

    # b. Feature Selection
    X = df[FITUR]
    y = df[KOLOM_TARGET]
    print(f"   - Feature Selection: Siap menggunakan 7 fitur atribut.")

except Exception as e:
    print(f"   ERROR PADA PREPROCESSING: {e}")
    exit()


# [IMPLEMENTASI 3.4.2: Tahap Pemodelan]
print("\n2. [Bab 3.4.2] Tahap Pemodelan...")

# a. Data Splitting (80:20)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
print(f"   - Data Splitting (80:20):")
print(f"     > Data Latih: {len(X_train)} baris")
print(f"     > Data Uji:   {len(X_test)} baris")

# b. Training Model
print("   - Training Model: Melatih Random Forest Classifier...")
rf_model = RandomForestClassifier(n_estimators=100, random_state=42)


# [IMPLEMENTASI 3.4.3: Tahap Evaluasi Model]
print("\n3. [Bab 3.4.3] Tahap Evaluasi Model...")

# a. Cross-Validation (K-Fold = 10)
try:
    print("   - Melakukan Cross-Validation (K-Fold=10)...")
    cv_scores = cross_val_score(rf_model, X, y, cv=10)
    print(f"     > Rata-rata Akurasi (10-Fold): {cv_scores.mean()*100:.2f}%")
except ValueError as ve:
    print(f"     Warning CrossVal: {ve}")

# Latih ulang model untuk finalisasi
rf_model.fit(X_train, y_train)

# b. Confusion Matrix & Laporan
print("   - Menghitung Hasil Pengujian...")
y_pred = rf_model.predict(X_test)

acc = accuracy_score(y_test, y_pred)
print(f"     > Akurasi pada Data Uji: {acc*100:.2f}%")

cm = confusion_matrix(y_test, y_pred)
print("\n   [Tabel Confusion Matrix]")
print(cm)

print("\n   [Classification Report]")
print(classification_report(y_test, y_pred))


# [FINALISASI]
print("\n4. Finalisasi...")
nama_model = 'random_forest_model.pkl'
joblib.dump(rf_model, nama_model)
print(f"   BERHASIL! Model disimpan ke '{nama_model}'.")