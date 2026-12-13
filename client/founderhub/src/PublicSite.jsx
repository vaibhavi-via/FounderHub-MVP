import React, { useEffect, useMemo, useState } from 'react';
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Atom,
  Bike,
  BrainCircuit,
  Building2,
  Factory,
  HeartPulse,
  Lightbulb,
  Menu,
  Recycle,
  Shield,
  ShieldCheck,
  Sprout,
  X,
  Zap
} from 'lucide-react';
import { API } from './api';
import './public-site.css';

export const DOMAIN_CATALOG = [
  {
    id: 'agricultural-technology',
    name: 'Agricultural Technology',
    shortName: 'Agriculture',
    description: 'Smarter farming, irrigation, food technology and practical tools for growers.',
    image: '/domains/agricultural-technology.jpeg',
    Icon: Sprout
  },
  {
    id: 'computational-intelligence',
    name: 'Computational Intelligence',
    shortName: 'Computational Intelligence',
    description: 'AI, machine learning, computer vision, data science and IT innovation.',
    image: '/domains/computational-intelligence.jpeg',
    Icon: BrainCircuit
  },
  {
    id: 'defence-cyber-security',
    name: 'Defence and Cyber Security',
    shortName: 'Defence & Cyber Security',
    description: 'Defence innovation, cyber security and privacy-focused technology.',
    image: '/domains/defence-cyber-security.jpeg',
    Icon: Shield
  },
  {
    id: 'energy',
    name: 'Energy',
    shortName: 'Energy',
    description: 'Renewable energy, energy efficiency and better ways to power communities.',
    image: '/domains/energy.jpeg',
    Icon: Zap
  },
  {
    id: 'healthcare-medical-technology',
    name: 'Healthcare/Medical Technology',
    shortName: 'Healthcare',
    description: 'Medical devices, digital health, telemedicine and healthcare innovation.',
    image: '/domains/healthcare-medical-technology.jpeg',
    Icon: HeartPulse
  },
  {
    id: 'industrial-automation',
    name: 'Industrial Automation',
    shortName: 'Industrial Automation',
    description: 'Robotics, instrumentation, connected manufacturing and Industry 4.0.',
    image: '/domains/industrial-automation.jpeg',
    Icon: Factory
  },
  {
    id: 'mobility',
    name: 'Mobility',
    shortName: 'Mobility',
    description: 'Automotive, aerospace, eMobility, drones and safer transportation.',
    image: '/domains/mobility.jpeg',
    Icon: Bike
  },
  {
    id: 'safety',
    name: 'Safety',
    shortName: 'Safety',
    description: 'Human, industrial, social and agricultural safety solutions.',
    image: '/domains/safety.jpeg',
    Icon: ShieldCheck
  },
  {
    id: 'sustainable-civil-infrastructure',
    name: 'Sustainable Civil Infrastructure',
    shortName: 'Civil Infrastructure',
    description: 'Resilient buildings, transport, public works and sustainable infrastructure.',
    image: '/domains/sustainable-civil-infrastructure.jpeg',
    Icon: Building2
  },
  {
    id: 'waste-management',
    name: 'Waste Management',
    shortName: 'Waste Management',
    description: 'Recycling, pollution control, waste-to-energy and circular materials.',
    image: '/domains/waste-management.jpeg',
    Icon: Recycle
  },
  {
    id: 'open-innovations',
    name: 'Open Innovations',
    shortName: 'Open Innovations',
    description: 'A home for valuable ideas that sit outside the other innovation domains.',
    image: '/domains/open-innovations.jpeg',
    Icon: Lightbulb
  }
];

const HERO_DOMAINS = [
  DOMAIN_CATALOG[0],
  DOMAIN_CATALOG[1],
  DOMAIN_CATALOG[3],
  DOMAIN_CATALOG[8]
];

const AUDIENCES = [
  {
    number: '01',
    title: 'Student Innovators',
    description: 'Have a project idea? Understand its feasibility and potential before developing your prototype.',
    Icon: Lightbulb
  },
  {
    number: '02',
    title: 'Project Leaders',
    description: 'Evaluate a project concept, explore existing technologies and discover where an opportunity may lie.',
    Icon: Atom
  },
  {
    number: '03',
    title: 'Young Entrepreneurs',
    description: 'Research customer problems, explore competitors and examine a startup opportunity.',
    Icon: ArrowUpRight
  }
];

function Logo({ onNavigate }) {
  return (
    <a className="public-brand" href="/" onClick={event => {
      event.preventDefault();
      onNavigate('/');
    }} aria-label="FounderBase home">
      <span className="public-brand-mark">F</span>
      <span>FounderBase</span>
    </a>
  );
}

function PublicNav({ activeUser, onNavigate, activePath = '/' }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const go = path => {
    setMenuOpen(false);
    onNavigate(path);
  };
  const validatePath = '/app?domain_id=open-innovations&validation_track_id=startup-track';
  const authPath = activeUser
    ? validatePath
    : `/login?next=${encodeURIComponent(validatePath)}`;

  return (
    <header className="public-nav">
      <div className="public-nav-inner">
        <Logo onNavigate={go} />
        <button
          type="button"
          className="public-menu-toggle"
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen(value => !value)}
        >
          {menuOpen ? <X size={21} /> : <Menu size={21} />}
        </button>
        <nav className={menuOpen ? 'public-nav-links open' : 'public-nav-links'} aria-label="Main navigation">
          <a href="/domains" aria-current={activePath.startsWith('/domains') ? 'page' : undefined} onClick={event => {
            event.preventDefault();
            go('/domains');
          }}>Explore Domains</a>
          <a href="/#how-it-works" onClick={event => {
            event.preventDefault();
            if (activePath === '/') {
              document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth' });
              setMenuOpen(false);
            } else {
              go('/#how-it-works');
            }
          }}>How It Works</a>
          <a href="/#about" onClick={event => {
            event.preventDefault();
            if (activePath === '/') {
              document.getElementById('about')?.scrollIntoView({ behavior: 'smooth' });
              setMenuOpen(false);
            } else {
              go('/#about');
            }
          }}>About</a>
          {activeUser
            ? <button className="public-nav-login" type="button" onClick={() => go('/app')}>Workspace</button>
            : <button className="public-nav-login" type="button" onClick={() => go('/login')}>Login</button>}
          <button className="public-button public-button-small" type="button" onClick={() => go(authPath)}>
            {activeUser ? 'Go to Workspace' : 'Get Started'}
            <ArrowRight size={15} />
          </button>
        </nav>
      </div>
    </header>
  );
}

function DomainCard({ domain, onNavigate, compact = false }) {
  const Icon = domain.Icon;
  return (
    <article className={`public-domain-card${compact ? ' compact' : ''}`}>
      <a
        className="public-domain-image"
        href={`/domains/${domain.id}`}
        onClick={event => {
          event.preventDefault();
          onNavigate(`/domains/${domain.id}`);
        }}
        tabIndex={-1}
        aria-hidden="true"
      >
        <img src={domain.image} alt="" loading="lazy" />
      </a>
      <div className="public-domain-card-content">
        <span className="public-domain-icon"><Icon size={18} aria-hidden="true" /></span>
        <h3>{compact ? domain.shortName : domain.name}</h3>
        <p>{domain.description}</p>
        <a
          className="public-text-link"
          href={`/domains/${domain.id}`}
          onClick={event => {
            event.preventDefault();
            onNavigate(`/domains/${domain.id}`);
          }}
        >
          Explore <ArrowUpRight size={15} />
        </a>
      </div>
    </article>
  );
}

function PublicFooter({ onNavigate, activeUser }) {
  return (
    <footer className="public-footer">
      <div className="public-footer-inner">
        <Logo onNavigate={onNavigate} />
        <p>Domain-aware validation for ideas that can make a difference.</p>
        <nav aria-label="Footer navigation">
          <a href="/domains" onClick={event => { event.preventDefault(); onNavigate('/domains'); }}>Explore domains</a>
          <a href={activeUser ? '/app' : '/login'} onClick={event => {
            event.preventDefault();
            onNavigate(activeUser ? '/app' : '/login');
          }}>{activeUser ? 'Workspace' : 'Login'}</a>
        </nav>
        <small>© {new Date().getFullYear()} FounderBase</small>
      </div>
    </footer>
  );
}

function HomePage({ onNavigate, activeUser }) {
  const validatePath = '/app?domain_id=open-innovations&validation_track_id=startup-track';
  const validateHref = activeUser
    ? validatePath
    : `/login?next=${encodeURIComponent(validatePath)}`;
  const goToValidation = () => onNavigate(validateHref);

  return (
    <>
      <section className="public-hero">
        <div className="public-hero-inner">
          <div className="public-hero-copy">
            <span className="public-eyebrow"><span /> IDEAS, MEET EVIDENCE</span>
            <h1>Your Idea Deserves More Than Just an Assumption.</h1>
            <p>Discover problems, explore existing innovations, and evaluate your ideas with AI-powered, domain-specific analysis.</p>
            <div className="public-hero-actions">
              <button className="public-button" type="button" onClick={goToValidation}>
                Validate My Idea <ArrowRight size={17} />
              </button>
              <a className="public-button-quiet" href="/domains" onClick={event => {
                event.preventDefault();
                onNavigate('/domains');
              }}>Explore Domains <ArrowDown size={16} /></a>
            </div>
            <div className="public-hero-proof">
              <span className="public-proof-mark"><ShieldCheck size={16} /></span>
              <span>One validation engine. Domain-specific questions. Evidence-first decisions.</span>
            </div>
          </div>
          <div className="public-hero-art" aria-label="FounderBase innovation domains">
            <div className="public-art-orbit orbit-one" />
            <div className="public-art-orbit orbit-two" />
            <div className="public-art-center">
              <span className="public-art-spark"><Lightbulb size={26} /></span>
              <strong>IDEA</strong>
              <small>meets evidence</small>
            </div>
            {HERO_DOMAINS.map((domain, index) => (
              <div className={`public-art-tile art-tile-${index + 1}`} key={domain.id}>
                <img src={domain.image} alt="" />
                <span>{domain.shortName}</span>
              </div>
            ))}
            <div className="public-art-note"><span /> 11 innovation domains</div>
          </div>
        </div>
      </section>

      <section className="public-proof-strip" aria-label="FounderBase approach">
        <div><strong>11</strong><span>innovation domains</span></div>
        <i />
        <div><strong>2</strong><span>validation tracks</span></div>
        <i />
        <div><strong>1</strong><span>unified validation engine</span></div>
      </section>

      <section className="public-section public-audience" id="about">
        <div className="public-section-heading">
          <span className="public-eyebrow">BUILT FOR PEOPLE WHO BUILD</span>
          <h2>Who Is FounderBase For?</h2>
          <p>Whether you are shaping a class project or exploring a business, make the next decision with more context.</p>
        </div>
        <div className="public-audience-grid">
          {AUDIENCES.map(({ number, title, description, Icon }) => (
            <article className="public-audience-card" key={title}>
              <div className="public-audience-top"><span>{number}</span><Icon size={22} /></div>
              <h3>{title}</h3>
              <p>{description}</p>
              <button type="button" className="public-text-link" onClick={goToValidation}>
                Start exploring <ArrowRight size={15} />
              </button>
            </article>
          ))}
        </div>
      </section>

      <section className="public-section public-domains-section" id="domains">
        <div className="public-section-heading public-section-heading-row">
          <div>
            <span className="public-eyebrow">ONE PLATFORM, MANY DISCIPLINES</span>
            <h2>Every Domain Has Different Challenges.</h2>
            <p>Every idea deserves the right evaluation. Start with a domain to see the questions that shape its validation.</p>
          </div>
          <button className="public-button-outline" type="button" onClick={() => onNavigate('/domains')}>
            Explore All Domains <ArrowRight size={16} />
          </button>
        </div>
        <div className="public-domain-grid public-domain-grid-home">
          {DOMAIN_CATALOG.slice(0, 6).map(domain => (
            <DomainCard key={domain.id} domain={domain} onNavigate={onNavigate} compact />
          ))}
        </div>
      </section>

      <section className="public-section public-process-section" id="how-it-works">
        <div className="public-section-heading">
          <span className="public-eyebrow">A CLEARER WAY FORWARD</span>
          <h2>How FounderBase Works</h2>
          <p>Turn a starting idea into a structured next step. The workflow stays simple while the context adapts to your domain.</p>
        </div>
        <div className="public-process-grid">
          {[
            ['01', 'Submit Your Idea', 'Describe the problem, your solution and who it is for.'],
            ['02', 'Select Your Domain', 'Choose the innovation area and the validation track that fits your goal.'],
            ['03', 'Analyze With AI', 'Review a structured analysis informed by domain-specific questions.'],
            ['04', 'Make Better Decisions', 'Decide what to build, test, research or reconsider next.']
          ].map(([number, title, description], index) => (
            <article className="public-process-step" key={number}>
              <div className="public-process-number">{number}<span>{index < 3 && <ArrowRight size={15} />}</span></div>
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="public-cta-section">
        <div className="public-cta-orbit" aria-hidden="true" />
        <span className="public-eyebrow">START WITH A QUESTION</span>
        <h2>Have an Idea? Let’s Explore Its Potential.</h2>
        <p>FounderBase is not just an AI idea generator. It helps you examine an innovation in the context of its domain.</p>
        <div className="public-hero-actions">
          <button className="public-button public-button-light" type="button" onClick={goToValidation}>Validate Your Idea <ArrowRight size={16} /></button>
          <button className="public-button-dark-outline" type="button" onClick={() => onNavigate('/domains')}>Explore Innovation Domains</button>
        </div>
      </section>
    </>
  );
}

function DomainsPage({ onNavigate }) {
  return (
    <main className="public-subpage">
      <section className="public-subpage-heading">
        <span className="public-eyebrow">EXPLORE THE POSSIBILITIES</span>
        <h1>Explore Innovation Domains</h1>
        <p>Every domain has unique challenges. Choose a domain to see what FounderBase considers when exploring an idea in that area.</p>
      </section>
      <section className="public-domain-grid" aria-label="Innovation domains">
        {DOMAIN_CATALOG.map(domain => <DomainCard key={domain.id} domain={domain} onNavigate={onNavigate} />)}
      </section>
    </main>
  );
}

function DomainPreviewPage({ domain, onNavigate, activeUser }) {
  const [domainConfig, setDomainConfig] = useState(null);
  const [tracks, setTracks] = useState([]);
  const [configError, setConfigError] = useState('');
  const [trackId, setTrackId] = useState('innovation-track');
  const selectedTrack = tracks.find(track => track.id === trackId);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API}/api/ai/status`)
      .then(response => {
        if (!response.ok) throw new Error('Domain validation settings are unavailable.');
        return response.json();
      })
      .then(status => {
        const foundDomain = status.domains?.find(item => item.id === domain.id);
        if (!foundDomain) throw new Error('This domain is not currently configured for validation.');
        if (!cancelled) {
          setDomainConfig(foundDomain);
          setTracks(Array.isArray(status.tracks) ? status.tracks : []);
          if (status.tracks?.some(track => track.id === 'innovation-track')) {
            setTrackId('innovation-track');
          }
        }
      })
      .catch(error => {
        if (!cancelled) setConfigError(error.message || 'Domain validation settings could not be loaded.');
      });
    return () => { cancelled = true; };
  }, [domain]);

  const validationPath = `/app?domain_id=${encodeURIComponent(domain.id)}&validation_track_id=${encodeURIComponent(trackId)}`;
  const startPath = activeUser ? validationPath : `/login?next=${encodeURIComponent(validationPath)}`;
  const Icon = domain.Icon;

  return (
    <main className="public-subpage public-preview-page">
      <div className="public-preview-back">
        <button type="button" className="public-text-link" onClick={() => onNavigate('/domains')}>
          <ArrowRight className="public-back-arrow" size={16} /> Back to Domains
        </button>
      </div>
      <section className="public-preview-hero">
        <div className="public-preview-image">
          <img src={domain.image} alt={`${domain.name} innovation`} />
          <span><Icon size={17} /> INNOVATION DOMAIN</span>
        </div>
        <div className="public-preview-copy">
          <span className="public-eyebrow">DOMAIN PREVIEW</span>
          <h1>{domain.name} Innovation Analysis</h1>
          <p>{domain.description} Explore how FounderBase frames questions and evidence for ideas in this domain.</p>
          <label className="public-track-select">
            <span>Choose a validation track</span>
            <select value={trackId} onChange={event => setTrackId(event.target.value)}>
              {tracks.map(track => <option key={track.id} value={track.id}>{track.name}</option>)}
            </select>
          </label>
          {selectedTrack && <p className="public-track-description">{selectedTrack.description}</p>}
        </div>
      </section>

      <section className="public-preview-criteria">
        <div className="public-section-heading">
          <span className="public-eyebrow">A DOMAIN-AWARE PROCESS</span>
          <h2>Questions that help frame the idea.</h2>
          <p>These are the configured domain prompts for validation—not scores, research findings or a completed assessment.</p>
        </div>
        {configError && <p className="public-config-error" role="status">{configError}</p>}
        {!domainConfig && !configError && <p className="public-config-loading" role="status">Loading configured domain questions…</p>}
        {domainConfig && (
          <ol className="public-question-list">
            {domainConfig.validation_questions.map((question, index) => (
              <li key={question}>
                <span>{String(index + 1).padStart(2, '0')}</span>
                <p>{question}</p>
              </li>
            ))}
          </ol>
        )}
        {selectedTrack && (
          <div className="public-track-criteria">
            <h3>{selectedTrack.name} evaluation areas</h3>
            <ul>{selectedTrack.evaluation_criteria.map(criterion => <li key={criterion}>{criterion}</li>)}</ul>
          </div>
        )}
      </section>

      <section className="public-preview-cta">
        <span className="public-domain-icon"><Icon size={19} /></span>
        <div>
          <h2>Ready to Evaluate Your Own Innovation?</h2>
          <p>Sign in or create an account to start a validation with this domain and track selected.</p>
        </div>
        <button className="public-button" type="button" onClick={() => onNavigate(startPath)}>
          Start Validation <ArrowRight size={16} />
        </button>
      </section>
    </main>
  );
}

export default function PublicSite({ path, user, onNavigate }) {
  const parsedPath = new URL(path, window.location.origin);
  const normalizedPath = parsedPath.pathname.replace(/\/+$/, '') || '/';
  const routeDomain = useMemo(() => {
    if (!normalizedPath.startsWith('/domains/')) return null;
    const id = normalizedPath.slice('/domains/'.length).split('/')[0];
    return DOMAIN_CATALOG.find(domain => domain.id === id) || null;
  }, [normalizedPath]);

  useEffect(() => {
    if (parsedPath.hash) {
      requestAnimationFrame(() => {
        document.getElementById(parsedPath.hash.slice(1))?.scrollIntoView({ behavior: 'smooth' });
      });
    } else {
      window.scrollTo({ top: 0, behavior: 'auto' });
    }
  }, [path]);

  return (
    <div className="public-site">
      <PublicNav activeUser={user} onNavigate={onNavigate} activePath={normalizedPath} />
      {normalizedPath === '/'
        ? <HomePage onNavigate={onNavigate} activeUser={user} />
        : normalizedPath === '/domains'
          ? <DomainsPage onNavigate={onNavigate} />
          : routeDomain
            ? <DomainPreviewPage domain={routeDomain} onNavigate={onNavigate} activeUser={user} />
            : (
              <main className="public-subpage public-not-found">
                <span className="public-eyebrow">DOMAIN NOT FOUND</span>
                <h1>Let’s find the right innovation area.</h1>
                <button className="public-button" type="button" onClick={() => onNavigate('/domains')}>
                  Explore Domains <ArrowRight size={16} />
                </button>
              </main>
            )}
      <PublicFooter onNavigate={onNavigate} activeUser={user} />
    </div>
  );
}
