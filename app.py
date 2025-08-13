# our_moments/app.py

import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
import uuid
from datetime import date
from werkzeug.utils import secure_filename # Import to secure filenames

# Initialize the Flask application
app = Flask(__name__)
app.secret_key = os.urandom(24)

# Define the path to the database and the uploads folder
DATABASE = 'instance/moments.db'
UPLOAD_FOLDER = 'uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the upload folder exists
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# --- Utility Functions for Database Interaction ---

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def get_user_by_username_and_shared_id(username, shared_id):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ? AND shared_id = ?', (username, shared_id)).fetchone()
    conn.close()
    return user

def get_user_count_in_space(shared_id):
    conn = get_db_connection()
    count = conn.execute('SELECT COUNT(*) FROM users WHERE shared_id = ?', (shared_id,)).fetchone()[0]
    conn.close()
    return count

def get_partner_username(current_user_id, shared_id):
    conn = get_db_connection()
    partner = conn.execute('SELECT username FROM users WHERE shared_id = ? AND id != ?', (shared_id, current_user_id)).fetchone()
    conn.close()
    return partner['username'] if partner else 'Partner'

def create_user(username, password_hash, shared_id):
    conn = get_db_connection()
    conn.execute('INSERT INTO users (username, password_hash, shared_id) VALUES (?, ?, ?)', (username, password_hash, shared_id))
    conn.commit()
    conn.close()

def add_memory(user_id, note, image_url, shared_id, date=None):
    conn = get_db_connection()
    if date:
        conn.execute('INSERT INTO memories (user_id, note, image_url, shared_id, timestamp) VALUES (?, ?, ?, ?, ?)', (user_id, note, image_url, shared_id, date))
    else:
        conn.execute('INSERT INTO memories (user_id, note, image_url, shared_id) VALUES (?, ?, ?, ?)', (user_id, note, image_url, shared_id))
    conn.commit()
    conn.close()

def get_all_memories_for_space(shared_id):
    conn = get_db_connection()
    memories = conn.execute('SELECT m.*, u.username FROM memories m JOIN users u ON m.user_id = u.id WHERE m.shared_id = ? ORDER BY m.timestamp DESC', (shared_id,)).fetchall()
    conn.close()
    return memories

# --- Flask Routes ---

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('home'))
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    username = request.form['username']
    password = request.form['password']
    shared_id = request.form['shared_id']

    if not shared_id:
        shared_id = str(uuid.uuid4())[:8]

    if get_user_count_in_space(shared_id) >= 2:
        return jsonify({'success': False, 'message': 'This shared ID already has two users. Please log in or create a new ID.'}), 403

    user = get_user_by_username_and_shared_id(username, shared_id)
    if user:
        return jsonify({'success': False, 'message': 'Username already exists for this shared ID.'}), 409

    password_hash = generate_password_hash(password)
    create_user(username, password_hash, shared_id)
    
    return jsonify({'success': True, 'message': 'Registration successful! You can now log in with your credentials and this ID.'}), 201

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']
    shared_id = request.form['shared_id']
    
    user = get_user_by_username_and_shared_id(username, shared_id)

    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['shared_id'] = user['shared_id']
        return jsonify({'success': True, 'message': 'Login successful!'}), 200
    else:
        return jsonify({'success': False, 'message': 'Invalid credentials or shared ID.'}), 401

@app.route('/home')
def home():
    if 'user_id' not in session or 'shared_id' not in session:
        return redirect(url_for('index'))
    
    partner_username = get_partner_username(session['user_id'], session['shared_id'])
    
    today_date = date.today().strftime('%Y-%m-%d')
    
    return render_template('home.html', username=session['username'], shared_id=session['shared_id'], partner_username=partner_username, today_date=today_date)

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('shared_id', None)
    return redirect(url_for('index'))

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg'}

@app.route('/api/memories', methods=['GET', 'POST'])
def api_memories():
    if 'user_id' not in session or 'shared_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    shared_id = session['shared_id']
    current_user_id = session['user_id']

    if request.method == 'POST':
        # Check for both note and image file
        note = request.form.get('note', '')
        image_file = request.files.get('image_file')
        image_url = ''

        if image_file and allowed_file(image_file.filename):
            # Generate a unique filename and save the file
            filename = str(uuid.uuid4()) + os.path.splitext(image_file.filename)[1]
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(filepath)
            image_url = url_for('uploaded_file', filename=filename)
        
        # Now save the memory with the URL path
        add_memory(current_user_id, note, image_url, shared_id, request.form.get('date'))
        return jsonify({'success': True}), 201
    
    if request.method == 'GET':
        memories = get_all_memories_for_space(shared_id)
        memories_list = [dict(row) for row in memories]
        return jsonify(memories_list), 200

# Route to serve the uploaded files
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True)