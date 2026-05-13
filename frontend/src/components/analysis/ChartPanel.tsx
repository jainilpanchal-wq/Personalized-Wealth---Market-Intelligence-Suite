'use client'

import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  TooltipProps,
} from 'recharts'
import { TechnicalOutput } from '@/store/analysisStore'

interface ChartPanelProps {
  technicalData: TechnicalOutput
}

interface ChartDataPoint {
  date: string
  close: number
  sma50?: number
  sma200?: number
  bbUpper?: number
  bbMiddle?: number
  bbLower?: number
}

function CustomTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload || !payload.length) {
    return null
  }

  return (
    <div className="bg-white p-3 border border-gray-300 rounded shadow-lg">
      <p className="text-sm font-semibold text-gray-900 mb-2">{label}</p>
      {payload.map((entry, index) => (
        <p key={index} className="text-xs" style={{ color: entry.color }}>
          <span className="font-medium">{entry.name}:</span>{' '}
          {typeof entry.value === 'number' ? entry.value.toFixed(2) : entry.value}
        </p>
      ))}
    </div>
  )
}

export default function ChartPanel({ technicalData }: ChartPanelProps) {
  // Transform data for Recharts — handle null values in indicator arrays
  const chartData: ChartDataPoint[] = technicalData.dates.map((date, index) => ({
    date: new Date(date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    close: technicalData.ohlcv_data[index]?.close ?? 0,
    sma50: technicalData.sma_50[index] ?? undefined,
    sma200: technicalData.sma_200[index] ?? undefined,
    bbUpper: technicalData.bb_upper[index] ?? undefined,
    bbMiddle: technicalData.bb_middle[index] ?? undefined,
    bbLower: technicalData.bb_lower[index] ?? undefined,
  }))

  // Calculate Y-axis domain with padding
  const allPrices = chartData.flatMap((d) => [
    d.close,
    d.sma50 ?? 0,
    d.sma200 ?? 0,
    d.bbUpper ?? 0,
    d.bbLower ?? 0,
  ]).filter((p) => p > 0)

  const minPrice = allPrices.length > 0 ? Math.min(...allPrices) : 0
  const maxPrice = allPrices.length > 0 ? Math.max(...allPrices) : 100
  const padding = (maxPrice - minPrice) * 0.1 || 10
  const yDomain = [Math.floor(minPrice - padding), Math.ceil(maxPrice + padding)]

  // Detect signals for annotations
  const hasGoldenCross = technicalData.signals.some((s) => s.signal_type === 'golden_cross')
  const hasDeathCross = technicalData.signals.some((s) => s.signal_type === 'death_cross')

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className="mb-4">
        <h2 className="text-xl font-bold text-gray-900 mb-2">Price Chart with Indicators</h2>
        <div className="flex flex-wrap gap-4 text-sm text-gray-600">
          {hasGoldenCross && (
            <span className="flex items-center gap-1 text-green-600 font-medium">
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-8.707l-3-3a1 1 0 00-1.414 0l-3 3a1 1 0 001.414 1.414L9 9.414V13a1 1 0 102 0V9.414l1.293 1.293a1 1 0 001.414-1.414z"
                  clipRule="evenodd"
                />
              </svg>
              Golden Cross Detected
            </span>
          )}
          {hasDeathCross && (
            <span className="flex items-center gap-1 text-red-600 font-medium">
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-11a1 1 0 10-2 0v3.586L7.707 9.293a1 1 0 00-1.414 1.414l3 3a1 1 0 001.414 0l3-3a1 1 0 00-1.414-1.414L11 10.586V7z"
                  clipRule="evenodd"
                />
              </svg>
              Death Cross Detected
            </span>
          )}
        </div>
      </div>

      <div
        aria-label={`Price chart showing closing price, 50-day and 200-day moving averages, and Bollinger Bands. Current price: ${chartData[chartData.length - 1]?.close?.toFixed(2) ?? 'N/A'}`}
      >
        <ResponsiveContainer width="100%" height={400}>
          <ComposedChart
            data={chartData}
            margin={{ top: 10, right: 30, left: 0, bottom: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 12 }}
              stroke="#6b7280"
              interval="preserveStartEnd"
            />
            <YAxis
              domain={yDomain}
              tick={{ fontSize: 12 }}
              stroke="#6b7280"
              tickFormatter={(value) => `$${value.toFixed(0)}`}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend
              wrapperStyle={{ fontSize: '12px' }}
              iconType="line"
            />

            {/* Bollinger Bands - Area fill between upper and lower */}
            <Area
              type="monotone"
              dataKey="bbUpper"
              stroke="none"
              fill="#e0e7ff"
              fillOpacity={0.3}
              name="BB Upper"
              isAnimationActive={false}
            />
            <Area
              type="monotone"
              dataKey="bbLower"
              stroke="none"
              fill="#e0e7ff"
              fillOpacity={0.3}
              name="BB Lower"
              isAnimationActive={false}
            />

            {/* Bollinger Band Middle (20-day SMA) */}
            <Line
              type="monotone"
              dataKey="bbMiddle"
              stroke="#818cf8"
              strokeWidth={1}
              strokeDasharray="5 5"
              dot={false}
              name="BB Middle"
              isAnimationActive={false}
            />

            {/* 50-day SMA */}
            <Line
              type="monotone"
              dataKey="sma50"
              stroke="#f59e0b"
              strokeWidth={2}
              dot={false}
              name="SMA 50"
              isAnimationActive={false}
            />

            {/* 200-day SMA */}
            <Line
              type="monotone"
              dataKey="sma200"
              stroke="#ef4444"
              strokeWidth={2}
              dot={false}
              name="SMA 200"
              isAnimationActive={false}
            />

            {/* Closing Price */}
            <Line
              type="monotone"
              dataKey="close"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={false}
              name="Close Price"
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Technical Signals */}
      {technicalData.signals.length > 0 && (
        <div className="mt-4 pt-4 border-t border-gray-200">
          <h3 className="text-sm font-semibold text-gray-900 mb-2">Recent Signals</h3>
          <div className="space-y-2">
            {technicalData.signals.slice(0, 3).map((signal, index) => (
              <div key={index} className="flex items-start gap-2 text-sm">
                <span className="text-blue-600 font-bold mt-0.5">•</span>
                <div>
                  <span className="font-medium text-gray-900">{signal.signal_type.replace('_', ' ')}:</span>{' '}
                  <span className="text-gray-700">{signal.description}</span>
                  <span className="text-gray-500 text-xs ml-2">
                    ({new Date(signal.detected_date).toLocaleDateString()})
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
