'use client'

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
  ReferenceArea,
  TooltipProps,
} from 'recharts'
import { TechnicalOutput } from '@/store/analysisStore'

interface RSIPanelProps {
  technicalData: TechnicalOutput
}

interface RSIDataPoint {
  date: string
  rsi: number
}

function CustomTooltip({ active, payload, label }: TooltipProps<number, string>) {
  if (!active || !payload || !payload.length) {
    return null
  }

  const rsiValue = payload[0]?.value as number
  let status = 'Neutral'
  let statusColor = '#6b7280'

  if (rsiValue > 70) {
    status = 'Overbought'
    statusColor = '#ef4444'
  } else if (rsiValue < 30) {
    status = 'Oversold'
    statusColor = '#10b981'
  }

  return (
    <div className="bg-white p-3 border border-gray-300 rounded shadow-lg">
      <p className="text-sm font-semibold text-gray-900 mb-2">{label}</p>
      <p className="text-xs">
        <span className="font-medium">RSI:</span>{' '}
        {typeof rsiValue === 'number' ? rsiValue.toFixed(2) : rsiValue}
      </p>
      <p className="text-xs font-medium" style={{ color: statusColor }}>
        {status}
      </p>
    </div>
  )
}

export default function RSIPanel({ technicalData }: RSIPanelProps) {
  // Transform data for Recharts — filter out null values
  const chartData: RSIDataPoint[] = technicalData.dates.map((date, index) => ({
    date: new Date(date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    rsi: technicalData.rsi_14[index] ?? 50,
  }))

  // Get current RSI and classification
  const lastRSI = technicalData.rsi_14.filter(v => v != null).slice(-1)[0]
  const currentRSI = lastRSI ?? 50
  const classification = technicalData.rsi_classification

  const getClassificationColor = (classification: string): string => {
    switch (classification) {
      case 'Overbought':
        return 'text-red-600 bg-red-50'
      case 'Oversold':
        return 'text-green-600 bg-green-50'
      case 'Neutral':
        return 'text-gray-600 bg-gray-50'
      default:
        return 'text-gray-600 bg-gray-50'
    }
  }

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className="mb-4">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-xl font-bold text-gray-900">RSI Indicator</h2>
          <div className={`px-3 py-1 rounded-lg font-semibold ${getClassificationColor(classification)}`}>
            {classification}
          </div>
        </div>
        <p className="text-sm text-gray-600">
          Relative Strength Index (14-day) • Current: <strong>{currentRSI.toFixed(2)}</strong>
        </p>
      </div>

      <div
        aria-label={`RSI chart showing 14-day Relative Strength Index. Current RSI: ${currentRSI.toFixed(2)}, classified as ${classification}`}
      >
        <ResponsiveContainer width="100%" height={300}>
          <LineChart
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
              domain={[0, 100]}
              tick={{ fontSize: 12 }}
              stroke="#6b7280"
              ticks={[0, 30, 50, 70, 100]}
            />
            <Tooltip content={<CustomTooltip />} />
            <Legend wrapperStyle={{ fontSize: '12px' }} />

            {/* Overbought zone (70-100) */}
            <ReferenceArea
              y1={70}
              y2={100}
              fill="#fee2e2"
              fillOpacity={0.3}
              label={{ value: 'Overbought', position: 'insideTopRight', fontSize: 10 }}
            />

            {/* Oversold zone (0-30) */}
            <ReferenceArea
              y1={0}
              y2={30}
              fill="#d1fae5"
              fillOpacity={0.3}
              label={{ value: 'Oversold', position: 'insideBottomRight', fontSize: 10 }}
            />

            {/* Reference lines */}
            <ReferenceLine
              y={70}
              stroke="#ef4444"
              strokeDasharray="5 5"
              strokeWidth={2}
              label={{ value: '70', position: 'left', fontSize: 10 }}
            />
            <ReferenceLine
              y={30}
              stroke="#10b981"
              strokeDasharray="5 5"
              strokeWidth={2}
              label={{ value: '30', position: 'left', fontSize: 10 }}
            />
            <ReferenceLine
              y={50}
              stroke="#9ca3af"
              strokeDasharray="3 3"
              label={{ value: '50', position: 'left', fontSize: 10 }}
            />

            {/* RSI Line */}
            <Line
              type="monotone"
              dataKey="rsi"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={false}
              name="RSI (14)"
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Interpretation */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
          <div>
            <p className="font-semibold text-gray-900 mb-1">Overbought (&gt;70)</p>
            <p className="text-gray-600">
              May indicate the stock is overvalued and could be due for a pullback
            </p>
          </div>
          <div>
            <p className="font-semibold text-gray-900 mb-1">Neutral (30-70)</p>
            <p className="text-gray-600">
              RSI is in a normal range with no extreme conditions
            </p>
          </div>
          <div>
            <p className="font-semibold text-gray-900 mb-1">Oversold (&lt;30)</p>
            <p className="text-gray-600">
              May indicate the stock is undervalued and could be due for a bounce
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
