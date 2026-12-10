def main(args: dict) -> dict:
    import json
    from datetime import datetime, timedelta

    checks, missing = [], []
    result = {"data_mode": None, "option_id": None, "status": "UNKNOWN", "checks": checks, "missing_information": missing}
    def add(key, status, detail):
        checks.append({"id": key, "status": status, "detail": detail})
        if status == "UNKNOWN" and detail not in missing:
            missing.append(detail)
    def reply():
        states = [c["status"] for c in checks]
        result["status"] = "FAIL" if "FAIL" in states else "UNKNOWN" if "UNKNOWN" in states or not states else "PASS"
        return {"result_json": json.dumps(result, ensure_ascii=False, separators=(",", ":"))}
    def stamp(value):
        try:
            if not isinstance(value, str) or len(value) < 16 or value[10] != "T":
                return None
            value = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
            return value if value.tzinfo is not None and value.utcoffset() is not None else None
        except (ValueError, OverflowError):
            return None
    def minutes(value):
        return value if not isinstance(value, bool) and isinstance(value, (int, float)) and 0 <= value <= 1000000 else None
    query = args.get("query") if isinstance(args, dict) else None
    try:
        data = json.loads(query) if isinstance(query, str) and len(query) <= 100000 else None
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        add("input", "UNKNOWN", "query 须为不超过100000字符的JSON对象文本")
        return reply()
    mode, candidate, constraints = data.get("data_mode"), data.get("candidate"), data.get("constraints")
    result["data_mode"] = mode if isinstance(mode, str) else None
    add("data_scope", "PASS" if mode == "simulation" else "UNKNOWN", "仅检验明确模拟输入，不证明真实开放、预约或交通事实" if mode == "simulation" else "真实事实未独立核实；本节点不能证明真实可行")
    if not isinstance(candidate, dict) or not isinstance(constraints, dict):
        add("input", "UNKNOWN", "缺少candidate或constraints对象")
        return reply()
    option = candidate.get("option_id")
    result["option_id"] = option if isinstance(option, str) else None
    if not isinstance(option, str) or not option.strip():
        add("option_id", "UNKNOWN", "缺少有效option_id")
    acts = candidate.get("activities")
    if not isinstance(acts, list) or not acts:
        add("activities", "UNKNOWN", "activities须为非空数组")
        return reply()
    indexed, times = {}, []
    for i, act in enumerate(acts):
        key = "activity:" + str(i + 1)
        if not isinstance(act, dict) or not isinstance(act.get("activity_id"), str) or not act["activity_id"].strip():
            add(key, "UNKNOWN", "活动缺少有效activity_id")
            times.append((None, None))
            continue
        aid = act["activity_id"]
        if aid in indexed:
            add(key, "FAIL", "活动ID重复：" + aid)
        indexed[aid] = act
        start, end = stamp(act.get("start_at")), stamp(act.get("end_at"))
        times.append((start, end))
        add(key + ":time", "UNKNOWN" if start is None or end is None else "PASS" if end > start else "FAIL", "活动须有带时区的完整有效起止时间，且结束晚于开始：" + aid)
        opening = act.get("opening_status")
        add(key + ":opening", "PASS" if opening == "confirmed_open" else "FAIL" if opening == "confirmed_closed" else "UNKNOWN", "根据输入核对开放状态：" + aid + "；未知不能视为开放")
        required, booking = act.get("booking_required"), act.get("booking_status")
        booking_state = "UNKNOWN" if not isinstance(required, bool) else "PASS" if required is False or booking == "confirmed" else "FAIL" if booking == "not_confirmed" else "UNKNOWN"
        add(key + ":booking", booking_state, "模拟预约要求/状态核验：" + aid + "；预约规则不代表真实预约成功")
        if i and start is not None and times[i - 1][1] is not None:
            add(key + ":overlap", "PASS" if start >= times[i - 1][1] else "FAIL", "活动不得重叠或逆序：" + aid)
    limit = constraints.get("max_walking_minutes_per_leg")
    if limit is not None and minutes(limit) is None:
        add("walking_limit", "UNKNOWN", "步行限制须为非负分钟数，不能为布尔值")
    legs = data.get("travel_legs")
    if not isinstance(legs, list):
        legs = []
        add("travel_legs", "UNKNOWN", "缺少独立原始travel_legs数组")
    def route(origin, destination, key):
        matches = [leg for leg in legs if isinstance(leg, dict) and leg.get("from") == origin and leg.get("to") == destination]
        if len(matches) != 1:
            add(key, "UNKNOWN", "路段资料缺失或不唯一：" + str(origin) + "→" + str(destination))
            return None
        travel, walking = minutes(matches[0].get("travel_minutes")), minutes(matches[0].get("walking_minutes"))
        add(key + ":duration", "UNKNOWN" if travel is None or walking is None else "PASS" if walking <= travel else "FAIL", "独立路段须有总耗时和步行耗时，总耗时已含步行：" + str(origin) + "→" + str(destination))
        if limit is not None and minutes(limit) is not None:
            add(key + ":walking", "UNKNOWN" if walking is None else "PASS" if walking <= limit else "FAIL", "路段步行须满足上限：" + str(origin) + "→" + str(destination))
        return travel, walking
    for i in range(1, len(acts)):
        if not isinstance(acts[i - 1], dict) or not isinstance(acts[i], dict):
            continue
        leg = route(acts[i - 1].get("activity_id"), acts[i].get("activity_id"), "leg:" + str(i))
        if leg is None:
            continue
        travel, walking = leg
        reported = (minutes(acts[i].get("travel_minutes_from_previous")), minutes(acts[i].get("walking_minutes_from_previous")))
        if travel is not None and walking is not None:
            add("leg:" + str(i) + ":reported", "UNKNOWN" if None in reported else "PASS" if reported == leg else "FAIL", "候选所列交通和步行耗时须与原始路段一致")
        if travel is not None and times[i][0] is not None and times[i - 1][1] is not None:
            add("connection:" + str(i), "PASS" if times[i][0] - times[i - 1][1] >= timedelta(minutes=travel) else "FAIL", "用独立路段总耗时复算活动衔接；不重复加步行")
    fixed = data.get("fixed_activities")
    if not isinstance(fixed, list):
        add("fixed", "UNKNOWN", "fixed_activities须为原始活动快照数组；无固定活动时显式传[]")
    else:
        seen_fixed = []
        for item in fixed:
            aid = item.get("activity_id") if isinstance(item, dict) else None
            if not isinstance(aid, str) or not aid or aid in seen_fixed:
                add("fixed", "UNKNOWN", "原始固定活动快照缺少唯一有效ID")
                continue
            seen_fixed.append(aid)
            current = indexed.get(aid)
            if current is None:
                add("fixed:" + aid, "FAIL", "固定活动不得删除或换ID：" + aid)
            elif stamp(item.get("start_at")) is None or stamp(item.get("end_at")) is None or not isinstance(item.get("name"), str):
                add("fixed:" + aid, "UNKNOWN", "固定活动原始快照缺少名称或带时区起止时间：" + aid)
            else:
                same = current.get("name") == item["name"] and stamp(current.get("start_at")) == stamp(item["start_at"]) and stamp(current.get("end_at")) == stamp(item["end_at"])
                same = same and all(current.get(k) == item[k] for k in ("poi_id", "booking_required", "booking_status") if k in item)
                add("fixed:" + aid, "PASS" if same else "FAIL", "固定活动原始身份、时段及已提供预约属性须保留；V1不执行改期：" + aid)
    deadline, kind = stamp(constraints.get("return_deadline")), constraints.get("return_deadline_kind")
    arrival, completed = stamp(candidate.get("arrival_at_return_station")), stamp(candidate.get("return_completed_at"))
    station = constraints.get("return_station_id")
    if not isinstance(station, str) or not station.strip():
        add("return_route", "UNKNOWN", "缺少return_station_id，无法复算末段到站")
    elif isinstance(acts[-1], dict):
        leg = route(acts[-1].get("activity_id"), station, "return_leg")
        travel = leg[0] if leg is not None else None
        ends = [pair[1] for pair in times if pair[1] is not None]
        if travel is not None and times[-1][1] is not None:
            plausible = arrival is not None and arrival - times[-1][1] >= timedelta(minutes=travel) and (not ends or arrival >= max(ends))
            add("return_arrival", "UNKNOWN" if arrival is None else "PASS" if plausible else "FAIL", "到站申报不得早于最后活动结束加独立末段耗时")
    if deadline is None or kind not in ("station_arrival", "return_completion"):
        add("return_deadline", "UNKNOWN", "须明确带时区return_deadline及station_arrival/return_completion语义")
    else:
        value = arrival if kind == "station_arrival" else completed
        passed = value is not None and (value <= deadline if kind == "station_arrival" else value < deadline)
        add("return_deadline", "UNKNOWN" if value is None else "PASS" if passed else "FAIL", "到站须<=截止；完整返程结束须严格<截止，二者不得混用")
    if kind == "return_completion":
        journey = data.get("return_journey")
        if not isinstance(journey, dict) or not station or journey.get("station_id") != station:
            add("return_completion", "UNKNOWN", "缺少同一返程站的独立返程资料 return_journey")
        else:
            depart, finish = stamp(journey.get("depart_at")), stamp(journey.get("arrive_at"))
            if arrival is None or completed is None or depart is None or finish is None:
                add("return_completion", "UNKNOWN", "需要到站、离站、完整返程结束及资料中的结束时刻")
            else:
                add("return_completion", "PASS" if arrival <= depart < finish and completed == finish else "FAIL", "到站后才能出发，且候选完整返程结束须与独立资料一致")
    budget = data.get("budget_result")
    bound = isinstance(budget, dict) and budget.get("data_mode") == mode and budget.get("option_id") == option and isinstance(option, str) and bool(option.strip())
    budget_status = budget.get("status") if bound and budget.get("cost_complete") is True else "UNKNOWN"
    add("budget", budget_status if budget_status in ("PASS", "FAIL", "UNKNOWN") else "UNKNOWN", "须提供同一候选且费用完整的WF_Budget结果")
    for key in ("active_events", "user_authorizations"):
        values = data.get(key, [])
        if not isinstance(values, list) or values:
            add(key, "UNKNOWN", "V1独立模拟未实现异常/授权改期核验，须补专项验证：" + key)
    if "baseline" in data and data["baseline"] is not None:
        add("baseline", "UNKNOWN", "V1未实现历史版本/资金不变性核验，不能据此确认正式版本")
    for key in ("fixed_activity_ids", "locked_activity_ids"):
        ids = constraints.get(key, [])
        if not isinstance(ids, list) or any(not isinstance(aid, str) or not aid.strip() for aid in ids):
            add(key, "UNKNOWN", "固定/历史锁定ID须为字符串数组：" + key)
        elif ids:
            add(key, "UNKNOWN", "V1不支持仅凭ID核验固定/历史快照：" + key)
    return reply()
