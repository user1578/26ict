def main(args: dict) -> dict:
    import json

    def read(value):
        for step in range(3):
            if isinstance(value, str) and len(value) <= 200000:
                value = value.strip()
                if value.startswith("```") and value.endswith("```"):
                    value = "\n".join(value.splitlines()[1:-1]).strip()
                try:
                    value = json.loads(value)
                except (ValueError, RecursionError):
                    return None
            elif isinstance(value, dict) and len(value) == 1 and "result_json" in value:
                value = value["result_json"]
            else:
                break
        return value if isinstance(value, dict) else None

    args = args if isinstance(args, dict) else {}
    context, budget = read(args.get("context_json")), read(args.get("budget_response"))
    if context is None:
        context = {"status": "UNKNOWN", "data_mode": None, "candidate": None, "option_id": None,
                   "missing_information": ["缺少有效上游context_json"]}
    issues = context.get("missing_information")
    if not isinstance(issues, list):
        issues = ["上游missing_information格式错误"]
        context["status"] = "UNKNOWN"
    context["missing_information"] = issues
    context["stage"], context["budget_result"] = "prepare_verify", budget
    query = {}
    if context.get("status") == "READY":
        request, candidate = context.get("request"), context.get("candidate")
        bound = isinstance(budget, dict) and context.get("data_mode") == "simulation" and budget.get("data_mode") == "simulation" and budget.get("option_id") == context.get("option_id")
        if not isinstance(request, dict) or not isinstance(candidate, dict) or candidate.get("option_id") != context.get("option_id"):
            issues.append("候选或原始请求与上游上下文不一致")
        elif not bound or budget.get("status") not in ("PASS", "FAIL", "UNKNOWN"):
            issues.append("WF_Budget结果缺失、格式错误或data_mode/option_id不一致")
        elif budget.get("status") == "PASS" and budget.get("cost_complete") is not True:
            issues.append("WF_Budget声称PASS但未声明cost_complete=true")
        else:
            query = {"data_mode": "simulation", "candidate": candidate, "budget_result": budget,
                     "constraints": request.get("constraints"), "fixed_activities": request.get("fixed_activities"),
                     "travel_legs": request.get("travel_legs")}
            for key in ("baseline", "active_events", "user_authorizations"):
                if key in request:
                    query[key] = request[key]
        if issues:
            context["status"] = "UNKNOWN"
    return {"result_json": json.dumps(context, ensure_ascii=False, separators=(",", ":")),
            "verify_query": json.dumps(query, ensure_ascii=False, separators=(",", ":"))}
