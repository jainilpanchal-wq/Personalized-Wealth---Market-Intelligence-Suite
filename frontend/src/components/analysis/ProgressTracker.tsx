import { AgentStatus, AgentStatuses } from '@/store/analysisStore'

interface ProgressTrackerProps {
  agentStatuses: AgentStatuses
  progressPct: number
}

interface AgentStatusBadgeProps {
  agentName: string
  status: AgentStatus
}

function AgentStatusBadge({ agentName, status }: AgentStatusBadgeProps) {
  const getStatusColor = (status: AgentStatus): string => {
    switch (status) {
      case 'pending':
        return 'bg-gray-200 text-gray-700'
      case 'running':
        return 'bg-blue-100 text-blue-700 animate-pulse'
      case 'completed':
        return 'bg-green-100 text-green-700'
      case 'failed':
        return 'bg-red-100 text-red-700'
      default:
        return 'bg-gray-200 text-gray-700'
    }
  }

  const getStatusIcon = (status: AgentStatus): JSX.Element => {
    switch (status) {
      case 'pending':
        return (
          <svg
            className="w-4 h-4"
            fill="currentColor"
            viewBox="0 0 20 20"
            aria-hidden="true"
          >
            <path
              fillRule="evenodd"
              d="M10 18a8 8 0 100-16 8 8 0 000 16zm1-12a1 1 0 10-2 0v4a1 1 0 00.293.707l2.828 2.829a1 1 0 101.415-1.415L11 9.586V6z"
              clipRule="evenodd"
            />
          </svg>
        )
      case 'running':
        return (
          <svg
            className="w-4 h-4 animate-spin"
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
        )
      case 'completed':
        return (
          <svg
            className="w-4 h-4"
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
        )
      case 'failed':
        return (
          <svg
            className="w-4 h-4"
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
        )
      default:
        return <></>
    }
  }

  const getStatusLabel = (status: AgentStatus): string => {
    switch (status) {
      case 'pending':
        return 'Pending'
      case 'running':
        return 'Running'
      case 'completed':
        return 'Completed'
      case 'failed':
        return 'Failed'
      default:
        return 'Unknown'
    }
  }

  return (
    <div
      className={`
        flex items-center gap-2 px-3 py-2 rounded-lg
        ${getStatusColor(status)}
        transition-colors duration-200
      `}
      role="status"
      aria-label={`${agentName}: ${getStatusLabel(status)}`}
    >
      {getStatusIcon(status)}
      <div className="flex flex-col">
        <span className="text-sm font-medium">{agentName}</span>
        <span className="text-xs">{getStatusLabel(status)}</span>
      </div>
    </div>
  )
}

export default function ProgressTracker({ agentStatuses, progressPct }: ProgressTrackerProps) {
  const agents: Array<{ name: string; key: keyof AgentStatuses }> = [
    { name: 'SEC Filer', key: 'SEC_Filer' },
    { name: 'Sentiment Analyst', key: 'Sentiment_Analyst' },
    { name: 'Technical Analyst', key: 'Technical_Analyst' },
    { name: 'Critic', key: 'Critic' },
  ]

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <h2 className="text-xl font-bold text-gray-900 mb-4">Analysis Progress</h2>

      {/* Overall Progress Bar */}
      <div
        className="mb-6"
        role="status"
        aria-live="polite"
        aria-label={`Overall progress: ${progressPct}%`}
      >
        <div className="flex justify-between items-center mb-2">
          <span className="text-sm font-medium text-gray-700">Overall Progress</span>
          <span className="text-sm font-semibold text-gray-900">{progressPct}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
          <div
            className="bg-blue-600 h-3 rounded-full transition-all duration-500 ease-out"
            style={{ width: `${progressPct}%` }}
            role="progressbar"
            aria-valuenow={progressPct}
            aria-valuemin={0}
            aria-valuemax={100}
          />
        </div>
      </div>

      {/* Agent Status Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {agents.map((agent) => (
          <AgentStatusBadge
            key={agent.key}
            agentName={agent.name}
            status={agentStatuses[agent.key]}
          />
        ))}
      </div>

      {/* Status Message */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        <p className="text-sm text-gray-600 text-center">
          {progressPct === 100
            ? 'Analysis complete! Scroll down to view results.'
            : progressPct > 0
            ? 'Analysis in progress... This typically takes 30-60 seconds.'
            : 'Initializing analysis...'}
        </p>
      </div>
    </div>
  )
}
