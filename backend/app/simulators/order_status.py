"""Status is derived from elapsed time, so it survives server restarts."""
STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
SECONDS_PER_STAGE = 60
CANCELLABLE = {"PLACED", "ACCEPTED"}


def status_of(order: dict, now: float) -> str:
    if order.get("cancelled"):
        return "CANCELLED"
    step = int((now - order["created_at"]) // SECONDS_PER_STAGE)
    return STAGES[max(0, min(step, len(STAGES) - 1))]
