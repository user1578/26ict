def main(args: dict) -> dict:
    import json

    def cents(value):
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise ValueError("金额须为非负人民币数值或字符串，精确到分")
        whole, dot, fraction = str(value).strip().partition(".")
        if not (whole and whole.isascii() and whole.isdecimal() and len(whole) <= 9):
            raise ValueError("金额须为非负人民币数值，整数部分最多 9 位")
        if dot and not (1 <= len(fraction) <= 2 and fraction.isascii() and fraction.isdecimal()):
            raise ValueError("金额最多保留两位小数")
        return int(whole) * 100 + int(fraction.ljust(2, "0"))


    def money(value):
        if value is None:
            return None
        sign = "-" if value < 0 else ""
        units, fraction = divmod(abs(value), 100)
        return f"{sign}{units}.{fraction:02d}"

    missing, errors = [], []
    result = {"data_mode": None, "option_id": None, "status": "UNKNOWN",
              "cost_complete": False, "budget_cny": None, "total_cost_cny": None,
              "remaining_budget_cny": None, "missing_information": missing,
              "errors": errors}

    def reply():
        return {"result_json": json.dumps(result, ensure_ascii=False, separators=(",", ":"))}

    def amount(value, path):
        if value is None:
            missing.append(path + "缺少金额")
            return None
        try:
            return cents(value)
        except ValueError as exc:
            errors.append(path + "：" + str(exc))
            return None

    query = args.get("query") if isinstance(args, dict) else None
    try:
        data = json.loads(query, parse_float=str) if isinstance(query, str) and len(query) <= 100000 else None
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        errors.append("query 须为不超过 100000 字符的 JSON 对象文本")
        return reply()

    mode = data.get("data_mode")
    if isinstance(mode, str) and mode.strip():
        result["data_mode"] = mode
    else:
        missing.append("缺少 data_mode")
    budget = amount(data.get("budget_cny"), "budget_cny")
    result["budget_cny"] = money(budget)

    candidate = data.get("candidate")
    if not isinstance(candidate, dict):
        missing.append("缺少有效的 candidate 对象")
        return reply()
    option_id = candidate.get("option_id")
    if isinstance(option_id, str) and option_id.strip():
        result["option_id"] = option_id
    else:
        missing.append("缺少 candidate.option_id")

    cost_missing = []
    for source in (data, candidate):
        if source.get("cost_complete") is False:
            cost_missing.append("输入标记费用明细不完整")
        elif "cost_complete" in source and not isinstance(source["cost_complete"], bool):
            errors.append("cost_complete 须为布尔值")
        if "missing_information" in source:
            extra = source["missing_information"]
            if not isinstance(extra, list) or any(not isinstance(item, str) for item in extra):
                errors.append("missing_information 须为字符串数组")
            else:
                cost_missing.extend(item.strip() for item in extra if item.strip())
    missing.extend(dict.fromkeys(cost_missing))
    nonledger_missing_count = len(missing)
    totals = dict(paid=0, planned=0, received=0, pending=0)
    seen_ids = set()
    charges_complete = True
    for key, statuses in (("charges", ("paid", "planned")), ("refunds", ("received", "pending"))):
        entries = candidate.get(key)
        if not isinstance(entries, list):
            (missing if entries is None else errors).append(key + "须为明确的数组，无记录时传 []")
            if key == "charges":
                charges_complete = False
            continue
        for index, entry in enumerate(entries, 1):
            path = f"{key} 第 {index} 项"
            item_id = entry.get("id") if isinstance(entry, dict) else None
            status = entry.get("status") if isinstance(entry, dict) else None
            if not isinstance(item_id, str) or not item_id.strip():
                errors.append(path + "缺少有效的 id")
            elif item_id.strip() in seen_ids:
                errors.append(path + "的 id 重复：" + item_id)
            elif status not in statuses:
                errors.append(path + "的 status 须为 " + " 或 ".join(statuses))
            else:
                seen_ids.add(item_id.strip())
                value = amount(entry.get("amount_cny"), path)
                if value is not None:
                    totals[status] += value
                    continue
            if key == "charges":
                charges_complete = False

    if charges_complete and totals["received"] > totals["paid"]:
        errors.append("已到账退款合计超过已支付费用")
    result["cost_complete"] = not errors and not cost_missing and len(missing) == nonledger_missing_count
    for status, total in totals.items():
        result[status + "_cny"] = money(total) if result["cost_complete"] else None
    if result["cost_complete"]:
        net = totals["paid"] + totals["planned"] - totals["received"]
        result["total_cost_cny"] = money(net)
        if budget is not None and not missing:
            result["remaining_budget_cny"] = money(budget - net)
            result["status"] = "PASS" if net <= budget else "FAIL"
    return reply()
