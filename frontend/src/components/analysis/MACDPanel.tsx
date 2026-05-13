'use client'

import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
  TooltipProps,
} from 'recharts'
import { TechnicalOutput } from '@/store/analysisStore'

interface MACDPanelProps {
  technicalData: TechnicalOutput
}

interface MACDDataPoint {
  date: string
  macdLine: number
  signalLine: number
  histogram: number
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
          {typeof entry.value === 'number' ? entry.value.toFixed(3) : entry.value}
        </p>
      ))}
    </div>
  )
}

export default function MACDPanel({ technicalData }: MACDPanelProps) {
  // Transform data for Recharts — handle null values
  const chartData: MACDDataPoint[] = technicalData.dates.map((date, index) => ({
    date: new Date(date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    macdLine: technicalData.macd_line[index] ?? 0,
    signalLine: technicalData.macd_signal[index] ?? 0,
    histogram: technicalData.macd_histogram[index] ?? 0,
  }))

  // Detect MACD crossovers
  const hasBullishCrossover = technicalData.signals.some(
    (s) => s.signal_type === 'macd_bullish_crossover'
  )
  const hasBearishCrossover = technicalData.signals.some(
    (s) => s.signal_type === 'macd_bearish_crossover'
  )

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className="mb-4">
        <h2 className="text-xl font-bold text-gray-900 mb-2">MACD Indicator</h2>
        <p className="text-sm text-gray-600">
          Moving Average Convergence Divergence (12, 26, 9)
        </p>
        <div className="flex flex-wrap gap-4 text-sm text-gray-600 mt-2">
          {hasBullishCrossover && (
            <span className="flex items-center gap-1 text-green-600 font-medium">
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-8.707l-3-3a1 1 0 00-1.414 0l-3 3a1 1 0 001.414 1.414L9 9.414V13a1 1 0 102 0V9.414l1.293 1.293a1 1 0 001.414-1.414z"
                  clipRule="evenodd"
                />
              </svg>
              Bullish Crossover
            </span>
          )}
          {hasBearishCrossover && (
            <span className="flex items-center gap-1 text-red-600 font-medium">
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-11a1 1 0 10-2 0v3.586L7.707 9.293a1 1 0 00-1.414 1.414l3 3a1 1 0 001.414 0l3-3a1 1 0 00-1.414-1.414L11 10.586V7z"
                  clipRule="evenodd"
                />
              </svg>
              Bearish Crossover
            </span>
          )}
        </div>
      </div>

      <div
        aria-label={`MACD chart showing MACD line, signal line, and histogram. Current MACD: ${(chartData[chartData.length - 1]?.macdLine ?? 0).toFixed(3)}`}
      >
        <ResponsiveContainer width="100%" height={300}>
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
              tick={{ fontSize: 12 }}
              stroke="#6b7280"
              tickFormatter={(value) => value.toFixed(2)}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: '12px' }} />

            {/* Zero reference line */}
            <ReferenceLine y={0} stroke="#9ca3af" strokeDasharray="3 3" />

            {/* Histogram bars */}
            <Bar
              dataKey="histogram"
              fill="#3b82f6"
              name="Histogram"
              opacity={0.6}
              isAnimationActive={false}
            />

            {/* MACD Line */}
            <Line
              type="monotone"
              dataKey="macdLine"
              stroke="#10b981"
              strokeWidth={2}
              dot={false}
              name="MACD Line"
              isAnimationActive={false}
            />

            {/* Signal Line */}
            <Line
              type="monotone"
              dataKey="signalLine"
              stroke="#ef4444"
              strokeWidth={2}
              dot={false}
              name="Signal Line"
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Interpretation */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        <p className="text-sm text-gray-600">
          <strong>Interpretation:</strong> When the MACD line (green) crosses above the signal line
          (red), it suggests bullish momentum. When it crosses below, it suggests bearish momentum.
          The histogram shows the difference between the two lines.
        </p>
      </div>
    </div>
  )
}
