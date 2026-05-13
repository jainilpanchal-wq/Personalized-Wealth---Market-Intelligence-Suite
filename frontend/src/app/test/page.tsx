'use client'

import { useEffect } from 'react'
import { useAnalysisStore } from '@/store/analysisStore'
import { mockDeepDiveReport } from '@/lib/mockData'
import AnalysisPage from '@/components/analysis/AnalysisPage'

export default function TestPage() {
  const { setReport, startAnalysis } = useAnalysisStore()

  useEffect(() => {
    // Initialize with mock data
    startAnalysis('AAPL', 'test-session-123')
    
    // Simulate loading delay
    setTimeout(() => {
      setReport(mockDeepDiveReport)
    }, 1000)
  }, [setReport, startAnalysis])

  return (
    <div>
      <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 mb-6">
        <div className="flex items-start gap-3">
          <svg
            className="w-5 h-5 text-yellow-600 flex-shrink-0 mt-0.5"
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
          <div>
            <p className="text-sm font-medium text-yellow-900 mb-1">Test Mode</p>
            <p className="text-sm text-yellow-700">
              This page displays mock data for testing and development purposes. No real API calls
              are made.
            </p>
          </div>
        </div>
      </div>
      
      <AnalysisPage sessionId="test-session-123" />
    </div>
  )
}
