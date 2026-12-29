-- Support engine: reporting queries
-- Business questions answered from the support_engine database.

-- 1. How many tickets are in each status?
SELECT status, COUNT(*) AS ticket_count
FROM tickets
GROUP BY status;

-- 2. How many tickets were resolved after their deadline?
SELECT COUNT(*) AS late_tickets
FROM tickets
WHERE resolved_at > resolution_due_at;

-- 3. Which problem types are late most often?
SELECT intent_name, COUNT(*) AS late_tickets
FROM tickets
JOIN intents USING (intent_id)
WHERE resolved_at > resolution_due_at
GROUP BY intent_name
ORDER BY late_tickets DESC;

-- 4. What percentage of resolved tickets met their deadline? (SLA rate)
-- The comparison returns 1 when on time and 0 when late, so its average is the on-time rate.
SELECT AVG(resolved_at <= resolution_due_at) * 100 AS on_time_percent
FROM tickets
WHERE status = 'resolved';

-- 5. SLA rate per problem type, worst first
SELECT intent_name,
       AVG(resolved_at <= resolution_due_at) * 100 AS on_time_percent
FROM tickets
JOIN intents USING (intent_id)
WHERE status = 'resolved'
GROUP BY intent_name
ORDER BY on_time_percent;

-- 6. Which route did routed tickets take: self-service or agent?
--    This is the routing decision, not proof that a ticket was resolved.
SELECT route_type, COUNT(*) AS tickets
FROM tickets
WHERE route_type IS NOT NULL
GROUP BY route_type;

-- 7. How many tickets are still waiting to be classified?
SELECT COUNT(*) AS unclassified_tickets
FROM tickets
WHERE intent_id IS NULL;

-- 8. What happened to the drafts a person has reviewed?
--    used_as_written is 1 when the approved reply is exactly what the AI wrote, 0 when it was edited.
SELECT status, final_text = draft_text AS used_as_written, COUNT(*) AS drafts
FROM drafts
WHERE status <> 'pending'
GROUP BY status, used_as_written;

-- 9. How often did the safety checks flag a draft?
SELECT COUNT(*) AS drafts,
       SUM(grounding_issues IS NOT NULL) AS grounding_flags,
       SUM(escalation_flag IS NOT NULL) AS escalation_flags
FROM drafts;
