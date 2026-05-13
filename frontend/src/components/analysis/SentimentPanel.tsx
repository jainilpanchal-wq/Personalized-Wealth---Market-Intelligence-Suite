import { SentimentOutput } from '@/store/analysisStore'

interface SentimentPanelProps {
  sentimentData: SentimentOutput
}

function SentimentGauge({ score, classification }: { score: number; classification: string }) {
  // Convert score from [-1, 1] to [0, 100] for display
  const percentage = ((score + 1) / 2) * 100

  const getGaugeColor = (score: number): string => {
    if (score > 0.2) return 'bg-green-500'
    if (score < -0.2) return 'bg-red-500'
    return 'bg-gray-400'
  }

  const getClassificationColor = (classification: string): string => {
    switch (classification) {
      case 'Bullish':
        return 'text-green-700 bg-green-100 border-green-300'
      case 'Bearish':
        return 'text-red-700 bg-red-100 border-red-300'
      case 'Neutral':
        return 'text-gray-700 bg-gray-100 border-gray-300'
      default:
        return 'text-gray-700 bg-gray-100 border-gray-300'
    }
  }

  return (
    <div className="flex flex-col items-center">
      {/* Gauge visualization */}
      <div className="relative w-48 h-24 mb-4">
        {/* Background arc */}
        <svg viewBox="0 0 200 100" className="w-full h-full">
          {/* Red zone (left) */}
          <path
            d="M 10 90 A 90 90 0 0 1 65 15"
            fill="none"
            stroke="#fee2e2"
            strokeWidth="20"
            strokeLinecap="round"
          />
          {/* Yellow zone (middle) */}
          <path
            d="M 65 15 A 90 90 0 0 1 135 15"
            fill="none"
            stroke="#fef3c7"
            strokeWidth="20"
            strokeLinecap="round"
          />
          {/* Green zone (right) */}
          <path
            d="M 135 15 A 90 90 0 0 1 190 90"
            fill="none"
            stroke="#d1fae5"
            strokeWidth="20"
            strokeLinecap="round"
          />

          {/* Needle */}
          <line
            x1="100"
            y1="90"
            x2={100 + 70 * Math.cos((Math.PI * (percentage / 100)))}
            y2={90 - 70 * Math.sin((Math.PI * (percentage / 100)))}
            stroke="#1f2937"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="100" cy="90" r="5" fill="#1f2937" />
        </svg>

        {/* Labels */}
        <div className="absolute bottom-0 left-0 text-xs text-red-600 font-semibold">
          Bearish
        </div>
        <div className="absolute bottom-0 right-0 text-xs text-green-600 font-semibold">
          Bullish
        </div>
      </div>

      {/* Score display */}
      <div className="text-center mb-3">
        <div className="text-3xl font-bold text-gray-900">{score.toFixed(2)}</div>
        <div className="text-sm text-gray-600">Sentiment Score</div>
      </div>

      {/* Classification badge */}
      <div
        className={`px-4 py-2 rounded-lg border-2 font-semibold ${getClassificationColor(classification)}`}
      >
        {classification}
      </div>
    </div>
  )
}

export default function SentimentPanel({ sentimentData }: SentimentPanelProps) {
  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <h2 className="text-xl font-bold text-gray-900 mb-6">Market Sentiment Analysis</h2>

      {/* Sentiment Gauge */}
      <div className="mb-6">
        <SentimentGauge
          score={sentimentData.aggregated_sentiment_score}
          classification={sentimentData.sentiment_classification}
        />
      </div>

      {/* Confidence Score */}
      <div className="mb-6 p-4 bg-blue-50 rounded-lg">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-semibold text-gray-900">Confidence Level</span>
          <span className="text-lg font-bold text-blue-600">
            {(sentimentData.confidence_score * 100).toFixed(0)}%
          </span>
        </div>
        <div className="w-full bg-blue-200 rounded-full h-2">
          <div
            className="bg-blue-600 h-2 rounded-full transition-all duration-500"
            style={{ width: `${sentimentData.confidence_score * 100}%` }}
            role="progressbar"
            aria-valuenow={sentimentData.confidence_score * 100}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`Confidence level: ${(sentimentData.confidence_score * 100).toFixed(0)}%`}
          />
        </div>
        <p className="text-xs text-gray-600 mt-2">
          Based on {sentimentData.data_points_analyzed} data points analyzed
        </p>
      </div>

      {/* Source Breakdown */}
      <div className="mb-6 grid grid-cols-2 gap-4">
        <div className="p-3 bg-gray-50 rounded-lg">
          <div className="text-xs text-gray-600 mb-1">News Sentiment</div>
          <div className="text-xl font-bold text-gray-900">
            {sentimentData.news_sentiment_score.toFixed(2)}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {sentimentData.news_sentiment_score > 0.2
              ? 'Positive'
              : sentimentData.news_sentiment_score < -0.2
              ? 'Negative'
              : 'Neutral'}
          </div>
        </div>
        <div className="p-3 bg-gray-50 rounded-lg">
          <div className="text-xs text-gray-600 mb-1">Social Media</div>
          <div className="text-xl font-bold text-gray-900">
            {sentimentData.reddit_sentiment_score.toFixed(2)}
          </div>
          <div className="text-xs text-gray-500 mt-1">
            {sentimentData.reddit_sentiment_score > 0.2
              ? 'Positive'
              : sentimentData.reddit_sentiment_score < -0.2
              ? 'Negative'
              : 'Neutral'}
          </div>
        </div>
      </div>

      {/* Trending Topics */}
      {sentimentData.trending_topics && sentimentData.trending_topics.length > 0 && (
        <div className="pt-4 border-t border-gray-200">
          <h3 className="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
            <svg
              className="w-4 h-4 text-blue-600"
              fill="currentColor"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M12.395 2.553a1 1 0 00-1.45-.385c-.345.23-.614.558-.822.88-.214.33-.403.713-.57 1.116-.334.804-.614 1.768-.84 2.734a31.365 31.365 0 00-.613 3.58 2.64 2.64 0 01-.945-1.067c-.328-.68-.398-1.534-.398-2.654A1 1 0 005.05 6.05 6.981 6.981 0 003 11a7 7 0 1011.95-4.95c-.592-.591-.98-.985-1.348-1.467-.363-.476-.724-1.063-1.207-2.03zM12.12 15.12A3 3 0 017 13s.879.5 2.5.5c0-1 .5-4 1.25-4.5.5 1 .786 1.293 1.371 1.879A2.99 2.99 0 0113 13a2.99 2.99 0 01-.879 2.121z"
                clipRule="evenodd"
              />
            </svg>
            Trending Topics
          </h3>
          <div className="flex flex-wrap gap-2">
            {sentimentData.trending_topics.map((topic, index) => (
              <span
                key={index}
                className="inline-flex items-center px-3 py-1 rounded-full text-sm bg-blue-100 text-blue-800"
              >
                #{topic}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Interpretation */}
      <div className="mt-6 pt-4 border-t border-gray-200">
        <p className="text-xs text-gray-600">
          <strong>Note:</strong> Sentiment analysis aggregates data from news articles and social
          media discussions. Higher confidence indicates more data points and recent information.
          Scores range from -1.0 (very bearish) to +1.0 (very bullish).
        </p>
      </div>
    </div>
  )
}
