# The core logic of the support engine, kept free of the database and the API
# so each piece can be tested on its own.

from datetime import timedelta


def deadline_for(created_at, target_hours):
    return created_at + timedelta(hours=target_hours)


def reply_text(response):
    # Claude's reply can contain more than one block (for example a thinking block),
    # so look for the text block instead of assuming it comes first
    for block in response.content:
        if block.type == "text":
            return block.text.strip()
    return ""


def parse_intent(answer, intent_names):
    # Only accept answers that are one of our real intents
    answer = answer.strip().strip(".").lower()
    if answer in intent_names:
        return answer
    return None


def route(workflow):
    # The workflow file is the only place that decides who handles a ticket
    if workflow["self_service"]:
        return workflow["team"], "self_service"
    return workflow["team"], "agent"
