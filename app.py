import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
# In production, a secure random key should be used
app.secret_key = os.environ.get('SECRET_KEY', 'ioi_singapore_secret_key_1337')

# Resolve database path from environment or default to local file
DB_PATH = os.environ.get('DB_PATH', 'ioi.db')

def get_db_connection():
    """Establish a connection to the SQLite database with row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def bootstrap_database():
    """Checks if the database exists. If not, initializes schema and seeds data from CSVs."""
    db_exists = os.path.exists(DB_PATH)
    
    # Import initialization helpers
    from import_data import init_db, import_csv_data
    
    if not db_exists:
        print(f"Database not found at {DB_PATH}. Initializing database...")
        init_db(DB_PATH)
        
        # Look for local CSV files to seed the data
        base_dir = os.path.dirname(os.path.abspath(__file__))
        contestants_csv = os.path.join(base_dir, 'contestants.csv')
        contest_info_csv = os.path.join(base_dir, 'contest_info.csv')
        
        if os.path.exists(contestants_csv) and os.path.exists(contest_info_csv):
            print("Seeding database with initial CSV files...")
            import_csv_data(DB_PATH, contestants_csv, contest_info_csv)
            print("Database successfully seeded.")
        else:
            print("Warning: CSV files not found. Database initialized as empty.")
    else:
        # Ensure schema tables exist even if file was empty
        init_db(DB_PATH)

# Bootstrap the database on application startup
bootstrap_database()

@app.route('/')
def index():
    """Leaderboard page showing all contest info, statistics, and filters."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Fetch all contest entries joined with contestant details, sorted by latest year
    # and highest absolute score
    cursor.execute('''
        SELECT 
            ci.year, 
            ci.contestant_id, 
            c.name AS contestant_name, 
            ci.score_abs, 
            ci.score_rel, 
            ci.rank_abs, 
            ci.rank_rel, 
            ci.award
        FROM ContestInfo ci
        JOIN Contestant c ON ci.contestant_id = c.id
        ORDER BY ci.year DESC, ci.score_abs DESC
    ''')
    entries = cursor.fetchall()
    
    # Calculate statistics for the dashboard cards
    total_contestants = cursor.execute('SELECT COUNT(*) FROM Contestant').fetchone()[0]
    total_entries = cursor.execute('SELECT COUNT(*) FROM ContestInfo').fetchone()[0]
    gold_medals = cursor.execute(
        "SELECT COUNT(*) FROM ContestInfo WHERE award LIKE '%Gold%'"
    ).fetchone()[0]
    latest_year = cursor.execute('SELECT MAX(year) FROM ContestInfo').fetchone()[0] or 'N/A'
    
    # Get unique years for the filter dropdown
    cursor.execute('SELECT DISTINCT year FROM ContestInfo ORDER BY year DESC')
    years = [row['year'] for row in cursor.fetchall()]
    
    conn.close()
    
    stats = {
        'total_contestants': total_contestants,
        'total_entries': total_entries,
        'gold_medals': gold_medals,
        'latest_year': latest_year
    }
    
    return render_template('index.html', entries=entries, stats=stats, years=years)

@app.route('/add_contestant', methods=['GET', 'POST'])
def add_contestant():
    """Register a new contestant."""
    if request.method == 'POST':
        c_id_raw = request.form.get('contestant_id', '').strip()
        name = request.form.get('name', '').strip()
        
        if not name:
            flash('Contestant name is required.', 'error')
            return redirect(url_for('add_contestant'))
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # ID generation/validation
        if c_id_raw:
            try:
                c_id = int(c_id_raw)
                if c_id <= 0:
                    flash('Contestant ID must be a positive integer.', 'error')
                    conn.close()
                    return redirect(url_for('add_contestant'))
            except ValueError:
                flash('Invalid Contestant ID format.', 'error')
                conn.close()
                return redirect(url_for('add_contestant'))
                
            # Check if ID already exists
            existing = cursor.execute('SELECT 1 FROM Contestant WHERE id = ?', (c_id,)).fetchone()
            if existing:
                flash(f'Contestant ID {c_id} is already in use.', 'error')
                conn.close()
                return redirect(url_for('add_contestant'))
        else:
            # Auto-generate ID: Find max ID and add 1, default to 1000 if empty
            max_id = cursor.execute('SELECT MAX(id) FROM Contestant').fetchone()[0]
            c_id = (max_id + 1) if max_id is not None else 1000
            
        try:
            cursor.execute('INSERT INTO Contestant (id, name) VALUES (?, ?)', (c_id, name))
            conn.commit()
            flash(f'Successfully added contestant: {name} (ID: {c_id})', 'success')
        except sqlite3.Error as e:
            flash(f'Database error: {str(e)}', 'error')
        finally:
            conn.close()
            
        return redirect(url_for('index'))
        
    return render_template('add_contestant.html')

@app.route('/add_contest_info', methods=['GET', 'POST'])
def add_contest_info():
    """Add a new contest information entry."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        contestant_id_raw = request.form.get('contestant_id', '').strip()
        year_raw = request.form.get('year', '').strip()
        score_abs_raw = request.form.get('score_abs', '').strip()
        score_rel = request.form.get('score_rel', '').strip() or None
        rank_abs = request.form.get('rank_abs', '').strip() or None
        rank_rel = request.form.get('rank_rel', '').strip() or None
        award = request.form.get('award', '').strip() or None
        
        # Validations
        if not contestant_id_raw or not year_raw:
            flash('Contestant and Year are required fields.', 'error')
            conn.close()
            return redirect(url_for('add_contest_info'))
            
        try:
            contestant_id = int(contestant_id_raw)
            year = int(year_raw)
        except ValueError:
            flash('Invalid format for Contestant ID or Year.', 'error')
            conn.close()
            return redirect(url_for('add_contest_info'))
            
        score_abs = None
        if score_abs_raw:
            try:
                score_abs = float(score_abs_raw)
            except ValueError:
                flash('Absolute score must be a number.', 'error')
                conn.close()
                return redirect(url_for('add_contest_info'))
                
        # Validate that the contestant exists
        contestant = cursor.execute('SELECT 1 FROM Contestant WHERE id = ?', (contestant_id,)).fetchone()
        if not contestant:
            flash('The selected contestant does not exist.', 'error')
            conn.close()
            return redirect(url_for('add_contest_info'))
            
        try:
            cursor.execute('''
                INSERT INTO ContestInfo 
                (year, contestant_id, score_abs, score_rel, rank_abs, rank_rel, award)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (year, contestant_id, score_abs, score_rel, rank_abs, rank_rel, award))
            conn.commit()
            flash('Successfully recorded contest entry.', 'success')
        except sqlite3.Error as e:
            flash(f'Database error: {str(e)}', 'error')
        finally:
            conn.close()
            
        return redirect(url_for('index'))
        
    # GET: fetch contestants list sorted by name for dropdown selection
    cursor.execute('SELECT id, name FROM Contestant ORDER BY name ASC')
    contestants = cursor.fetchall()
    conn.close()
    
    return render_template('add_contest_info.html', contestants=contestants)

if __name__ == '__main__':
    # Local development server settings
    # Binds to 0.0.0.0 and defaults to port 5000 if PORT is not set
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
