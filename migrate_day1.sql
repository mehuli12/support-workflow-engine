-- Day 1 changes for a database that was built with the old schema.
-- (A fresh install doesn't need this: schema.sql already includes these changes.)

USE support_engine;

-- Workbench blocks UPDATEs that don't filter on a key, so switch that off for this script
SET SQL_SAFE_UPDATES = 0;

-- 1. Tickets classified by Claude never got a deadline. Give them one now.
UPDATE tickets
JOIN intents USING (intent_id)
SET resolution_due_at = created_at + INTERVAL target_resolution_hours HOUR
WHERE intent_id IS NOT NULL
  AND resolution_due_at IS NULL;

-- 2. Self-service is decided by the workflow files only, so remove the copy here.
ALTER TABLE workflows DROP COLUMN is_self_service;

-- 3. Record how each ticket was actually handled when it gets routed.
ALTER TABLE tickets
  ADD COLUMN assigned_team VARCHAR(50) NULL,
  ADD COLUMN route_type ENUM('self_service', 'agent') NULL;

-- 4. Store the AI's drafts and what a person decided about them.
--    UNIQUE on ticket_id means a ticket can never get 2 drafts.
CREATE TABLE drafts (
    draft_id INT AUTO_INCREMENT PRIMARY KEY,
    ticket_id INT NOT NULL UNIQUE,
    draft_text TEXT NOT NULL,
    status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    created_at DATETIME NOT NULL,
    reviewed_at DATETIME NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id)
);

SET SQL_SAFE_UPDATES = 1;
