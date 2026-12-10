"""Self-contained responsive HTML homepage for the NIGHT WATCH backend."""

HOMEPAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>NIGHT WATCH — Stateful Real-Time Banking Fraud Decision Engine</title>
  <style>
    :root {
      --bg-navy: #070d1a;
      --bg-surface: #0d172b;
      --bg-card: #111e36;
      --bg-card-hover: #152543;
      --border-subtle: rgba(56, 189, 248, 0.16);
      --border-strong: rgba(56, 189, 248, 0.38);
      --text-primary: #f1f5f9;
      --text-secondary: #cbd5e1;
      --text-muted: #94a3b8;
      --accent-blue: #3b82f6;
      --accent-cyan: #22d3ee;
      --accent-emerald: #34d399;
      --accent-amber: #fbbf24;
      --accent-rose: #fb7185;
      --shadow-glow: 0 0 60px rgba(34, 211, 238, 0.12);
      --radius-lg: 16px;
      --radius-md: 12px;
      --radius-sm: 8px;
    }

    *,
    *::before,
    *::after {
      box-sizing: border-box;
    }

    html {
      scroll-behavior: smooth;
    }

    body {
      margin: 0;
      min-height: 100vh;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: var(--text-primary);
      background-color: var(--bg-navy);
      background-image:
        radial-gradient(ellipse 80% 50% at 50% -10%, rgba(34, 211, 238, 0.14), transparent 70%),
        radial-gradient(ellipse 60% 40% at 85% 20%, rgba(59, 130, 246, 0.12), transparent 65%);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }

    a {
      color: inherit;
      text-decoration: none;
    }

    .container {
      width: 100%;
      max-width: 1120px;
      margin: 0 auto;
      padding: 0 24px;
    }

    /* Header Navigation */
    .site-header {
      position: sticky;
      top: 0;
      z-index: 10;
      backdrop-filter: blur(12px);
      background: rgba(7, 13, 26, 0.85);
      border-bottom: 1px solid var(--border-subtle);
    }

    .nav-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      min-height: 68px;
      flex-wrap: wrap;
      padding: 10px 0;
    }

    .brand {
      display: inline-flex;
      align-items: center;
      gap: 12px;
      font-weight: 700;
      letter-spacing: 0.06em;
      font-size: 1rem;
      color: var(--text-primary);
    }

    .brand-mark {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 34px;
      height: 34px;
      border-radius: var(--radius-sm);
      background: linear-gradient(135deg, rgba(34, 211, 238, 0.22), rgba(59, 130, 246, 0.3));
      border: 1px solid var(--border-strong);
      color: var(--accent-cyan);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.85rem;
      font-weight: 800;
    }

    .nav-links {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .nav-link {
      padding: 8px 14px;
      border-radius: var(--radius-sm);
      font-size: 0.9rem;
      font-weight: 500;
      color: var(--text-secondary);
      border: 1px solid transparent;
      transition: background-color 0.18s ease, border-color 0.18s ease, color 0.18s ease;
    }

    .nav-link:hover,
    .nav-link:focus-visible {
      color: var(--text-primary);
      background: rgba(56, 189, 248, 0.09);
      border-color: var(--border-subtle);
      outline: none;
    }

    /* Hero Section */
    .hero {
      padding: 68px 0 48px;
    }

    .hero-grid {
      display: grid;
      grid-template-columns: 1.25fr 0.95fr;
      gap: 32px;
      align-items: center;
    }

    .eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 14px;
      border-radius: 999px;
      background: rgba(34, 211, 238, 0.1);
      border: 1px solid var(--border-strong);
      color: var(--accent-cyan);
      font-size: 0.8rem;
      font-weight: 600;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      margin-bottom: 18px;
    }

    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--accent-emerald);
      box-shadow: 0 0 10px var(--accent-emerald);
    }

    h1 {
      margin: 0 0 10px;
      font-size: clamp(2.25rem, 4.5vw, 3.35rem);
      line-height: 1.1;
      letter-spacing: -0.02em;
      font-weight: 800;
      background: linear-gradient(120deg, #ffffff 30%, #7dd3fc 75%, #22d3ee 100%);
      -webkit-background-clip: text;
      background-clip: text;
      color: transparent;
    }

    .subtitle {
      margin: 0 0 18px;
      font-size: clamp(1.1rem, 2vw, 1.35rem);
      font-weight: 600;
      color: #bae6fd;
    }

    .hero-lead {
      margin: 0 0 14px;
      font-size: 1.06rem;
      font-weight: 600;
      color: var(--text-primary);
    }

    .hero-body {
      margin: 0 0 28px;
      color: var(--text-secondary);
      max-width: 60ch;
    }

    .cta-group {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }

    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 12px 20px;
      border-radius: var(--radius-sm);
      font-size: 0.94rem;
      font-weight: 600;
      border: 1px solid var(--border-subtle);
      transition: transform 0.16s ease, box-shadow 0.16s ease, background-color 0.16s ease, border-color 0.16s ease;
    }

    .btn:focus-visible {
      outline: 2px solid var(--accent-cyan);
      outline-offset: 2px;
    }

    .btn-primary {
      background: linear-gradient(135deg, var(--accent-blue), #0891b2);
      color: #ffffff;
      border-color: rgba(34, 211, 238, 0.5);
      box-shadow: 0 8px 24px rgba(14, 165, 233, 0.24);
    }

    .btn-primary:hover {
      transform: translateY(-1px);
      box-shadow: 0 12px 28px rgba(34, 211, 238, 0.32);
    }

    .btn-secondary {
      background: var(--bg-card);
      color: var(--text-primary);
      border-color: var(--border-strong);
    }

    .btn-secondary:hover {
      background: var(--bg-card-hover);
      transform: translateY(-1px);
    }

    /* Pipeline Decision Card */
    .telemetry-card {
      background: linear-gradient(180deg, rgba(17, 30, 54, 0.95), rgba(13, 23, 43, 0.98));
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-lg);
      padding: 24px;
      box-shadow: var(--shadow-glow);
    }

    .telemetry-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border-subtle);
      font-size: 0.85rem;
      color: var(--text-muted);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }

    .pill-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 18px;
    }

    .decision-pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 700;
      letter-spacing: 0.04em;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }

    .pill-approve {
      color: var(--accent-emerald);
      background: rgba(52, 211, 153, 0.12);
      border: 1px solid rgba(52, 211, 153, 0.35);
    }

    .pill-hold {
      color: var(--accent-amber);
      background: rgba(251, 191, 36, 0.12);
      border: 1px solid rgba(251, 191, 36, 0.35);
    }

    .pill-decline {
      color: var(--accent-rose);
      background: rgba(251, 113, 133, 0.12);
      border: 1px solid rgba(251, 113, 133, 0.35);
    }

    .endpoint-list {
      display: grid;
      gap: 10px;
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .endpoint-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 12px;
      border-radius: var(--radius-sm);
      background: rgba(7, 13, 26, 0.65);
      border: 1px solid var(--border-subtle);
      font-size: 0.86rem;
    }

    .method-badge {
      display: inline-block;
      min-width: 48px;
      text-align: center;
      padding: 2px 8px;
      border-radius: 6px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.75rem;
      font-weight: 700;
      color: var(--accent-cyan);
      background: rgba(34, 211, 238, 0.12);
    }

    .method-post {
      color: #93c5fd;
      background: rgba(59, 130, 246, 0.18);
    }

    .route-path {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      color: var(--text-primary);
      font-weight: 600;
    }

    .route-note {
      color: var(--text-muted);
      font-size: 0.82rem;
    }

    /* Sections */
    .section {
      padding: 36px 0;
    }

    .section-header {
      margin-bottom: 24px;
    }

    .section-title {
      margin: 0 0 6px;
      font-size: 1.5rem;
      font-weight: 700;
      color: var(--text-primary);
    }

    .section-desc {
      margin: 0;
      color: var(--text-muted);
      font-size: 0.96rem;
    }

    .cards-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
    }

    .card {
      background: var(--bg-card);
      border: 1px solid var(--border-subtle);
      border-radius: var(--radius-md);
      padding: 20px;
      transition: transform 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
    }

    .card:hover {
      transform: translateY(-2px);
      background: var(--bg-card-hover);
      border-color: var(--border-strong);
    }

    .card-index {
      display: inline-block;
      margin-bottom: 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.78rem;
      font-weight: 700;
      color: var(--accent-cyan);
      background: rgba(34, 211, 238, 0.1);
      padding: 3px 8px;
      border-radius: 6px;
    }

    .card h3 {
      margin: 0 0 8px;
      font-size: 1rem;
      font-weight: 700;
      color: var(--text-primary);
    }

    .card p {
      margin: 0;
      font-size: 0.88rem;
      color: var(--text-secondary);
    }

    /* Tech Stack */
    .stack-panel {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }

    .stack-chip {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 10px 16px;
      border-radius: var(--radius-sm);
      background: var(--bg-surface);
      border: 1px solid var(--border-subtle);
      color: var(--text-primary);
      font-weight: 600;
      font-size: 0.92rem;
    }

    .stack-chip::before {
      content: "";
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--accent-cyan);
    }

    /* Footer */
    .site-footer {
      margin-top: 32px;
      border-top: 1px solid var(--border-subtle);
      background: rgba(7, 13, 26, 0.9);
      padding: 28px 0 36px;
    }

    .footer-inner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
    }

    .footer-title {
      margin: 0;
      font-weight: 600;
      color: var(--text-primary);
      font-size: 0.95rem;
    }

    .footer-subtitle {
      margin: 4px 0 0;
      color: var(--text-muted);
      font-size: 0.88rem;
    }

    /* Responsive Breakpoints */
    @media (max-width: 980px) {
      .hero-grid {
        grid-template-columns: 1fr;
      }
      .cards-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }

    @media (max-width: 600px) {
      .hero {
        padding: 44px 0 32px;
      }
      .cards-grid {
        grid-template-columns: 1fr;
      }
      .btn {
        width: 100%;
      }
    }
  </style>
</head>
<body>
  <header class="site-header">
    <div class="container nav-bar">
      <a class="brand" href="/">
        <span class="brand-mark">NW</span>
        <span>NIGHT WATCH</span>
      </a>
      <nav class="nav-links" aria-label="Primary navigation">
        <a class="nav-link" href="/docs">API Documentation</a>
        <a class="nav-link" href="/health">Health Check</a>
        <a class="nav-link" href="/openapi.json">OpenAPI Schema</a>
      </nav>
    </div>
  </header>

  <main>
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <div class="eyebrow">
            <span class="status-dot" aria-hidden="true"></span>
            <span>Real-Time Fraud Engine &middot; Mission 01</span>
          </div>
          <h1>NIGHT WATCH</h1>
          <p class="subtitle">A Stateful, Real-Time Banking Fraud Decision Engine</p>
          <p class="hero-lead">
            Intelligent event processing. Deterministic fraud decisions. Reliable banking state.
          </p>
          <p class="hero-body">
            NIGHT WATCH processes banking and security events across isolated simulated nights,
            compiles and evaluates configurable natural-language fraud policies, enforces strict
            ledger invariants, and produces synchronous decisions including
            <strong>APPROVE</strong>, <strong>HOLD</strong>, and <strong>DECLINE</strong>.
          </p>
          <div class="cta-group">
            <a class="btn btn-primary" href="/docs">Explore API Documentation</a>
            <a class="btn btn-secondary" href="/health">Health Check</a>
            <a class="btn btn-secondary" href="/openapi.json">OpenAPI Schema</a>
          </div>
        </div>

        <aside class="telemetry-card" aria-label="Decision Engine Overview">
          <div class="telemetry-header">
            <span>POST /decide</span>
            <span>SYNCHRONOUS PIPELINE</span>
          </div>
          <div class="pill-row">
            <span class="decision-pill pill-approve">APPROVE</span>
            <span class="decision-pill pill-hold">HOLD</span>
            <span class="decision-pill pill-decline">DECLINE</span>
          </div>
          <ul class="endpoint-list">
            <li class="endpoint-item">
              <span><span class="method-badge">GET</span> <span class="route-path">/health</span></span>
              <span class="route-note">Service readiness probe</span>
            </li>
            <li class="endpoint-item">
              <span><span class="method-badge method-post">POST</span> <span class="route-path">/decide</span></span>
              <span class="route-note">15-type event decisioning</span>
            </li>
            <li class="endpoint-item">
              <span><span class="method-badge">GET</span> <span class="route-path">/docs</span></span>
              <span class="route-note">Interactive Swagger UI</span>
            </li>
            <li class="endpoint-item">
              <span><span class="method-badge">GET</span> <span class="route-path">/openapi.json</span></span>
              <span class="route-note">OpenAPI 3.1 contract</span>
            </li>
          </ul>
        </aside>
      </div>
    </section>

    <section class="section" aria-labelledby="capabilities-heading">
      <div class="container">
        <div class="section-header">
          <h2 class="section-title" id="capabilities-heading">Core Capabilities</h2>
          <p class="section-desc">
            Built to enforce bank policies accurately under out-of-order delivery, retries, and concurrent load.
          </p>
        </div>
        <div class="cards-grid">
          <article class="card">
            <span class="card-index">01</span>
            <h3>15 Supported Event Types</h3>
            <p>Full envelope and payload validation across session lifecycle, security, transfer, card, bill, credit, rule update, and verdict events.</p>
          </article>
          <article class="card">
            <span class="card-index">02</span>
            <h3>Natural-Language Rule Compiler</h3>
            <p>Deterministically compiles spoken English fraud rules into strict operator trees with live mid-night replacement support.</p>
          </article>
          <article class="card">
            <span class="card-index">03</span>
            <h3>Ordered Event Processing</h3>
            <p>Executes events strictly by sequence number using buffering and gap timeouts rather than network arrival order.</p>
          </article>
          <article class="card">
            <span class="card-index">04</span>
            <h3>Idempotent Request Handling</h3>
            <p>Replays exact original responses for duplicate deliveries and rejects conflicting payloads with PAYLOAD_MISMATCH.</p>
          </article>
          <article class="card">
            <span class="card-index">05</span>
            <h3>Independent Session Isolation</h3>
            <p>Maintains isolated state, locks, balances, rulesets, and history per session_id with zero cross-night leakage.</p>
          </article>
          <article class="card">
            <span class="card-index">06</span>
            <h3>Banking Ledger and Balance Management</h3>
            <p>Enforces integer balance invariants, incoming credits, immediate internal transfers, and insufficient-funds protection.</p>
          </article>
          <article class="card">
            <span class="card-index">07</span>
            <h3>Hold and Freeze Management</h3>
            <p>Reserves held funds within hourly Dhaka-clock analyst capacity and applies permanent per-night account freezes.</p>
          </article>
          <article class="card">
            <span class="card-index">08</span>
            <h3>Analyst Verdict Processing</h3>
            <p>Resolves open holds on FRAUD or LEGIT verdicts and tracks confirmed fraudulent payees across the night.</p>
          </article>
        </div>
      </div>
    </section>

    <section class="section" aria-labelledby="stack-heading">
      <div class="container">
        <div class="section-header">
          <h2 class="section-title" id="stack-heading">Technology Stack</h2>
          <p class="section-desc">Lightweight, deterministic Python backend architecture.</p>
        </div>
        <div class="stack-panel">
          <span class="stack-chip">Python</span>
          <span class="stack-chip">FastAPI</span>
          <span class="stack-chip">Pydantic</span>
          <span class="stack-chip">Uvicorn</span>
          <span class="stack-chip">Pytest</span>
        </div>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <div>
        <p class="footer-title">Built for BYTE CITY &mdash; RUET CSE Fest 2K27</p>
        <p class="footer-subtitle">An event-driven backend focused on correctness, reproducibility, and predictable behavior.</p>
      </div>
    </div>
  </footer>
</body>
</html>
"""


def render_homepage_html() -> str:
    """Return the static HTML string for the NIGHT WATCH homepage."""
    return HOMEPAGE_HTML
