/**
 * Mock data for testing and development
 */

import { DeepDiveReport } from '@/store/analysisStore'

export const mockDeepDiveReport: DeepDiveReport = {
  session_id: 'mock-session-123',
  ticker: 'AAPL',
  company_name: 'Apple Inc.',
  
  sec_output: {
    risk_factors: {
      'supply-chain': {
        title: 'Supply Chain Disruptions',
        description: 'The company relies on a limited number of suppliers for critical components. Disruptions could materially impact production and revenue.',
        severity: 'high',
      },
      'competition': {
        title: 'Intense Market Competition',
        description: 'The technology sector is highly competitive with rapid innovation cycles. Failure to innovate could result in loss of market share.',
        severity: 'medium',
      },
      'regulatory': {
        title: 'Regulatory Compliance',
        description: 'Operating in multiple jurisdictions requires compliance with varying regulations. Non-compliance could result in fines and operational restrictions.',
        severity: 'medium',
      },
      'cybersecurity': {
        title: 'Cybersecurity Threats',
        description: 'Increasing sophistication of cyber attacks poses risks to customer data and intellectual property.',
        severity: 'high',
      },
      'currency': {
        title: 'Foreign Currency Fluctuations',
        description: 'Significant international operations expose the company to currency exchange rate volatility.',
        severity: 'low',
      },
    },
    financial_warnings: [
      'Gross margin may be impacted by component cost increases',
      'R&D expenses expected to increase as percentage of revenue',
      'Potential for inventory write-downs if demand weakens',
    ],
    regulatory_concerns: [
      'Ongoing antitrust investigations in multiple jurisdictions',
      'Privacy regulations may require significant compliance investments',
      'App Store policies under regulatory scrutiny',
    ],
    filing_metadata: {
      accession_number: '0000320193-23-000077',
      filing_date: '2023-11-03',
      form_type: '10-K',
    },
    citations: [
      {
        source_type: 'sec_filing',
        source_identifier: '10-K Item 1A',
        source_url: 'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000320193',
        retrieval_timestamp: new Date().toISOString(),
        claim_text: 'Supply chain risk factors extracted from Item 1A',
        content_hash: 'abc123def456',
        metadata: { section: 'Risk Factors' },
      },
    ],
  },
  
  sentiment_output: {
    news_sentiment_score: 0.65,
    reddit_sentiment_score: 0.42,
    aggregated_sentiment_score: 0.54,
    sentiment_classification: 'Bullish',
    confidence_score: 0.78,
    trending_topics: [
      'iPhone 15 Launch',
      'Services Revenue Growth',
      'AI Integration',
      'Vision Pro',
      'Sustainability Initiatives',
    ],
    data_points_analyzed: 127,
    citations: [
      {
        source_type: 'news_article',
        source_identifier: 'Bloomberg Tech - Apple Q4 Results',
        source_url: 'https://www.bloomberg.com/technology',
        retrieval_timestamp: new Date().toISOString(),
        claim_text: 'Apple reports strong quarterly earnings',
        content_hash: 'news123',
      },
      {
        source_type: 'reddit_post',
        source_identifier: 'r/stocks - AAPL Discussion',
        source_url: 'https://www.reddit.com/r/stocks',
        retrieval_timestamp: new Date().toISOString(),
        claim_text: 'Community sentiment on Apple stock',
        content_hash: 'reddit456',
      },
    ],
  },
  
  technical_output: {
    dates: Array.from({ length: 200 }, (_, i) => {
      const date = new Date()
      date.setDate(date.getDate() - (199 - i))
      return date.toISOString().split('T')[0]
    }),
    rsi_14: Array.from({ length: 200 }, (_, i) => 50 + Math.sin(i / 10) * 20),
    macd_line: Array.from({ length: 200 }, (_, i) => Math.sin(i / 15) * 2),
    macd_signal: Array.from({ length: 200 }, (_, i) => Math.sin((i - 5) / 15) * 2),
    macd_histogram: Array.from({ length: 200 }, (_, i) => Math.sin(i / 15) * 0.5),
    bb_upper: Array.from({ length: 200 }, (_, i) => 180 + Math.sin(i / 20) * 10 + 5),
    bb_middle: Array.from({ length: 200 }, (_, i) => 180 + Math.sin(i / 20) * 10),
    bb_lower: Array.from({ length: 200 }, (_, i) => 180 + Math.sin(i / 20) * 10 - 5),
    sma_50: Array.from({ length: 200 }, (_, i) => 175 + Math.sin(i / 25) * 8),
    sma_200: Array.from({ length: 200 }, (_, i) => 170 + Math.sin(i / 40) * 5),
    momentum_14: Array.from({ length: 200 }, (_, i) => Math.sin(i / 12) * 5),
    ohlcv_data: Array.from({ length: 200 }, (_, i) => {
      const base = 180 + Math.sin(i / 20) * 10
      return {
        date: new Date(Date.now() - (199 - i) * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
        open: base - 1,
        high: base + 2,
        low: base - 2,
        close: base + 0.5,
        volume: 50000000 + Math.random() * 20000000,
      }
    }),
    signals: [
      {
        signal_type: 'golden_cross',
        detected_date: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString(),
        description: '50-day SMA crossed above 200-day SMA, indicating potential bullish trend',
      },
      {
        signal_type: 'macd_bullish_crossover',
        detected_date: new Date(Date.now() - 3 * 24 * 60 * 60 * 1000).toISOString(),
        description: 'MACD line crossed above signal line, suggesting upward momentum',
      },
    ],
    rsi_classification: 'Neutral',
    final_interpretation: 'Technical indicators show bullish momentum with RSI in neutral territory',
    citations: [
      {
        source_type: 'market_data',
        source_identifier: 'Yahoo Finance - AAPL Historical Data',
        retrieval_timestamp: new Date().toISOString(),
        claim_text: 'OHLCV data for technical analysis',
        content_hash: 'market789',
      },
    ],
  },
  
  critic_output: {
    contradiction_detected: false,
    revision_iterations: 0,
    final_interpretation: 'Sentiment and technical analysis are aligned, both indicating bullish outlook',
    validation_status: 'consistent',
  },
  
  ai_summary: {
    overall_signal: 'Apple Inc. (AAPL) shows strong fundamentals with bullish technical and sentiment indicators. The stock has demonstrated positive momentum with a recent golden cross formation and favorable market sentiment. However, investors should be aware of supply chain risks and regulatory challenges that could impact future performance.',
    investment_signal_label: 'BUY',
    key_risk_factors: [
      'Supply chain disruptions could impact production',
      'Intense competition in technology sector',
      'Regulatory scrutiny in multiple jurisdictions',
      'Cybersecurity threats to customer data',
      'Increasing R&D expenses as percentage of revenue',
    ],
    sentiment_overview: 'Market sentiment is bullish with a score of 0.54 based on 127 data points. News coverage is particularly positive (0.65) following strong quarterly results. Social media sentiment is moderately positive (0.42). Key trending topics include iPhone 15 launch, services revenue growth, and AI integration.',
    technical_trend_summary: 'Technical analysis reveals bullish momentum with a recent golden cross (50-day SMA crossing above 200-day SMA) and MACD bullish crossover. RSI is in neutral territory at 55, indicating room for further upside. Bollinger Bands show normal volatility with price trading near the upper band.',
    contradiction_notes: undefined,
  },
  
  error_sections: [],
  generated_at: new Date().toISOString(),
  cached: false,
}

/**
 * Generate mock streaming events for testing
 */
export function* generateMockStreamingEvents(sessionId: string) {
  const agents = ['SEC_Filer', 'Sentiment_Analyst', 'Technical_Analyst', 'Critic']
  let sequenceNumber = 0

  // Agent started events
  for (const agent of agents.slice(0, 3)) {
    yield {
      event_type: 'agent_started',
      agent_id: agent,
      session_id: sessionId,
      status: 'running' as const,
      timestamp: new Date().toISOString(),
      sequence_number: sequenceNumber++,
      progress_pct: (sequenceNumber / 10) * 100,
      message: `${agent} started`,
    }
  }

  // Agent completed events
  for (const agent of agents.slice(0, 3)) {
    yield {
      event_type: 'agent_completed',
      agent_id: agent,
      session_id: sessionId,
      status: 'completed' as const,
      timestamp: new Date().toISOString(),
      sequence_number: sequenceNumber++,
      progress_pct: (sequenceNumber / 10) * 100,
      message: `${agent} completed`,
    }
  }

  // Critic started
  yield {
    event_type: 'agent_started',
    agent_id: 'Critic',
    session_id: sessionId,
    status: 'running' as const,
    timestamp: new Date().toISOString(),
    sequence_number: sequenceNumber++,
    progress_pct: 85,
    message: 'Critic started',
  }

  // Critic completed
  yield {
    event_type: 'agent_completed',
    agent_id: 'Critic',
    session_id: sessionId,
    status: 'completed' as const,
    timestamp: new Date().toISOString(),
    sequence_number: sequenceNumber++,
    progress_pct: 95,
    message: 'Critic completed',
  }

  // Report ready
  yield {
    event_type: 'report_ready',
    session_id: sessionId,
    timestamp: new Date().toISOString(),
    sequence_number: sequenceNumber++,
    progress_pct: 100,
    message: 'Analysis complete',
  }
}
