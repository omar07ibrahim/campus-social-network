/** New post form: rich text plus audience (campus or one of my groups). */

import { useState, type FormEvent } from 'react'

import { api, errorText } from '../api/client'
import type { Post } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import Notice from './Notice'
import RichTextEditor from './RichTextEditor'

export default function Composer({ onPosted }: { onPosted: (post: Post) => void }) {
  const { user } = useAuth()
  const [html, setHtml] = useState('')
  const [audience, setAudience] = useState('campus')
  const [resetKey, setResetKey] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const body =
        audience === 'campus'
          ? { content_html: html, visibility: 'campus' }
          : { content_html: html, visibility: 'group', group_id: Number(audience) }
      const post = await api<Post>('/posts', { method: 'POST', body })
      onPosted(post)
      setHtml('')
      setResetKey((k) => k + 1)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card composer" onSubmit={submit}>
      <RichTextEditor value={html} onChange={setHtml} resetKey={resetKey} />
      <div className="row">
        <label>
          Audience{' '}
          <select
            value={audience}
            onChange={(e) => setAudience(e.target.value)}
            aria-label="Audience"
          >
            <option value="campus">Everyone on campus</option>
            {user?.memberships.map((m) => (
              <option key={m.group_id} value={m.group_id}>
                Only {m.group_name}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="primary" disabled={busy || !html}>
          Post
        </button>
      </div>
      <Notice text={error} />
    </form>
  )
}
