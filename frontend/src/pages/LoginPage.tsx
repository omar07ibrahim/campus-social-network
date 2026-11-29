/** Sign in or create an account (university email only, FR-11). */

import { useState, type FormEvent } from 'react'

import { errorText } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import Notice from '../components/Notice'

export default function LoginPage() {
  const { login, register } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    try {
      if (mode === 'login') await login(email, password)
      else await register(email, name, password)
    } catch (err) {
      setError(errorText(err))
    }
  }

  return (
    <main className="login">
      <h1>CampusConnect</h1>
      <p className="muted">The MBZUAI community network. University accounts only.</p>
      <form className="card" onSubmit={submit}>
        <label>
          University email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="username"
          />
        </label>
        {mode === 'register' && (
          <label>
            Display name
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={100}
            />
          </label>
        )}
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === 'register' ? 8 : undefined}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          />
        </label>
        <button type="submit" className="primary">
          {mode === 'login' ? 'Sign in' : 'Create account'}
        </button>
        <Notice text={error} />
        <button
          type="button"
          className="link"
          onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
        >
          {mode === 'login' ? 'New here? Create an account' : 'Have an account? Sign in'}
        </button>
      </form>
      <p className="muted small">
        Demo accounts: omar@, salama@, aro@, makar@ (moderator), hessa@ (Student Affairs) …
        @mbzuai.ac.ae, password campus123
      </p>
    </main>
  )
}
