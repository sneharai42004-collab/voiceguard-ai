"""Finding severity aggregation."""
SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def classify(findings) -> str:
    if not findings:
        return "SAFE"
    highest = max(SEVERITY_ORDER.get(item.severity, 1) for item in findings)
    if highest >= 4:
        return "ESCALATE"
    if highest >= 3:
        return "BLOCK_OR_REVIEW"
    return "FLAG_FOR_REVIEW"
