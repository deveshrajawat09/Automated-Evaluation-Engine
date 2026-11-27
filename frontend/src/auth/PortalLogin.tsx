import { useState, type FormEvent } from 'react'
import { portalPathForRole, roleLabel, type LegalPage, type Session, type UserRole } from './types'

type ApiClient = <T,>(path: string, options?: RequestInit) => Promise<T>

export type PortalLoginProps = {
  role: UserRole
  api: ApiClient
  onLogin: (session: Session) => void
  onNavigate: (view: LegalPage) => void
}

export const PortalLogin = ({ role, api, onLogin, onNavigate }: PortalLoginProps) => {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [portalAccessPassword, setPortalAccessPassword] = useState('')
  const [showPortalAccessPassword, setShowPortalAccessPassword] = useState(false)
  const [gateVerified, setGateVerified] = useState(role === 'PARTICIPANT')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [rememberMe, setRememberMe] = useState(false)
  const [mode, setMode] = useState<'login' | 'register' | 'forgot'>(() =>
    window.location.pathname === '/student/register' ? 'register' : 'login',
  )
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)
  const requiresPortalGate = role !== 'PARTICIPANT'

  const verifyPortalAccess = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const result = await api<{ verified: boolean }>('/api/auth/portal-access/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: portalAccessPassword }),
      })
      if (!result.verified) throw new Error('Unable to verify portal access')
      setGateVerified(true)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to verify portal access')
    } finally {
      setLoading(false)
    }
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setNotice('')
    setLoading(true)
    try {
      if (mode === 'forgot') {
        const result = await api<{ message: string }>('/api/auth/password-reset/request', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: email.trim().toLowerCase() }),
        })
        setNotice(result.message)
        return
      }
      if (mode === 'register') {
        await api('/api/auth/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: name.trim(), email: email.trim().toLowerCase(), password, role: 'PARTICIPANT' }),
        })
      }
      const result = await api<Session>('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          password,
          portal: role,
          remember_me: rememberMe,
          ...(requiresPortalGate ? { portal_access_password: portalAccessPassword } : {}),
        }),
      })
      setPortalAccessPassword('')
      onLogin(result)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to sign in')
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = () => {
    const accounts = {
      PARTICIPANT: ['participant@hackeval.ai', 'Participant123!'],
      ORGANIZER: ['host@hackeval.ai', 'HostAdmin123!'],
      JUDGE: ['judge@hackeval.ai', 'Judge123!'],
      ADMIN: ['admin@hackeval.ai', 'Admin123!'],
    } as const
    setEmail(accounts[role][0])
    setPassword(accounts[role][1])
    setError('')
  }

  const portalClass = role === 'ADMIN' ? 'portal-admin' : role === 'ORGANIZER' ? 'portal-host' : role === 'JUDGE' ? 'portal-judge' : 'portal-student'

  return (
    <div className={`auth-shell ${portalClass}`}>
      <div className="auth-visual">
        <div className="auth-grid" />
        <div className="auth-brand">
          <span className="brand-mark">H</span>
          <span>HackEval <b>AI</b></span>
          <span className="brand-badge">BETA</span>
        </div>
        <div className="auth-hero-copy">
          <span className="eyebrow">AUTOMATED EVALUATION ENGINE</span>
          <h1>Run hackathons.<br /><strong>Score submissions automatically.</strong></h1>
          <p>
            HackEval handles registration, team formation, code submission, and
            AI-assisted evaluation in one platform. Organizers get a structured
            leaderboard. Participants get clear, consistent feedback.
          </p>
        </div>
        <div className="auth-visual-footer">
          <span>HACKEVAL.AI</span>
          <span>BETA</span>
        </div>
      </div>

      <div className="auth-panel">
        {requiresPortalGate && !gateVerified ? <div className="auth-card">
          <span className="mobile-brand">
            <span className="brand-mark">H</span>
            HackEval <b>AI</b>
          </span>
          <div className="auth-card-header">
            <span className="auth-kicker">RESTRICTED PORTAL</span>
            <span className="online-status"><i />Access check</span>
          </div>
          <h2>Portal access password</h2>
          <p className="auth-subtitle">Enter the special access password to open the {roleLabel(role)} sign-in page. This is separate from your account password.</p>
          <form onSubmit={verifyPortalAccess}>
            <label>
              Special access password
              <div className="password-field">
                <input
                  type={showPortalAccessPassword ? 'text' : 'password'}
                  autoComplete="off"
                  required
                  maxLength={128}
                  value={portalAccessPassword}
                  onChange={event => setPortalAccessPassword(event.target.value)}
                  placeholder="Enter portal access password"
                />
                <button type="button" onClick={() => setShowPortalAccessPassword(current => !current)} aria-label={showPortalAccessPassword ? 'Hide access password' : 'Show access password'}>
                  {showPortalAccessPassword ? 'Hide' : 'Show'}
                </button>
              </div>
            </label>
            {error && <div className="auth-error">{error}</div>}
            <button className="auth-submit" disabled={loading}>
              {loading ? 'Verifying…' : 'Continue to sign in'}
            </button>
          </form>
          <a className="change-portal-link" href="/login">Back to portal selection</a>
        </div> : <div className="auth-card">
          <span className="mobile-brand">
            <span className="brand-mark">H</span>
            HackEval <b>AI</b>
          </span>
          <div className="auth-card-header">
            <span className="auth-kicker">{roleLabel(role).toUpperCase()} SIGN IN</span>
            <span className="online-status"><i />System online</span>
          </div>
          <h2>Welcome, {roleLabel(role)}</h2>
          <p className="auth-subtitle">Sign in to your {roleLabel(role).toLowerCase()} workspace.</p>

          <form onSubmit={submit}>
            {mode === 'register' && <label>
              Full name
              <input required minLength={2} maxLength={100} value={name} onChange={event => setName(event.target.value)} placeholder="Your full name" />
            </label>}
            <label>
              Email address
              <input type="email" required value={email} onChange={event => setEmail(event.target.value)} placeholder="you@company.com" />
            </label>
            {mode !== 'forgot' && <label>
              Password
              <div className="password-field">
                <input type={showPassword ? 'text' : 'password'} required minLength={8} value={password} onChange={event => setPassword(event.target.value)} placeholder="Enter your password" />
                <button type="button" onClick={() => setShowPassword(current => !current)} aria-label={showPassword ? 'Hide password' : 'Show password'}>
                  {showPassword ? 'Hide' : 'Show'}
                </button>
              </div>
            </label>}
            {mode === 'login' && <label className="remember-row">
              <span><input type="checkbox" checked={rememberMe} onChange={event => setRememberMe(event.target.checked)} />Remember me</span>
            </label>}
            {error && <div className="auth-error">{error}</div>}
            {notice && <div className="auth-notice">{notice}</div>}
            <button className="auth-submit" disabled={loading}>
              {loading ? 'Please wait…' : mode === 'forgot' ? 'Send reset link' : mode === 'register' ? 'Create student account' : `Sign in as ${roleLabel(role)}`}
            </button>
          </form>

          <div className="auth-divider"><span>or</span></div>
          {mode === 'login'
            ? <button type="button" className="demo-link" onClick={fillDemo}>Use demo account</button>
            : <button type="button" className="demo-link" onClick={() => {
              setMode('login')
              setError('')
              setNotice('')
              window.history.pushState({}, '', portalPathForRole(role))
            }}>Back to sign in</button>}
          {mode === 'login' && <div className="login-shortcuts">
            <button type="button" className="text-button" onClick={() => { setMode('forgot'); setNotice(''); setError('') }}>Forgot password?</button>
            {role === 'PARTICIPANT' && <button type="button" className="text-button" onClick={() => {
              setMode('register')
              setNotice('')
              setError('')
              window.history.pushState({}, '', '/student/register')
            }}>Create student account</button>}
          </div>}
          {mode === 'login' && <a className="change-portal-link" href="/login">Choose a different portal</a>}

          <p className="auth-legal">
            By continuing, you agree to our{' '}
            <button type="button" className="demo-link" style={{ display: 'inline', margin: 0 }} onClick={() => onNavigate('terms')}>Terms and Conditions</button>
            {' '}and{' '}
            <button type="button" className="demo-link" style={{ display: 'inline', margin: 0 }} onClick={() => onNavigate('privacy')}>Privacy Policy</button>.
          </p>
        </div>}
      </div>
    </div>
  )
}
