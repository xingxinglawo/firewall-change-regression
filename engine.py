TITLE = "防火墙变更回归台"
DESCRIPTION = "把变更前后的抽象策略应用到已登记的业务流，定位首条命中规则与预期差异。"

def validate_rules(rules, zones, services):
    if len({r["id"] for r in rules}) != len(rules):
        raise ValueError("规则编号重复")
    for rule in rules:
        if (rule["from"] not in zones | {"*"} or rule["to"] not in zones | {"*"}
            or rule["service"] not in services | {"*"} or rule["action"] not in {"allow", "deny"}):
            raise ValueError(f'规则无效：{rule["id"]}')

def first_match(rules, flow):
    for rule in rules:
        if all(rule[field] in {"*", flow[field]} for field in ("from", "to", "service")):
            return rule["action"], rule["id"]
    return "deny", "默认拒绝"

def verdict(before, after, expected):
    if after == expected:
        return "已纠正" if before != expected else "通过"
    if before != expected:
        return "历史偏差"
    return "业务误拦" if expected == "allow" else "隔离回归"

def evaluate(data):
    zones, services = set(data["zones"]), set(data["services"])
    if "*" in zones or "*" in services:
        raise ValueError("业务标签不能使用通配符")
    validate_rules(data["before"], zones, services)
    validate_rules(data["after"], zones, services)
    flows = data["contracts"]
    if not flows or len({flow["id"] for flow in flows}) != len(flows):
        raise ValueError("请提供唯一的业务用例编号")
    labels = {"allow": "允许", "deny": "拒绝"}
    rows = []
    for flow in flows:
        expected = flow["expected"]
        if (flow["from"] not in zones or flow["to"] not in zones or flow["service"] not in services
                or expected not in labels):
            raise ValueError(f'用例无效：{flow["id"]}')
        before, previous_rule = first_match(data["before"], flow)
        after, matched_rule = first_match(data["after"], flow)
        rows.append({"业务用例": flow["id"], "预期": labels[expected],
                     "变更前": labels[before], "变更后": labels[after],
                     "首条规则": f"{previous_rule} → {matched_rule}",
                     "状态": verdict(before, after, expected)})
    metrics = {label: sum(row["状态"] == label for row in rows) for label in (
        "通过", "业务误拦", "隔离回归", "已纠正", "历史偏差")}
    if metrics["隔离回归"] or metrics["业务误拦"]:
        decision = "退回变更"
    elif metrics["历史偏差"]:
        decision = "交人工复核"
    else:
        decision = "样例验收通过"
    return {"decision": decision, "metrics": metrics, "rows": rows}
