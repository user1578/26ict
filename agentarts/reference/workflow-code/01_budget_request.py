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
            elif isinstance(value, dict) and len(value) == 1 and ("result_json" in value or "response_content" in value):
                value = value.get("result_json", value.get("response_content"))
            else:
                break
        return value if isinstance(value, dict) else None

    args = args if isinstance(args, dict) else {}
    request, plan = read(args.get("query")), read(args.get("plan_response"))
    issues = []
    result = {"workflow": "TravelGuard_Main", "stage": "prepare_budget", "status": "UNKNOWN", "data_mode": None,
              "request": request, "plan_result": plan, "candidate": None, "option_id": None,
              "selection_policy": "first_candidate_simulation_only", "other_option_ids_not_evaluated": [], "missing_information": issues}
    query = {}
    if request is None:
        issues.append("原始query须为JSON对象文本")
    else:
        result["data_mode"] = request.get("data_mode") if isinstance(request.get("data_mode"), str) else None
        action = request.get("action", request.get("intent", "plan"))
        if action in ("replan", "WF_Replan", "应急重规划") or request.get("active_events"):
            result["status"] = "WAITING_REPLAN_ADAPTER"
            issues.append("WF_Replan云端输出契约尚未确认，等待真实适配；未调用或伪造重规划结果")
        elif result["data_mode"] != "simulation":
            issues.append("此内部联调只接受显式data_mode=simulation")
        elif plan is None or plan.get("data_mode") != "simulation":
            issues.append("WF_Plan结果缺失、不是JSON对象或data_mode未绑定simulation")
        else:
            options = plan.get("options", plan.get("candidates"))
            if not isinstance(options, list) or not options or not isinstance(options[0], dict):
                issues.append("WF_Plan须有非空options/candidates数组；不猜测其他云端输出结构")
            else:
                candidate = options[0]
                result["candidate"] = candidate
                result["option_id"] = candidate.get("option_id")
                result["other_option_ids_not_evaluated"] = [item.get("option_id") for item in options[1:] if isinstance(item, dict)]
                if not isinstance(result["option_id"], str) or not result["option_id"].strip():
                    issues.append("第一个候选缺少有效option_id")
                if not isinstance(candidate.get("activities"), list) or not candidate["activities"]:
                    issues.append("第一个候选缺少非空activities")
                if candidate.get("data_mode", "simulation") != "simulation":
                    issues.append("候选data_mode与原请求不一致")
                for source in (plan, candidate):
                    if source.get("status") in ("FAIL", "UNKNOWN", "needs_information") or source.get("draft_status") == "needs_information" or source.get("feasibility") in ("conditional", "unverified", "infeasible"):
                        issues.append("WF_Plan或首个候选明确存在失败/未知/待补条件；原始状态完整保留")
                constraints = request.get("constraints")
                budget = request.get("budget_cny", constraints.get("budget_cny") if isinstance(constraints, dict) else None)
                if budget is None:
                    issues.append("原始请求缺少budget_cny；不从模型输出推测预算上限")
                if not issues:
                    result["status"] = "READY"
                    query = {"data_mode": "simulation", "budget_cny": budget, "candidate": candidate}
                    for key in ("cost_complete", "missing_information"):
                        if key in request:
                            query[key] = request[key]
    return {"result_json": json.dumps(result, ensure_ascii=False, separators=(",", ":")),
            "budget_query": json.dumps(query, ensure_ascii=False, separators=(",", ":"))}
