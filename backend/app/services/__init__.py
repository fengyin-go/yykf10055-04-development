"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.expo import ExpoService
from app.services.hall import HallService
from app.services.booth import BoothService
from app.services.material import MaterialService
from app.services.transport import TransportService
from app.services.contractor import ContractorService
from app.services.electric import ElectricService
from app.services.network import NetworkService
from app.services.signage import SignageService
from app.services.security import SecurityService
from app.services.secauth import SecAuthService
from app.services.proxysign import ProxySignService
from app.services.clean import CleanService
from app.services.movein import MoveinService
from app.services.moveout import MoveoutService
from app.services.checkin import CheckinService
from app.services.change import ChangeService
from app.services.progress import ProgressService
from app.services.inspect import InspectService
from app.services.handover import HandoverService
from app.services.final import FinalService
from app.services.report import ReportService

SERVICES: dict[str, BaseModuleService] = {
    "expo": ExpoService(),
    "hall": HallService(),
    "booth": BoothService(),
    "material": MaterialService(),
    "transport": TransportService(),
    "contractor": ContractorService(),
    "electric": ElectricService(),
    "network": NetworkService(),
    "signage": SignageService(),
    "security": SecurityService(),
    "secauth": SecAuthService(),
    "proxysign": ProxySignService(),
    "clean": CleanService(),
    "movein": MoveinService(),
    "moveout": MoveoutService(),
    "checkin": CheckinService(),
    "change": ChangeService(),
    "progress": ProgressService(),
    "inspect": InspectService(),
    "handover": HandoverService(),
    "final": FinalService(),
    "report": ReportService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
