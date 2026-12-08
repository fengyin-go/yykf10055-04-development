"""安保授权领域服务：登记替班人的责任区域与截止时刻，区域授权只适用于注明的巡逻区。

班次交班后授权归档为「已交班」，此后不能再凭该授权发起新的代签；
仍在途的代签申请按交班续办继续受理（见 proxysign 服务）。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class SecAuthService(BaseModuleService):
    MODULE = "secauth"
    ENTITY = "代签授权"
    OPERATION_TERM = "确认授权"
    ACTION_HOLD = None
    LIST_FIELDS = ["替班人", "责任区域", "截止时刻", "关联班次", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["替班人", "责任区域", "截止时刻"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已交班"]
    ACTION_RULES = {"确认授权": "已确认", "提交确认": "待确认", "交班归档": "已交班"}
    NEGATIVE_ACTIONS: list[str] = []

    def _run_action(self, entry_id: int, action: str, values: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "交班归档":
            if entry.get("status") != "已确认":
                return None, "只有已确认的代签授权才能交班归档"
            entry["status"] = "已交班"
            entry["pending"] = False
            entry["abnormal"] = False
            inflight = [
                row for row in store.rows("proxysign")
                if row.get("替班人") == entry.get("替班人")
                and row.get("巡逻区域") == entry.get("责任区域")
                and row.get("status") in ("在途", "待核验")
            ]
            message = "代签授权已交班归档，此后不能发起新的代签"
            if inflight:
                refs = "、".join(str(row.get("登记编号")) for row in inflight)
                message += f"；{len(inflight)} 笔在途申请（{refs}）转入交班续办，仍可沿原核验依据受理签收"
            return entry, message
        return super()._run_action(entry_id, action, values)
