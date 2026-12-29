# Review the AI's pending drafts, one at a time.
# A person approves, edits, rejects or escalates each one. Nothing reaches a customer without this step,
# because an unreviewed reply could promise something the company doesn't owe.

from datetime import datetime
from getpass import getpass

import mysql.connector
import yaml

from engine import unsupported_numbers

connection = mysql.connector.connect(
    host="localhost",
    user="root",
    password=getpass("MySQL password: "),
    database="support_engine",
)
cursor = connection.cursor()


def read_new_reply():
    print("Type the new reply below. When you're done, type END on a line of its own and press Return.")
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def load_article(config_file):
    with open(config_file) as file:
        workflow = yaml.safe_load(file)
    with open("help_articles/" + workflow["help_article"]) as file:
        return file.read()


def add_event(ticket_id, event_type):
    cursor.execute(
        "INSERT INTO ticket_events (ticket_id, event_type, occurred_at) VALUES (%s, %s, %s)",
        (ticket_id, event_type, datetime.now()),
    )


def close_review(draft_id, status, final_text):
    # "AND status = 'pending'" means a draft can only be reviewed once,
    # even if two people review at the same time. Returns False if someone got there first.
    cursor.execute(
        """UPDATE drafts SET status = %s, final_text = %s, reviewed_at = %s
           WHERE draft_id = %s AND status = 'pending'""",
        (status, final_text, datetime.now(), draft_id),
    )
    return cursor.rowcount == 1


def review(draft):
    draft_id, ticket_id, subject, team, route_type, config_file, draft_text, grounding_issues, escalation_flag = draft

    print()
    print("=" * 60)
    print(f"Ticket {ticket_id}: {subject}")
    print(f"Team: {team} ({route_type})")
    if grounding_issues:
        print(f"Warning: {grounding_issues}")
    if escalation_flag:
        print(f"Escalation flag: {escalation_flag}")
    print("-" * 60)
    print(draft_text)
    print("-" * 60)

    choice = input("[a]pprove, [e]dit, [r]eject, e[x]calate, [s]kip or [q]uit: ").strip().lower()

    if choice == "q":
        return False
    if choice not in ["a", "e", "r", "x"]:
        print("Skipped, it stays pending")
        return True

    # The original AI draft is never changed. What the person approves goes in final_text,
    # so we can always compare what the model wrote with what was actually sent.
    if choice == "a":
        status, final_text, event = "approved", draft_text, "reply_approved"
    elif choice == "e":
        new_reply = read_new_reply()
        if not new_reply:
            print("Empty reply, so nothing was saved. It stays pending.")
            return True

        # Show exactly what the customer would get before anything is saved
        print("This is the reply the customer will get:")
        print("-" * 60)
        print(new_reply)
        print("-" * 60)

        # A person's edit gets the same number check as the AI's draft
        numbers = unsupported_numbers(new_reply, load_article(config_file), subject)
        if numbers:
            print(f"Warning: your reply uses numbers that aren't in the help article: {', '.join(numbers)}")

        if input("Save this as the reply? [y/n]: ").strip().lower() != "y":
            print("Not saved. It stays pending.")
            return True

        status, final_text, event = "approved", new_reply, "reply_approved"
    elif choice == "r":
        status, final_text, event = "rejected", None, "reply_rejected"
    else:
        status, final_text, event = "rejected", None, "escalated"

    if not close_review(draft_id, status, final_text):
        connection.rollback()
        print("Someone else already reviewed this draft, so nothing was changed")
        return True

    add_event(ticket_id, event)
    if choice == "x":
        cursor.execute("UPDATE tickets SET status = 'escalated' WHERE ticket_id = %s", (ticket_id,))
    connection.commit()

    # Approving a reply is not the same as solving the problem,
    # so the ticket stays in progress until it is actually resolved
    if choice in ["a", "e"]:
        print("Reply approved. The ticket stays in progress until the problem is actually resolved.")
    elif choice == "r":
        print("Draft rejected. The ticket stays with the team for an agent to answer.")
    else:
        print("Ticket escalated. The draft will not be sent.")
    return True


cursor.execute(
    """SELECT draft_id, ticket_id, subject, assigned_team, route_type, config_file,
              draft_text, grounding_issues, escalation_flag
       FROM drafts
       JOIN tickets USING (ticket_id)
       JOIN workflows USING (intent_id)
       WHERE drafts.status = 'pending'
       ORDER BY drafts.created_at"""
)
drafts = cursor.fetchall()
print(f"{len(drafts)} drafts waiting for review")

try:
    for draft in drafts:
        if not review(draft):
            break
except KeyboardInterrupt:
    # Ctrl + C stops cleanly. Every finished review is already saved,
    # and the draft that was open stays pending.
    connection.rollback()
    print("\nStopped. Anything not reviewed yet stays pending.")

connection.close()
