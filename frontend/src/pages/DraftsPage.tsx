/** Shared drafts of the groups I am an officer of. */

import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { api, errorText } from '../api/client'
import type { Draft, Membership } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import Notice from '../components/Notice'

function GroupDrafts({ group }: { group: Membership }) {
  const navigate = useNavigate()
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [title, setTitle] = useState('')
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api<Draft[]>(`/groups/${group.group_id}/drafts`)
      .then(setDrafts)
      .catch((err) => setError(errorText(err)))
  }, [group.group_id])
  useEffect(load, [load])

  const create = async (e: FormEvent) => {
    e.preventDefault()
    try {
      const d = await api<Draft>(`/groups/${group.group_id}/drafts`, {
        method: 'POST',
        body: { title },
      })
      navigate(`/drafts/${d.id}`)
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <section className="card">
      <h3>{group.group_name}</h3>
      <ul>
        {drafts.map((d) => (
          <li key={d.id}>
            <Link to={`/drafts/${d.id}`}>{d.title}</Link>{' '}
            <span className="muted">
              v{d.version}, last edit by {d.editor.display_name}
            </span>
          </li>
        ))}
        {drafts.length === 0 && <li className="muted">No open drafts.</li>}
      </ul>
      <form className="row" onSubmit={create}>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="New draft title"
          aria-label="New draft title"
          required
        />
        <button type="submit">Start draft</button>
      </form>
      <Notice text={error} />
    </section>
  )
}

export default function DraftsPage() {
  const { user } = useAuth()
  const officerOf = user?.memberships.filter((m) => m.role === 'officer') ?? []
  return (
    <main>
      <h2>Shared drafts</h2>
      <p className="muted">Officers prepare group announcements together and publish them.</p>
      {officerOf.length === 0 && <p>You are not an officer of any group.</p>}
      {officerOf.map((m) => (
        <GroupDrafts key={m.group_id} group={m} />
      ))}
    </main>
  )
}
