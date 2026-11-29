/** Layout, navigation and routes. */

import { NavLink, Navigate, Route, Routes } from 'react-router-dom'

import { useAuth } from './auth/AuthContext'
import { useConnectionStatus } from './realtime/hooks'
import DraftEditorPage from './pages/DraftEditorPage'
import DraftsPage from './pages/DraftsPage'
import FeedPage from './pages/FeedPage'
import GroupsPage from './pages/GroupsPage'
import LoginPage from './pages/LoginPage'
import ModerationPage from './pages/ModerationPage'

const STATUS_TEXT = {
  online: 'Live',
  connecting: 'Connecting…',
  reconnecting: 'Reconnecting…',
  offline: 'Offline',
}

export default function App() {
  const { user, loading, logout } = useAuth()
  const status = useConnectionStatus()

  if (loading) return <p className="muted center">Connecting to the server…</p>
  if (!user) return <LoginPage />

  return (
    <>
      <nav className="topbar">
        <strong>CampusConnect</strong>
        <NavLink to="/" end>
          Feed
        </NavLink>
        <NavLink to="/groups">Groups</NavLink>
        <NavLink to="/drafts">Drafts</NavLink>
        <NavLink to="/moderation">Moderation</NavLink>
        <span className="spacer" />
        <span
          className={`status ${status}`}
          role="status"
          aria-live="polite"
          title="Live updates connection"
        >
          ● {STATUS_TEXT[status]}
        </span>
        <span>
          {user.display_name} <span className="muted">({user.role.replace('_', ' ')})</span>
        </span>
        <button type="button" onClick={logout}>
          Sign out
        </button>
      </nav>
      <Routes>
        <Route path="/" element={<FeedPage />} />
        <Route path="/groups" element={<GroupsPage />} />
        <Route path="/drafts" element={<DraftsPage />} />
        <Route path="/drafts/:id" element={<DraftEditorPage />} />
        <Route path="/moderation" element={<ModerationPage />} />
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </>
  )
}
