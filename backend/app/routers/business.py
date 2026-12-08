"""跨模块业务链路 API：串联多个领域服务。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services import SERVICES

router = APIRouter(prefix="/api/business", tags=["跨模块业务"])


@router.get("/booth-materials/{booth_id}")
def booth_to_material(booth_id: int):
    """展位分配 → 物料需求计算"""
    svc = SERVICES.get("booth")
    if not svc:
        raise HTTPException(500, "booth 服务未就绪")
    result = svc.compute_materials(booth_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "计算失败"))
    return result


@router.get("/transport-zones/{booth_id}")
def transport_to_booth(booth_id: int):
    """物流排期 → 卸货区域匹配"""
    svc = SERVICES.get("transport")
    if not svc:
        raise HTTPException(500, "transport 服务未就绪")
    result = svc.match_unloading_zones(booth_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "匹配失败"))
    return result


@router.get("/contractor-inspections/{team_id}")
def contractor_to_inspect(team_id: int):
    """搭建团队完成 → 生成验收项"""
    svc = SERVICES.get("contractor")
    if not svc:
        raise HTTPException(500, "contractor 服务未就绪")
    result = svc.generate_inspections(team_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "生成失败"))
    return result


@router.get("/change-hold-final")
def change_hold_final():
    """变更签收 → 布展终版 action_hold 阻塞检查"""
    svc = SERVICES.get("change")
    if not svc:
        raise HTTPException(500, "change 服务未就绪")
    return svc.check_hold_final()


@router.get("/diversion-permit/{change_ref}")
def diversion_permit(change_ref: str):
    """代签申请 → 导流组执行许可：核对可验证的正式签收、办理阶段与代签归属"""
    svc = SERVICES.get("proxysign")
    if not svc:
        raise HTTPException(500, "proxysign 服务未就绪")
    return svc.diversion_permit(change_ref)


@router.get("/electric-booth-limits")
def electric_booth_limits():
    """电力配置 → 展位用电限制汇总"""
    svc = SERVICES.get("electric")
    if not svc:
        raise HTTPException(500, "electric 服务未就绪")
    return svc.booth_power_limits()


@router.get("/progress-dashboard")
def progress_dashboard():
    """进度看板 → 汇总所有模块状态"""
    svc = SERVICES.get("progress")
    if not svc:
        raise HTTPException(500, "progress 服务未就绪")
    return svc.aggregate_all_modules()


@router.get("/daily-aggregate")
def daily_aggregate(date: str = Query(default="")):
    """布展日报 → 汇总当日事项"""
    svc = SERVICES.get("report")
    if not svc:
        raise HTTPException(500, "report 服务未就绪")
    return svc.aggregate_daily(date)


@router.get("/handover-freeze")
def handover_freeze():
    """策展交接 → 冻结未完成项"""
    svc = SERVICES.get("handover")
    if not svc:
        raise HTTPException(500, "handover 服务未就绪")
    return svc.freeze_incomplete()