# Draft replies for open tickets and route each one to its team.
# Drafts are saved as "pending": nothing goes to a customer until a person approves it.

from datetime import datetime
from getpass import getpass

import anthropic
import mysql.connector
import yaml

from engine import reply_text, route

MODEL = "claude-haiku-5-5"
HOW_MANY = 3

connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password=getpass("MySQL password: "),
    database="support_engine",
)
cursor = connection.cursor()

# Oldest open tickets first, skipping any that already have a draft
cursor.execute(
    """SELECT ticket_id, customer_name, subject, config_file
       FROM tickets
       JOIN customers USING (customer_id)
       JOIN workflows USING (intent_id)
       LEFT JOIN drafts USING (ticket_id)
       WHERE tickets.status = 'open' AND drafts.draft_id IS NULL
       ORDER BY tickets.created_at
       LIMIT %s""",
    (HOW_MANY,),
)
tickets = cursor.fetchall()

client = anthropic.Anthropic()

for ticket_id, customer_name, subject, config_file in tickets:
    with open(config_file) as file:
        workflow = yaml.safe_load(file)  # reads JSON files too, because JSON is valid YAML

    with open("help_articles/" + workflow["help_article"]) as file:
        article = file.read()

    first_name = customer_name.split()[0]
    prompt = f"""You are a customer support agent. Write a short, friendly reply to this customer, in plain text.
Use only the information in the help article below. If it doesn't answer their question,
say that a member of the team will follow up.

Customer name: {first_name}
Customer message: "{subject}"

Help article:
{article}"""

    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": prompt}],
    )
    draft = reply_text(response)
    if not draft:
        print(f"Ticket {ticket_id}: no reply text came back, skipped")
        continue

    team, route_type = route(workflow)
    now = datetime.now()

    # Save the draft, route the ticket and record the event together
    cursor.execute(
        "INSERT INTO drafts (ticket_id, draft_text, created_at) VALUES (%s, %s, %s)",
        (ticket_id, draft, now),
    )
    cursor.execute(
        """UPDATE tickets SET assigned_team = %s, route_type = %s, status = 'in_progress'
           WHERE ticket_id = %s""",
        (team, route_type, ticket_id),
    )
    cursor.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, occurred_at) VALUES (%s, 'routed', %s)",
        (ticket_id, now),
    )
    connection.commit()

    print(f"Ticket {ticket_id}: {subject}")
    print(f"Routed to {team} ({route_type}), draft saved for review")
    print()
    print(draft)
    print("-" * 60)

connection.close()
