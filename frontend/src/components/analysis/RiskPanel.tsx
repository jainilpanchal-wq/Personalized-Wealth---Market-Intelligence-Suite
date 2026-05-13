import { SECFilingOutput, RiskFactor } from '@/store/analysisStore'

interface RiskPanelProps {
  secData: SECFilingOutput
}

function SeverityBadge({ severity }: { severity: 'high' | 'medium' | 'low' }) {
  const getSeverityStyles = (severity: string): string => {
    switch (severity) {
      case 'high':
        return 'bg-red-100 text-red-800 border-red-300'
      case 'medium':
        return 'bg-yellow-100 text-yellow-800 border-yellow-300'
      case 'low':
        return 'bg-green-100 text-green-800 border-green-300'
      default:
        return 'bg-gray-100 text-gray-800 border-gray-300'
    }
  }

  return (
    <span
      className={`inline-flex items-center px-2 py-1 rounded border text-xs font-semibold uppercase ${getSeverityStyles(severity)}`}
    >
      {severity}
    </span>
  )
}

export default function RiskPanel({ secData }: RiskPanelProps) {
  // Convert risk_factors object to array
  const riskFactorsArray = Object.entries(secData.risk_factors || {}).map(([key, value]) => ({
    id: key,
    ...value,
  }))

  // Sort by severity: high > medium > low
  const severityOrder = { high: 0, medium: 1, low: 2 }
  const sortedRisks = riskFactorsArray.sort(
    (a, b) => severityOrder[a.severity] - severityOrder[b.severity]
  )

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className="flex items-center gap-2 mb-6">
        <svg
          className="w-6 h-6 text-red-600"
          fill="currentColor"
          viewBox="0 0 20 20"
          aria-hidden="true"
        >
          <path
            fillRule="evenodd"
            d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z"
            clipRule="evenodd"
          />
        </svg>
        <h2 className="text-xl font-bold text-gray-900">SEC Filing Risk Factors</h2>
      </div>

      {/* Filing Metadata */}
      {secData.filing_metadata && (
        <div className="mb-6 p-4 bg-gray-50 rounded-lg">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
            <div>
              <span className="text-gray-600">Form Type:</span>{' '}
              <span className="font-semibold text-gray-900">
                {secData.filing_metadata.form_type}
              </span>
            </div>
            <div>
              <span className="text-gray-600">Filing Date:</span>{' '}
              <span className="font-semibold text-gray-900">
                {new Date(secData.filing_metadata.filing_date).toLocaleDateString()}
              </span>
            </div>
            <div>
              <span className="text-gray-600">Accession:</span>{' '}
              <span className="font-mono text-xs text-gray-700">
                {secData.filing_metadata.accession_number.slice(0, 18)}...
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Risk Factors */}
      {sortedRisks.length > 0 ? (
        <div className="space-y-4 mb-6">
          {sortedRisks.map((risk, index) => (
            <div
              key={risk.id || index}
              className="p-4 border border-gray-200 rounded-lg hover:border-gray-300 transition-colors"
            >
              <div className="flex items-start justify-between gap-3 mb-2">
                <h3 className="text-base font-semibold text-gray-900 flex-1">{risk.title}</h3>
                <SeverityBadge severity={risk.severity} />
              </div>
              <p className="text-sm text-gray-700 leading-relaxed">{risk.description}</p>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-center py-8 text-gray-500">
          <p>No risk factors extracted from SEC filings</p>
        </div>
      )}

      {/* Financial Warnings */}
      {secData.financial_warnings && secData.financial_warnings.length > 0 && (
        <div className="mb-6 pt-4 border-t border-gray-200">
          <h3 className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
            <svg
              className="w-4 h-4 text-orange-600"
              fill="currentColor"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
                clipRule="evenodd"
              />
            </svg>
            Financial Warnings
          </h3>
          <ul className="space-y-2">
            {secData.financial_warnings.map((warning, index) => (
              <li key={index} className="flex items-start gap-2 text-sm text-gray-700">
                <span className="text-orange-600 font-bold mt-0.5">•</span>
                <span>{warning}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Regulatory Concerns */}
      {secData.regulatory_concerns && secData.regulatory_concerns.length > 0 && (
        <div className="pt-4 border-t border-gray-200">
          <h3 className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
            <svg
              className="w-4 h-4 text-purple-600"
              fill="currentColor"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M10 2a1 1 0 011 1v1.323l3.954 1.582 1.599-.8a1 1 0 01.894 1.79l-1.233.616 1.738 5.42a1 1 0 01-.285 1.05A3.989 3.989 0 0115 15a3.989 3.989 0 01-2.667-1.019 1 1 0 01-.285-1.05l1.715-5.349L11 6.477V16h2a1 1 0 110 2H7a1 1 0 110-2h2V6.477L6.237 7.582l1.715 5.349a1 1 0 01-.285 1.05A3.989 3.989 0 015 15a3.989 3.989 0 01-2.667-1.019 1 1 0 01-.285-1.05l1.738-5.42-1.233-.617a1 1 0 01.894-1.788l1.599.799L9 4.323V3a1 1 0 011-1z"
                clipRule="evenodd"
              />
            </svg>
            Regulatory Concerns
          </h3>
          <ul className="space-y-2">
            {secData.regulatory_concerns.map((concern, index) => (
              <li key={index} className="flex items-start gap-2 text-sm text-gray-700">
                <span className="text-purple-600 font-bold mt-0.5">•</span>
                <span>{concern}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
