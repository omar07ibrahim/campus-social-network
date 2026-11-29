/** Comments of one post, updated live through the post:<id> channel. */

import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { api, errorText } from '../api/client'
import type { Comment } from '../api/types'
import { useChannel, useRefetchOnReconnect } from '../realtime/hooks'
import Notice from './Notice'
import SummaryPanel from './SummaryPanel'

export default function CommentsPanel({
  postId,
  canComment,
}: {
  postId: number
  canComment: boolean
}) {
  const [comments, setComments] = useState<Comment[]>([])
  const [text, setText] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [highlight, setHighlight] = useState<number[]>([])

  const load = useCallback(() => {
    api<Comment[]>(`/posts/${postId}/comments`)
      .then(setComments)
      .catch((err) => setError(errorText(err)))
  }, [postId])

  useEffect(load, [load])
  useRefetchOnReconnect(load)
  useChannel(`post:${postId}`, (msg) => {
    if (msg.type === 'comment.created') {
      const c = msg.comment as Comment
      setComments((list) => (list.some((x) => x.id === c.id) ? list : [...list, c]))
    }
  })

  const showSources = (ids: number[]) => {
    setHighlight(ids)
    document
      .getElementById(`comment-${ids[0]}`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      const c = await api<Comment>(`/posts/${postId}/comments`, {
        method: 'POST',
        body: { content: text },
      })
      setComments((list) => (list.some((x) => x.id === c.id) ? list : [...list, c]))
      setText('')
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <div className="comments">
      <SummaryPanel postId={postId} commentCount={comments.length} onHighlight={showSources} />
      <ul>
        {comments.map((c) => (
          <li
            key={c.id}
            id={`comment-${c.id}`}
            className={highlight.includes(c.id) ? 'highlight' : ''}
          >
            <strong>{c.author.display_name}</strong> <span className="muted">#{c.id}</span>{' '}
            {c.content}
          </li>
        ))}
      </ul>
      {canComment && (
        <form onSubmit={submit} className="row">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Write a comment"
            aria-label="Comment"
            maxLength={1000}
          />
          <button type="submit" disabled={!text.trim()}>
            Send
          </button>
        </form>
      )}
      <Notice text={error} />
    </div>
  )
}
