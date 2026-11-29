/**
 * AI thread summary (FR-8, FR-15). The browser only calls our backend; the backend calls
 * the model and checks the answer. Each point links to the comments it cites.
 */

import { useEffect, useState } from 'react'

import { ApiError, api, errorText } from '../api/client'
import type { Summary } from '../api/types'
import Notice from './Notice'

interface Props {
  postId: number
  commentCount: number
  onHighlight: (ids: number[]) => void
}

export default function SummaryPanel({ postId, commentCount, onHighlight }: Props) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [flagged, setFlagged] = useState(false)

  useEffect(() => {
    api<Summary>(`/posts/${postId}/summary`)
      .then(setSummary)
      .catch(() => setSummary(null)) // 404 = no summary yet
  }, [postId])

  const generate = async () => {
    setBusy(true)
    setError(null)
    try {
      setSummary(await api<Summary>(`/posts/${postId}/summary`, { method: 'POST' }))
      setFlagged(false)
    } catch (err) {
      // The backend's message already explains timeouts, outages and unusable answers.
      setError(
        err instanceof ApiError && err.code === 'too_few_comments' ? err.message : errorText(err),
      )
    } finally {
      setBusy(false)
    }
  }

  const flag = async () => {
    if (!summary) return
    const reason = window.prompt('What is wrong with this summary?')
    if (!reason) return
    try {
      setSummary(
        await api<Summary>(`/summaries/${summary.id}/flag`, { method: 'POST', body: { reason } }),
      )
      setFlagged(true)
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <div className="summary">
      <button type="button" onClick={generate} disabled={busy}>
        {busy
          ? 'Summarising… (can take a while)'
          : summary
            ? 'Regenerate summary'
            : 'Summarise thread'}
      </button>
      <Notice text={error} />
      {summary && (
        <div className="summary-box" aria-live="polite">
          <p className="muted">
            ✨ {summary.label}. Based on {summary.comment_count} comments
            {summary.comment_count < commentCount
              ? ` (${commentCount - summary.comment_count} new since)`
              : ''}
            , model {summary.model}.
          </p>
          <ul>
            {summary.points.map((p, i) => (
              <li key={i}>
                {p.text}{' '}
                <button
                  type="button"
                  className="link"
                  onClick={() => onHighlight(p.source_comment_ids)}
                >
                  sources ({p.source_comment_ids.length})
                </button>
              </li>
            ))}
          </ul>
          <button type="button" className="link" onClick={flag} disabled={flagged}>
            {flagged ? 'Flagged - thank you' : 'Flag as wrong'}
          </button>
        </div>
      )}
    </div>
  )
}
