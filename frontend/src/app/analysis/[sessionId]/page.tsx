import AnalysisPage from '@/components/analysis/AnalysisPage'

export default function AnalysisRoute({ params }: { params: { sessionId: string } }) {
  return <AnalysisPage sessionId={params.sessionId} />
}
