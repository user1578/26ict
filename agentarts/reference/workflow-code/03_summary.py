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
    context, budget, verify = read(args.get("context_json")), read(args.get("budget_response")), read(args.get("verify_response"))
    context = context if isinstance(context, dict) else {}
    issues = list(context.get("missing_information", [])) if isinstance(context.get("missing_information", []), list) else ["上游缺失信息格式错误"]
    mode, option, candidate = context.get("data_mode"), context.get("option_id"), context.get("candidate")
    statuses = []
    ready = context.get("status") == "READY" and mode == "simulation" and isinstance(option, str) and bool(option.strip()) and isinstance(candidate, dict) and candidate.get("option_id") == option
    if not ready:
        issues.append("上下文尚未就绪，不能交付可确认候选")
    for label, value in (("WF_Budget", budget), ("WF_Verify", verify)):
        if not isinstance(value, dict) or value.get("data_mode") != mode or value.get("option_id") != option or not isinstance(option, str) or not option.strip() or value.get("status") not in ("PASS", "FAIL", "UNKNOWN"):
            issues.append(label + "缺失/格式错误或data_mode、option_id不一致")
            statuses.append("UNKNOWN")
            continue
        statuses.append(value["status"])
        if label == "WF_Budget" and value["status"] == "PASS" and value.get("cost_complete") is not True:
            issues.append("WF_Budget的PASS缺少完整费用明细声明")
        if label == "WF_Verify" and value["status"] == "PASS":
            checks = value.get("checks")
            if not isinstance(checks, list) or not checks or any(not isinstance(check, dict) or check.get("status") != "PASS" for check in checks):
                issues.append("WF_Verify声称PASS但必要checks未全部PASS")
        more = value.get("missing_information", [])
        if isinstance(more, list):
            issues.extend(item for item in more if isinstance(item, str) and item)
    status = "FAIL" if "FAIL" in statuses else "UNKNOWN" if issues or "UNKNOWN" in statuses or not ready else "PASS"
    waiting = context.get("status") == "WAITING_REPLAN_ADAPTER"
    result = {"workflow": "TravelGuard_Main", "data_mode": mode, "status": status,
              "draft_status": "waiting_replan_adapter" if waiting else "awaiting_user_confirmation" if status == "PASS" else "blocked" if status == "FAIL" else "needs_information",
              "is_simulation": mode == "simulation", "selected_option_id": option, "draft": candidate,
              "selection_policy": context.get("selection_policy"), "other_option_ids_not_evaluated": context.get("other_option_ids_not_evaluated", []),
              "plan_result": context.get("plan_result"), "budget_result": budget, "verify_result": verify,
              "missing_information": issues, "requires_user_confirmation": True, "auto_submit": False,
              "official_version_unchanged": True,
              "note": "仅为内部模拟草案及输入条件下核验；不证明真实开放、预约、交通或交易完成，未连接或修改队友系统。"}
    return {"result_json": json.dumps(result, ensure_ascii=False, separators=(",", ":"))}
