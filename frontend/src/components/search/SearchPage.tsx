'use client'

import { useState, FormEvent, ChangeEvent } from 'react'
import { useRouter } from 'next/navigation'

const TICKER_REGEX = /^[A-Z0-9]{1,10}$/

export default function SearchPage() {
  const router = useRouter()
  const [ticker, setTicker] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const validateTicker = (value: string): boolean => {
    if (!value) {
      setError('Please enter a ticker symbol')
      return false
    }
    if (!TICKER_REGEX.test(value)) {
      setError('Ticker must be 1-10 uppercase alphanumeric characters (e.g., AAPL, MSFT)')
      return false
    }
    setError('')
    return true
  }

  const handleInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value.toUpperCase()
    setTicker(value)
    
    // Clear error when user starts typing
    if (error && value) {
      setError('')
    }
  }

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    
    if (!validateTicker(ticker)) {
      return
    }

    setIsSubmitting(true)
    setError('')

    try {
      // Use relative path to go through nginx reverse proxy
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || ''
      const response = await fetch(`${apiUrl}/api/v1/analysis`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ticker: ticker,
          company_name: ticker, // Using ticker as company name for now
        }),
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}))
        
        if (response.status === 400) {
          setError(errorData.detail || 'Invalid ticker symbol')
        } else if (response.status === 429) {
          setError('Rate limit exceeded. Please try again later.')
        } else {
          setError('Failed to start analysis. Please try again.')
        }
        setIsSubmitting(false)
        return
      }

      const data = await response.json()
      
      // Navigate to analysis page with session ID
      if (data.session_id) {
        router.push(`/analysis/${data.session_id}`)
      } else {
        setError('Invalid response from server')
        setIsSubmitting(false)
      }
    } catch (err) {
      console.error('Analysis request failed:', err)
      setError('Network error. Please check your connection and try again.')
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto">
      <div className="bg-white rounded-lg shadow-md p-8">
        <div className="text-center mb-8">
          <h2 className="text-3xl font-bold text-gray-900 mb-2">
            Company Analysis
          </h2>
          <p className="text-gray-600">
            Enter a stock ticker symbol to generate a comprehensive Deep Dive Analysis
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label
              htmlFor="ticker-input"
              className="block text-sm font-medium text-gray-700 mb-2"
            >
              Stock Ticker Symbol
            </label>
            <input
              id="ticker-input"
              type="text"
              value={ticker}
              onChange={handleInputChange}
              placeholder="e.g., AAPL, MSFT, TSLA"
              aria-label="Stock ticker symbol"
              aria-invalid={!!error}
              aria-describedby={error ? 'ticker-error' : undefined}
              disabled={isSubmitting}
              className={`
                w-full px-4 py-3 text-lg border rounded-lg
                focus:ring-2 focus:ring-blue-500 focus:border-blue-500
                disabled:bg-gray-100 disabled:cursor-not-allowed
                ${error ? 'border-red-500' : 'border-gray-300'}
              `}
              maxLength={10}
              autoComplete="off"
              autoFocus
            />
            {error && (
              <p
                id="ticker-error"
                className="mt-2 text-sm text-red-600"
                role="alert"
              >
                {error}
              </p>
            )}
            <p className="mt-2 text-sm text-gray-500">
              Enter 1-10 uppercase alphanumeric characters
            </p>
          </div>

          <button
            type="submit"
            disabled={isSubmitting || !ticker}
            aria-label="Start analysis"
            className={`
              w-full py-3 px-6 text-lg font-semibold rounded-lg
              transition-colors duration-200
              focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500
              ${
                isSubmitting || !ticker
                  ? 'bg-gray-300 text-gray-500 cursor-not-allowed'
                  : 'bg-blue-600 text-white hover:bg-blue-700'
              }
            `}
          >
            {isSubmitting ? (
              <span className="flex items-center justify-center">
                <svg
                  className="animate-spin -ml-1 mr-3 h-5 w-5 text-white"
                  xmlns="http://www.w3.org/2000/svg"
                  fill="none"
                  viewBox="0 0 24 24"
                  aria-hidden="true"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
                Starting Analysis...
              </span>
            ) : (
              'Start Analysis'
            )}
          </button>
        </form>

        <div className="mt-8 pt-6 border-t border-gray-200">
          <h3 className="text-sm font-semibold text-gray-900 mb-3">
            What you&apos;ll get:
          </h3>
          <ul className="space-y-2 text-sm text-gray-600">
            <li className="flex items-start">
              <svg
                className="h-5 w-5 text-green-500 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                  clipRule="evenodd"
                />
              </svg>
              <span>SEC filing analysis with risk factors and regulatory concerns</span>
            </li>
            <li className="flex items-start">
              <svg
                className="h-5 w-5 text-green-500 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                  clipRule="evenodd"
                />
              </svg>
              <span>Market sentiment from news and social media</span>
            </li>
            <li className="flex items-start">
              <svg
                className="h-5 w-5 text-green-500 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                  clipRule="evenodd"
                />
              </svg>
              <span>Technical analysis with indicators (RSI, MACD, Bollinger Bands)</span>
            </li>
            <li className="flex items-start">
              <svg
                className="h-5 w-5 text-green-500 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                  clipRule="evenodd"
                />
              </svg>
              <span>AI-generated summary with investment signals</span>
            </li>
            <li className="flex items-start">
              <svg
                className="h-5 w-5 text-green-500 mr-2 flex-shrink-0"
                fill="currentColor"
                viewBox="0 0 20 20"
                aria-hidden="true"
              >
                <path
                  fillRule="evenodd"
                  d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z"
                  clipRule="evenodd"
                />
              </svg>
              <span>Complete source citations for transparency</span>
            </li>
          </ul>
        </div>
      </div>

      <div className="mt-6 text-center text-sm text-gray-500">
        <p>Analysis typically completes within 60 seconds</p>
      </div>
    </div>
  )
}
