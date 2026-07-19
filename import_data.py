import os
import csv
import sqlite3

def init_db(db_path):
    """Create the SQLite database tables if they do not exist."""
    db_dir = os.path.dirname(db_path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create Contestant table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Contestant (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        )
    ''')
    
    # Create ContestInfo table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ContestInfo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER NOT NULL,
            contestant_id INTEGER NOT NULL,
            score_abs REAL,
            score_rel TEXT,
            rank_abs TEXT,
            rank_rel TEXT,
            award TEXT,
            FOREIGN KEY (contestant_id) REFERENCES Contestant(id)
        )
    ''')
    
    conn.commit()
    conn.close()

def import_csv_data(db_path, contestants_csv, contest_info_csv):
    """Import contestant and contest info records from CSV files into the database."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Import Contestant
    if os.path.exists(contestants_csv):
        with open(contestants_csv, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                c_id = int(row['id'].strip())
                name = row['name'].strip()
                # Use INSERT OR IGNORE to avoid duplicate key errors on initial seeds
                cursor.execute(
                    "INSERT OR IGNORE INTO Contestant (id, name) VALUES (?, ?)",
                    (c_id, name)
                )
    else:
        print(f"Warning: {contestants_csv} not found.")

    # 2. Import ContestInfo
    if os.path.exists(contest_info_csv):
        with open(contest_info_csv, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                year = int(row['year'].strip())
                contestant_id = int(row['contestant_id'].strip())
                
                # Convert empty strings to None/NULL
                score_abs = row['score_abs'].strip()
                score_abs = float(score_abs) if score_abs else None
                
                score_rel = row['score_rel'].strip() or None
                rank_abs = row['rank_abs'].strip() or None
                rank_rel = row['rank_rel'].strip() or None
                award = row['award'].strip() or None
                
                # Check if this record already exists to prevent duplicate imports
                cursor.execute('''
                    SELECT 1 FROM ContestInfo 
                    WHERE year = ? AND contestant_id = ? AND score_abs IS ? AND award IS ?
                ''', (year, contestant_id, score_abs, award))
                
                if not cursor.fetchone():
                    cursor.execute('''
                        INSERT INTO ContestInfo 
                        (year, contestant_id, score_abs, score_rel, rank_abs, rank_rel, award) 
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (year, contestant_id, score_abs, score_rel, rank_abs, rank_rel, award))
    else:
        print(f"Warning: {contest_info_csv} not found.")
        
    conn.commit()
    conn.close()

if __name__ == '__main__':
    # Default local testing paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    target_db = os.path.join(base_dir, 'ioi.db')
    contestants_f = os.path.join(base_dir, 'contestants.csv')
    contest_info_f = os.path.join(base_dir, 'contest_info.csv')
    
    print(f"Initializing database: {target_db}")
    init_db(target_db)
    
    print("Importing CSV data...")
    import_csv_data(target_db, contestants_f, contest_info_f)
    print("Import complete!")
