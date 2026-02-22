-- Drop tables if they exist to start fresh
DROP TABLE IF EXISTS votes;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS settings;
DROP TABLE IF EXISTS candidates;

-- Create Candidates Table
CREATE TABLE candidates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dept TEXT NOT NULL,
    description TEXT,
    image_path TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Create Votes Table
CREATE TABLE votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reg_no TEXT NOT NULL UNIQUE,
    candidate_id TEXT NOT NULL,
    reason TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (candidate_id) REFERENCES candidates(id)
);

-- Create Students Table (For Validation)
CREATE TABLE students (
    reg_no TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dept TEXT NOT NULL,
    dob TEXT NOT NULL
);

-- Create Settings Table (For Admin Controls)
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT
);