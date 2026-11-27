import { useEffect, useState, type FormEvent } from 'react'
import { LandingPage, RoleSelectionPage } from './LandingPage'
import { AdminLogin } from './auth/AdminLogin'
import { HostAdminLogin } from './auth/HostAdminLogin'
import { JudgeLogin } from './auth/JudgeLogin'
import { portalPathForRole, roleLabel, type Session, type UserRole } from './auth/types'

type Hackathon = {
  id: string
  name: string
  description: string
  status: string
  participants: number
  teams: number
  submissions: number
  start_date?: string
  end_date?: string
  host_admin_id?: string | null
}

type Submission = {
  id: string
  project_name: string
  team_name: string
  status: string
  score: number | null
  risk: number | null
}
type Team = { id: string; name: string; description?: string; hackathon_id: string; invite_code?: string }
type JudgeAccount = { id: string; name: string; email: string }
type LeaderboardEntry = {
  rank: number
  team: string
  project: string
  score: number
  risk: number | null
  status: string
}

type Analytics = {
  total_participants?: number
  total_teams?: number
  total_submissions?: number
  evaluated_projects?: number
  flagged_projects?: number
  average_score?: number
  evaluation_progress?: number
  assigned_submissions?: Submission[]
  pending_count?: number
  users?: number
  hackathons?: number
  teams?: number
  submissions?: number
  flagged_submissions?: number
  audit_events?: number
  host_admins?: number
  judges?: number
  students?: number
}

type Page = 'Overview' | 'Hackathons' | 'Submissions' | 'Leaderboard' | 'Analytics' | 'Settings'
type AppView = 'app' | 'privacy' | 'terms'

const portalRoleFromPath = (path: string): UserRole => {
  if (path.startsWith('/admin/')) return 'ADMIN'
  if (path.startsWith('/host/')) return 'ORGANIZER'
  if (path.startsWith('/judge/')) return 'JUDGE'
  return 'PARTICIPANT'
}

let refreshRequest: Promise<boolean> | null = null

const api = async <T,>(path: string, options?: RequestInit): Promise<T> => {
  const headers = new Headers(options?.headers)
  const baseUrl = import.meta.env.VITE_API_URL ?? ''
  const request = () => fetch(`${baseUrl}${path}`, { ...options, headers, credentials: 'include' })
  let response = await request()
  const refreshExcluded = new Set([
    '/api/auth/login',
    '/api/auth/register',
    '/api/auth/refresh',
    '/api/auth/logout',
    '/api/auth/password-reset/request',
    '/api/auth/password-reset/confirm',
    '/api/auth/portal-access/verify',
  ])
  if (response.status === 401 && !refreshExcluded.has(path)) {
    if (!refreshRequest) {
      refreshRequest = fetch(`${baseUrl}/api/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
      }).then(result => result.ok).finally(() => { refreshRequest = null })
    }
    if (await refreshRequest) response = await request()
  }
  if (!response.ok) {
    if (response.status === 401 && path !== '/api/auth/me' && !refreshExcluded.has(path)) {
      window.dispatchEvent(new Event('hackeval:unauthorized'))
    }
    let detail = ''
    try {
      const body = await response.json() as { detail?: string | { msg?: string }[] }
      detail = typeof body.detail === 'string'
        ? body.detail
        : Array.isArray(body.detail)
          ? body.detail.map(item => item.msg).filter(Boolean).join('; ')
          : ''
    } catch {
      detail = ''
    }
    throw new Error(detail ? `API request failed (${response.status}): ${detail}` : `API request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

const EmptyState = ({ label }: { label: string }) => (
  <div className="empty-state">
    <div className="empty-icon">+</div>
    <h2>No {label} yet</h2>
    <p>Data will appear here once it has been created or uploaded.</p>
    <button className="secondary-button">Get started</button>
  </div>
)

/* ΓöÇΓöÇΓöÇ Legal Pages ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ */

const PrivacyPolicy = ({ onBack }: { onBack: () => void }) => (
  <div className="legal-shell">
    <nav className="legal-nav">
      <span className="legal-nav-brand">
        <span className="brand-mark">H</span>
        HackEval <b>AI</b>
      </span>
      <button className="legal-back" onClick={onBack}>Back to sign in</button>
    </nav>
    <div className="legal-content">
      <h1>Privacy Policy</h1>
      <span className="legal-date">Last updated: October 2025</span>

      <h2>1. What we collect</h2>
      <p>We collect the information you provide when you register and use HackEval. This includes your email address, name, and any project content you submit through the platform.</p>

      <h2>2. How we use it</h2>
      <p>We use your data solely to operate the HackEval platform. This means authenticating your account, displaying your submissions, and running automated evaluations on code you upload. We do not sell your data.</p>

      <h2>3. Code execution</h2>
      <p>Source code you submit for evaluation is run in an isolated sandbox environment. It is not stored beyond the evaluation period unless you have an active submission on the platform.</p>

      <h2>4. Data retention</h2>
      <p>Your account data is retained while your account is active. You may request deletion of your account and associated data by contacting us.</p>

      <h2>5. Third parties</h2>
      <p>We use Google Fonts (Inter, DM Mono) for typography, loaded from Google's CDN. No analytics trackers, advertising networks, or session-recording tools are used on this platform.</p>

      <h2>6. Security</h2>
      <p>All API communication is over HTTPS. Passwords are hashed and never stored in plain text. Access tokens expire and are not persisted server-side.</p>

      <h2>7. Contact</h2>
      <p>For privacy-related requests, email us at <a href="mailto:privacy@hackeval.ai">privacy@hackeval.ai</a>.</p>

      <div className="legal-footer">
        <p>HackEval AI ΓÇö Automated Evaluation Engine</p>
      </div>
    </div>
  </div>
)

const TermsAndConditions = ({ onBack }: { onBack: () => void }) => (
  <div className="legal-shell">
    <nav className="legal-nav">
      <span className="legal-nav-brand">
        <span className="brand-mark">H</span>
        HackEval <b>AI</b>
      </span>
      <button className="legal-back" onClick={onBack}>Back to sign in</button>
    </nav>
    <div className="legal-content">
      <h1>Terms and Conditions</h1>
      <span className="legal-date">Last updated: October 2025</span>

      <h2>1. Acceptance</h2>
      <p>By creating an account or using HackEval, you agree to these terms. If you do not agree, do not use the platform.</p>

      <h2>2. Accounts</h2>
      <p>You are responsible for the security of your account. Do not share credentials. Accounts may only be used by the person they were created for.</p>

      <h2>3. Submissions</h2>
      <ul>
        <li>You retain ownership of the code and content you submit.</li>
        <li>By submitting, you grant HackEval a limited license to run, evaluate, and display your submission within the platform for the duration of the event.</li>
        <li>Submissions must be your own original work. Plagiarism is grounds for immediate disqualification.</li>
      </ul>

      <h2>4. Code execution</h2>
      <p>Submitted code runs in a restricted, sandboxed environment. You may not submit code designed to escape the sandbox, access the host network, or disrupt other users. Violations result in immediate account termination.</p>

      <h2>5. Prohibited conduct</h2>
      <ul>
        <li>Attempting to manipulate scores or leaderboard data</li>
        <li>Submitting malicious code or payloads</li>
        <li>Impersonating other participants or organizers</li>
        <li>Using the platform in any way that violates applicable law</li>
      </ul>

      <h2>6. Platform availability</h2>
      <p>HackEval is provided as-is. We do not guarantee uninterrupted access or that evaluations will complete within any specific time frame.</p>

      <h2>7. Termination</h2>
      <p>We reserve the right to suspend or terminate accounts that violate these terms, without prior notice.</p>

      <h2>8. Governing law</h2>
      <p>These terms are governed by the laws of India. Disputes shall be resolved in the courts of the jurisdiction in which HackEval operates.</p>

      <h2>9. Contact</h2>
      <p>Questions about these terms: <a href="mailto:legal@hackeval.ai">legal@hackeval.ai</a>.</p>

      <div className="legal-footer">
        <p>HackEval AI ΓÇö Automated Evaluation Engine</p>
      </div>
    </div>
  </div>
)

/* ΓöÇΓöÇΓöÇ Login ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ */

const Login = ({
  initialRole,
  onLogin,
  onNavigate,
}: {
  initialRole: UserRole
  onLogin: (session: Session) => void
  onNavigate: (view: AppView) => void
}) => {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const role = initialRole
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [rememberMe, setRememberMe] = useState(false)
  const [mode, setMode] = useState<'login' | 'register' | 'forgot'>(() =>
    window.location.pathname === '/student/register' ? 'register' : 'login',
  )
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)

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
        body: JSON.stringify({ email: email.trim().toLowerCase(), password, portal: role, remember_me: rememberMe }),
      })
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
      {/* Left panel */}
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

      {/* Right panel */}
      <div className="auth-panel">
        <div className="auth-card">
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
              {loading ? 'Please wait…' : mode === 'forgot' ? 'Send reset link' : mode === 'register' ? 'Create student account' : `Sign in as ${role === 'ORGANIZER' ? 'Host Admin' : role === 'PARTICIPANT' ? 'Student' : role === 'ADMIN' ? 'Super Admin' : 'Judge'}`}
            </button>
          </form>

          <div className="auth-divider"><span>or</span></div>
          {mode === 'login'
            ? <button type="button" className="demo-link" onClick={fillDemo}>Use demo account <span>Γåù</span></button>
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
        </div>
      </div>
    </div>
  )
}

/* ΓöÇΓöÇΓöÇ App shell ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇ */

type AdminUser = { id: string; name: string; email: string; role: UserRole; is_active: boolean; created_at?: string }
type AdminAudit = { id: string; action: string; details: string; created_at: string }

const AdminDashboard = ({
  user,
  onPortalAccess,
  onSignOut,
}: {
  user: Session
  onPortalAccess: (role: UserRole) => void
  onSignOut: () => void
}) => {
  const [summary, setSummary] = useState<Analytics | null>(null)
  const [users, setUsers] = useState<AdminUser[]>([])
  const [hackathons, setHackathons] = useState<Hackathon[]>([])
  const [auditLogs, setAuditLogs] = useState<AdminAudit[]>([])
  const [registrationEnabled, setRegistrationEnabled] = useState(true)
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'ORGANIZER' as UserRole })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [metrics, accounts, events, logs, settings] = await Promise.all([
        api<Analytics>('/api/dashboard/admin'),
        api<AdminUser[]>('/api/admin/users'),
        api<Hackathon[]>('/api/hackathons'),
        api<AdminAudit[]>('/api/admin/audit'),
        api<{ student_registration_enabled: boolean }>('/api/admin/settings'),
      ])
      setSummary(metrics)
      setUsers(accounts)
      setHackathons(events)
      setAuditLogs(logs)
      setRegistrationEnabled(settings.student_registration_enabled)
      setError('')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to load platform data')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [])

  const createUser = async (event: FormEvent) => {
    event.preventDefault()
    try {
      await api('/api/admin/users', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      })
      setForm({ name: '', email: '', password: '', role: 'ORGANIZER' })
      await load()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to create account')
    }
  }

  const updateUser = async (id: string, updates: Partial<Pick<AdminUser, 'role' | 'is_active'>>) => {
    try {
      await api(`/api/admin/users/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(updates),
      })
      await load()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to update account')
    }
  }

  const assignHost = async (eventId: string, hostId: string) => {
    try {
      await api(`/api/hackathons/${eventId}/host${hostId ? `/${hostId}` : ''}`, { method: hostId ? 'PATCH' : 'DELETE' })
      await load()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to assign host')
    }
  }

  const updateRegistration = async (enabled: boolean) => {
    setRegistrationEnabled(enabled)
    try {
      await api('/api/admin/settings', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ student_registration_enabled: enabled }),
      })
    } catch (requestError) {
      setRegistrationEnabled(!enabled)
      setError(requestError instanceof Error ? requestError.message : 'Unable to update platform setting')
    }
  }

  return <div className="admin-shell">
    <aside className="admin-sidebar">
      <div className="brand"><span className="brand-mark">H</span><span>HackEval <b>AI</b></span></div>
      <p className="admin-caption">SUPER ADMIN</p>
      <a className="admin-nav active" href="#platform-overview">Platform overview</a>
      <a className="admin-nav" href="#user-management">User management</a>
      <a className="admin-nav" href="#event-management">Hackathons</a>
      <a className="admin-nav" href="#platform-settings">Settings</a>
      <a className="admin-nav" href="#audit-log">Audit logs</a>
      <div className="admin-sidebar-footer"><b>{user.name}</b><small>{user.role}</small><button onClick={onSignOut}>Sign out</button></div>
    </aside>
    <main className="admin-main">
      <header className="admin-header">
        <div><small>PLATFORM CONTROL</small><h1>Super Admin Dashboard</h1></div>
        <div className="portal-access">
          <span>Portal Access</span>
          <button onClick={() => onPortalAccess('ORGANIZER')}>Host</button>
          <button onClick={() => onPortalAccess('JUDGE')}>Judge</button>
          <button onClick={() => onPortalAccess('PARTICIPANT')}>Student</button>
        </div>
      </header>
      {error && <div className="auth-error admin-error">{error}</div>}
      {loading && <p className="admin-loading">Loading platform data…</p>}
      <section id="platform-overview" className="admin-metrics">
        {[
          ['Total users', summary?.users],
          ['Host admins', summary?.host_admins],
          ['Judges', summary?.judges],
          ['Students', summary?.students],
          ['Hackathons', summary?.hackathons],
          ['Submissions', summary?.submissions],
        ].map(([label, value]) => <article key={label as string}><span>{label}</span><strong>{value ?? 0}</strong></article>)}
      </section>
      <section id="user-management" className="admin-panel">
        <div className="admin-section-heading"><div><h2>User management</h2><p>Create accounts, assign roles, and control access.</p></div></div>
        <form className="admin-create-user" onSubmit={createUser}>
          <input required minLength={2} placeholder="Full name" value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} />
          <input required type="email" placeholder="Email" value={form.email} onChange={event => setForm({ ...form, email: event.target.value })} />
          <input required minLength={8} type="password" placeholder="Temporary password" value={form.password} onChange={event => setForm({ ...form, password: event.target.value })} />
          <select value={form.role} onChange={event => setForm({ ...form, role: event.target.value as UserRole })}>
            <option value="ORGANIZER">Host Admin</option><option value="JUDGE">Judge</option><option value="PARTICIPANT">Student</option><option value="ADMIN">Super Admin</option>
          </select>
          <button className="primary-button">Create user</button>
        </form>
        <div className="admin-table-wrap"><table className="admin-table">
          <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Status</th><th>Access</th></tr></thead>
          <tbody>{users.map(account => <tr key={account.id}>
            <td><b>{account.name}</b></td><td>{account.email}</td>
            <td><select value={account.role} disabled={account.id === user.id} onChange={event => void updateUser(account.id, { role: event.target.value as UserRole })}>
              <option value="ADMIN">Super Admin</option><option value="ORGANIZER">Host Admin</option><option value="JUDGE">Judge</option><option value="PARTICIPANT">Student</option>
            </select></td>
            <td><span className={`status-pill ${account.is_active ? 'active' : 'inactive'}`}>{account.is_active ? 'Active' : 'Inactive'}</span></td>
            <td><button className="secondary-button" disabled={account.id === user.id} onClick={() => void updateUser(account.id, { is_active: !account.is_active })}>{account.is_active ? 'Deactivate' : 'Activate'}</button></td>
          </tr>)}</tbody>
        </table></div>
      </section>
      <section id="event-management" className="admin-panel">
        <div className="admin-section-heading"><div><h2>Hackathon management</h2><p>Assign each event to an active Host Admin.</p></div></div>
        <div className="admin-table-wrap"><table className="admin-table">
          <thead><tr><th>Hackathon</th><th>Status</th><th>Host Admin</th></tr></thead>
          <tbody>{hackathons.map(event => <tr key={event.id}><td><b>{event.name}</b></td><td>{event.status}</td><td><select value={event.host_admin_id ?? ''} onChange={change => void assignHost(event.id, change.target.value)}>
            <option value="">Unassigned</option>{users.filter(account => account.role === 'ORGANIZER' && account.is_active).map(host => <option key={host.id} value={host.id}>{host.name}</option>)}
          </select></td></tr>)}</tbody>
        </table></div>
      </section>
      <section id="platform-settings" className="admin-panel admin-setting">
        <div><h2>Platform settings</h2><p>Control whether new student accounts can be registered.</p></div>
        <label><span>Student registration</span><input type="checkbox" checked={registrationEnabled} onChange={event => void updateRegistration(event.target.checked)} /></label>
      </section>
      <section id="audit-log" className="admin-panel">
        <div className="admin-section-heading"><div><h2>Audit logs</h2><p>Recent platform account and configuration actions.</p></div></div>
        <div className="admin-audit-list">{auditLogs.slice(0, 20).map(item => <article key={item.id}><b>{item.action}</b><span>{item.details}</span><small>{new Date(item.created_at).toLocaleString()}</small></article>)}</div>
      </section>
    </main>
  </div>
}

const PasswordResetPage = () => {
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const token = new URLSearchParams(window.location.search).get('token') ?? ''

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setMessage('')
    setLoading(true)
    try {
      const result = await api<{ message: string }>('/api/auth/password-reset/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, password }),
      })
      setMessage(result.message)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to reset password')
    } finally {
      setLoading(false)
    }
  }

  return <main className="reset-shell">
    <form className="reset-card" onSubmit={submit}>
      <div className="brand"><span className="brand-mark">H</span><span>HackEval <b>AI</b></span></div>
      <h1>Reset your password</h1>
      {!token && <p>This reset link is missing its one-time token.</p>}
      {token && <label>New password<input required minLength={8} type="password" autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} /></label>}
      {error && <div className="auth-error">{error}</div>}
      {message && <div className="auth-notice">{message}</div>}
      {token && <button className="auth-submit" disabled={loading}>{loading ? 'Updating…' : 'Set new password'}</button>}
      <button type="button" className="demo-link" onClick={() => window.location.assign('/student/login')}>Back to sign in</button>
    </form>
  </main>
}

const App = () => {
  const [view, setView] = useState<AppView>('app')
  const [loginRole, setLoginRole] = useState<UserRole>(() => portalRoleFromPath(window.location.pathname))
  const [session, setSession] = useState<Session | null>(null)
  const workspaceRole = session?.role === 'ADMIN' ? loginRole : session?.role ?? loginRole
  const [authLoading, setAuthLoading] = useState(true)
  const [page, setPage] = useState<Page>('Overview')
  const [hackathons, setHackathons] = useState<Hackathon[]>([])
  const [submissions, setSubmissions] = useState<Submission[]>([])
  const [teams, setTeams] = useState<Team[]>([])
  const [judgeDirectory, setJudgeDirectory] = useState<JudgeAccount[]>([])
  const [assignmentForm, setAssignmentForm] = useState({ hackathon_id: '', judge_id: '' })
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([])
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [leaderboardHackathonId, setLeaderboardHackathonId] = useState('')
  const [error, setError] = useState('')
  const [compactMode, setCompactMode] = useState(() => localStorage.getItem('hackeval-compact-mode') === 'true')
  const [emailUpdates, setEmailUpdates] = useState(() => localStorage.getItem('hackeval-email-updates') !== 'false')
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState({ name: '', description: '', start_date: '', end_date: '', registration_deadline: '' })
  const [showSubmit, setShowSubmit] = useState(false)
  const [showTeam, setShowTeam] = useState(false)
  const [teamForm, setTeamForm] = useState({ name: '', description: '', hackathon_id: '' })
  const [inviteCode, setInviteCode] = useState('')
  const [submissionForm, setSubmissionForm] = useState({ hackathon_id: '', team_id: '', project_name: '', project_description: '', problem_statement: '', solution: '', technologies: '', github_url: '', live_demo_url: '', artifact_ids: [] as string[] })
  const [uploading, setUploading] = useState(false)
  const [judgeForm, setJudgeForm] = useState({ submission_id: '', score: '80', comments: '' })
  const [sandboxForm, setSandboxForm] = useState({ source_archive_id: '', language: 'python', stdin: '', expected_stdout: '' })
  const [sandboxResult, setSandboxResult] = useState<{ passed?: boolean; tests?: { passed: boolean; stdout: string; stderr: string }[] } | null>(null)

  const [evalModalData, setEvalModalData] = useState<{ submission: Submission; data: any } | null>(null)
  const [aiEvaluatingId, setAiEvaluatingId] = useState<string | null>(null)

  useEffect(() => {
    if (window.location.pathname === '/' || window.location.pathname === '/login') {
      setAuthLoading(false)
      return
    }
    let active = true
    api<Session>('/api/auth/me')
      .then(user => { if (active) setSession(user) })
      .catch(() => { if (active) setSession(null) })
      .finally(() => { if (active) setAuthLoading(false) })
    return () => { active = false }
  }, [])

  useEffect(() => {
    const handlePopState = () => setLoginRole(portalRoleFromPath(window.location.pathname))
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  useEffect(() => {
    const handleUnauthorized = () => {
      setSession(null)
      setError('Your session expired. Please sign in again.')
    }
    window.addEventListener('hackeval:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('hackeval:unauthorized', handleUnauthorized)
  }, [])

  const triggerAiEvaluation = async (sub: Submission) => {
    if (!session) return
    setAiEvaluatingId(sub.id)
    try {
      await api('/api/ai/evaluate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ submission_id: sub.id }),
      })
      await loadData()
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to run AI evaluation')
    } finally {
      setAiEvaluatingId(null)
    }
  }

  const openEvaluationReport = async (sub: Submission) => {
    if (!session) return
    try {
      const data = await api<any>(`/api/evaluations/${sub.id}`)
      setEvalModalData({ submission: sub, data })
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load evaluation details')
    }
  }

  useEffect(() => {
    if (!session || !leaderboardHackathonId) return
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/api/ws/hackathons/${leaderboardHackathonId}`
    let ws: WebSocket | null = null
    try {
      ws = new WebSocket(wsUrl)
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (msg.event) {
            void loadLeaderboard(leaderboardHackathonId)
            void loadData()
          }
        } catch {}
      }
    } catch {}
    return () => {
      if (ws) ws.close()
    }
  }, [session, leaderboardHackathonId])

  const loadLeaderboard = async (hackathonId: string) => {
    if (!session || !hackathonId) { setLeaderboard([]); return }
    const leaderboardData = await api<{ entries: LeaderboardEntry[] }>(`/api/leaderboard/${hackathonId}`)
    setLeaderboard(leaderboardData.entries)
  }

  const loadData = async () => {
    if (!session) return
    try {
      const [hackathonData, submissionData, teamData] = await Promise.all([
        api<Hackathon[]>('/api/hackathons'),
        api<Submission[]>('/api/submissions'),
        api<Team[]>('/api/teams'),
      ])
      setHackathons(hackathonData)
      setSubmissions(submissionData)
      setTeams(teamData)
      setAssignmentForm(current => ({
        hackathon_id: hackathonData.some(item => item.id === current.hackathon_id)
          ? current.hackathon_id
          : hackathonData[0]?.id ?? '',
        judge_id: current.judge_id,
      }))
      if (workspaceRole === 'ORGANIZER') {
        setJudgeDirectory(await api<JudgeAccount[]>('/api/hackathons/judges/directory'))
      } else {
        setJudgeDirectory([])
      }
      const selectedHackathonId = hackathonData.some(item => item.id === leaderboardHackathonId)
        ? leaderboardHackathonId
        : hackathonData[0]?.id ?? ''
      setLeaderboardHackathonId(selectedHackathonId)
      await loadLeaderboard(selectedHackathonId)
      if (workspaceRole === 'ORGANIZER' || workspaceRole === 'ADMIN' || workspaceRole === 'JUDGE') {
        const dashboardPath = workspaceRole === 'ORGANIZER' ? '/api/dashboard/organizer' : workspaceRole === 'JUDGE' ? '/api/dashboard/judge' : '/api/dashboard/admin'
        setAnalytics(await api<Analytics>(dashboardPath))
      } else {
        setAnalytics(null)
      }
      setError('')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to load data')
    }
  }

  const updateCompactMode = (enabled: boolean) => {
    setCompactMode(enabled)
    localStorage.setItem('hackeval-compact-mode', String(enabled))
  }

  const updateEmailUpdates = (enabled: boolean) => {
    setEmailUpdates(enabled)
    localStorage.setItem('hackeval-email-updates', String(enabled))
  }

  const createSubmission = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      await api('/api/submissions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...submissionForm, technologies: submissionForm.technologies.split(',').map(item => item.trim()).filter(Boolean), live_demo_url: submissionForm.live_demo_url || null }) })
      setShowSubmit(false)
      await loadData()
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to submit project') }
  }

  const submissionTeams = teams.filter(item => item.hackathon_id === submissionForm.hackathon_id)

  const createTeam = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      await api('/api/teams', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(teamForm) })
      setShowTeam(false)
      setTeamForm({ name: '', description: '', hackathon_id: '' })
      await loadData()
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to create team') }
  }

  const joinTeam = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      await api('/api/teams/join', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ invite_code: inviteCode.trim() }) })
      setInviteCode('')
      await loadData()
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to join team') }
  }

  const uploadArtifact = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file || !session) return
    setUploading(true)
    try {
      const body = new FormData()
      body.append('file', file)
      const artifact = await api<{ id: string }>('/api/uploads', { method: 'POST', body })
      setSubmissionForm(current => ({ ...current, artifact_ids: [...current.artifact_ids, artifact.id] }))
      setError('')
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to upload artifact') }
    finally { setUploading(false) }
  }

  const evaluateSubmission = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      await api('/api/submissions/judges/evaluate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ submission_id: judgeForm.submission_id, score: Number(judgeForm.score), comments: judgeForm.comments, approved: true, criteria: {} }) })
      await loadData()
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to save evaluation') }
  }

  const runSandbox = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      const result = await api<typeof sandboxResult>('/api/sandbox/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          language: sandboxForm.language,
          source_archive_id: sandboxForm.source_archive_id.trim(),
          tests: [{ stdin: sandboxForm.stdin, ...(sandboxForm.expected_stdout ? { expected_stdout: sandboxForm.expected_stdout } : {}) }],
        }),
      })
      setSandboxResult(result)
      setError('')
    } catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to run sandbox tests') }
  }

  // eslint-disable-next-line react-hooks/rules-of-hooks
  useEffect(() => {
    if (session) void loadData()
  }, [session, loginRole])

  const createHackathon = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    try {
      await api('/api/hackathons', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...form, start_date: new Date(form.start_date).toISOString(), end_date: new Date(form.end_date).toISOString(),
          registration_deadline: new Date(form.registration_deadline).toISOString(), max_participants: 500, max_team_size: 5,
          rules: 'Build an original project and document all external APIs.', rubric: [{ criterion: 'Innovation', weight: 25 }, { criterion: 'Functionality', weight: 25 }, { criterion: 'Impact', weight: 25 }, { criterion: 'Presentation', weight: 25 }],
        }),
      })
      setShowCreate(false)
      setForm({ name: '', description: '', start_date: '', end_date: '', registration_deadline: '' })
      await loadData()
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to create hackathon')
    }
  }

  const assignJudge = async (event: FormEvent) => {
    event.preventDefault()
    try {
      await api(`/api/hackathons/${assignmentForm.hackathon_id}/judges/${assignmentForm.judge_id}`, { method: 'POST' })
      setAssignmentForm(current => ({ ...current, judge_id: '' }))
      setError('')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to assign judge')
    }
  }

  const signOut = async () => {
    try {
      await api('/api/auth/logout', { method: 'POST' })
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to sign out')
    } finally {
      if (session) {
        setSession(null)
        setLoginRole(session.role)
        window.history.pushState({}, '', portalPathForRole(session.role))
      }
    }
  }

  if (view === 'privacy') return <PrivacyPolicy onBack={() => setView('app')} />
  if (view === 'terms') return <TermsAndConditions onBack={() => setView('app')} />
  if (authLoading) return <main className="auth-loading"><span className="loading-spinner" />Verifying secure session…</main>
  if (window.location.pathname === '/reset-password') return <PasswordResetPage />
  if (window.location.pathname === '/') return <LandingPage />
  if (window.location.pathname === '/login') return <RoleSelectionPage />
  if (session?.role === 'ADMIN' && loginRole === 'ADMIN') return <AdminDashboard user={session} onSignOut={() => void signOut()} onPortalAccess={role => {
    setLoginRole(role)
    window.history.pushState({}, '', portalPathForRole(role).replace('/login', '/dashboard'))
  }} />
  if (!session) {
    const handleLogin = (user: Session) => {
      setError('')
      setSession(user)
      setLoginRole(user.role)
      window.history.pushState({}, '', portalPathForRole(user.role).replace('/login', '/dashboard'))
    }
    if (loginRole === 'ADMIN') return <AdminLogin api={api} onLogin={handleLogin} onNavigate={setView} />
    if (loginRole === 'ORGANIZER') return <HostAdminLogin api={api} onLogin={handleLogin} onNavigate={setView} />
    if (loginRole === 'JUDGE') return <JudgeLogin api={api} onLogin={handleLogin} onNavigate={setView} />
    return <Login initialRole="PARTICIPANT" onLogin={handleLogin} onNavigate={setView} />
  }

  const title = page === 'Overview' ? 'Workspace' : page
  const description = page === 'Overview'
    ? 'Showing data created or uploaded by you.'
    : `Manage your ${page.toLowerCase()}.`

  /* Nav labels ΓÇö text only, no emoji or decorative symbols */
  const navItems: { label: Page; abbr: string }[] = [
    { label: 'Overview', abbr: 'OV' },
    { label: 'Hackathons', abbr: 'HK' },
    { label: 'Submissions', abbr: 'SB' },
    { label: 'Leaderboard', abbr: 'LB' },
    { label: 'Analytics', abbr: 'AN' },
    { label: 'Settings', abbr: 'ST' },
  ]

  return (
    <div className={`${compactMode ? 'app-shell compact-mode' : 'app-shell'} portal-${workspaceRole === 'ADMIN' ? 'admin' : workspaceRole === 'ORGANIZER' ? 'host' : workspaceRole === 'JUDGE' ? 'judge' : 'student'}`}>
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">H</div><span>HackEval <b>AI</b></span></div>
        <div className="workspace-label">{workspaceRole === 'ORGANIZER' ? 'HOST CONSOLE' : workspaceRole === 'PARTICIPANT' ? 'PARTICIPANT HUB' : `${workspaceRole} CONSOLE`}</div>
        <div className="workspace-select">
          <span className="workspace-avatar">U</span>
          <span>My workspace</span>
          <span className="workspace-chevron">v</span>
        </div>
        <nav>
          {session.role === 'ADMIN' && loginRole !== 'ADMIN' && (
            <button
              type="button"
              className="nav-item admin-return-button"
              title="Return to the Super Admin dashboard"
              aria-label="Back to Super Admin dashboard"
              onClick={() => {
                setLoginRole('ADMIN')
                setPage('Overview')
                setError('')
                window.history.pushState({}, '', '/admin/dashboard')
              }}
            >
              <span className="nav-icon">SA</span><span>Back to Super Admin</span>
            </button>
          )}
          {navItems.map(({ label, abbr }) => (
            <button key={label} onClick={() => setPage(label)} className={page === label ? 'nav-item active' : 'nav-item'}>
              <span className="nav-icon">{abbr}</span><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-footer"><div className="status-dot" /> API connected</div>
      </aside>

      <main className="main-content">
        <header className="page-header">
          <div className="breadcrumb">Workspace <span>/</span> {title}</div>
          <div className="header-actions">
            <span className="role-badge">{workspaceRole === 'ORGANIZER' ? 'Host Admin' : workspaceRole === 'PARTICIPANT' ? 'Student' : workspaceRole === 'ADMIN' ? 'Super Admin' : 'Judge'}</span>
            <button className="icon-button" aria-label="Notifications">N</button>
            <button className="avatar-button">{session.name[0]}</button>
            <button className="primary-button" onClick={() => void loadData()}>Refresh</button>
            <button className="logout-button" onClick={() => void signOut()}>Sign out</button>
          </div>
        </header>

        <div className="content-scroll">
          {error && <div className="card" style={{ padding: '14px 18px', color: '#b91c1c', marginBottom: '16px' }}>{error}</div>}

          {/* Overview */}
          {page === 'Overview' && (
            <>
              <section className="welcome-banner">
                <div>
                  <span className="eyebrow">{workspaceRole === 'ORGANIZER' ? 'HOST CONSOLE' : workspaceRole === 'PARTICIPANT' ? 'PARTICIPANT HUB' : `${workspaceRole} CONSOLE`}</span>
                  <h1>{workspaceRole === 'ORGANIZER' ? 'Manage your hackathons' : 'Your hackathon workspace'}</h1>
                  <p>{description}</p>
                  <button className="banner-action" onClick={() => workspaceRole === 'ORGANIZER' ? setShowCreate(true) : setPage('Hackathons')}>
                    {workspaceRole === 'ORGANIZER' ? '+ Create hackathon' : 'Browse hackathons'}
                  </button>
                </div>
              </section>

              <section className="metrics">
                <article className="metric-card">
                  <span className="metric-symbol blue-tag">HK</span>
                  <div className="metric-copy">
                    <span>Hackathons</span>
                    <strong>{hackathons.length}</strong>
                    <small>Created by you</small>
                  </div>
                </article>
                <article className="metric-card">
                  <span className="metric-symbol slate-tag">SB</span>
                  <div className="metric-copy">
                    <span>Submissions</span>
                    <strong>{submissions.length}</strong>
                    <small>Uploaded projects</small>
                  </div>
                </article>
                <article className="metric-card">
                  <span className="metric-symbol green-tag">TM</span>
                  <div className="metric-copy">
                    <span>Teams</span>
                    <strong>{hackathons.reduce((total, item) => total + item.teams, 0)}</strong>
                    <small>Registered teams</small>
                  </div>
                </article>
              </section>

              {hackathons.length === 0 && submissions.length === 0
                ? <EmptyState label="data" />
                : <div className="dashboard-grid">
                  <section className="card"><h2>Your hackathons</h2>{hackathons.map(item => <p key={item.id}><b>{item.name}</b> ┬╖ {item.status}</p>)}</section>
                  <section className="card"><h2>Your submissions</h2>{submissions.map(item => <p key={item.id}><b>{item.project_name}</b> ┬╖ {item.status}</p>)}</section>
                </div>}
            </>
          )}

          {/* Hackathons */}
          {page === 'Hackathons' && <>
            {workspaceRole === 'ORGANIZER' && <button className="primary-button create-inline" onClick={() => setShowCreate(true)}>+ Create hackathon</button>}
            {workspaceRole === 'ORGANIZER' && <form className="card assign-judge-form" onSubmit={assignJudge}>
              <h2>Assign a judge</h2>
              <select required value={assignmentForm.hackathon_id} onChange={event => setAssignmentForm({ ...assignmentForm, hackathon_id: event.target.value })}>
                <option value="">Select hackathon</option>{hackathons.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
              <select required value={assignmentForm.judge_id} onChange={event => setAssignmentForm({ ...assignmentForm, judge_id: event.target.value })}>
                <option value="">Select judge</option>{judgeDirectory.map(judge => <option key={judge.id} value={judge.id}>{judge.name} · {judge.email}</option>)}
              </select>
              <button className="primary-button" disabled={!assignmentForm.hackathon_id || !assignmentForm.judge_id}>Assign</button>
            </form>}
            {workspaceRole === 'PARTICIPANT' && <div className="action-row">
              <button className="primary-button" onClick={() => setShowTeam(true)}>+ Create team</button>
              <form onSubmit={joinTeam}>
                <input required placeholder="Invite code" value={inviteCode} onChange={event => setInviteCode(event.target.value)} />
                <button className="secondary-button">Join team</button>
              </form>
            </div>}
            {hackathons.length
              ? <section className="card">{hackathons.map(item => <div className="hackathon-row" key={item.id}><div><h2>{item.name}</h2><p>{item.description}</p><small>{item.status} ┬╖ {item.participants} participants ┬╖ {item.teams} teams</small></div><button className="secondary-button">Open</button></div>)}</section>
              : <EmptyState label="hackathons" />}
            {workspaceRole === 'PARTICIPANT' && teams.length > 0 && <section className="card team-list"><h2>Your teams</h2>{teams.map(team => <div key={team.id}><b>{team.name}</b><small>{team.invite_code ? `Invite code: ${team.invite_code}` : ''}</small></div>)}</section>}
          </>}

          {/* Submissions */}
          {page === 'Submissions' && <>
            {workspaceRole === 'PARTICIPANT' && <button className="primary-button create-inline" onClick={() => setShowSubmit(true)}>+ Submit project</button>}
            {submissions.length
              ? <section className="card">{submissions.map(item => <div key={item.id} className="hackathon-row">
                  <div>
                    <h2>{item.project_name}</h2>
                    <p>{item.team_name} · {item.status}</p>
                    <small>Score: {item.score !== null && item.score !== undefined ? item.score.toFixed(1) : 'Not evaluated'} · Risk: {item.risk !== null && item.risk !== undefined ? `${item.risk}%` : 'Not analyzed'}</small>
                  </div>
                  <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                    {(workspaceRole === 'ORGANIZER' || workspaceRole === 'JUDGE' || workspaceRole === 'ADMIN') && (
                      <button className="secondary-button" style={{ fontSize: '11px', padding: '4px 8px' }} disabled={aiEvaluatingId === item.id} onClick={() => void triggerAiEvaluation(item)}>
                        {aiEvaluatingId === item.id ? '⚡ Evaluating...' : '⚡ AI Evaluate'}
                      </button>
                    )}
                    <button className="secondary-button" style={{ fontSize: '11px', padding: '4px 8px' }} onClick={() => void openEvaluationReport(item)}>
                      📊 View Report
                    </button>
                  </div>
                </div>)}</section>
              : <EmptyState label="submissions" />}
            {(workspaceRole === 'JUDGE' || workspaceRole === 'ADMIN') && <>
              <form className="card inline-form" onSubmit={evaluateSubmission}>
                <h2>Manual evaluation</h2>
                <select required value={judgeForm.submission_id} onChange={event => setJudgeForm({ ...judgeForm, submission_id: event.target.value })}>
                  <option value="">Select a submission</option>
                  {submissions.map(item => <option key={item.id} value={item.id}>{item.project_name}</option>)}
                </select>
                <input required type="number" min="0" max="100" value={judgeForm.score} onChange={event => setJudgeForm({ ...judgeForm, score: event.target.value })} />
                <textarea required placeholder="Judge comments" value={judgeForm.comments} onChange={event => setJudgeForm({ ...judgeForm, comments: event.target.value })} />
                <button className="primary-button">Save evaluation</button>
              </form>
              <form className="card sandbox-form" onSubmit={runSandbox}>
                <h2>Run isolated tests</h2>
                <p>Paste the uploaded source artifact ID. Code runs only in the restricted sandbox.</p>
                <input required placeholder="Source artifact ID" value={sandboxForm.source_archive_id} onChange={event => setSandboxForm({ ...sandboxForm, source_archive_id: event.target.value })} />
                <select value={sandboxForm.language} onChange={event => setSandboxForm({ ...sandboxForm, language: event.target.value })}>
                  <option value="python">Python</option>
                  <option value="javascript">JavaScript</option>
                  <option value="java">Java</option>
                  <option value="cpp">C++</option>
                </select>
                <textarea placeholder="Test stdin (optional)" value={sandboxForm.stdin} onChange={event => setSandboxForm({ ...sandboxForm, stdin: event.target.value })} />
                <input placeholder="Expected stdout (optional)" value={sandboxForm.expected_stdout} onChange={event => setSandboxForm({ ...sandboxForm, expected_stdout: event.target.value })} />
                <button className="primary-button">Run sandbox</button>
                {sandboxResult && <div className={sandboxResult.passed ? 'sandbox-success' : 'sandbox-failure'}>
                  {sandboxResult.passed ? 'All tests passed' : 'Test failed'}
                  {sandboxResult.tests?.map((test, index) => <small key={index}>Test {index + 1}: {test.passed ? 'passed' : test.stderr || 'failed'}{test.stdout ? ` ┬╖ ${test.stdout}` : ''}</small>)}
                </div>}
              </form>
            </>}
          </>}

          {/* Leaderboard */}
          {page === 'Leaderboard' && <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
              {hackathons.length > 0 && <select style={{ margin: 0 }} value={leaderboardHackathonId} onChange={event => { setLeaderboardHackathonId(event.target.value); void loadLeaderboard(event.target.value) }}>
                <option value="">Select a hackathon</option>
                {hackathons.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>}
              {leaderboardHackathonId && (
                <div className="export-group">
                  <span className="live-badge"><span className="live-dot"></span> Live Sync Active</span>
                  <a className="btn-export" href={`/api/exports/${leaderboardHackathonId}.csv`} download>📥 Export CSV</a>
                  <a className="btn-export btn-export-primary" href={`/api/exports/${leaderboardHackathonId}/report.html`} target="_blank" rel="noreferrer">📄 Printable Report (PDF)</a>
                </div>
              )}
            </div>
            {leaderboard.length
              ? <section className="card"><h2>{hackathons.find(item => item.id === leaderboardHackathonId)?.name ?? 'Leaderboard'}</h2>
                {leaderboard.map(item => <div className="hackathon-row" key={`${item.rank}-${item.project}`}>
                  <div><h2>#{item.rank} · {item.project}</h2><p>{item.team} · {item.status}</p><small>Risk: {item.risk !== null && item.risk !== undefined ? `${item.risk}%` : 'Not analyzed'}</small></div>
                  <strong>{item.score.toFixed(1)}</strong>
                </div>)}
              </section>
              : <EmptyState label="evaluated submissions" />}
          </>}

          {/* Analytics */}
          {page === 'Analytics' && (
            analytics
              ? <section className="analytics-grid">
                <article className="card analytics-card"><span>Total participants</span><strong>{analytics.total_participants ?? analytics.users ?? 0}</strong><small>Registered users in your workspace</small></article>
                <article className="card analytics-card"><span>Total teams</span><strong>{analytics.total_teams ?? analytics.teams ?? 0}</strong><small>Teams created for your events</small></article>
                <article className="card analytics-card"><span>Submissions</span><strong>{analytics.total_submissions ?? analytics.submissions ?? 0}</strong><small>Projects received</small></article>
                <article className="card analytics-card"><span>Average score</span><strong>{analytics.average_score ?? 0}</strong><small>Across evaluated projects</small></article>
                <article className="card analytics-card"><span>Evaluation progress</span><strong>{analytics.evaluation_progress ?? 0}%</strong><small>{analytics.pending_count ?? analytics.flagged_projects ?? analytics.flagged_submissions ?? 0} requiring attention</small></article>
                <article className="card analytics-card"><span>Audit events</span><strong>{analytics.audit_events ?? analytics.evaluated_projects ?? 0}</strong><small>Recorded review activity</small></article>
              </section>
              : <EmptyState label="analytics" />
          )}

          {/* Settings */}
          {page === 'Settings' && (
            <section className="card settings-card">
              <div className="settings-heading">
                <div>
                  <span className="eyebrow">WORKSPACE PREFERENCES</span>
                  <h2>Settings</h2>
                  <p>Control how this dashboard behaves on this device.</p>
                </div>
                <span className="settings-avatar">{session.name[0]}</span>
              </div>
              <label className="setting-row">
                <span><b>Compact dashboard</b><small>Reduce spacing in lists and cards.</small></span>
                <input type="checkbox" checked={compactMode} onChange={event => updateCompactMode(event.target.checked)} />
              </label>
              <label className="setting-row">
                <span><b>Email updates</b><small>Keep notification preferences ready for future workspace alerts.</small></span>
                <input type="checkbox" checked={emailUpdates} onChange={event => updateEmailUpdates(event.target.checked)} />
              </label>
              <div className="setting-row">
                <span><b>Signed in as</b><small>{session.name} ┬╖ {session.role}</small></span>
                <button className="secondary-button" onClick={() => void signOut()}>Sign out</button>
              </div>
              <div className="setting-row" style={{ cursor: 'default' }}>
                <span><b>Legal</b><small>Review platform policies</small></span>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <button className="secondary-button" onClick={() => setView('privacy')}>Privacy Policy</button>
                  <button className="secondary-button" onClick={() => setView('terms')}>Terms</button>
                </div>
              </div>
            </section>
          )}

          {/* Create hackathon modal */}
          {showCreate && <div className="modal-backdrop"><form className="modal-card" onSubmit={createHackathon}>
            <button type="button" className="modal-close" onClick={() => setShowCreate(false)}>x</button>
            <span className="eyebrow">HOST CONSOLE</span>
            <h2>Create hackathon</h2>
            <p>Set up the event details participants will see.</p>
            <input required placeholder="Hackathon name" value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} />
            <textarea required placeholder="Description" value={form.description} onChange={event => setForm({ ...form, description: event.target.value })} />
            <label>Registration deadline<input required type="datetime-local" value={form.registration_deadline} onChange={event => setForm({ ...form, registration_deadline: event.target.value })} /></label>
            <div className="modal-grid">
              <label>Starts<input required type="datetime-local" value={form.start_date} onChange={event => setForm({ ...form, start_date: event.target.value })} /></label>
              <label>Ends<input required type="datetime-local" value={form.end_date} onChange={event => setForm({ ...form, end_date: event.target.value })} /></label>
            </div>
            <button className="primary-button">Publish hackathon</button>
          </form></div>}

          {/* Submit project modal */}
          {showSubmit && <div className="modal-backdrop"><form className="modal-card" onSubmit={createSubmission}>
            <button type="button" className="modal-close" onClick={() => setShowSubmit(false)}>x</button>
            <span className="eyebrow">PARTICIPANT HUB</span>
            <h2>Submit your project</h2>
            <select required value={submissionForm.hackathon_id} onChange={event => setSubmissionForm({ ...submissionForm, hackathon_id: event.target.value, team_id: '' })}><option value="">Hackathon</option>{hackathons.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
            <select required value={submissionForm.team_id} onChange={event => setSubmissionForm({ ...submissionForm, team_id: event.target.value })} disabled={!submissionForm.hackathon_id}><option value="">Team</option>{submissionTeams.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
            <input required placeholder="Project name" value={submissionForm.project_name} onChange={event => setSubmissionForm({ ...submissionForm, project_name: event.target.value })} />
            <textarea required minLength={30} placeholder="Project description" value={submissionForm.project_description} onChange={event => setSubmissionForm({ ...submissionForm, project_description: event.target.value })} />
            <textarea required placeholder="Problem statement" value={submissionForm.problem_statement} onChange={event => setSubmissionForm({ ...submissionForm, problem_statement: event.target.value })} />
            <textarea required placeholder="Solution" value={submissionForm.solution} onChange={event => setSubmissionForm({ ...submissionForm, solution: event.target.value })} />
            <input required placeholder="Technologies (comma separated)" value={submissionForm.technologies} onChange={event => setSubmissionForm({ ...submissionForm, technologies: event.target.value })} />
            <input required type="url" placeholder="GitHub URL" value={submissionForm.github_url} onChange={event => setSubmissionForm({ ...submissionForm, github_url: event.target.value })} />
            <label>Artifact upload<input type="file" accept=".pdf,.ppt,.pptx,video/mp4,video/webm,video/quicktime" onChange={uploadArtifact} disabled={uploading} /></label>
            {submissionForm.artifact_ids.length > 0 && <small>{submissionForm.artifact_ids.length} artifact uploaded</small>}
            <button className="primary-button">Submit project</button>
          </form></div>}

          {/* AI & Plagiarism Evaluation modal */}
          {evalModalData && (
            <div className="eval-report-modal" onClick={() => setEvalModalData(null)}>
              <div className="eval-report-content" onClick={e => e.stopPropagation()}>
                <div className="eval-header">
                  <div>
                    <span className="eyebrow">AI & PLAGIARISM REPORT</span>
                    <h2 style={{ fontSize: '18px', marginTop: '4px' }}>{evalModalData.submission.project_name}</h2>
                    <p style={{ color: '#6b7280', fontSize: '13px' }}>Team: {evalModalData.submission.team_name}</p>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <span className="grade-pill">{evalModalData.data.evaluation?.code_quality_grade ?? 'B+'}</span>
                    <div style={{ fontSize: '12px', fontWeight: 'bold', marginTop: '4px' }}>
                      Score: {evalModalData.data.evaluation?.overall_score ?? 'Pending'} / 100
                    </div>
                  </div>
                </div>

                <div style={{ marginBottom: '18px', padding: '12px', background: '#f9fafb', borderRadius: '8px', border: '1px solid #e5e7eb' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ fontSize: '13px' }}>Plagiarism & Duplication Verdict:</strong>
                    <span style={{
                      fontWeight: 'bold',
                      fontSize: '12px',
                      color: evalModalData.data.fraud_report?.risk_level === 'HIGH' ? '#dc2626' : evalModalData.data.fraud_report?.risk_level === 'MEDIUM' ? '#d97706' : '#16a34a',
                    }}>
                      {evalModalData.data.fraud_report?.verdict ?? evalModalData.data.fraud_report?.risk_level ?? 'Clear'}
                    </span>
                  </div>
                  {evalModalData.data.fraud_report?.cross_submission_matches && evalModalData.data.fraud_report.cross_submission_matches.length > 0 && (
                    <div style={{ marginTop: '10px' }}>
                      <span style={{ fontSize: '11px', fontWeight: 'bold', color: '#b91c1c' }}>CROSS-SUBMISSION MATCHES FOUND:</span>
                      {evalModalData.data.fraud_report.cross_submission_matches.map((m: any, idx: number) => (
                        <div key={idx} className="match-item">
                          <strong>{m.team_name} ({m.project_name})</strong>: {m.matched_reason} (Similarity: {m.similarity_pct}%)
                        </div>
                      ))}
                    </div>
                  )}
                  {evalModalData.data.fraud_report?.reasons && (
                    <ul style={{ margin: '8px 0 0 16px', padding: 0, fontSize: '11px', color: '#6b7280' }}>
                      {evalModalData.data.fraud_report.reasons.map((r: string, idx: number) => <li key={idx}>{r}</li>)}
                    </ul>
                  )}
                </div>

                {evalModalData.data.evaluation?.criteria && (
                  <div style={{ marginBottom: '16px' }}>
                    <strong style={{ fontSize: '13px', display: 'block', marginBottom: '8px' }}>Rubric Breakdown</strong>
                    {evalModalData.data.evaluation.criteria.map((c: any, i: number) => (
                      <div key={i} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', padding: '6px 0', borderBottom: '1px solid #f3f4f6' }}>
                        <span><b>{c.criterion}</b> ({c.weight}% weight)</span>
                        <span style={{ fontWeight: 'bold', color: '#2563eb' }}>{c.score}/100</span>
                      </div>
                    ))}
                  </div>
                )}

                {evalModalData.data.evaluation?.strengths && (
                  <div style={{ marginBottom: '14px', fontSize: '12px' }}>
                    <strong style={{ color: '#16a34a' }}>Key Strengths:</strong>
                    <ul style={{ margin: '4px 0 0 16px', padding: 0 }}>
                      {evalModalData.data.evaluation.strengths.map((s: string, idx: number) => <li key={idx}>{s}</li>)}
                    </ul>
                  </div>
                )}

                {evalModalData.data.evaluation?.actionable_suggestions && (
                  <div style={{ marginBottom: '14px', fontSize: '12px' }}>
                    <strong style={{ color: '#4f46e5' }}>Actionable Suggestions for Students:</strong>
                    <ul style={{ margin: '4px 0 0 16px', padding: 0 }}>
                      {evalModalData.data.evaluation.actionable_suggestions.map((s: string, idx: number) => <li key={idx}>{s}</li>)}
                    </ul>
                  </div>
                )}

                <div style={{ textAlign: 'right', marginTop: '16px' }}>
                  <button className="primary-button" onClick={() => setEvalModalData(null)}>Close</button>
                </div>
              </div>
            </div>
          )}

          {/* Create team modal */}
          {showTeam && <div className="modal-backdrop"><form className="modal-card" onSubmit={createTeam}>
            <button type="button" className="modal-close" onClick={() => setShowTeam(false)}>x</button>
            <span className="eyebrow">PARTICIPANT HUB</span>
            <h2>Create a team</h2>
            <select required value={teamForm.hackathon_id} onChange={event => setTeamForm({ ...teamForm, hackathon_id: event.target.value })}><option value="">Hackathon</option>{hackathons.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
            <input required minLength={3} placeholder="Team name" value={teamForm.name} onChange={event => setTeamForm({ ...teamForm, name: event.target.value })} />
            <textarea required minLength={5} placeholder="Team description" value={teamForm.description} onChange={event => setTeamForm({ ...teamForm, description: event.target.value })} />
            <button className="primary-button">Create team</button>
          </form></div>}
        </div>
      </main>
    </div>
  )
}

export default App
