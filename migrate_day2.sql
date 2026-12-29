-- Day 2 changes for a database that was updated on Day 1.
-- (A fresh install doesn't need this: schema.sql already includes these changes.)

USE support_engine;

-- Workbench blocks UPDATEs and DELETEs that don't filter on a key, so switch that off for this script
SET SQL_SAFE_UPDATES = 0;

-- 1. Keep the AI's draft and what a person approved side by side, plus the safety check results.
ALTER TABLE drafts
  ADD COLUMN final_text TEXT NULL AFTER draft_text,
  ADD COLUMN grounding_issues VARCHAR(255) NULL AFTER final_text,
  ADD COLUMN escalation_flag VARCHAR(255) NULL AFTER grounding_issues;

-- 2. Record review decisions in each ticket's history.
ALTER TABLE ticket_events
  MODIFY COLUMN event_type ENUM('created', 'classified', 'routed', 'reply_approved',
                                'reply_rejected', 'resolved', 'escalated') NOT NULL;

-- 3. The Day 1 drafts were made before the safety checks existed.
--    Put their tickets back in the queue and remove the drafts, so they are redrafted with the checks.
UPDATE tickets
JOIN drafts USING (ticket_id)
SET tickets.status = 'open', tickets.assigned_team = NULL, tickets.route_type = NULL
WHERE drafts.status = 'pending';

DELETE FROM drafts WHERE status = 'pending';

SET SQL_SAFE_UPDATES = 1;
