'use client'

import { useEffect } from 'react'
import { useAnalysisStore } from '@/store/analysisStore'
import { useAnalysisStream } from '@/hooks/useAnalysisStream'
import ErrorBoundary from '@/components/ui/ErrorBoundary'
import LoadingSkeleton from '@/components/ui/LoadingSkeleton'
import CacheIndicator from '@/components/ui/CacheIndicator'
import ProgressTracker from './ProgressTracker'
import SummaryCard from './SummaryCard'
import ChartPanel from './ChartPanel'
import MACDPanel from './MACDPanel'
import RSIPanel from './RSIPanel'
import SentimentPanel from './SentimentPanel'
import RiskPanel from './RiskPanel'
import CitationPanel from './CitationPanel'

interface AnalysisPageProps {
  sessionId: string
}

export default function AnalysisPage({ sessionId }: AnalysisPageProps) {
  const {
    ticker,
    agentStatuses,
    progressPct,
    report,
    isCached,
    cachedAt,
    connectionStatus,
    error,
    startAnalysis,
    refreshAnalysis,
  } = useAnalysisStore()

  // Initialize analysis on mount
  useEffect(() => {
    if (sessionId) {
      startAnalysis(sessionId, sessionId)
    }
  }, [sessionId, startAnalysis])

  // Connect to SSE stream
  useAnalysisStream({
    sessionId,
    onError: (err) => {
      console.error('Stream error:', err)
    },
    onComplete: () => {
      console.log('Analysis stream complete')
    },
  })

  // Collect all citations from report
  const allCitations = report
    ? [
        ...(report.sec_output?.citations || []),
        ...(report.sentiment_output?.citations || []),
        ...(report.technical_output?.citations || []),
      ]
    : []

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow-md p-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-gray-900">
              {ticker || 'Loading...'} Analysis
            </h1>
            <p className="text-sm text-gray-600 mt-1">
              Session ID: <span className="font-mono text-xs">{sessionId}</span>
            </p>
          </div>
          {connectionStatus === 'error' && (
            <div className="flex items-center gap-2 text-red-600">
              <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
                  clipRule="evenodd"
                />
              </svg>
              <span className="text-sm font-medium">Connection Error</span>
            </div>
          )}
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4" role="alert">
          <div className="flex items-start gap-3">
            <svg
              className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5"
              fill="currentColor"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z"
                clipRule="evenodd"
              />
            </svg>
            <p className="text-sm text-red-700">{error}</p>
          </div>
        </div>
      )}

      {/* Cache Indicator */}
      {isCached && cachedAt && (
        <CacheIndicator isCached={isCached} cachedAt={cachedAt} onRefresh={refreshAnalysis} />
      )}

      {/* Progress Tracker */}
      <ErrorBoundary>
        <ProgressTracker agentStatuses={agentStatuses} progressPct={progressPct} />
      </ErrorBoundary>

      {/* Main Content Grid */}
      {report ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Summary Card - Full Width */}
          <div className="lg:col-span-3">
            <ErrorBoundary>
              <SummaryCard summary={report.ai_summary} citations={allCitations} />
            </ErrorBoundary>
          </div>

          {/* Technical Analysis Charts - 2 columns */}
          {report.technical_output && (
            <>
              <div className="lg:col-span-2">
                <ErrorBoundary>
                  <ChartPanel technicalData={report.technical_output} />
                </ErrorBoundary>
              </div>

              <div className="lg:col-span-1">
                <div className="space-y-6">
                  <ErrorBoundary>
                    <RSIPanel technicalData={report.technical_output} />
                  </ErrorBoundary>
                  <ErrorBoundary>
                    <MACDPanel technicalData={report.technical_output} />
                  </ErrorBoundary>
                </div>
              </div>
            </>
          )}

          {/* Sentiment Panel */}
          {report.sentiment_output && (
            <div className="lg:col-span-1">
              <ErrorBoundary>
                <SentimentPanel sentimentData={report.sentiment_output} />
              </ErrorBoundary>
            </div>
          )}

          {/* Risk Panel */}
          {report.sec_output && (
            <div className="lg:col-span-2">
              <ErrorBoundary>
                <RiskPanel secData={report.sec_output} />
              </ErrorBoundary>
            </div>
          )}

          {/* Citations Panel - Full Width */}
          {allCitations.length > 0 && (
            <div className="lg:col-span-3">
              <ErrorBoundary>
                <CitationPanel citations={allCitations} />
              </ErrorBoundary>
            </div>
          )}

          {/* Error Sections Notice */}
          {report.error_sections && report.error_sections.length > 0 && (
            <div className="lg:col-span-3">
              <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                <div className="flex items-start gap-3">
                  <svg
                    className="w-5 h-5 text-yellow-600 flex-shrink-0 mt-0.5"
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
                  <div>
                    <p className="text-sm font-medium text-yellow-900 mb-1">
                      Partial Analysis Available
                    </p>
                    <p className="text-sm text-yellow-700">
                      The following sections could not be completed:{' '}
                      {report.error_sections.join(', ')}. The analysis continues with available
                      data.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Loading Skeletons */
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-3">
            <LoadingSkeleton type="card" />
          </div>
          <div className="lg:col-span-2">
            <LoadingSkeleton type="chart" />
          </div>
          <div className="lg:col-span-1">
            <LoadingSkeleton type="card" count={2} />
          </div>
          <div className="lg:col-span-1">
            <LoadingSkeleton type="card" />
          </div>
          <div className="lg:col-span-2">
            <LoadingSkeleton type="list" />
          </div>
        </div>
      )}
    </div>
  )
}
