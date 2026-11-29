/** One post with its actions: comments, report, hide (moderators / own-group officers). */

import { useState } from 'react'

import { api, errorText } from '../api/client'
import type { Post } from '../api/types'
import { isOfficer, useAuth } from '../auth/AuthContext'
import CommentsPanel from './CommentsPanel'
import Notice from './Notice'
import RichText from './RichText'

export default function PostCard({
  post,
  onHidden,
}: {
  post: Post
  onHidden: (id: number) => void
}) {
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const [notice, setNotice] = useState<{ text: string; kind: 'error' | 'info' } | null>(null)
  // UI convenience only: the backend checks the same rule on every request.
  const canHide = user?.role === 'moderator' || isOfficer(user, post.group?.id)

  const report = async () => {
    const reason = window.prompt('Why are you reporting this post?')
    if (!reason) return
    try {
      await api(`/posts/${post.id}/reports`, { method: 'POST', body: { reason } })
      setNotice({ text: 'Reported to moderators.', kind: 'info' })
    } catch (err) {
      setNotice({ text: errorText(err), kind: 'error' })
    }
  }

  const hide = async () => {
    const reason = window.prompt('Reason for hiding this post (shown to the author)')
    if (!reason) return
    try {
      await api(`/posts/${post.id}/hide`, { method: 'POST', body: { reason } })
      onHidden(post.id)
    } catch (err) {
      setNotice({ text: errorText(err), kind: 'error' })
    }
  }

  return (
    <article className="card post" data-post-id={post.id}>
      <header className="meta">
        <strong>{post.author.display_name}</strong>
        {post.group && (
          <span className="badge">
            {post.group.name}
            {post.group.verified && <span title="Verified by Student Affairs"> ✓</span>}
          </span>
        )}
        <span className="badge subtle">
          {post.visibility === 'group' ? 'Group only' : 'Campus'}
        </span>
        <time className="muted">{new Date(post.created_at).toLocaleString()}</time>
      </header>
      <RichText html={post.content_html} />
      <footer className="row actions">
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
          💬 {post.comment_count} {open ? 'Hide comments' : 'Comments'}
        </button>
        <button type="button" onClick={report}>
          Report
        </button>
        {canHide && (
          <button type="button" className="danger" onClick={hide}>
            Hide
          </button>
        )}
      </footer>
      <Notice text={notice?.text ?? null} kind={notice?.kind} />
      {open && <CommentsPanel postId={post.id} canComment={post.status === 'published'} />}
    </article>
  )
}
