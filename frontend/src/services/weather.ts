import type { CalendarDay } from './recommendations.ts'
import { formatDate } from './time.ts'

export const weatherRisks: Record<string, string> = {
  high_temperature: '高温', freezing_temperature: '低温', precipitation: '降水较强',
  strong_wind: '大风', thunder_or_snow: '雷雨或降雪',
}

export function forecastText(forecast: CalendarDay['weather'], date: string): string {
  const weather = forecast?.data
  if (weather) {
    const risk = weather.risk_factors.map(code => weatherRisks[code]).filter(Boolean).join('、')
    return `${[...new Set(weather.conditions)].join(' / ')} · ${Math.round(weather.temperature_min_c)}–${Math.round(weather.temperature_max_c)}°C${risk ? ` · ${risk}` : ''}${forecast.evidence.data_type === 'simulated' ? ' · 演示' : ''}`
  }
  if (forecast?.code === 'forecast_out_of_range') return date < formatDate(new Date().toISOString()) ? '此日期的预报已过期' : '临近出发时再查看天气'
  return '天气预报待核实'
}
