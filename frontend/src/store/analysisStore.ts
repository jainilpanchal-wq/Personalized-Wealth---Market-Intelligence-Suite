import { create } from 'zustand'

// Type definitions matching backend schemas
export type AgentStatus = 'pending' | 'running' | 'completed' | 'failed'

export type AgentName = 'SEC_Filer' | 'Sentiment_Analyst' | 'Technical_Analyst' | 'Critic'

export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error'

export type InvestmentSignal = 'BUY' | 'SELL' | 'HOLD' | 'INSUFFICIENT_DATA'

export interface AgentStatuses {
  SEC_Filer: AgentStatus
  Sentiment_Analyst: AgentStatus
  Technical_Analyst: AgentStatus
  Critic: AgentStatus
}

export interface StreamingEvent {
  event_type: string
  agent_id?: string
  session_id: string
  status?: AgentStatus
  timestamp: string
  sequence_number: number
  progress_pct?: number
  payload?: any
  message?: string
}

export interface Citation {
  source_type: string
  source_identifier: string
  source_url?: string
  retrieval_timestamp: string
  claim_text: string
  content_hash: string
  metadata?: Record<string, any>
}

export interface RiskFactor {
  title: string
  description: string
  severity: 'high' | 'medium' | 'low'
}

export interface TechnicalSignal {
  signal_type: string
  detected_date: string
  description: string
}

export interface OHLCVBar {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface SECFilingOutput {
  risk_factors: Record<string, RiskFactor>
  financial_warnings: string[]
  regulatory_concerns: string[]
  filing_metadata: {
    accession_number: string
    filing_date: string
    form_type: string
  }
  citations: Citation[]
}

export interface SentimentOutput {
  news_sentiment_score: number
  reddit_sentiment_score: number
  aggregated_sentiment_score: number
  sentiment_classification: 'Bullish' | 'Bearish' | 'Neutral'
  confidence_score: number
  trending_topics: string[]
  data_points_analyzed: number
  citations: Citation[]
}

export interface TechnicalOutput {
  dates: string[]
  rsi_14: number[]
  macd_line: number[]
  macd_signal: number[]
  macd_histogram: number[]
  bb_upper: number[]
  bb_middle: number[]
  bb_lower: number[]
  sma_50: number[]
  sma_200: number[]
  momentum_14: number[]
  ohlcv_data: OHLCVBar[]
  signals: TechnicalSignal[]
  rsi_classification: 'Overbought' | 'Oversold' | 'Neutral'
  final_interpretation: string
  citations: Citation[]
}

export interface CriticOutput {
  contradiction_detected: boolean
  contradiction_details?: string
  revision_iterations: number
  final_interpretation: string
  validation_status: string
}

export interface AISummary {
  overall_signal: string
  investment_signal_label: InvestmentSignal
  key_risk_factors: string[]
  sentiment_overview: string
  technical_trend_summary: string
  contradiction_notes?: string
}

export interface DeepDiveReport {
  session_id: string
  ticker: string
  company_name: string
  sec_output?: SECFilingOutput
  sentiment_output?: SentimentOutput
  technical_output?: TechnicalOutput
  critic_output?: CriticOutput
  ai_summary: AISummary
  error_sections: string[]
  generated_at: string
  cached: boolean
}

interface AnalysisState {
  // Session data
  sessionId: string | null
  ticker: string | null
  
  // Agent execution state
  agentStatuses: AgentStatuses
  progressPct: number
  
  // Report data
  report: DeepDiveReport | null
  
  // Cache info
  isCached: boolean
  cachedAt: string | null
  
  // Connection state
  connectionStatus: ConnectionStatus
  
  // Error state
  error: string | null
  
  // Actions
  startAnalysis: (ticker: string, sessionId: string) => void
  handleStreamEvent: (event: StreamingEvent) => void
  setReport: (report: DeepDiveReport) => void
  refreshAnalysis: () => Promise<void>
  setConnectionStatus: (status: ConnectionStatus) => void
  setError: (error: string | null) => void
  reset: () => void
}

const initialAgentStatuses: AgentStatuses = {
  SEC_Filer: 'pending',
  Sentiment_Analyst: 'pending',
  Technical_Analyst: 'pending',
  Critic: 'pending',
}

export const useAnalysisStore = create<AnalysisState>((set, get) => ({
  // Initial state
  sessionId: null,
  ticker: null,
  agentStatuses: initialAgentStatuses,
  progressPct: 0,
  report: null,
  isCached: false,
  cachedAt: null,
  connectionStatus: 'disconnected',
  error: null,

  // Start a new analysis
  startAnalysis: (ticker: string, sessionId: string) => {
    set({
      ticker,
      sessionId,
      agentStatuses: initialAgentStatuses,
      progressPct: 0,
      report: null,
      isCached: false,
      cachedAt: null,
      connectionStatus: 'connecting',
      error: null,
    })
  },

  // Handle streaming events from SSE
  handleStreamEvent: (event: StreamingEvent) => {
    const { agentStatuses } = get()

    // Update agent status if event contains agent info
    if (event.agent_id && event.status) {
      const agentName = event.agent_id as AgentName
      if (agentName in agentStatuses) {
        set({
          agentStatuses: {
            ...agentStatuses,
            [agentName]: event.status,
          },
        })
      }
    }

    // Update progress percentage
    if (event.progress_pct !== undefined) {
      set({ progressPct: event.progress_pct })
    }

    // Handle report_ready event
    if (event.event_type === 'report_ready') {
      // Fetch the full report
      const { sessionId } = get()
      if (sessionId) {
        const apiUrl = process.env.NEXT_PUBLIC_API_URL || ''
        fetch(`${apiUrl}/api/v1/analysis/${sessionId}/report`)
          .then((res) => res.json())
          .then((report: DeepDiveReport) => {
            set({
              report,
              isCached: report.cached || false,
              cachedAt: report.cached ? report.generated_at : null,
              progressPct: 100,
            })
          })
          .catch((err) => {
            console.error('Failed to fetch report:', err)
            set({ error: 'Failed to fetch report' })
          })
      }
    }
  },

  // Set the full report (for cached results)
  setReport: (report: DeepDiveReport) => {
    set({
      report,
      isCached: report.cached || false,
      cachedAt: report.cached ? report.generated_at : null,
      progressPct: 100,
      agentStatuses: {
        SEC_Filer: 'completed',
        Sentiment_Analyst: 'completed',
        Technical_Analyst: 'completed',
        Critic: 'completed',
      },
    })
  },

  // Refresh analysis (invalidate cache and start new)
  refreshAnalysis: async () => {
    const { sessionId, ticker } = get()
    if (!sessionId || !ticker) return

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || ''
      const response = await fetch(`${apiUrl}/api/v1/analysis/${sessionId}/refresh`, {
        method: 'POST',
      })

      if (!response.ok) {
        throw new Error('Failed to refresh analysis')
      }

      const data = await response.json()
      
      // Start new analysis with new session ID
      set({
        sessionId: data.session_id,
        agentStatuses: initialAgentStatuses,
        progressPct: 0,
        report: null,
        isCached: false,
        cachedAt: null,
        connectionStatus: 'connecting',
        error: null,
      })
    } catch (err) {
      console.error('Failed to refresh analysis:', err)
      set({ error: 'Failed to refresh analysis' })
    }
  },

  // Set connection status
  setConnectionStatus: (status: ConnectionStatus) => {
    set({ connectionStatus: status })
  },

  // Set error
  setError: (error: string | null) => {
    set({ error })
  },

  // Reset store to initial state
  reset: () => {
    set({
      sessionId: null,
      ticker: null,
      agentStatuses: initialAgentStatuses,
      progressPct: 0,
      report: null,
      isCached: false,
      cachedAt: null,
      connectionStatus: 'disconnected',
      error: null,
    })
  },
}))
