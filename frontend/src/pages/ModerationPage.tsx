/**
 * Moderation (FR-5, FR-10, FR-14).
 * Everyone: decisions about my own posts, with a one-time appeal.
 * Moderators: the live report queue and pending appeals from other moderators' decisions.
 */

import { useCallback, useEffect, useState } from 'react'

import { api, errorText } from '../api/client'
import type { ModerationRecord, Post, Report } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import Notice from '../components/Notice'
import RichText from '../components/RichText'
import { useChannel, useRefetchOnReconnect } from '../realtime/hooks'

function PostPreview({ postId }: { postId: number }) {
  const [post, setPost] = useState<Post | null>(null)
  useEffect(() => {
    api<Post>(`/posts/${postId}`)
      .then(setPost)
      .catch(() => setPost(null))
  }, [postId])
  if (!post) return <p className="muted">Post #{postId}</p>
  return (
    <blockquote>
      <strong>{post.author.display_name}</strong> <span className="muted">({post.status})</span>
      <RichText html={post.content_html} />
    </blockquote>
  )
}

function MyDecisions() {
  const [records, setRecords] = useState<ModerationRecord[]>([])
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    api<ModerationRecord[]>('/moderation/mine')
      .then(setRecords)
      .catch((err) => setError(errorText(err)))
  }, [])
  useEffect(load, [load])

  const appeal = async (id: number) => {
    const statement = window.prompt('Why should this decision be reviewed? (one appeal only)')
    if (!statement) return
    try {
      await api(`/moderation/${id}/appeal`, { method: 'POST', body: { statement } })
      load()
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <section>
      <h3>Decisions about my posts</h3>
      {records.length === 0 && <p className="muted">None of your posts have been hidden.</p>}
      {records.map((r) => (
        <div key={r.id} className="card">
          <PostPreview postId={r.post_id} />
          <p>
            Hidden because: <em>{r.reason}</em> · appeal: <strong>{r.appeal_status}</strong>
            {r.appeal_note ? ` - "${r.appeal_note}"` : ''}
          </p>
          {r.appeal_status === 'none' && (
            <button type="button" onClick={() => appeal(r.id)}>
              Appeal
            </button>
          )}
        </div>
      ))}
      <Notice text={error} />
    </section>
  )
}

function ModeratorTools() {
  const { user } = useAuth()
  const [reports, setReports] = useState<Report[]>([])
  const [appeals, setAppeals] = useState<ModerationRecord[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    Promise.all([
      api<Report[]>('/moderation/reports'),
      api<ModerationRecord[]>('/moderation/records?appeal_status=pending'),
    ])
      .then(([r, a]) => {
        setReports(r)
        setAppeals(a)
      })
      .catch((err) => setError(errorText(err)))
  }, [])
  useEffect(load, [load])
  useRefetchOnReconnect(load)
  useChannel('moderation', (msg) => {
    if (msg.type === 'report.created') setReports((list) => [...list, msg.report as Report])
  })

  const run = async (fn: () => Promise<unknown>) => {
    setError(null)
    try {
      await fn()
      load()
    } catch (err) {
      setError(errorText(err))
    }
  }

  const hide = (postId: number) => {
    const reason = window.prompt('Reason for hiding (shown to the author)')
    if (reason) run(() => api(`/posts/${postId}/hide`, { method: 'POST', body: { reason } }))
  }

  const decide = (id: number, outcome: 'restored' | 'upheld') => {
    const note = window.prompt(`Note for the author (${outcome})`) ?? ''
    run(() => api(`/moderation/${id}/appeal/decision`, { method: 'POST', body: { outcome, note } }))
  }

  return (
    <>
      <section>
        <h3>Open reports (live)</h3>
        {reports.length === 0 && <p className="muted">No open reports.</p>}
        {reports.map((r) => (
          <div key={r.id} className="card">
            <PostPreview postId={r.post_id} />
            <p>
              Reported: <em>{r.reason}</em>
            </p>
            <button type="button" className="danger" onClick={() => hide(r.post_id)}>
              Hide post
            </button>
          </div>
        ))}
      </section>
      <section>
        <h3>Pending appeals</h3>
        {appeals.length === 0 && <p className="muted">No pending appeals.</p>}
        {appeals.map((a) => (
          <div key={a.id} className="card">
            <PostPreview postId={a.post_id} />
            <p>
              Hidden for: <em>{a.reason}</em>. Author says: <em>{a.appeal_statement}</em>
            </p>
            {a.decided_by === user?.id ? (
              <p className="muted">
                You made the original decision, so another moderator must decide.
              </p>
            ) : (
              <div className="row actions">
                <button type="button" onClick={() => decide(a.id, 'restored')}>
                  Restore post
                </button>
                <button type="button" onClick={() => decide(a.id, 'upheld')}>
                  Uphold decision
                </button>
              </div>
            )}
          </div>
        ))}
      </section>
      <Notice text={error} />
    </>
  )
}

export default function ModerationPage() {
  const { user } = useAuth()
  return (
    <main>
      <h2>Moderation</h2>
      {user?.role === 'moderator' && <ModeratorTools />}
      <MyDecisions />
    </main>
  )
}
