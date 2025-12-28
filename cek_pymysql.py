import pymysql

print("Mencoba koneksi dengan PyMySQL...")

try:
    conn = pymysql.connect(
        host='127.0.0.1',
        user='root',
        password='',
        database='db_prediksi'
    )
    print("BERHASIL! Koneksi Aman.")
    conn.close()
except Exception as e:
    print(f"Gagal: {e}")
    
input("Enter...")