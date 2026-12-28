# Classify tickets that don't have an intent yet, using Claude,
# and give each one a deadline based on its intent.

from datetime import datetime
from getpass import getpass

import anthropic
import mysql.connector

from engine import deadline_for, parse_intent, reply_text

MODEL = "claude-haiku-5-5"
HOW_MANY = 5  # 5 for a test run, 400 for everything

connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password=getpass("MySQL password: "),
    database="support_engine",
)
cursor = connection.cursor()

# name -> (id, target hours), plus the list of intents we show Claude
cursor.execute("SELECT intent_id, intent_name, description, target_resolution_hours FROM intents")
intents = {}
intent_list = ""
for intent_id, intent_name, description, target_hours in cursor.fetchall():
    intents[intent_name] = (intent_id, target_hours)
    intent_list += f"- {intent_name}: {description}\n"

cursor.execute("SELECT ticket_id, subject, created_at FROM tickets WHERE intent_id IS NULL LIMIT %s", (HOW_MANY,))
tickets = cursor.fetchall()

client = anthropic.Anthropic()  # uses ANTHROPIC_API_KEY

for ticket_id, subject, created_at in tickets:
    prompt = f"""Classify this customer support ticket into one of these intents:

{intent_list}
Ticket: "{subject}"

Reply with the intent name only."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=20,
        thinking={"type": "disabled"},  # a one-word answer doesn't need thinking
        messages=[{"role": "user", "content": prompt}],
    )
    intent_name = parse_intent(reply_text(response), intents)

    if intent_name is None:
        print(f"Ticket {ticket_id}: unexpected answer, skipped")
        continue

    intent_id, target_hours = intents[intent_name]

    # "AND intent_id IS NULL" means a ticket is never classified twice,
    # even if two copies of this script run at the same time
    cursor.execute(
        "UPDATE tickets SET intent_id = %s, resolution_due_at = %s WHERE ticket_id = %s AND intent_id IS NULL",
        (intent_id, deadline_for(created_at, target_hours), ticket_id),
    )
    if cursor.rowcount == 0:
        print(f"Ticket {ticket_id}: already classified, skipped")
        continue

    cursor.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, occurred_at) VALUES (%s, 'classified', %s)",
        (ticket_id, datetime.now()),
    )
    connection.commit()  # per ticket, so a crash halfway doesn't lose anything
    print(f"Ticket {ticket_id}: {subject} -> {intent_name}")

connection.close()
