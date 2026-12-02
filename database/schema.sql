-- FindMate — Autonomous Lost & Found Investigation Agent Schema (MySQL / Reference DDL)
-- Note: SQLAlchemy automatically initializes tables on startup for SQLite/MySQL/Postgres.

CREATE DATABASE IF NOT EXISTS findmate;
USE findmate;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    student_id VARCHAR(50),
    phone VARCHAR(30),
    campus_zone VARCHAR(120),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lost_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    item_name VARCHAR(150) NOT NULL,
    category VARCHAR(50),
    description TEXT,
    brand VARCHAR(100),
    color VARCHAR(50),
    date_lost DATE,
    time_lost TIME,
    location_lost VARCHAR(200),
    private_details TEXT,
    image_path VARCHAR(255),
    text_embedding JSON,
    image_embedding JSON,
    structured_attributes JSON,
    completeness_score FLOAT DEFAULT 0.0,
    missing_fields JSON,
    conflicts JSON,
    clarification_prompts JSON,
    is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
    suspicious_reason TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS found_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    item_name VARCHAR(150) NOT NULL,
    category VARCHAR(50),
    description TEXT,
    brand VARCHAR(100),
    color VARCHAR(50),
    date_found DATE,
    time_found TIME,
    location_found VARCHAR(200),
    private_details TEXT,
    image_path VARCHAR(255),
    text_embedding JSON,
    image_embedding JSON,
    structured_attributes JSON,
    completeness_score FLOAT DEFAULT 0.0,
    missing_fields JSON,
    conflicts JSON,
    clarification_prompts JSON,
    is_suspicious BOOLEAN NOT NULL DEFAULT FALSE,
    suspicious_reason TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS investigations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    subject_type VARCHAR(30) NOT NULL,
    subject_id INT NOT NULL,
    goal TEXT NOT NULL,
    current_stage VARCHAR(40) NOT NULL DEFAULT 'RECEIVE_GOAL',
    status VARCHAR(40) NOT NULL DEFAULT 'running',
    iteration_count INT NOT NULL DEFAULT 0,
    max_iterations INT NOT NULL DEFAULT 8,
    tools_used JSON,
    plan JSON,
    findings JSON,
    termination_reason TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS matches (
    id INT AUTO_INCREMENT PRIMARY KEY,
    investigation_id INT NULL,
    lost_item_id INT NOT NULL,
    found_item_id INT NOT NULL,
    confidence_score FLOAT NOT NULL,
    signal_scores JSON,
    supporting_evidence JSON,
    contradictory_evidence JSON,
    missing_information JSON,
    match_reasons JSON,
    explanation TEXT,
    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    admin_notes TEXT,
    reviewed_by INT NULL,
    reviewed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id) ON DELETE SET NULL,
    FOREIGN KEY (lost_item_id) REFERENCES lost_items(id) ON DELETE CASCADE,
    FOREIGN KEY (found_item_id) REFERENCES found_items(id) ON DELETE CASCADE,
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS verification_questions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    match_id INT NOT NULL,
    question TEXT NOT NULL,
    ground_truth_hint TEXT,
    detail_source VARCHAR(40) DEFAULT 'private_details',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS verification_attempts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    question_id INT NOT NULL,
    user_id INT NULL,
    submitted_answer TEXT NOT NULL,
    is_correct BOOLEAN,
    ai_confidence FLOAT,
    grading_method VARCHAR(40) DEFAULT 'hybrid',
    explanation TEXT,
    attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (question_id) REFERENCES verification_questions(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    match_id INT NULL,
    investigation_id INT NULL,
    event_key VARCHAR(160),
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'normal',
    category VARCHAR(30) NOT NULL DEFAULT 'match',
    link VARCHAR(255),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_decisions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    investigation_id INT NULL,
    user_id INT NULL,
    agent_name VARCHAR(60) NOT NULL,
    stage VARCHAR(40) NOT NULL DEFAULT 'DECIDE',
    subject_type VARCHAR(50),
    subject_id INT,
    selected_tool VARCHAR(80),
    reason_for_selection TEXT,
    tool_input JSON,
    tool_output JSON,
    observation TEXT,
    decision VARCHAR(120) NOT NULL,
    reasoning TEXT,
    replan_note TEXT,
    confidence FLOAT,
    duration_ms INT,
    extra JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    actor_user_id INT NULL,
    actor_email VARCHAR(150),
    action VARCHAR(100) NOT NULL,
    target_type VARCHAR(50),
    target_id INT,
    details JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
