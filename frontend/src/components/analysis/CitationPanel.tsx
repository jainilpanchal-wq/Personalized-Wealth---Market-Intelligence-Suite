import { Citation } from '@/store/analysisStore'

interface CitationPanelProps {
  citations: Citation[]
}

function CitationCard({ citation, index }: { citation: Citation; index: number }) {
  const getSourceIcon = (sourceType: string): JSX.Element => {
    switch (sourceType) {
      case 'sec_filing':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
            <path
              fillRule="evenodd"
              d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4zm2 6a1 1 0 011-1h6a1 1 0 110 2H7a1 1 0 01-1-1zm1 3a1 1 0 100 2h6a1 1 0 100-2H7z"
              clipRule="evenodd"
            />
          </svg>
        )
      case 'news_article':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
            <path
              fillRule="evenodd"
              d="M2 5a2 2 0 012-2h8a2 2 0 012 2v10a2 2 0 002 2H4a2 2 0 01-2-2V5zm3 1h6v4H5V6zm6 6H5v2h6v-2z"
              clipRule="evenodd"
            />
            <path d="M15 7h1a2 2 0 012 2v5.5a1.5 1.5 0 01-3 0V7z" />
          </svg>
        )
      case 'reddit_post':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
            <path d="M2 5a2 2 0 012-2h7a2 2 0 012 2v4a2 2 0 01-2 2H9l-3 3v-3H4a2 2 0 01-2-2V5z" />
            <path d="M15 7v2a4 4 0 01-4 4H9.828l-1.766 1.767c.28.149.599.233.938.233h2l3 3v-3h2a2 2 0 002-2V9a2 2 0 00-2-2h-1z" />
          </svg>
        )
      case 'market_data':
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
            <path d="M2 11a1 1 0 011-1h2a1 1 0 011 1v5a1 1 0 01-1 1H3a1 1 0 01-1-1v-5zM8 7a1 1 0 011-1h2a1 1 0 011 1v9a1 1 0 01-1 1H9a1 1 0 01-1-1V7zM14 4a1 1 0 011-1h2a1 1 0 011 1v12a1 1 0 01-1 1h-2a1 1 0 01-1-1V4z" />
          </svg>
        )
      default:
        return (
          <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
            <path
              fillRule="evenodd"
              d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
              clipRule="evenodd"
            />
          </svg>
        )
    }
  }

  const getSourceColor = (sourceType: string): string => {
    switch (sourceType) {
      case 'sec_filing':
        return 'bg-blue-50 border-blue-200 text-blue-700'
      case 'news_article':
        return 'bg-green-50 border-green-200 text-green-700'
      case 'reddit_post':
        return 'bg-orange-50 border-orange-200 text-orange-700'
      case 'market_data':
        return 'bg-purple-50 border-purple-200 text-purple-700'
      default:
        return 'bg-gray-50 border-gray-200 text-gray-700'
    }
  }

  return (
    <div className={`p-4 border rounded-lg ${getSourceColor(citation.source_type)}`}>
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0 mt-0.5">{getSourceIcon(citation.source_type)}</div>
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2 mb-2">
            <h4 className="text-sm font-semibold">
              {citation.source_type.replace('_', ' ').toUpperCase()} #{index + 1}
            </h4>
            <span className="text-xs text-gray-500 whitespace-nowrap">
              {new Date(citation.retrieval_timestamp).toLocaleDateString()}
            </span>
          </div>
          
          {citation.claim_text && (
            <p className="text-sm mb-2 line-clamp-2">{citation.claim_text}</p>
          )}
          
          <div className="flex items-center gap-2 text-xs text-gray-600">
            <span className="font-mono truncate">{citation.source_identifier}</span>
          </div>
          
          {citation.source_url && (
            <a
              href={citation.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 mt-2 text-sm font-medium hover:underline"
              aria-label={`View source: ${citation.source_type}`}
            >
              View Source
              <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
                <path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
              </svg>
            </a>
          )}
        </div>
      </div>
    </div>
  )
}

export default function CitationPanel({ citations }: CitationPanelProps) {
  // Group citations by agent/source type
  const groupedCitations = citations.reduce((acc, citation) => {
    const type = citation.source_type
    if (!acc[type]) {
      acc[type] = []
    }
    acc[type].push(citation)
    return acc
  }, {} as Record<string, Citation[]>)

  const sourceTypeLabels: Record<string, string> = {
    sec_filing: 'SEC Filings',
    news_article: 'News Articles',
    reddit_post: 'Social Media',
    market_data: 'Market Data',
  }

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <div className="flex items-center gap-2 mb-6">
        <svg
          className="w-6 h-6 text-blue-600"
          fill="currentColor"
          viewBox="0 0 20 20"
          aria-hidden="true"
        >
          <path
            fillRule="evenodd"
            d="M12.586 4.586a2 2 0 112.828 2.828l-3 3a2 2 0 01-2.828 0 1 1 0 00-1.414 1.414 4 4 0 005.656 0l3-3a4 4 0 00-5.656-5.656l-1.5 1.5a1 1 0 101.414 1.414l1.5-1.5zm-5 5a2 2 0 012.828 0 1 1 0 101.414-1.414 4 4 0 00-5.656 0l-3 3a4 4 0 105.656 5.656l1.5-1.5a1 1 0 10-1.414-1.414l-1.5 1.5a2 2 0 11-2.828-2.828l3-3z"
            clipRule="evenodd"
          />
        </svg>
        <h2 className="text-xl font-bold text-gray-900">Source Citations</h2>
      </div>

      <p className="text-sm text-gray-600 mb-6">
        All claims in this analysis are backed by the following sources. Click any citation to view
        the original source.
      </p>

      {citations.length === 0 ? (
        <div className="text-center py-8 text-gray-500">
          <p>No citations available</p>
        </div>
      ) : (
        <div className="space-y-6">
          {Object.entries(groupedCitations).map(([sourceType, typeCitations]) => (
            <div key={sourceType}>
              <h3 className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-blue-600"></span>
                {sourceTypeLabels[sourceType] || sourceType} ({typeCitations.length})
              </h3>
              <div className="space-y-3">
                {typeCitations.map((citation, index) => (
                  <CitationCard
                    key={`${sourceType}-${index}`}
                    citation={citation}
                    index={index}
                  />
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Summary */}
      <div className="mt-6 pt-4 border-t border-gray-200">
        <p className="text-xs text-gray-600">
          <strong>Total Citations:</strong> {citations.length} sources across{' '}
          {Object.keys(groupedCitations).length} categories
        </p>
      </div>
    </div>
  )
}
