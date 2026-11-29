/**
 * Collaborative draft editor (FR-7, docs/websocket.md, ADR-04).
 *
 * - Presence: who else has the draft open (draft.presence).
 * - Live: other officers' saves arrive as draft.updated; if I have no unsaved changes the
 *   editor updates in place, otherwise I am warned that my save will conflict.
 * - Conflicts: a save based on an old version gets 409 with the latest draft; I can take
 *   theirs or keep mine on top of their version and save again.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { ApiError, api, errorText } from '../api/client'
import type { Draft, Post } from '../api/types'
import Notice from '../components/Notice'
import RichText from '../components/RichText'
import RichTextEditor from '../components/RichTextEditor'
import { useChannel, useRefetchOnReconnect } from '../realtime/hooks'

export default function DraftEditorPage() {
  const draftId = Number(useParams().id)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [title, setTitle] = useState('')
  const [html, setHtml] = useState('')
  const [baseVersion, setBaseVersion] = useState(0)
  const [dirty, setDirty] = useState(false)
  const [resetKey, setResetKey] = useState(0)
  const [viewers, setViewers] = useState<string[]>([])
  const [conflict, setConflict] = useState<Draft | null>(null)
  const [staleBy, setStaleBy] = useState<string | null>(null)
  const [published, setPublished] = useState<number | null>(null)
  const [revoked, setRevoked] = useState(false)
  const [notice, setNotice] = useState<{ text: string; kind: 'error' | 'info' } | null>(null)
  const dirtyRef = useRef(dirty)
  useEffect(() => {
    dirtyRef.current = dirty
  }, [dirty])

  /** Show `d` as the current text and version. */
  const adopt = useCallback((d: Draft) => {
    setDraft(d)
    setTitle(d.title)
    setHtml(d.content_html)
    setBaseVersion(d.version)
    setDirty(false)
    setStaleBy(null)
    setResetKey((k) => k + 1)
    if (d.published_post_id) setPublished(d.published_post_id)
  }, [])

  const load = useCallback(() => {
    api<Draft>(`/drafts/${draftId}`)
      .then((d) => {
        if (!dirtyRef.current) adopt(d)
        else setDraft(d)
      })
      .catch((err) => setNotice({ text: errorText(err), kind: 'error' }))
  }, [draftId, adopt])

  useEffect(load, [load])
  useRefetchOnReconnect(load)

  useChannel(`draft:${draftId}`, (msg) => {
    if (msg.type === 'draft.presence') setViewers(msg.viewers as string[])
    if (msg.type === 'draft.updated') {
      const d = msg.draft as Draft
      if (d.version <= baseVersion) return // my own save, already applied
      if (dirtyRef.current) {
        setDraft(d)
        setStaleBy(
          `${d.editor.display_name} saved version ${d.version}. Saving now will show both versions to merge.`,
        )
      } else adopt(d)
    }
    if (msg.type === 'draft.published') setPublished(msg.post_id as number)
    if (msg.type === 'unsubscribed' && msg.reason === 'access_revoked') setRevoked(true)
  })

  const save = async () => {
    setNotice(null)
    try {
      const saved = await api<Draft>(`/drafts/${draftId}`, {
        method: 'PUT',
        body: { title, content_html: html, version: baseVersion },
      })
      setDraft(saved)
      setBaseVersion(saved.version)
      setDirty(false)
      setStaleBy(null)
      setNotice({ text: `Saved as version ${saved.version}.`, kind: 'info' })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.body.current) {
        const current = err.body.current as Draft
        if (err.code === 'already_published') setPublished(current.published_post_id)
        else setConflict(current)
      } else setNotice({ text: errorText(err), kind: 'error' })
    }
  }

  const keepMine = () => {
    if (!conflict) return
    setBaseVersion(conflict.version) // my text, rebased on their version
    setDraft(conflict)
    setConflict(null)
    setStaleBy(null)
    setNotice({
      text: `Your text is kept. Edit it to include their changes, then Save (as version ${conflict.version + 1}).`,
      kind: 'info',
    })
  }

  const takeTheirs = () => {
    if (!conflict) return
    adopt(conflict)
    setConflict(null)
  }

  const publish = async (visibility: 'group' | 'campus') => {
    if (dirty) {
      setNotice({ text: 'Save your changes before publishing.', kind: 'error' })
      return
    }
    try {
      const post = await api<Post>(`/drafts/${draftId}/publish`, {
        method: 'POST',
        body: { version: baseVersion, visibility },
      })
      setPublished(post.id)
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.body.current)
        setConflict(err.body.current as Draft)
      else setNotice({ text: errorText(err), kind: 'error' })
    }
  }

  if (revoked)
    return (
      <main className="card">
        You are no longer an officer of this group, so the draft was closed.
      </main>
    )
  if (!draft)
    return (
      <main>
        <Notice text={notice?.text ?? null} kind={notice?.kind} />
      </main>
    )
  if (published)
    return (
      <main className="card">
        This draft was published. <Link to="/">See it in the feed</Link>.
      </main>
    )

  return (
    <main>
      <div className="row">
        <h2>Shared draft</h2>
        <span className="muted" aria-live="polite">
          👥 Editing now: {viewers.join(', ') || '—'}
        </span>
      </div>
      <p className="muted">
        Version {baseVersion}
        {dirty ? ' · unsaved changes' : ''} · last saved by {draft.editor.display_name}
      </p>
      {staleBy && <Notice text={staleBy} kind="info" />}
      {conflict && (
        <section className="card conflict" role="alert">
          <h3>
            Someone saved first (version {conflict.version}, by {conflict.editor.display_name})
          </h3>
          <div className="columns">
            <div>
              <h4>Their version</h4>
              <RichText html={conflict.content_html} />
            </div>
            <div>
              <h4>Your version</h4>
              <RichText html={html} />
            </div>
          </div>
          <div className="row actions">
            <button type="button" onClick={takeTheirs}>
              Use their version
            </button>
            <button type="button" className="primary" onClick={keepMine}>
              Keep mine and merge
            </button>
          </div>
        </section>
      )}
      <input
        className="title-input"
        value={title}
        onChange={(e) => {
          setTitle(e.target.value)
          setDirty(true)
        }}
        aria-label="Draft title"
      />
      <RichTextEditor
        value={html}
        resetKey={resetKey}
        ariaLabel="Draft text"
        onChange={(h) => {
          setHtml(h)
          setDirty(true)
        }}
      />
      <div className="row actions">
        <button type="button" className="primary" onClick={save} disabled={!dirty || !!conflict}>
          Save
        </button>
        <button type="button" onClick={() => publish('group')} disabled={!!conflict}>
          Publish to group
        </button>
        <button type="button" onClick={() => publish('campus')} disabled={!!conflict}>
          Publish to campus
        </button>
      </div>
      <Notice text={notice?.text ?? null} kind={notice?.kind} />
    </main>
  )
}
