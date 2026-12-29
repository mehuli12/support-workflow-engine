# Draft replies for open tickets, run the safety checks and route each ticket to its team.
# Drafts are saved as "pending": nothing goes to a customer until a person approves it.

from datetime import datetime
from getpass import getpass

import anthropic
import mysql.connector
import yaml
from mysql.connector import errorcode

from engine import (
    ask_claude,
    draft_prompt,
    escalation_prompt,
    parse_escalation,
    route,
    unsupported_numbers,
)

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
    draft = ask_claude(client, draft_prompt(first_name, subject, article), max_tokens=300)
    if not draft:
        print(f"Ticket {ticket_id}: no draft came back, ticket left for the next run")
        continue

    # Safety check 1: does the reply use any number that isn't in the article?
    numbers = unsupported_numbers(draft, article, subject)
    grounding_issues = None
    if numbers:
        grounding_issues = "Numbers not in the help article: " + ", ".join(numbers)

    # Safety check 2: does one of the workflow's escalation rules apply?
    # Claude only flags it here. A person decides in review_drafts.py.
    answer = ask_claude(client, escalation_prompt(workflow["escalate_when"], subject), max_tokens=5)
    if answer is None:
        escalation_flag = "Escalation check failed, please check by hand"
    else:
        escalation_flag = parse_escalation(answer, workflow["escalate_when"])

    team, route_type = route(workflow)
    now = datetime.now()

    try:
        cursor.execute(
            """INSERT INTO drafts (ticket_id, draft_text, grounding_issues, escalation_flag, created_at)
               VALUES (%s, %s, %s, %s, %s)""",
            (ticket_id, draft, grounding_issues, escalation_flag, now),
        )
    except mysql.connector.IntegrityError as error:
        connection.rollback()
        if error.errno != errorcode.ER_DUP_ENTRY:
            raise  # a different integrity problem, such as a missing ticket, so don't hide it
        # Another run saved a draft for this ticket first. Its draft stands, ours is dropped.
        print(f"Ticket {ticket_id}: already has a draft, skipped")
        continue

    cursor.execute(
        """UPDATE tickets SET assigned_team = %s, route_type = %s, status = 'in_progress'
           WHERE ticket_id = %s""",
        (team, route_type, ticket_id),
    )
    cursor.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, occurred_at) VALUES (%s, 'routed', %s)",
        (ticket_id, now),
    )
    connection.commit()  # the draft, the routing and the event are saved together

    print(f"Ticket {ticket_id}: {subject}")
    print(f"Routed to {team} ({route_type}), draft saved for review")
    if grounding_issues:
        print(f"Warning: {grounding_issues}")
    if escalation_flag:
        print(f"Escalation flag: {escalation_flag}")
    print()
    print(draft)
    print("-" * 60)

connection.close()
