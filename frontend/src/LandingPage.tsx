import { useEffect, useState, type ReactNode } from 'react'
import './landing.css'

type IconName = 'sparkles' | 'users' | 'chart' | 'shield' | 'code' | 'trophy' | 'arrow' | 'check' | 'menu' | 'close'

const iconShapes: Record<IconName, ReactNode> = {
  sparkles: <><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Z" /><path d="m19 14 .9 2.1L22 17l-2.1.9L19 20l-.9-2.1L16 17l2.1-.9L19 14ZM5 3l.7 1.3L7 5l-1.3.7L5 7l-.7-1.3L3 5l1.3-.7L5 3Z" /></>,
  users: <><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="10" cy="7" r="4" /><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" /></>,
  chart: <><path d="M3 3v18h18" /><path d="m19 9-5 5-4-4-5 5" /><path d="M15 9h4v4" /></>,
  shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" /><path d="m9 12 2 2 4-4" /></>,
  code: <><path d="m8 17-5-5 5-5M16 7l5 5-5 5M14 4l-4 16" /></>,
  trophy: <><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4ZM7 7H4v2a4 4 0 0 0 4 4M17 7h3v2a4 4 0 0 1-4 4" /></>,
  arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
  check: <path d="m5 12 4 4L19 6" />,
  menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
  close: <><path d="m18 6-12 12M6 6l12 12" /></>,
}

const Icon = ({ name, size = 22 }: { name: IconName; size?: number }) => (
  <svg aria-hidden="true" focusable="false" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    {iconShapes[name]}
  </svg>
)

const highlights: { icon: IconName; title: string; description: string }[] = [
  { icon: 'sparkles', title: 'Smart evaluation', description: 'AI-assisted scoring helps judges review projects with clarity and consistency.' },
  { icon: 'users', title: 'Team collaboration', description: 'Bring participants together to form teams and build something meaningful.' },
  { icon: 'chart', title: 'Live leaderboard', description: 'Follow project progress and rankings as evaluations are completed.' },
  { icon: 'shield', title: 'Secure and reliable', description: 'Role-based access keeps organizer, judge, and student workspaces separate.' },
]

const steps = [
  'Organizer creates a hackathon',
  'Students register and form teams',
  'Teams build and submit projects',
  'Judges review assigned submissions',
  'AI assists with structured evaluation',
  'Results appear on the leaderboard',
]

const features: { icon: IconName; title: string; description: string }[] = [
  { icon: 'chart', title: 'Hackathon management', description: 'Set up events, dates, rules, and registration.' },
  { icon: 'users', title: 'Team registration', description: 'Create teams and manage participant access.' },
  { icon: 'code', title: 'Project submissions', description: 'Collect project details, links, and code artifacts.' },
  { icon: 'sparkles', title: 'AI-assisted evaluation', description: 'Give judges useful, explainable evaluation support.' },
  { icon: 'check', title: 'Judge management', description: 'Assign judges and keep reviews scoped to events.' },
  { icon: 'trophy', title: 'Automated leaderboard', description: 'Present results in a clear, timely ranking.' },
  { icon: 'chart', title: 'Analytics and reports', description: 'Review participation, submissions, and outcomes.' },
]

const questions = [
  {
    question: 'What is HackEval AI?',
    answer: 'HackEval AI is a platform for organizing hackathons, collecting project submissions, coordinating judges, and presenting evaluation results.',
  },
  {
    question: 'Who can use the platform?',
    answer: 'Students, Host Admins, Judges, and Super Admins each have a dedicated portal with permissions suited to their role.',
  },
  {
    question: 'How does AI help evaluate projects?',
    answer: 'AI provides structured evaluation assistance. Judges remain responsible for reviewing submissions and making final scoring decisions.',
  },
  {
    question: 'Can judges access every hackathon?',
    answer: 'No. Judge access is limited to the hackathons and submissions assigned to them.',
  },
]

export const LandingPage = () => {
  const [menuOpen, setMenuOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const updateScrollState = () => setScrolled(window.scrollY > 8)
    updateScrollState()
    window.addEventListener('scroll', updateScrollState, { passive: true })
    return () => window.removeEventListener('scroll', updateScrollState)
  }, [])

  return (
    <div className="landing-page">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className={`landing-header${scrolled ? ' is-scrolled' : ''}`}>
        <div className="landing-nav-wrap">
          <a className="landing-brand" href="/" aria-label="HackEval AI home">
            <span className="landing-brand-mark">H</span>
            <span>HackEval <b>AI</b></span>
          </a>
          <button
            type="button"
            className="landing-menu-toggle"
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={menuOpen}
            aria-controls="landing-navigation"
            onClick={() => setMenuOpen(open => !open)}
          >
            <Icon name={menuOpen ? 'close' : 'menu'} />
          </button>
          <nav id="landing-navigation" className={`landing-navigation${menuOpen ? ' is-open' : ''}`} aria-label="Main navigation">
            <a href="/" onClick={() => setMenuOpen(false)}>Home</a>
            <a href="#about" onClick={() => setMenuOpen(false)}>About</a>
            <a href="#features" onClick={() => setMenuOpen(false)}>Features</a>
            <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
            <a href="#leaderboard" onClick={() => setMenuOpen(false)}>Leaderboard</a>
            <a href="#faq" onClick={() => setMenuOpen(false)}>FAQ</a>
            <details className="landing-portals">
              <summary>Portals</summary>
              <div className="landing-portals-menu">
                <a href="/student/login" onClick={() => setMenuOpen(false)}>Student</a>
                <a href="/host/login" onClick={() => setMenuOpen(false)}>Host Admin</a>
                <a href="/judge/login" onClick={() => setMenuOpen(false)}>Judge</a>
                <a href="/admin/login" onClick={() => setMenuOpen(false)}>Super Admin</a>
              </div>
            </details>
            <a className="landing-nav-login" href="/login">Log in</a>
          </nav>
        </div>
      </header>

      <main id="main-content">
        <section className="landing-hero">
          <div className="landing-container hero-layout">
            <div className="hero-copy">
              <span className="hero-badge"><span /> India's Smartest Hackathon Platform</span>
              <h1>HackEval <span>AI</span></h1>
              <p className="hero-tagline">Run hackathons. Score submissions fairly and efficiently.</p>
              <p className="hero-description">
                A modern platform for hackathon organizers, judges, and participants—with AI-assisted evaluation and live leaderboards.
              </p>
              <div className="hero-actions">
                <a className="button-primary" href="/login">Get started <Icon name="arrow" size={18} /></a>
                <a className="button-secondary" href="#about">Learn more</a>
              </div>
              <div className="hero-note"><Icon name="shield" size={16} /> Built for clear, role-based collaboration</div>
            </div>

            <div className="hero-visual" aria-label="Illustration of a laptop showing code and an award" role="img">
              <div className="visual-glow" />
              <div className="visual-orbit orbit-one" />
              <div className="visual-orbit orbit-two" />
              <div className="visual-spark spark-one">✦</div>
              <div className="visual-spark spark-two">✧</div>
              <div className="laptop">
                <div className="laptop-screen">
                  <div className="screen-topbar">
                    <span className="window-dots"><i /><i /><i /></span>
                    <span>HackEval Studio</span>
                    <span className="screen-status"><i /> Live</span>
                  </div>
                  <div className="screen-content">
                    <div className="code-heading"><span>submission.py</span><span>···</span></div>
                    <div className="code-editor" aria-hidden="true">
                      <span className="line-number">01</span><code><b>from</b> hackeval <b>import</b> evaluate</code>
                      <span className="line-number">02</span><code />
                      <span className="line-number">03</span><code>project = <em>"great_ideas"</em></code>
                      <span className="line-number">04</span><code>score = evaluate(project)</code>
                      <span className="line-number">05</span><code><b>print</b>(score.feedback)</code>
                    </div>
                    <div className="editor-footer"><span><i /> All checks passed</span><span>Python 3.12</span></div>
                  </div>
                </div>
                <div className="laptop-base"><span /></div>
              </div>
              <div className="trophy-float">
                <span className="trophy-icon"><Icon name="trophy" size={22} /></span>
                <span><b>Great work, team!</b><small>Evaluation complete</small></span>
                <Icon name="check" size={18} />
              </div>
              <div className="visual-caption"><span className="caption-dot" /> One workspace. Better hackathons.</div>
            </div>
          </div>
        </section>

        <section className="highlights-section" aria-label="Platform highlights">
          <div className="landing-container highlights-grid">
            {highlights.map(item => (
              <article className="highlight-item" key={item.title}>
                <span className="highlight-icon"><Icon name={item.icon} /></span>
                <div><h2>{item.title}</h2><p>{item.description}</p></div>
              </article>
            ))}
          </div>
        </section>

        <section className="landing-section about-section" id="about">
          <div className="landing-container about-layout">
            <div>
              <span className="section-eyebrow">ABOUT HACKEVAL AI</span>
              <h2>Make room for ideas.<br /><span>We’ll help with the rest.</span></h2>
            </div>
            <div className="about-copy">
              <p>
                Great hackathons bring people together to solve meaningful problems. HackEval AI gives organizers one clear place to run events, helps judges review work consistently, and gives participants a fair way to share what they built.
              </p>
              <p>
                From registration to results, the workflow stays organized—so teams can focus on creating, not chasing updates.
              </p>
              <a className="text-link" href="#how-it-works">See how it works <Icon name="arrow" size={17} /></a>
            </div>
          </div>
        </section>

        <section className="landing-section workflow-section" id="how-it-works">
          <div className="landing-container">
            <div className="section-heading">
              <span className="section-eyebrow">A CLEAR PATH FROM IDEA TO AWARD</span>
              <h2>How it works</h2>
              <p>Every role knows what to do next, from the first registration to the final result.</p>
            </div>
            <ol className="workflow-grid">
              {steps.map((step, index) => (
                <li className="workflow-step" key={step}>
                  <span className="step-number">{String(index + 1).padStart(2, '0')}</span>
                  <span className="step-connector" aria-hidden="true" />
                  <h3>{step}</h3>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="landing-section features-section" id="features">
          <div className="landing-container">
            <div className="section-heading">
              <span className="section-eyebrow">TOOLS FOR THE WHOLE JOURNEY</span>
              <h2>Everything your hackathon needs</h2>
              <p>Purpose-built tools that keep events organized, reviews focused, and outcomes easy to share.</p>
            </div>
            <div className="features-grid">
              {features.map(item => (
                <article className="feature-card" key={item.title}>
                  <span className="feature-icon"><Icon name={item.icon} size={21} /></span>
                  <h3>{item.title}</h3>
                  <p>{item.description}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="leaderboard-section" id="leaderboard">
          <div className="landing-container leaderboard-layout">
            <div className="leaderboard-copy">
              <span className="section-eyebrow">RESULTS, MADE CLEAR</span>
              <h2>Good work deserves to be seen.</h2>
              <p>Keep participants up to date with a leaderboard that reflects completed evaluations and gives everyone a clear view of progress.</p>
              <a className="text-link" href="#how-it-works">Explore the workflow <Icon name="arrow" size={17} /></a>
            </div>
            <div className="leaderboard-preview" aria-label="Preview of a hackathon leaderboard">
              <div className="preview-header"><span className="preview-title"><Icon name="chart" size={17} /> Live leaderboard</span><span className="preview-live"><i /> Updates as judges score</span></div>
              <div className="preview-columns"><span>RANK</span><span>TEAM / PROJECT</span><span>STATUS</span></div>
              <div className="preview-empty">
                <span className="preview-empty-icon"><Icon name="trophy" size={22} /></span>
                <b>Your event, your results</b>
                <span>Rankings appear here as submissions are evaluated.</span>
              </div>
              <div className="preview-footer"><span><Icon name="shield" size={15} /> Only assigned judges can score submissions</span></div>
            </div>
          </div>
        </section>

        <section className="landing-section faq-section" id="faq">
          <div className="landing-container faq-layout">
            <div className="faq-intro">
              <span className="section-eyebrow">QUESTIONS, ANSWERED</span>
              <h2>Frequently asked questions</h2>
              <p>Need more help? <a href="mailto:support@hackeval.ai">Contact our team</a>.</p>
            </div>
            <div className="faq-list">
              {questions.map(item => (
                <details className="faq-item" key={item.question}>
                  <summary>{item.question}<span aria-hidden="true">+</span></summary>
                  <p>{item.answer}</p>
                </details>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-container footer-top">
          <div className="footer-brand-block">
            <a className="landing-brand" href="/" aria-label="HackEval AI home">
              <span className="landing-brand-mark">H</span><span>HackEval <b>AI</b></span>
            </a>
            <p>Thoughtful tools for better hackathons.</p>
          </div>
          <nav className="footer-links" aria-label="Footer navigation">
            <a href="#about">About</a><a href="#features">Features</a><a href="#how-it-works">How it works</a><a href="#faq">FAQ</a><a href="/login">Log in</a>
            <a href="/host/login">Host Admin portal</a><a href="/judge/login">Judge portal</a><a href="/admin/login">Super Admin portal</a>
          </nav>
        </div>
        <div className="landing-container footer-bottom">
          <span>© {new Date().getFullYear()} HackEval AI. All rights reserved.</span>
          <span>Built for ideas that move us forward.</span>
        </div>
      </footer>
    </div>
  )
}

const roles = [
  { name: 'Student', description: 'Join hackathons, build with a team, and submit your project.', href: '/student/login', icon: 'users' as const },
  { name: 'Host Admin', description: 'Create events, manage registrations, and coordinate judges.', href: '/host/login', icon: 'chart' as const },
  { name: 'Judge', description: 'Review assigned submissions and share structured feedback.', href: '/judge/login', icon: 'check' as const },
]

export const RoleSelectionPage = () => (
  <main className="role-select-page">
    <header className="role-select-header">
      <a className="landing-brand" href="/" aria-label="HackEval AI home">
        <span className="landing-brand-mark">H</span><span>HackEval <b>AI</b></span>
      </a>
      <a className="role-back-link" href="/">Back to home</a>
    </header>
    <section className="role-select-content" aria-labelledby="role-select-heading">
      <span className="section-eyebrow">WELCOME TO HACKEVAL AI</span>
      <h1 id="role-select-heading">Choose your workspace</h1>
      <p className="role-select-intro">Select your role to continue to its secure sign-in page.</p>
      <div className="role-choice-grid">
        {roles.map(role => (
          <article className="role-choice-card" key={role.name}>
            <span className="role-choice-icon"><Icon name={role.icon} /></span>
            <h2>{role.name}</h2>
            <p>{role.description}</p>
            <a href={role.href}>Continue as {role.name}<Icon name="arrow" size={17} /></a>
          </article>
        ))}
      </div>
      <p className="role-security-note"><Icon name="shield" size={17} /> Access is verified by your account and the server, not by this selection.</p>
      <div className="role-admin-access">
        <span>Platform administrator?</span>
        <a href="/admin/login">Go to the separate Super Admin sign-in <Icon name="arrow" size={17} /></a>
      </div>
    </section>
  </main>
)
