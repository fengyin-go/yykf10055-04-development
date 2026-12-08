import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
  values: Record<string, string> = {},
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action, values }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

/** 跨模块业务 API */
export async function fetchBoothMaterials(boothId: number): Promise<Record<string, unknown>> {
  const response = await request(`/api/business/booth-materials/${boothId}`)
  if (!response.ok) throw new Error('物料计算失败')
  return response.json()
}

export async function fetchTransportZones(boothId: number): Promise<Record<string, unknown>> {
  const response = await request(`/api/business/transport-zones/${boothId}`)
  if (!response.ok) throw new Error('卸货区域查询失败')
  return response.json()
}

export async function fetchContractorInspections(teamId: number): Promise<Record<string, unknown>> {
  const response = await request(`/api/business/contractor-inspections/${teamId}`)
  if (!response.ok) throw new Error('验收项生成失败')
  return response.json()
}

export async function fetchChangeHoldFinal(): Promise<Record<string, unknown>> {
  const response = await request('/api/business/change-hold-final')
  if (!response.ok) throw new Error('变更阻塞检查失败')
  return response.json()
}

export async function fetchElectricBoothLimits(): Promise<Record<string, unknown>> {
  const response = await request('/api/business/electric-booth-limits')
  if (!response.ok) throw new Error('用电限制查询失败')
  return response.json()
}

export async function fetchProgressDashboard(): Promise<Record<string, unknown>> {
  const response = await request('/api/business/progress-dashboard')
  if (!response.ok) throw new Error('进度看板加载失败')
  return response.json()
}

export async function fetchHandoverFreeze(): Promise<Record<string, unknown>> {
  const response = await request('/api/business/handover-freeze')
  if (!response.ok) throw new Error('交接冻结检查失败')
  return response.json()
}

/** 跨模块路由映射：当前页面关联哪些跨模块接口 */
export const CROSS_MODULE_MAP: Record<string, Array<{ label: string; endpoint: string }>> = {
  booth: [
    { label: '物料需求计算', endpoint: 'booth-materials' },
    { label: '用电限制查询', endpoint: 'electric-booth-limits' },
  ],
  transport: [
    { label: '卸货区域匹配', endpoint: 'transport-zones' },
  ],
  contractor: [
    { label: '验收项生成', endpoint: 'contractor-inspections' },
  ],
  change: [
    { label: '终版阻塞检查', endpoint: 'change-hold-final' },
    { label: '导流执行许可', endpoint: 'diversion-permit' },
  ],
  proxysign: [
    { label: '导流执行许可', endpoint: 'diversion-permit' },
  ],
  electric: [
    { label: '展位用电汇总', endpoint: 'electric-booth-limits' },
  ],
  progress: [
    { label: '全模块看板', endpoint: 'progress-dashboard' },
  ],
  report: [
    { label: '全模块看板', endpoint: 'progress-dashboard' },
  ],
  handover: [
    { label: '未完成项冻结', endpoint: 'handover-freeze' },
    { label: '终版阻塞检查', endpoint: 'change-hold-final' },
  ],
  final: [
    { label: '终版阻塞检查', endpoint: 'change-hold-final' },
    { label: '全模块看板', endpoint: 'progress-dashboard' },
  ],
}
