"""变更通知领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

签收变更支持区域代签：辖区内变更若存在代签申请，须凭已受理的代签完成签收，
并回写代签归属（实际签收人、签收班次、核验依据、办理阶段）。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class ChangeService(BaseModuleService):
    MODULE = "change"
    ENTITY = "变更单"
    OPERATION_TERM = "签收变更"
    ACTION_HOLD = None
    LIST_FIELDS = ["变更事项", "影响展位", "生效时间", "签收期限", "登记编号", "负责人", "生效版本", "备注说明"]
    REQUIRED_FIELDS = ["变更事项", "影响展位", "生效时间"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"签收变更": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def _run_action(self, entry_id: int, action: str, values: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str]:
        if action != "签收变更":
            return super()._run_action(entry_id, action, values)
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        ref = str(entry.get("登记编号") or "")
        applications = [
            row for row in store.rows("proxysign")
            if row.get("变更编号") == ref and row.get("status") != "已作废"
        ]
        signed = [row for row in applications if row.get("status") == "已签收"]
        if applications and not signed:
            refs = "、".join(str(row.get("登记编号")) for row in applications)
            return None, f"辖区内代签申请（{refs}）尚未正式签收，变更须凭区域代签凭据受理后再签收"
        entry["status"] = "已确认"
        entry["pending"] = False
        entry["abnormal"] = False
        if signed:
            application = signed[-1]
            attribution = {
                "代签申请": application.get("登记编号"),
                "替班人": application.get("替班人"),
                "实际签收人": application.get("实际签收人"),
                "签收班次": application.get("签收班次"),
                "核验依据": application.get("核验依据"),
                "办理阶段": application.get("办理阶段"),
            }
            entry["代签归属"] = attribution
            return entry, (
                f"变更单已凭区域代签凭据签收（{attribution['办理阶段']}），"
                f"实际签收人：{attribution['实际签收人']}，签收班次：{attribution['签收班次'] or '未登记'}"
            )
        return entry, "变更单已签收变更"

    def check_hold_final(self) -> dict:
        """变更签收 → 布展终版 action_hold：列出被未签收变更阻塞的终版版本。"""
        from app.store import store
        changes = store.rows(self.MODULE)
        pending_changes = [c for c in changes if c.get("status") == "待确认"]
        finals = store.rows("final")
        blocked = []
        for final in finals:
            version = final.get("生效版本", "")
            if any(c.get("生效版本", "") == version for c in pending_changes):
                blocked.append({"final_id": final["id"], "version": version, "status": final.get("status")})
        return {
            "ok": True,
            "pending_change_count": len(pending_changes),
            "blocked_finals": blocked,
            "blocked_count": len(blocked),
            "message": "本版还有待确认的变更单，请先签收变更。" if blocked else "所有变更已签收",
        }
