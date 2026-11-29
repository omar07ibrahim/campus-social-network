/** Communities: join/leave, create, members and officers, verification (FR-9, FR-12). */

import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { api, errorText } from '../api/client'
import type { Group, Member } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import Notice from '../components/Notice'

function MemberList({ group, onChanged }: { group: Group; onChanged: () => void }) {
  const [members, setMembers] = useState<Member[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api<Member[]>(`/groups/${group.id}/members`)
      .then(setMembers)
      .catch((err) => setError(errorText(err)))
  }, [group.id])
  useEffect(load, [load])

  const setRole = async (userId: number, role: 'member' | 'officer') => {
    try {
      await api(`/groups/${group.id}/members/${userId}`, { method: 'PUT', body: { role } })
      load()
      onChanged()
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <div className="members">
      <ul>
        {members.map((m) => (
          <li key={m.user.id}>
            {m.user.display_name} <span className="muted">{m.role}</span>{' '}
            {group.my_role === 'officer' &&
              (m.role === 'member' ? (
                <button
                  type="button"
                  className="link"
                  onClick={() => setRole(m.user.id, 'officer')}
                >
                  make officer
                </button>
              ) : (
                <button type="button" className="link" onClick={() => setRole(m.user.id, 'member')}>
                  remove officer
                </button>
              ))}
          </li>
        ))}
      </ul>
      <Notice text={error} />
    </div>
  )
}

export default function GroupsPage() {
  const { user, refresh } = useAuth()
  const [groups, setGroups] = useState<Group[]>([])
  const [name, setName] = useState('')
  const [open, setOpen] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api<Group[]>('/groups')
      .then(setGroups)
      .catch((err) => setError(errorText(err)))
  }, [])
  useEffect(load, [load])

  const act = async (fn: () => Promise<unknown>) => {
    setError(null)
    try {
      await fn()
      load()
      await refresh()
    } catch (err) {
      setError(errorText(err))
    }
  }

  const create = (e: FormEvent) => {
    e.preventDefault()
    act(() => api('/groups', { method: 'POST', body: { name } })).then(() => setName(''))
  }

  return (
    <main>
      <h2>Groups</h2>
      <Notice text={error} />
      {groups.map((g) => (
        <section key={g.id} className="card">
          <div className="row">
            <strong>
              {g.name}{' '}
              {g.verified && (
                <span className="badge" title="Verified by Student Affairs">
                  ✓ verified
                </span>
              )}
            </strong>
            <span className="muted">
              {g.member_count} members{g.my_role ? ` · you are ${g.my_role}` : ''}
            </span>
          </div>
          <p>{g.description}</p>
          <div className="row actions">
            {g.my_role ? (
              <>
                <button type="button" onClick={() => setOpen(open === g.id ? null : g.id)}>
                  Members
                </button>
                <button
                  type="button"
                  onClick={() => act(() => api(`/groups/${g.id}/members/me`, { method: 'DELETE' }))}
                >
                  Leave
                </button>
              </>
            ) : (
              <button
                type="button"
                className="primary"
                onClick={() => act(() => api(`/groups/${g.id}/join`, { method: 'POST' }))}
              >
                Join
              </button>
            )}
            {user?.role === 'student_affairs' && !g.verified && (
              <button
                type="button"
                onClick={() => act(() => api(`/groups/${g.id}/verify`, { method: 'POST' }))}
              >
                Verify group
              </button>
            )}
          </div>
          {open === g.id && g.my_role && (
            <MemberList group={g} onChanged={() => act(async () => {})} />
          )}
        </section>
      ))}
      <form className="card row" onSubmit={create}>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="New group name"
          aria-label="New group name"
          minLength={2}
          required
        />
        <button type="submit">Create group</button>
      </form>
    </main>
  )
}
