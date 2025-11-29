import mysql.connector
from mysql.connector import Error
import datetime
import secrets
import base64
import io
from flask import Flask, jsonify, render_template, request, send_file
from flask_cors import CORS
from collections import defaultdict

# --- INISIALISASI APLIKASI ---
app = Flask(__name__)
CORS(app)

# --- KONFIGURASI DATABASE (LOCALHOST) ---
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Kosongkan jika default XAMPP
    'database': 'smartlock_db'
}

# PIN RAHASIA UTAMA
CORRECT_PIN = "1234"

# --- BAGIAN 1: FUNGSI BANTUAN DATABASE (HELPER) ---

def get_db_conn():
    try:
        conn = mysql.connector.connect(**db_config)
        return conn
    except Error as e:
        print(f"Error koneksi ke MySQL: {e}")
        return None

def process_image_data(base64_string):
    """Mengubah string Base64 dari frontend menjadi bytes untuk database"""
    if not base64_string:
        return None
    try:
        # Hapus header data url jika ada (data:image/jpeg;base64,...)
        if "base64," in base64_string:
            base64_string = base64_string.split("base64,")[1]
        
        # Decode menjadi bytes
        return base64.b64decode(base64_string)
    except Exception as e:
        print(f"Gagal memproses gambar: {e}")
        return None

def log_activity(action, success, snapshot_blob=None):
    conn = None
    cursor = None
    try:
        conn = get_db_conn()
        if conn:
            cursor = conn.cursor()
            # UPDATE: Menyimpan data BLOB (Binary Large Object)
            query = "INSERT INTO logs (action, timestamp, success, snapshot_data) VALUES (%s, %s, %s, %s)"
            values = (action, datetime.datetime.now(), success, snapshot_blob)
            cursor.execute(query, values)
            conn.commit()
    except Error as e:
        print(f"Error logging activity: {e}")
    finally:
        if cursor: cursor.close()
        if conn and conn.is_connected(): conn.close()

# UPDATE: _perform_lock sekarang menerima snapshot_blob
def _perform_lock(conn, reason="lock", snapshot_blob=None):
    cursor = conn.cursor()
    query = "UPDATE door_status SET locked = %s, last_access = %s WHERE id = %s"
    values = (True, datetime.datetime.now(), 1)
    cursor.execute(query, values)
    conn.commit()
    
    # Simpan log dengan gambar jika ada
    log_activity(reason, True, snapshot_blob)
    cursor.close()
    print(f"LOCK: Pintu telah terkunci (Alasan: {reason}).")

def _perform_unlock(conn, reason="unlock", snapshot_blob=None):
    cursor = conn.cursor()
    query = "UPDATE door_status SET locked = %s, last_access = %s WHERE id = %s"
    values = (False, datetime.datetime.now(), 1)
    cursor.execute(query, values)
    conn.commit()
    
    # Kirim data blob ke fungsi log
    log_activity(reason, True, snapshot_blob)
    cursor.close()
    print(f"UNLOCK: Pintu telah dibuka (Alasan: {reason}).")

# --- BAGIAN 2: HALAMAN WEB & IMAGE SERVING ---

@app.route('/')
def index():
    return render_template('index.html')

# ENDPOINT BARU: Mengambil gambar dari database berdasarkan ID Log
@app.route('/logs/image/<int:log_id>')
def get_log_image(log_id):
    conn = None
    try:
        conn = get_db_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT snapshot_data FROM logs WHERE id = %s", (log_id,))
        record = cursor.fetchone()
        
        if record and record[0]:
            # Mengembalikan bytes sebagai file gambar
            return send_file(
                io.BytesIO(record[0]),
                mimetype='image/jpeg',
                as_attachment=False,
                download_name=f'snapshot_{log_id}.jpg'
            )
        else:
            return "No image found", 404
    except Error as e:
        return str(e), 500
    finally:
        if conn: conn.close()

# --- BAGIAN 3: API ENDPOINTS UTAMA ---

@app.route('/door/status', methods=['GET'])
def get_door_status():
    conn = None
    cursor = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "Koneksi database gagal"}), 500
            
        cursor = conn.cursor(dictionary=True) 
        
        # 1. AMBIL DATA
        cursor.execute("SELECT locked, last_access FROM door_status WHERE id = 1")
        status = cursor.fetchone()
        cursor.execute("SELECT auto_lock_delay, schedule_enabled, schedule_lock_time, schedule_unlock_time, active_days FROM config WHERE id = 1")
        config = cursor.fetchone()
        
        if not status or not config: return jsonify({"error": "Data belum siap"}), 500

        is_locked = bool(status['locked'])
        last_access_time = status['last_access']
        delay_seconds = config['auto_lock_delay']

        # 2. LOGIKA AUTO-LOCK
        if not is_locked and delay_seconds > 0:
            time_since_unlocked = datetime.datetime.now() - last_access_time
            if time_since_unlocked.total_seconds() > delay_seconds:
                # Auto lock biasanya tidak ada selfie, jadi snapshot_blob None
                _perform_lock(conn, "lock (auto)")
                # Refresh status local variable
                status['locked'] = True
        
        # 3. LOGIKA JADWAL (SCHEDULE)
        if config['schedule_enabled']:
            now = datetime.datetime.now()
            current_day_code = now.strftime('%a').lower() # mon, tue...
            active_days_list = config['active_days'].split(',') if config['active_days'] else []
            
            # Hanya jalankan jadwal jika hari ini aktif
            if current_day_code in active_days_list:
                current_time_str = now.strftime('%H:%M')
                sch_lock = str(config['schedule_lock_time'])[:5]
                sch_unlock = str(config['schedule_unlock_time'])[:5]

                if current_time_str == sch_lock and not is_locked:
                    _perform_lock(conn, "lock (schedule)")
                    status['locked'] = True
                elif current_time_str == sch_unlock and is_locked:
                    _perform_unlock(conn, "unlock (schedule)")
                    status['locked'] = False
                
        status['locked'] = bool(status['locked'])
        return jsonify(status)
    
    except Error as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

# UPDATE: Endpoint Lock sekarang menerima JSON body untuk gambar
@app.route('/door/lock', methods=['POST'])
def lock_door():
    conn = None
    try:
        # Coba ambil data JSON jika ada (untuk foto selfie)
        data = request.get_json(silent=True)
        image_base64 = data.get('image') if data else None
        
        # Proses konversi gambar
        image_blob = process_image_data(image_base64)
        
        conn = get_db_conn()
        if not conn: return jsonify({"error": "Koneksi database gagal"}), 500
        
        # Panggil _perform_lock dengan data gambar
        _perform_lock(conn, "lock (manual)", image_blob)
        return jsonify({"success": True, "message": "Door locked"})
    except Error as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn: conn.close()

@app.route('/door/unlock', methods=['POST'])
def unlock_door():
    data = request.get_json()
    pin_input = data.get('pin')
    image_base64 = data.get('image') # Menerima foto selfie
    
    # Proses konversi gambar
    image_blob = process_image_data(image_base64)
    
    conn = None
    cursor = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "Koneksi database gagal"}), 500
        
        access_granted = False
        unlock_reason = "unlock (manual)"

        # 1. Cek Master PIN
        if pin_input == CORRECT_PIN:
            access_granted = True
        
        # 2. Cek OTP (Jika Master PIN salah)
        if not access_granted:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id FROM otp_codes WHERE code = %s AND is_used = 0", (pin_input,))
            otp_record = cursor.fetchone()
            
            if otp_record:
                access_granted = True
                unlock_reason = "unlock (OTP)"
                # Tandai OTP sebagai sudah digunakan
                cursor.execute("UPDATE otp_codes SET is_used = 1 WHERE id = %s", (otp_record['id'],))
                conn.commit()

        if access_granted:
            _perform_unlock(conn, unlock_reason, image_blob)
            return jsonify({"success": True, "message": "Door unlocked"})
        else:
            log_activity("unlock (fail)", False, image_blob)
            return jsonify({"success": False, "message": "Invalid PIN"}), 401
            
    except Error as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

# --- FITUR BARU: GENERATE OTP ---
@app.route('/otp/generate', methods=['POST'])
def generate_otp():
    conn = None
    try:
        # Generate 6 digit angka random
        new_otp = ''.join([str(secrets.randbelow(10)) for _ in range(6)])
        
        conn = get_db_conn()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO otp_codes (code, created_at, is_used) VALUES (%s, %s, 0)", (new_otp, datetime.datetime.now()))
        conn.commit()
        
        return jsonify({"success": True, "otp": new_otp})
    except Error as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn: conn.close()


# --- BAGIAN 4: CONFIG & LOGS ---

@app.route('/logs', methods=['GET'])
def get_logs():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
            
        cursor = conn.cursor(dictionary=True)
        # Cek apakah ada gambar (snapshot_data tidak NULL) -> has_image
        query = "SELECT id, action, timestamp, success, (snapshot_data IS NOT NULL) as has_image FROM logs ORDER BY timestamp DESC LIMIT 20"
        cursor.execute(query)
        logs = cursor.fetchall()
        
        for log in logs:
            log['success'] = bool(log['success'])
            log['has_image'] = bool(log['has_image'])
            
        return jsonify(logs)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

# === MODIFIKASI: DELETE LOGS TERPILIH ===
@app.route('/logs/delete', methods=['POST'])
def delete_selected_logs():
    data = request.get_json()
    log_ids = data.get('ids', [])
    
    if not log_ids:
        return jsonify({"success": False, "message": "Tidak ada log yang dipilih"})
        
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
            
        cursor = conn.cursor()
        
        # Membuat placeholder string dinamis (%s, %s, %s) sesuai jumlah ID
        format_strings = ','.join(['%s'] * len(log_ids))
        
        # Query untuk menghapus hanya ID yang ada di list
        query = "DELETE FROM logs WHERE id IN (%s)" % format_strings
        
        # Eksekusi dengan tuple log_ids untuk mencegah SQL Injection
        cursor.execute(query, tuple(log_ids))
        conn.commit()
        
        rows_deleted = cursor.rowcount
        return jsonify({"success": True, "message": f"{rows_deleted} log berhasil dihapus"})
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()
# ========================================

@app.route('/health', methods=['GET'])
def health_check():
    conn = None
    try:
        conn = get_db_conn()
        if conn and conn.is_connected():
            return jsonify({"status": "online", "database": "MySQL connected"})
        else:
            return jsonify({"status": "offline", "database": "MySQL connection failed"}), 503
    finally:
        if conn: conn.close()

@app.route('/config', methods=['GET'])
def get_config():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT auto_lock_delay, schedule_enabled, schedule_lock_time, schedule_unlock_time, active_days FROM config WHERE id = 1")
        config = cursor.fetchone()
        
        if config:
            config['schedule_enabled'] = bool(config['schedule_enabled'])
            config['schedule_lock_time'] = str(config['schedule_lock_time'])
            config['schedule_unlock_time'] = str(config['schedule_unlock_time'])
            # Convert string "mon,tue" -> list ["mon", "tue"]
            config['days'] = config['active_days'].split(',') if config['active_days'] else []
                
        return jsonify(config)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

@app.route('/config', methods=['PUT'])
def update_config():
    data = request.get_json()
    conn = None
    try:
        new_delay = int(data.get('auto_lock_delay', 30))
        new_schedule_enabled = bool(data.get('schedule_enabled', False))
        new_schedule_lock = data.get('schedule_lock_time', '22:00')
        new_schedule_unlock = data.get('schedule_unlock_time', '06:00')
        
        # Convert list ["mon", "tue"] -> string "mon,tue"
        new_days_list = data.get('days', [])
        new_days_str = ",".join(new_days_list)
        
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
            
        cursor = conn.cursor()
        query = """
            UPDATE config 
            SET auto_lock_delay = %s, schedule_enabled = %s, schedule_lock_time = %s, 
                schedule_unlock_time = %s, active_days = %s, updated_at = %s 
            WHERE id = %s
        """
        values = (new_delay, new_schedule_enabled, new_schedule_lock, new_schedule_unlock, new_days_str, datetime.datetime.now(), 1)
        cursor.execute(query, values)
        conn.commit()
        return jsonify({"success": True, "message": "Pengaturan disimpan."})
    except (Error, ValueError, TypeError) as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

# --- BAGIAN 5: API ANALYTICS (TETAP ADA) ---

@app.route('/analytics/activity_by_hour', methods=['GET'])
def get_activity_by_hour():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
        
        query = "SELECT HOUR(timestamp) as hour, action, COUNT(*) as count FROM logs WHERE success = 1 GROUP BY hour, action"
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        
        hourly_stats = defaultdict(lambda: {"locks": 0, "unlocks": 0})
        for row in rows:
            hour_key = int(row['hour'])
            if 'lock' in row['action']:
                hourly_stats[hour_key]['locks'] += row['count']
            elif 'unlock' in row['action']:
                hourly_stats[hour_key]['unlocks'] += row['count']
        
        result = [{"hour": hour, "locks": hourly_stats[hour]['locks'], "unlocks": hourly_stats[hour]['unlocks']} for hour in range(24)]
        return jsonify(result)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

@app.route('/analytics/daily_activity', methods=['GET'])
def get_daily_activity():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
        query = "SELECT DATE(timestamp) as event_date, COUNT(*) as total_events FROM logs WHERE success = 1 GROUP BY event_date ORDER BY event_date DESC LIMIT 30"
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        result = []
        for row in rows:
            row['event_date'] = row['event_date'].isoformat()
            result.append(row)
        return jsonify(result)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

@app.route('/analytics/unlocked_duration', methods=['GET'])
def get_unlocked_duration():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
        
        query = """
            SELECT t1.timestamp AS unlocked_at,
                (SELECT MIN(t2.timestamp) FROM logs t2 
                 WHERE t2.timestamp > t1.timestamp AND t2.action LIKE 'lock%' AND t2.success = 1) AS locked_at
            FROM logs t1 WHERE t1.action LIKE 'unlock%' AND t1.success = 1
            ORDER BY t1.timestamp DESC LIMIT 50 
        """
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        durations = []
        for row in rows:
            unlocked_at_obj = row['unlocked_at']
            locked_at_obj = row['locked_at']
            duration_minutes = None
            if locked_at_obj:
                duration = locked_at_obj - unlocked_at_obj
                duration_minutes = round(duration.total_seconds() / 60, 1)
            durations.append({
                "unlocked_at": unlocked_at_obj.isoformat(),
                "locked_at": locked_at_obj.isoformat() if locked_at_obj else None,
                "duration_minutes": duration_minutes
            })
        return jsonify(durations)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

@app.route('/analytics/threats', methods=['GET'])
def get_threat_logs():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
        query = "SELECT timestamp, action FROM logs WHERE success = 0 ORDER BY timestamp DESC LIMIT 50"
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        rows = cursor.fetchall()
        threats = []
        for row in rows:
            threats.append({"timestamp": row['timestamp'].isoformat(), "action": row['action']})
        return jsonify(threats)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

@app.route('/analytics/total_counts', methods=['GET'])
def get_total_counts():
    conn = None
    try:
        conn = get_db_conn()
        if not conn: return jsonify({"error": "DB Error"}), 500
        query = """SELECT 
                (SELECT COUNT(*) FROM logs WHERE success = 1 AND action LIKE 'unlock%') AS total_unlocks,
                (SELECT COUNT(*) FROM logs WHERE success = 1 AND action LIKE 'lock%') AS total_locks"""
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query)
        counts = cursor.fetchone()
        if not counts: return jsonify({"total_locks": 0, "total_unlocks": 0})
        return jsonify(counts)
    except Error as e: 
        return jsonify({"error": str(e)}), 500
    finally: 
        if conn: conn.close()

if __name__ == '__main__':
    app.run(debug=True, port=5000)