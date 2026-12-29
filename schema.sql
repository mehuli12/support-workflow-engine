CREATE DATABASE IF NOT EXISTS support_engine;
USE support_engine;

CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    country VARCHAR(60) NULL,
    signup_date DATE NOT NULL
);

CREATE TABLE intents (
    intent_id INT AUTO_INCREMENT PRIMARY KEY,
    intent_name VARCHAR(50) UNIQUE NOT NULL,
    description VARCHAR(255),
    target_resolution_hours INT NOT NULL
);

CREATE TABLE tickets (
    ticket_id INT AUTO_INCREMENT PRIMARY KEY,
    subject VARCHAR(200) NOT NULL,
    channel ENUM('email', 'chat', 'app') NOT NULL,
    status ENUM('open', 'in_progress', 'resolved', 'escalated') NOT NULL DEFAULT 'open',
    created_at DATETIME NOT NULL,
    resolution_due_at DATETIME,
    resolved_at DATETIME,
    assigned_team VARCHAR(50) NULL,
    route_type ENUM('self_service', 'agent') NULL,
    customer_id INT NOT NULL,
    intent_id INT,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    FOREIGN KEY (intent_id) REFERENCES intents (intent_id)
);

CREATE TABLE ticket_events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL,
    event_type ENUM('created', 'classified', 'routed', 'reply_approved',
                    'reply_rejected', 'resolved', 'escalated') NOT NULL,
    occurred_at DATETIME NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id)
);

CREATE TABLE workflows (
    workflow_id INT AUTO_INCREMENT PRIMARY KEY,
    workflow_name VARCHAR(100) NOT NULL,
    config_file VARCHAR(100) NOT NULL,
    intent_id INT NOT NULL UNIQUE,
    FOREIGN KEY (intent_id) REFERENCES intents (intent_id)
);

CREATE TABLE drafts (
    draft_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL UNIQUE,
    draft_text TEXT NOT NULL,
    final_text TEXT NULL,
    grounding_issues VARCHAR(255) NULL,
    escalation_flag VARCHAR(255) NULL,
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    created_at DATETIME NOT NULL,
    reviewed_at DATETIME NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id)
);
