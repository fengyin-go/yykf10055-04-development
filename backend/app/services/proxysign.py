"""代签申请领域服务：替班人凭区域代签凭据为变更单办理辖区内签收。

规则要点：
- 发起代签先按核验依据衔接在途申请（离线巡逻终端恢复联络后重交同一笔，不重复建单）；
  衔接不上才校验授权：区域授权只适用于注明的巡逻区，须已确认且未过截止时刻，
  上一班组交班（授权已交班）后不能再发起新的代签。
- 接班岗尚未取得本区权限时只能查看原申请，不能改动上一班留下的核验依据。
- 受理签收写明当时的实际签收人和班次；交班续办与现场效力在办理阶段上区分。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

IN_FLIGHT = ("在途", "待核验")


def _expired(deadline: Any) -> bool:
    """截止时刻已过视为凭据失效；无法解析的时刻不拦截（由排班岗负责填写规范）。"""
    text = str(deadline or "").strip()
    if not text:
        return False
    try:
        moment = datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        return False
    return moment < datetime.now()


def _authorizations_for(substitute: str, area: str) -> list[dict[str, Any]]:
    return [
        row for row in store.rows("secauth")
        if row.get("替班人") == substitute and row.get("责任区域") == area
    ]


def _active_authorization(substitute: str, area: str) -> dict[str, Any] | None:
    """已确认且未过截止时刻、未交班的区域授权。"""
    for row in _authorizations_for(substitute, area):
        if row.get("status") == "已确认" and not _expired(row.get("截止时刻")):
            return row
    return None


def _check_initiate_allowed(substitute: str, area: str) -> str | None:
    """新发起代签前的授权校验，返回拒绝原因；允许时返回 None。"""
    known = [row for row in store.rows("secauth") if row.get("替班人") == substitute]
    if not known:
        return f"{substitute} 未登记区域代签授权，权限不足"
    candidates = _authorizations_for(substitute, area)
    if not candidates:
        zones = "、".join(str(row.get("责任区域")) for row in known)
        return f"区域授权只适用于注明的巡逻区（{zones}），{substitute} 在 {area} 无授权，权限不足"
    if _active_authorization(substitute, area):
        return None
    auth = candidates[0]
    if auth.get("status") == "已交班":
        return "上一班组已交班，区域代签凭据已失效，不能发起新的代签（权限不足）"
    if auth.get("status") != "已确认":
        return "区域代签授权尚未确认生效，权限不足"
    return "区域代签授权已过截止时刻，权限不足"


def _stage_for(row: dict[str, Any]) -> str:
    """办理阶段：申请所凭授权已交班为「交班续办」，否则为「现场效力」。

    优先按核验依据里钉住的授权编号判定（VER-{授权编号}-{变更编号}），
    同一替班人日后获得新授权也不影响旧申请的阶段归属。
    """
    basis = str(row.get("核验依据") or "")
    change_ref = str(row.get("变更编号") or "")
    suffix = f"-{change_ref}"
    if change_ref and basis.startswith("VER-") and basis.endswith(suffix):
        auth_ref = basis[len("VER-"):-len(suffix)]
        auth = next(
            (item for item in store.rows("secauth") if item.get("登记编号") == auth_ref),
            None,
        )
        if auth is not None:
            return "交班续办" if auth.get("status") == "已交班" else "现场效力"
    for auth in _authorizations_for(str(row.get("替班人") or ""), str(row.get("巡逻区域") or "")):
        if auth.get("status") == "已交班":
            return "交班续办"
    return "现场效力"


def _has_area_authority(person: str, area: str) -> bool:
    """接班岗本区权限：本班班组长，或持有本区有效代签授权的替班人。"""
    if _active_authorization(person, area):
        return True
    return any(
        row.get("班组长") == person and row.get("巡逻区域") == area and row.get("status") == "已确认"
        for row in store.rows("security")
    )


def _current_shift_label(area: str) -> str:
    for row in store.rows("security"):
        if row.get("巡逻区域") == area and row.get("status") == "已确认":
            return str(row.get("登记编号") or row.get("班次时间") or "")
    return ""


def _attribution(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "代签申请": row.get("登记编号"),
        "替班人": row.get("替班人"),
        "实际签收人": row.get("实际签收人"),
        "签收班次": row.get("签收班次"),
        "核验依据": row.get("核验依据"),
        "办理阶段": _stage_for(row),
    }


class ProxySignService(BaseModuleService):
    MODULE = "proxysign"
    ENTITY = "代签申请"
    OPERATION_TERM = "受理签收"
    ACTION_HOLD = None
    LIST_FIELDS = ["变更编号", "巡逻区域", "替班人", "实际签收人", "签收班次", "办理阶段", "核验依据", "登记编号"]
    REQUIRED_FIELDS = ["变更编号", "巡逻区域", "替班人"]
    STATUS_ORDER = ["在途", "待核验", "已签收", "已作废"]
    ACTION_RULES = {"受理签收": "已签收", "接班核验": "待核验", "作废申请": "已作废"}
    NEGATIVE_ACTIONS = ["作废申请"]

    # ---- 查询：办理阶段随授权状态刷新，交班续办与现场效力始终可分清 ----
    def list_entries(self, **kwargs: Any) -> tuple[list[dict[str, Any]], int]:
        items, total = super().list_entries(**kwargs)
        for row in items:
            row["办理阶段"] = _stage_for(row)
        return items, total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        row = super().get_entry(entry_id)
        if row is not None:
            row["办理阶段"] = _stage_for(row)
        return row

    # ---- 登记：先衔接在途申请，再校验区域授权 ----
    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str], str | None]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing, None
        change_ref = str(values["变更编号"]).strip()
        area = str(values["巡逻区域"]).strip()
        substitute = str(values["替班人"]).strip()
        basis = str(values.get("核验依据") or "").strip()

        # 幂等衔接：同一核验依据或同一变更的在途/已签收申请直接返回原单，
        # 离线终端恢复联络后重交不会重复建单，原有效核验继续沿用。
        for row in store.rows(self.MODULE):
            if row.get("status") == "已作废":
                continue
            same_basis = basis and row.get("核验依据") == basis
            same_target = (
                row.get("变更编号") == change_ref
                and row.get("巡逻区域") == area
                and row.get("替班人") == substitute
            )
            if same_basis or same_target:
                row["办理阶段"] = _stage_for(row)
                return row, [], (
                    f"该变更已有{row['status']}的代签申请（{row['登记编号']}），"
                    f"衔接原核验依据 {row['核验依据']} 继续办理，办理阶段：{row['办理阶段']}"
                )

        denied = _check_initiate_allowed(substitute, area)
        if denied:
            return None, [], denied

        auth = _active_authorization(substitute, area) or {}
        rows = store.rows(self.MODULE)
        entry = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["变更编号"] = change_ref
        entry["巡逻区域"] = area
        entry["替班人"] = substitute
        entry["实际签收人"] = ""
        entry["签收班次"] = ""
        entry["核验依据"] = basis or f"VER-{auth.get('登记编号', 'SECA')}-{change_ref}"
        entry["登记编号"] = str(values.get("登记编号") or "").strip() or f"PROX-{entry['id']:04d}"
        entry["办理阶段"] = _stage_for(entry)
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        rows.append(entry)
        return entry, [], None

    # ---- 动作：接班核验 / 受理签收 / 作废申请 ----
    def _run_action(self, entry_id: int, action: str, values: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        values = values or {}

        if action == "接班核验":
            if entry.get("status") != "在途":
                return None, f"只有在途申请需要接班核验，当前状态：{entry.get('status')}"
            verifier = str(values.get("核验人") or "").strip()
            if not verifier:
                return None, "接班核验需填写核验人"
            if not _has_area_authority(verifier, str(entry.get("巡逻区域") or "")):
                return None, "接班岗尚未取得本区权限，只能查看原申请，不能改动上一班留下的核验依据"
            entry["status"] = "待核验"
            entry["pending"] = True
            entry["abnormal"] = False
            entry["办理阶段"] = _stage_for(entry)
            return entry, f"接班岗 {verifier} 已核对上一班核验依据 {entry.get('核验依据')}，可继续受理签收"

        if action == "受理签收":
            if entry.get("status") == "已签收":
                return entry, (
                    f"该申请已完成正式签收（实际签收人：{entry.get('实际签收人')}，"
                    f"签收班次：{entry.get('签收班次')}），重复提交不再改动"
                )
            if entry.get("status") not in IN_FLIGHT:
                return None, "已作废的申请不能受理签收"
            area = str(entry.get("巡逻区域") or "")
            signer = str(values.get("实际签收人") or "").strip() or str(entry.get("替班人") or "")
            shift = str(values.get("签收班次") or "").strip() or _current_shift_label(area)
            entry["实际签收人"] = signer
            entry["签收班次"] = shift
            entry["办理阶段"] = _stage_for(entry)
            entry["status"] = "已签收"
            entry["pending"] = False
            entry["abnormal"] = False
            return entry, (
                f"代签申请已受理签收（{entry['办理阶段']}），"
                f"实际签收人：{signer}，签收班次：{shift or '未登记'}"
            )

        if action == "作废申请":
            if entry.get("status") == "已签收":
                return None, "已正式签收的申请不能作废"
            if entry.get("status") == "已作废":
                return entry, "该申请已作废，无需重复操作"
            entry["status"] = "已作废"
            entry["pending"] = False
            entry["abnormal"] = True
            return entry, "代签申请已作废"

        return None, f"动作「{action}」不属于{self.MODULE}可执行范围"

    # ---- 跨模块：导流组执行许可 ----
    def diversion_permit(self, change_ref: str) -> dict[str, Any]:
        """导流组领取执行许可：须有可验证的正式签收，并能回查代签归属与办理阶段。"""
        change = next(
            (row for row in store.rows("change") if row.get("登记编号") == change_ref),
            None,
        )
        if change is None:
            return {"ok": False, "变更编号": change_ref, "可执行": False, "message": f"变更单 {change_ref} 不存在"}
        applications = [
            row for row in store.rows("proxysign")
            if row.get("变更编号") == change_ref and row.get("status") != "已作废"
        ]
        signed = [row for row in applications if row.get("status") == "已签收"]
        change_signed = change.get("status") == "已确认"
        executable = change_signed and (not applications or bool(signed))
        attribution = change.get("代签归属") or (_attribution(signed[-1]) if signed else None)
        stage = (
            attribution.get("办理阶段") if attribution
            else (_stage_for(applications[-1]) if applications else ("现场效力" if change_signed else "暂无"))
        )
        if executable:
            message = f"已取得可验证的正式签收（{stage}），导流组可执行"
        elif applications:
            message = "代签申请尚未完成正式签收，导流组须等到有可验证的正式签收才可以执行"
        else:
            message = "变更单尚未签收，导流组须等到有可验证的正式签收才可以执行"
        return {
            "ok": True,
            "变更编号": change_ref,
            "变更状态": change.get("status"),
            "可执行": executable,
            "办理阶段": stage,
            "代签归属": attribution,
            "关联申请": [
                {
                    "登记编号": row.get("登记编号"),
                    "status": row.get("status"),
                    "实际签收人": row.get("实际签收人"),
                    "签收班次": row.get("签收班次"),
                    "办理阶段": _stage_for(row),
                    "核验依据": row.get("核验依据"),
                }
                for row in applications
            ],
            "message": message,
        }
