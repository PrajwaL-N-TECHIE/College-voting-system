from flask import Flask, request, jsonify, g, send_file
import sqlite3
import os
import csv
import io
from datetime import datetime

app = Flask(__name__)
DATABASE = 'voting.db'

# --- Pre-seeded Data (10 Students with DOB) ---
INITIAL_STUDENTS = [
    ('21UCS101', 'Aarav Sharma', 'CS', '2000-05-15'),
    ('21UCS102', 'Vivaan Gupta', 'CS', '2000-08-22'),
    ('21UCS103', 'Aditya Kumar', 'CS', '2000-03-10'),
    ('21ENG201', 'Diya Reddy', 'English', '2001-01-30'),
    ('21ENG202', 'Ananya Patel', 'English', '2000-11-18'),
    ('21ENG203', 'Saanvi Singh', 'English', '2000-07-05'),
    ('21COM301', 'Rohan Mehta', 'Commerce', '2001-02-14'),
    ('21COM302', 'Ishaan Joshi', 'Commerce', '2000-09-25'),
    ('21COM303', 'Vihaan Malhotra', 'Commerce', '2000-12-08'),
    ('21COM304', 'Arjun Verma', 'Commerce', '2001-04-03')
]

# Initial Candidates
INITIAL_CANDIDATES = [
    ('c1', 'Arun Kumar', 'CS', 'Focusing on digital campus initiatives and better Wi-Fi.', ''),
    ('c2', 'Priya Lakshmi', 'English', 'Promoting cultural events, arts, and library modernization.', ''),
    ('c3', 'Vikram Singh', 'Commerce', 'Enhancing industry tie-ups, internships, and cafeteria food.', '')
]

# --- Database Helper Functions ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """Initialize DB and seed with students and default settings"""
    with app.app_context():
        db = get_db()
        with open('schema.sql', mode='r') as f:
            db.cursor().executescript(f.read())
        
        # Seed Students with DOB
        db.executemany('INSERT OR IGNORE INTO students (reg_no, name, dept, dob) VALUES (?, ?, ?, ?)', INITIAL_STUDENTS)
        
        # Seed Candidates
        db.executemany('INSERT OR IGNORE INTO candidates (id, name, dept, description, image_path) VALUES (?, ?, ?, ?, ?)', INITIAL_CANDIDATES)
        
        # Seed Settings
        db.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('show_results', '0')")
        
        db.commit()
        print("Database initialized with students, candidates, and default settings.")

# --- Routes ---

@app.route('/')
def index():
    return open('index.html', 'r', encoding='utf-8').read()

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    reg_no = data.get('regNo')
    dob = data.get('dob')
    
    db = get_db()
    
    # 1. Validate Student Exists with DOB
    student = db.execute('SELECT * FROM students WHERE reg_no = ? AND dob = ?', (reg_no, dob)).fetchone()
    if not student:
        return jsonify({'error': 'Invalid Register Number or Date of Birth. Access Denied.'}), 401
    
    # 2. Check if already voted
    vote = db.execute('SELECT * FROM votes WHERE reg_no = ?', (reg_no,)).fetchone()
    
    # 3. Check if results are public
    setting = db.execute("SELECT value FROM settings WHERE key='show_results'").fetchone()
    results_public = setting['value'] == '1' if setting else False

    return jsonify({
        'status': 'success',
        'name': student['name'],
        'hasVoted': vote is not None,
        'resultsPublic': results_public
    })

@app.route('/api/vote', methods=['POST'])
def vote():
    data = request.json
    reg_no = data.get('regNo')
    candidate_id = data.get('candidateId')
    reason = data.get('reason')
    
    db = get_db()
    
    # Double check duplicate
    if db.execute('SELECT 1 FROM votes WHERE reg_no = ?', (reg_no,)).fetchone():
        return jsonify({'error': 'Already voted'}), 400
        
    db.execute(
        'INSERT INTO votes (reg_no, candidate_id, reason) VALUES (?, ?, ?)',
        (reg_no, candidate_id, reason)
    )
    db.commit()
    
    return jsonify({'status': 'success'})

@app.route('/api/results', methods=['GET'])
def results():
    db = get_db()
    
    # Check if results are allowed
    is_admin = request.args.get('admin') == 'true'
    setting = db.execute("SELECT value FROM settings WHERE key='show_results'").fetchone()
    results_public = setting['value'] == '1' if setting else False
    
    if not is_admin and not results_public:
        return jsonify({'status': 'pending', 'message': 'Results have not been announced yet.'})
    
    # Fetch Counts
    cur = db.execute('SELECT candidate_id, COUNT(*) as count FROM votes GROUP BY candidate_id')
    counts = {row['candidate_id']: row['count'] for row in cur.fetchall()}
    
    return jsonify({
        'status': 'published',
        'counts': counts,
        'isPublic': results_public
    })

# --- Admin Routes ---

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    if data.get('username') == 'admin' and data.get('password') == 'admin123':
        return jsonify({'status': 'success'})
    return jsonify({'error': 'Invalid Admin Credentials'}), 401

@app.route('/api/admin/toggle', methods=['POST'])
def toggle_results():
    data = request.json
    new_status = '1' if data.get('show') else '0'
    
    db = get_db()
    db.execute("UPDATE settings SET value = ? WHERE key = 'show_results'", (new_status,))
    db.commit()
    
    return jsonify({'status': 'success', 'resultsPublic': new_status == '1'})

# --- New Candidate Management Routes ---

@app.route('/api/admin/candidates', methods=['GET'])
def get_candidates():
    db = get_db()
    candidates = db.execute('SELECT * FROM candidates ORDER BY created_at').fetchall()
    return jsonify([dict(candidate) for candidate in candidates])

@app.route('/api/admin/candidates', methods=['POST'])
def add_candidate():
    data = request.json
    candidate_id = data.get('id')
    name = data.get('name')
    dept = data.get('dept')
    description = data.get('description', '')
    image_path = data.get('image_path', '')
    
    db = get_db()
    try:
        db.execute(
            'INSERT INTO candidates (id, name, dept, description, image_path) VALUES (?, ?, ?, ?, ?)',
            (candidate_id, name, dept, description, image_path)
        )
        db.commit()
        return jsonify({'status': 'success'})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Candidate ID already exists'}), 400

@app.route('/api/admin/candidates/<candidate_id>', methods=['DELETE'])
def delete_candidate(candidate_id):
    db = get_db()
    
    # Check if candidate has votes
    votes = db.execute('SELECT COUNT(*) FROM votes WHERE candidate_id = ?', (candidate_id,)).fetchone()[0]
    if votes > 0:
        return jsonify({'error': 'Cannot delete candidate with existing votes'}), 400
    
    db.execute('DELETE FROM candidates WHERE id = ?', (candidate_id,))
    db.commit()
    return jsonify({'status': 'success'})

# --- New Report Download Route ---

@app.route('/api/admin/report')
def download_report():
    db = get_db()
    
    # Get all votes with student and candidate details
    votes = db.execute('''
        SELECT v.reg_no, s.name as student_name, s.dept as student_dept, 
               c.name as candidate_name, c.dept as candidate_dept, 
               v.reason, v.timestamp
        FROM votes v
        JOIN students s ON v.reg_no = s.reg_no
        JOIN candidates c ON v.candidate_id = c.id
        ORDER BY v.timestamp
    ''').fetchall()
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(['Register No', 'Student Name', 'Student Dept', 'Candidate Name', 'Candidate Dept', 'Reason', 'Timestamp'])
    
    # Write data
    for vote in votes:
        writer.writerow([vote['reg_no'], vote['student_name'], vote['student_dept'], 
                        vote['candidate_name'], vote['candidate_dept'], vote['reason'], vote['timestamp']])
    
    # Prepare response
    output.seek(0)
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=f'election_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )

# --- New System Reset Route ---

@app.route('/api/admin/reset', methods=['POST'])
def reset_system():
    db = get_db()
    
    # Delete all votes
    db.execute('DELETE FROM votes')
    
    # Reset settings
    db.execute("UPDATE settings SET value = '0' WHERE key = 'show_results'")
    
    db.commit()
    return jsonify({'status': 'success', 'message': 'System reset successfully. All votes cleared.'})

if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        init_db()
    app.run(debug=True, port=5000)