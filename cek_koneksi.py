import mysql.connector

print("--- 1. MEMULAI TES KONEKSI ---")

try:
    # Kita coba konek dengan timeout pendek (5 detik)
    conn = mysql.connector.connect(
        host='192.168.1.211',
        user='root',
        password='',
        database='db_prediksi',
        connection_timeout=5
    )
    
    if conn.is_connected():
        print("--- 2. BERHASIL! KONEKSI AMAN ---")
        print(f"Versi Server MySQL: {conn.get_server_info()}")
        cursor = conn.cursor()
        cursor.execute("SELECT DATABASE();")
        record = cursor.fetchone()
        print(f"Terhubung ke database: {record}")
        cursor.close()
        conn.close()
        print("--- 3. KONEKSI DITUTUP ---")

except mysql.connector.Error as e:
    print("\n!!! GAGAL KONEKSI !!!")
    print(f"Pesan Error: {e}")

except Exception as e:
    print(f"\nError Lainnya: {e}")

input("\nTekan Enter untuk keluar...")