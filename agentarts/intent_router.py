def main(args: dict) -> dict:
    """Code node for TravelGuard_Main's AgentArts intent workflow."""
    import json

    def unique_object(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("Duplicate JSON field")
        return value

    workflows = {"plan": "WF_PlanPipeline", "replan": "WF_Replan"}
    unrecognized = 1
    messages, intents = args.get("messages"), args.get("intents")
    result = {"intent_id": unrecognized}
    if not isinstance(messages, list) or not messages or not isinstance(intents, list):
        return result

    latest = messages[-1]
    if not isinstance(latest, dict) or latest.get("role") != "user":
        return result
    content = latest.get("content")
    if not isinstance(content, str):
        return result
    try:
        request = json.loads(content, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return result
    intent = request.get("intent") if isinstance(request, dict) else None
    if not isinstance(intent, str) or intent not in workflows:
        return result

    choices = [choice for choice in intents if isinstance(choice, dict)]
    matching_ids = [choice.get("id") for choice in choices if choice.get("name") == workflows[intent]]
    if len(matching_ids) != 1:
        return result
    target = matching_ids[0]
    # AgentArts disallows type(), and JSON booleans are not intent IDs.
    if not isinstance(target, int) or isinstance(target, bool) or target <= unrecognized:
        return result
    if sum(choice.get("id") == target for choice in choices) != 1:
        return result
    return {"intent_id": target}
