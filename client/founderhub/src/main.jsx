import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Rocket,
  Brain,
  BookOpen,
  FlaskConical,
  Users,
  Upload,
  Plus,
  CheckCircle,
  ArrowRight,
  Microscope,
  Building2,
  FileText,
  Sparkles,
  Target
} from 'lucide-react';
import { API, apiFetch } from './api';
import AuthPage from './AuthPage';
import Community from './Community';
import PatentIntelligence from './PatentIntelligence';
import PublicSite from './PublicSite';
import './styles.css';
import './feedback.css';

async function readResponse(response) {
  if (response.status === 204) {
    if (!response.ok) {
      throw new Error(`Request failed (HTTP ${response.status}).`);
    }
    return null;
  }

  let payload;

  try {
    payload = await response.json();
  } catch {
    throw new Error(`Server returned an invalid response (HTTP ${response.status}).`);
  }

  if (!response.ok) {
    const detail = payload?.detail;
    const message = typeof detail === 'string'
      ? detail
      : Array.isArray(detail)
        ? detail.map(item => {
            const field = Array.isArray(item.loc)
              ? item.loc.filter(part => part !== 'body').join('.')
              : '';
            return `${field ? `${field}: ` : ''}${item.msg || 'Invalid value.'}`;
          }).join(' ')
        : `Request failed (HTTP ${response.status}).`;
    throw new Error(message);
  }

  return payload;
}

function isValidAnalysis(value) {
  return value !== null
    && typeof value === 'object'
    && Number.isFinite(value.overall_score)
    && [
      'problem_strength',
      'market_potential',
      'competition',
      'differentiation',
      'feasibility'
    ].every(key => Number.isFinite(value[key]))
    && typeof value.summary === 'string'
    && ['strengths', 'risks', 'next_actions'].every(
      key => Array.isArray(value[key])
        && value[key].every(item => typeof item === 'string')
    );
}

function startupFormFromRecord(record) {
  return {
    name: record.name || '',
    tagline: record.tagline || '',
    industry: record.industry || '',
    stage: record.stage || 'Idea',
    problem: record.problem || '',
    solution: record.solution || '',
    target_customer: record.target_customer || '',
    business_model: record.business_model || '',
    usp: record.usp || '',
    website: record.website || '',
    is_public: record.is_public === true,
    domain_id: record.domain_id || '',
    validation_track_id: record.validation_track_id || 'startup-track'
  };
}

const navGroups = [
  {
    label: 'YOUR WORKSPACE',
    items: [
      ['Dashboard', Rocket],
      ['Startup Profile', Building2],
      ['Roadmap', ArrowRight]
    ]
  },
  {
    label: 'VALIDATION LAB',
    items: [
      ['AI Validation', Brain],
      ['Experiments', FlaskConical],
      ['Evidence', Target],
      ['Patent Intelligence', Microscope]
    ]
  },
  {
    label: 'FIELD NOTES',
    items: [
      ['Founder Experiences', Users],
      ['Documentation', BookOpen],
      ['OCR Documents', Upload]
    ]
  },
  {
    label: 'COMMUNITY',
    items: [['Community', Users]]
  }
];

function Card({ title, icon, children }) {
  return (
    <section className="card">
      <div className="cardhead">
        {icon}
        <h2>{title}</h2>
      </div>
      {children}
    </section>
  );
}

function Analysis({ a }) {
  return (
    <div className="analysis">
      <div className="bigscore">
        {a.overall_score}
        <small>/100</small>
      </div>

      <div className="metrics">
        {[
          'problem_strength',
          'market_potential',
          'competition',
          'differentiation',
          'feasibility'
        ].map(k => (
          <div key={k}>
            <b>{k.replaceAll('_', ' ')}</b>
            <strong>{a[k]}/10</strong>
          </div>
        ))}
      </div>

      <p>{a.summary}</p>

      <h3>Strengths</h3>
      <ul>
        {a.strengths?.map(x => <li key={x}>{x}</li>)}
      </ul>

      <h3>Risks</h3>
      <ul>
        {a.risks?.map(x => <li key={x}>{x}</li>)}
      </ul>

      <h3>Next actions</h3>
      <ol>
        {a.next_actions?.map(x => <li key={x}>{x}</li>)}
      </ol>
    </div>
  );
}

function Workspace({ user, onUserChange, onLogout }) {
  const [active, setActive] = useState('Dashboard');
  const initialRouteParams = new URLSearchParams(window.location.search);
  const requestedDomainId = initialRouteParams.get('domain_id');
  const requestedTrackId = initialRouteParams.get('validation_track_id');

  const [idea, setIdea] = useState('');
  const [validationDomains, setValidationDomains] = useState([]);
  const [validationTracks, setValidationTracks] = useState([]);
  const [selectedDomainId, setSelectedDomainId] = useState(requestedDomainId || 'open-innovations');
  const [selectedTrackId, setSelectedTrackId] = useState(requestedTrackId || 'startup-track');

  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  const [analysisMode, setAnalysisMode] = useState('unconfigured');
  const [analysisDailyLimit, setAnalysisDailyLimit] = useState(null);
  const [analysisHistory, setAnalysisHistory] = useState([]);
  const [analysisHistoryError, setAnalysisHistoryError] = useState('');

  const [experiences, setExperiences] = useState([]);
  const [experiencesLoading, setExperiencesLoading] = useState(true);
  const [experiencesError, setExperiencesError] = useState('');
  const [docs, setDocs] = useState([]);
  const [docsLoading, setDocsLoading] = useState(true);
  const [docsError, setDocsError] = useState('');
  const [savingStartup, setSavingStartup] = useState(false);
  const [startupMessage, setStartupMessage] = useState(null);
  const [startups, setStartups] = useState([]);
  const [startupsLoading, setStartupsLoading] = useState(true);
  const [startupsError, setStartupsError] = useState('');
  const [selectedStartupId, setSelectedStartupId] = useState('');

  const [roadmapTasks, setRoadmapTasks] = useState([]);
  const [roadmapLoading, setRoadmapLoading] = useState(false);
  const [roadmapError, setRoadmapError] = useState('');
  const [experiments, setExperiments] = useState([]);
  const [experimentsLoading, setExperimentsLoading] = useState(false);
  const [experimentsError, setExperimentsError] = useState('');
  const [savingExperiment, setSavingExperiment] = useState(false);
  const [experimentMessage, setExperimentMessage] = useState(null);
  const [experimentForm, setExperimentForm] = useState({
    hypothesis: '',
    experiment: '',
    result: '',
    learning: '',
    next_action: '',
    is_public: false
  });
  const [ocrDocuments, setOcrDocuments] = useState([]);
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrError, setOcrError] = useState('');
  const [ocrText, setOcrText] = useState('');
  const [evidenceRecords, setEvidenceRecords] = useState([]);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState('');
  const [evidenceSummary, setEvidenceSummary] = useState(null);
  const [evidenceForm, setEvidenceForm] = useState({
    evidence_type: 'manual',
    stance: 'neutral',
    source_name: '',
    source_url: '',
    title: '',
    description: '',
    claim: '',
    verification_status: 'unverified'
  });

  const [startup, setStartup] = useState({
    name: '',
    tagline: '',
    industry: 'EdTech',
    stage: 'Idea',
    problem: '',
    solution: '',
    target_customer: '',
    business_model: '',
    usp: '',
    website: '',
    is_public: false,
    domain_id: requestedDomainId || 'open-innovations',
    validation_track_id: requestedTrackId || 'startup-track'
  });

  useEffect(() => {
    let cancelled = false;

    async function loadExperiences() {
      try {
        const response = await apiFetch(`${API}/api/experiences`);
        const data = await readResponse(response);
        if (!Array.isArray(data)) {
          throw new Error('The experiences endpoint returned an unexpected response.');
        }
        if (!cancelled) setExperiences(data);
      } catch (error) {
        if (!cancelled) {
          setExperiencesError(error.message || 'Could not load founder experiences.');
        }
      } finally {
        if (!cancelled) setExperiencesLoading(false);
      }
    }

    async function loadDocuments() {
      try {
        const response = await apiFetch(`${API}/api/documents`);
        const data = await readResponse(response);
        if (!Array.isArray(data)) {
          throw new Error('The documents endpoint returned an unexpected response.');
        }
        if (!cancelled) setDocs(data);
      } catch (error) {
        if (!cancelled) {
          setDocsError(error.message || 'Could not load documentation guides.');
        }
      } finally {
        if (!cancelled) setDocsLoading(false);
      }
    }

    loadExperiences();
    loadDocuments();
    apiFetch(`${API}/api/ai/status`)
      .then(readResponse)
      .then(data => {
        if (!cancelled) {
          setAnalysisMode(data.mode);
          setAnalysisDailyLimit(data.daily_user_limit ?? null);
          setValidationDomains(Array.isArray(data.domains) ? data.domains : []);
          setValidationTracks(Array.isArray(data.tracks) ? data.tracks : []);
        }
      })
      .catch(error => {
        if (!cancelled) setAnalysisError(error.message || 'Could not load AI status.');
      });

    async function loadStartups() {
      try {
        const response = await apiFetch(`${API}/api/startups`);
        const data = await readResponse(response);
        if (!Array.isArray(data)) {
          throw new Error('The startups endpoint returned an unexpected response.');
        }
        if (!cancelled) {
          setStartups(data);
          if (data.length > 0) {
            setSelectedStartupId(data[0].id);
            const initialStartup = startupFormFromRecord(data[0]);
            setStartup(initialStartup);
            setSelectedDomainId(requestedDomainId || initialStartup.domain_id || 'open-innovations');
            setSelectedTrackId(requestedTrackId || initialStartup.validation_track_id || 'startup-track');
          }
        }
      } catch (error) {
        if (!cancelled) setStartupsError(error.message || 'Could not load startups.');
      } finally {
        if (!cancelled) setStartupsLoading(false);
      }
    }

    loadStartups();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedStartupId) {
      setRoadmapTasks([]);
      setRoadmapLoading(false);
      setRoadmapError('');
      setExperiments([]);
      setExperimentsLoading(false);
      setExperimentsError('');
      setAnalysisHistory([]);
      setAnalysisHistoryError('');
      setOcrDocuments([]);
      setOcrError('');
      setEvidenceRecords([]);
      setEvidenceSummary(null);
      setEvidenceError('');
      return undefined;
    }

    let cancelled = false;
    const query = `?startup_id=${encodeURIComponent(selectedStartupId)}`;

    async function loadStartupData(path, setData, setLoading, setError, label) {
      setLoading(true);
      setError('');
      try {
        const response = await apiFetch(`${API}${path}`);
        const data = await readResponse(response);
        if (!Array.isArray(data)) {
          throw new Error(`The ${label} endpoint returned an unexpected response.`);
        }
        if (!cancelled) setData(data);
      } catch (error) {
        if (!cancelled) setError(error.message || `Could not load ${label}.`);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadStartupData(
      `/api/roadmap/${selectedStartupId}`,
      setRoadmapTasks,
      setRoadmapLoading,
      setRoadmapError,
      'roadmap'
    );
    loadStartupData(
      `/api/experiments/${selectedStartupId}`,
      setExperiments,
      setExperimentsLoading,
      setExperimentsError,
      'experiments'
    );
    loadStartupData(
      `/api/ai/history${query}`,
      setAnalysisHistory,
      () => {},
      setAnalysisHistoryError,
      'analysis history'
    );
    loadStartupData(
      `/api/documents/uploads${query}`,
      setOcrDocuments,
      () => {},
      setOcrError,
      'uploaded documents'
    );

    async function loadEvidence() {
      setEvidenceLoading(true);
      setEvidenceError('');
      try {
        const recordsResponse = await apiFetch(`${API}/api/evidence/records${query}`);
        const records = await readResponse(recordsResponse);
        if (!Array.isArray(records)) throw new Error('The evidence service returned an unexpected response.');
        if (!cancelled) setEvidenceRecords(records);
        const summaryResponse = await apiFetch(
          `${API}/api/evidence/summary?startup_id=${encodeURIComponent(selectedStartupId)}`
        );
        const summary = await readResponse(summaryResponse);
        if (!cancelled) setEvidenceSummary(summary);
      } catch (error) {
        if (!cancelled) setEvidenceError(error.message || 'Could not load evidence.');
      } finally {
        if (!cancelled) setEvidenceLoading(false);
      }
    }
    loadEvidence();

    return () => {
      cancelled = true;
    };
  }, [selectedStartupId]);

  async function analyze() {
    if (!idea.trim()) {
      setAnalysisError('Enter an idea before requesting an analysis.');
      setAnalysis(null);
      return;
    }

    setLoading(true);
    setAnalysisError('');
    setAnalysis(null);

    try {
      const response = await apiFetch(`${API}/api/ai/idea-analysis`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          idea: idea.trim(),
          domain_id: selectedDomainId,
          validation_track_id: selectedTrackId,
          ...(selectedStartupId ? { startup_id: selectedStartupId } : {})
        })
      });
      const data = await readResponse(response);
      if (!isValidAnalysis(data)) {
        throw new Error('The analysis service returned data in an unexpected format.');
      }
      setAnalysis(data);
      const historyResponse = await apiFetch(
        `${API}/api/ai/history${selectedStartupId ? `?startup_id=${encodeURIComponent(selectedStartupId)}` : ''}`
      );
      setAnalysisHistory(await readResponse(historyResponse));
    } catch (error) {
      setAnalysisError(error.message || 'Could not analyze this idea.');
    } finally {
      setLoading(false);
    }
  }

  async function saveStartup() {
    if (!startup.name.trim()) {
      setStartupMessage({ type: 'error', text: 'Enter a startup name before saving.' });
      return;
    }

    const website = startup.website.trim();
    if (website) {
      try {
        const parsedWebsite = new URL(website);
        if (!['http:', 'https:'].includes(parsedWebsite.protocol) || !parsedWebsite.hostname) {
          throw new Error('invalid website');
        }
      } catch {
        setStartupMessage({
          type: 'error',
          text: 'Enter a complete website URL starting with https:// (for example, https://example.com).'
        });
        return;
      }
    }

    setSavingStartup(true);
    setStartupMessage(null);

    try {
      const response = await apiFetch(
        `${API}/api/startups${selectedStartupId ? `/${selectedStartupId}` : ''}`,
        {
        method: selectedStartupId ? 'PUT' : 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ ...startup, name: startup.name.trim() })
        }
      );
      const savedStartup = await readResponse(response);
      if (!savedStartup || typeof savedStartup.id !== 'string') {
        throw new Error('The startup service returned an unexpected response.');
      }
      setStartups(current => [
        savedStartup,
        ...current.filter(item => item.id !== savedStartup.id)
      ]);
      setSelectedStartupId(savedStartup.id);
      setStartup(startupFormFromRecord(savedStartup));
      if (user.account_type !== 'founder') {
        onUserChange({ ...user, account_type: 'founder' });
      }
      setStartupMessage({
        type: 'success',
        text: selectedStartupId ? 'Startup changes saved.' : 'Startup created.'
      });
    } catch (error) {
      setStartupMessage({
        type: 'error',
        text: error.message || 'Could not save startup.'
      });
    } finally {
      setSavingStartup(false);
    }
  }

  function startNewStartup() {
    setSelectedStartupId('');
    setAnalysis(null);
    setAnalysisError('');
    setStartup({
      name: '',
      tagline: '',
      industry: '',
      stage: 'Idea',
      problem: '',
      solution: '',
      target_customer: '',
      business_model: '',
      usp: '',
      website: '',
      is_public: false,
      domain_id: 'open-innovations',
      validation_track_id: 'startup-track'
    });
    setStartupMessage(null);
  }

  async function deleteStartup() {
    if (!selectedStartupId || !window.confirm('Delete this startup and its related roadmap, experiments, analyses, and documents?')) {
      return;
    }

    setStartupMessage(null);
    try {
      const response = await apiFetch(`${API}/api/startups/${selectedStartupId}`, {
        method: 'DELETE'
      });
      await readResponse(response);
      setAnalysis(null);
      setAnalysisError('');
      const remaining = startups.filter(item => item.id !== selectedStartupId);
      setStartups(remaining);
      if (remaining.length > 0) {
        setSelectedStartupId(remaining[0].id);
        setStartup(startupFormFromRecord(remaining[0]));
      } else {
        startNewStartup();
      }
      setStartupMessage({ type: 'success', text: 'Startup deleted.' });
    } catch (error) {
      setStartupMessage({ type: 'error', text: error.message || 'Could not delete startup.' });
    }
  }

  async function toggleRoadmapTask(task) {
    setRoadmapError('');
    try {
      const response = await apiFetch(`${API}/api/roadmap/tasks/${task.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ completed: !task.completed })
      });
      const updated = await readResponse(response);
      setRoadmapTasks(current => current.map(item => item.id === updated.id ? updated : item));
    } catch (error) {
      setRoadmapError(error.message || 'Could not update roadmap task.');
    }
  }

  async function saveExperiment(event) {
    event.preventDefault();
    if (!selectedStartupId) {
      setExperimentMessage({ type: 'error', text: 'Save or select a startup before adding an experiment.' });
      return;
    }
    if (!experimentForm.hypothesis.trim()) {
      setExperimentMessage({ type: 'error', text: 'Enter a hypothesis before adding an experiment.' });
      return;
    }

    setSavingExperiment(true);
    setExperimentMessage(null);
    try {
      const response = await apiFetch(`${API}/api/experiments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...experimentForm,
          hypothesis: experimentForm.hypothesis.trim(),
          startup_id: selectedStartupId
        })
      });
      const created = await readResponse(response);
      setExperiments(current => [created, ...current]);
      setExperimentForm({
        hypothesis: '',
        experiment: '',
        result: '',
        learning: '',
        next_action: '',
        is_public: false
      });
      setExperimentMessage({ type: 'success', text: 'Experiment saved.' });
    } catch (error) {
      setExperimentMessage({
        type: 'error',
        text: error.message || 'Could not save experiment.'
      });
    } finally {
      setSavingExperiment(false);
    }
  }

  async function updateExperimentStatus(experiment, status) {
    setExperimentsError('');
    try {
      const response = await apiFetch(`${API}/api/experiments/${experiment.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });
      const updated = await readResponse(response);
      setExperiments(current => current.map(item => item.id === updated.id ? updated : item));
    } catch (error) {
      setExperimentsError(error.message || 'Could not update experiment status.');
    }
  }

  async function deleteExperiment(experimentId) {
    setExperimentsError('');
    try {
      const response = await apiFetch(`${API}/api/experiments/${experimentId}`, {
        method: 'DELETE'
      });
      await readResponse(response);
      setExperiments(current => current.filter(item => item.id !== experimentId));
    } catch (error) {
      setExperimentsError(error.message || 'Could not delete experiment.');
    }
  }

  async function saveEvidence(event) {
    event.preventDefault();
    if (!selectedStartupId) {
      setEvidenceError('Save or select a startup before adding evidence.');
      return;
    }
    if (!evidenceForm.source_name.trim() || !evidenceForm.description.trim()) {
      setEvidenceError('Add a source name and evidence description.');
      return;
    }

    setEvidenceLoading(true);
    setEvidenceError('');
    try {
      const response = await apiFetch(`${API}/api/evidence/records`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...evidenceForm,
          startup_id: selectedStartupId,
          domain_id: selectedDomainId,
          source_url: evidenceForm.source_url.trim() || null,
          title: evidenceForm.title.trim() || null,
          claim: evidenceForm.claim.trim() || null
        })
      });
      const created = await readResponse(response);
      setEvidenceRecords(current => [created, ...current]);
      setEvidenceForm({
        evidence_type: 'manual',
        stance: 'neutral',
        source_name: '',
        source_url: '',
        title: '',
        description: '',
        claim: '',
        verification_status: 'unverified'
      });
      const summaryResponse = await apiFetch(
        `${API}/api/evidence/summary?startup_id=${encodeURIComponent(selectedStartupId)}`
      );
      setEvidenceSummary(await readResponse(summaryResponse));
    } catch (error) {
      setEvidenceError(error.message || 'Could not save evidence.');
    } finally {
      setEvidenceLoading(false);
    }
  }

  async function deleteEvidence(recordId) {
    setEvidenceError('');
    try {
      const response = await apiFetch(`${API}/api/evidence/records/${recordId}`, {
        method: 'DELETE'
      });
      await readResponse(response);
      setEvidenceRecords(current => current.filter(record => record.id !== recordId));
      const summaryResponse = await apiFetch(
        `${API}/api/evidence/summary?startup_id=${encodeURIComponent(selectedStartupId)}`
      );
      setEvidenceSummary(await readResponse(summaryResponse));
    } catch (error) {
      setEvidenceError(error.message || 'Could not delete evidence.');
    }
  }

  async function uploadOcrImage(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setOcrText('');
    setOcrError('');
    const supportedTypes = new Set([
      'image/png',
      'image/jpeg',
      'image/webp',
      'image/tiff',
      'image/bmp'
    ]);
    if (!supportedTypes.has(file.type)) {
      setOcrError('Choose a PNG, JPEG, WebP, TIFF, or BMP image.');
      event.target.value = '';
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setOcrError('Image uploads must be 10 MB or smaller.');
      event.target.value = '';
      return;
    }
    if (!selectedStartupId) {
      setOcrError('Save or select a startup before uploading a document.');
      event.target.value = '';
      return;
    }

    const formData = new FormData();
    formData.append('file', file);
    formData.append('startup_id', selectedStartupId);
    setOcrLoading(true);
    try {
      const response = await apiFetch(`${API}/api/ocr/extract`, {
        method: 'POST',
        body: formData
      });
      const document = await readResponse(response);
      setOcrDocuments(current => [document, ...current]);
      setOcrText(document.extracted_text || '');
      if (document.status !== 'Extracted') {
        setOcrError('OCR completed, but no text was detected in the image.');
      }
    } catch (error) {
      setOcrError(error.message || 'Could not process this image.');
    } finally {
      setOcrLoading(false);
      event.target.value = '';
    }
  }

  const roadmapProgress = roadmapTasks.length
    ? Math.round(roadmapTasks.filter(task => task.completed).length / roadmapTasks.length * 100)
    : 0;
  const selectedStartup = startups.find(item => item.id === selectedStartupId);
  const completedRoadmapCount = roadmapTasks.filter(task => task.completed).length;
  const nextRoadmapTask = roadmapTasks.find(task => !task.completed);
  const inFlightExperimentCount = experiments.filter(
    experiment => experiment.status === 'Planned' || experiment.status === 'In Progress'
  ).length;

  return (
    <div className="app">

      <aside>

        <div className="brand">
          <div className="logo">F</div>

          <div>
            <b>FounderHub</b>
            <small>Your idea-to-evidence studio</small>
          </div>
        </div>

        <nav className="workspace-nav" aria-label="FounderHub workspace">
          {navGroups.map(group => (
            <div className="nav-group" key={group.label}>
              <span className="nav-group-label">{group.label}</span>
              {group.items.map(([label, Icon]) => (
                <button
                  key={label}
                  className={active === label ? 'nav active' : 'nav'}
                  aria-label={label}
                  aria-current={active === label ? 'page' : undefined}
                  title={label}
                  onClick={() => setActive(label)}
                >
                  <Icon size={18} aria-hidden="true" />
                  <span className="nav-label">{label}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-note">
          <Sparkles size={16} aria-hidden="true" />
          <span>Small tests create real momentum.</span>
        </div>

      </aside>

      <main>

        <header>

          <div>
            <span className="eyebrow">
              FOUNDERHUB · VALIDATION STUDIO
            </span>

            <h1>{active === 'Dashboard' ? 'Your founder journey' : active}</h1>

            <p>
              Turn your next assumption into something you can learn from.
            </p>
          </div>

          <div className="header-actions">
            <div className="account-summary">
              <span>{user.name}</span>
              <small>{user.account_type === 'founder' ? 'Founder' : 'Community member'}</small>
            </div>
            <label className="startup-switcher">
              <span>Active startup</span>
              <select
                value={selectedStartupId}
                onChange={event => {
                  const id = event.target.value;
                  setSelectedStartupId(id);
                  setAnalysis(null);
                  setAnalysisError('');
                  setExperimentMessage(null);
                  setOcrText('');
                  const selected = startups.find(item => item.id === id);
                  const nextStartup = selected ? startupFormFromRecord(selected) : {
                    name: '',
                    tagline: '',
                    industry: '',
                    stage: 'Idea',
                    problem: '',
                    solution: '',
                    target_customer: '',
                    business_model: '',
                    usp: '',
                    website: '',
                    is_public: false,
                    domain_id: 'open-innovations',
                    validation_track_id: 'startup-track'
                  };
                  setStartup(nextStartup);
                  setSelectedDomainId(nextStartup.domain_id || 'open-innovations');
                  setSelectedTrackId(nextStartup.validation_track_id || 'startup-track');
                  setStartupMessage(null);
                }}
                disabled={startupsLoading}
              >
                <option value="">
                  {startupsLoading ? 'Loading startups...' : 'New startup draft'}
                </option>
                {startups.map(item => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </select>
            </label>
            <button
              className="primary"
              onClick={() => setActive('Startup Profile')}
            >
              <Plus size={18} />
              {selectedStartupId ? 'Edit startup' : 'Create startup'}
            </button>
            <button className="secondary" type="button" onClick={onLogout}>Sign out</button>
            {startupMessage && (
              <p
                className={`feedback ${startupMessage.type}`}
                role={startupMessage.type === 'error' ? 'alert' : 'status'}
              >
                {startupMessage.text}
              </p>
            )}
          </div>

        </header>

        {active === 'Dashboard' && (
          <>
            <section className="journey-hero">
              <div className="journey-copy">
                <span className="hero-kicker"><Sparkles size={15} /> THE FOUNDER VALIDATION LOOP</span>
                <h2>{selectedStartup
                  ? `Make the next move for ${selectedStartup.name}.`
                  : 'Start with a problem worth solving.'}</h2>
                <p>{selectedStartup
                  ? 'Build confidence by testing one important assumption at a time. Keep what you learn close to the decisions you make.'
                  : 'Capture your startup idea, find the riskiest assumption, and turn it into a small test you can learn from.'}</p>
                <div className="hero-actions">
                  <button className="hero-primary" onClick={() => setActive(selectedStartup ? 'Roadmap' : 'Startup Profile')}>
                    {selectedStartup ? 'Continue your roadmap' : 'Create your startup'}
                    <ArrowRight size={17} />
                  </button>
                  {selectedStartup && (
                    <button className="hero-secondary" onClick={() => setActive('Experiments')}>
                      Plan an experiment
                    </button>
                  )}
                </div>
              </div>
              <div className="hero-progress" aria-label={selectedStartup ? `${roadmapProgress}% roadmap complete` : 'Create a startup to begin'}>
                <span className="progress-caption">YOUR MOMENTUM</span>
                {selectedStartup ? (
                  <>
                    <strong>{roadmapProgress}<small>%</small></strong>
                    <span className="progress-track"><i style={{ width: `${roadmapProgress}%` }} /></span>
                    <span className="progress-detail">{completedRoadmapCount} of {roadmapTasks.length} roadmap steps complete</span>
                  </>
                ) : (
                  <>
                    <Target size={34} />
                    <span className="progress-detail">Your first step is to describe the problem.</span>
                  </>
                )}
              </div>
            </section>

            <section className="domain-validation-panel" aria-labelledby="domain-validation-heading">
              <div className="domain-validation-copy">
                <span className="hero-kicker"><Brain size={15} /> DOMAIN-SPECIFIC VALIDATION</span>
                <h2 id="domain-validation-heading">Validate your idea for its real-world context.</h2>
                <p>
                  Choose an innovation domain and an evaluation track. FounderBase adapts the analysis to the questions and criteria that matter for your idea.
                </p>
                <div className="domain-validation-selections">
                  <label>
                    <span>Validation track</span>
                    <select value={selectedTrackId} onChange={event => {
                      setSelectedTrackId(event.target.value);
                    }}>
                      {validationTracks.map(track => (
                        <option key={track.id} value={track.id}>{track.name}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <div className="domain-card-grid" role="group" aria-label="Choose an innovation domain">
                  {validationDomains.map(domain => (
                    <button
                      className={`domain-card${selectedDomainId === domain.id ? ' selected' : ''}`}
                      key={domain.id}
                      type="button"
                      aria-pressed={selectedDomainId === domain.id}
                      onClick={() => setSelectedDomainId(domain.id)}
                    >
                      <img src={`/domains/${domain.id}.jpeg`} alt="" loading="lazy" />
                      <span>{domain.name}</span>
                    </button>
                  ))}
                </div>
                <p className="domain-validation-context">
                  {validationDomains.find(domain => domain.id === selectedDomainId)?.description}
                </p>
              </div>
              <div className="domain-validation-action">
                <span className="domain-validation-track">
                  {validationTracks.find(track => track.id === selectedTrackId)?.name}
                </span>
                <p>{validationTracks.find(track => track.id === selectedTrackId)?.description}</p>
                <button className="hero-primary" type="button" onClick={() => setActive('AI Validation')}>
                  Start validation <ArrowRight size={17} />
                </button>
              </div>
            </section>

            <div className="journey-loop" aria-label="Founder validation workflow">
              {[
                ['01', 'Name the problem', 'Startup Profile', Building2],
                ['02', 'Check your thinking', 'AI Validation', Brain],
                ['03', 'Run a small test', 'Experiments', FlaskConical],
                ['04', 'Choose what is next', 'Roadmap', ArrowRight]
              ].map(([number, title, destination, Icon], index) => (
                <button className="loop-step" key={number} onClick={() => setActive(destination)}>
                  <span className="loop-number">{number}</span>
                  <Icon size={18} aria-hidden="true" />
                  <span>{title}</span>
                  {index < 3 && <span className="loop-connector" aria-hidden="true" />}
                </button>
              ))}
            </div>

            <section className="next-step-panel">
              <span className="next-step-icon"><Target size={20} /></span>
              <div className="next-step-copy">
                <span className="eyebrow">A PRACTICAL NEXT STEP</span>
                <h2>{!selectedStartup
                  ? 'Create a workspace for the problem you want to solve.'
                  : roadmapLoading
                    ? 'Finding your next roadmap step…'
                    : nextRoadmapTask?.title || (roadmapTasks.length ? 'You have completed this roadmap.' : 'Your roadmap is ready to guide your next step.')}</h2>
                <p>{!selectedStartup
                  ? 'Start with the people and problem. You can build the rest as you learn.'
                  : roadmapLoading
                    ? 'Your startup steps will appear here in a moment.'
                    : nextRoadmapTask?.description || (roadmapTasks.length ? 'Review what you learned and choose what to explore next.' : 'Open the roadmap to see the first validation task.')}</p>
              </div>
              <button className="secondary" onClick={() => setActive(selectedStartup ? 'Roadmap' : 'Startup Profile')}>
                {!selectedStartup ? 'Create workspace' : 'Open roadmap'}<ArrowRight size={15} />
              </button>
            </section>

            {selectedStartup && (
              <div className="momentum-grid">
                <article className="momentum-card">
                  <span className="momentum-icon"><Building2 size={18} /></span>
                  <span className="momentum-label">CURRENT STAGE</span>
                  <strong>{selectedStartup.stage || 'Idea'}</strong>
                  <button onClick={() => setActive('Startup Profile')}>View startup profile <ArrowRight size={14} /></button>
                </article>
                <article className="momentum-card">
                  <span className="momentum-icon"><CheckCircle size={18} /></span>
                  <span className="momentum-label">ROADMAP STEPS</span>
                  <strong>{completedRoadmapCount}<small> / {roadmapTasks.length}</small></strong>
                  <button onClick={() => setActive('Roadmap')}>Open your roadmap <ArrowRight size={14} /></button>
                </article>
                <article className="momentum-card">
                  <span className="momentum-icon"><FlaskConical size={18} /></span>
                  <span className="momentum-label">TESTS IN MOTION</span>
                  <strong>{inFlightExperimentCount}</strong>
                  <button onClick={() => setActive('Experiments')}>Review experiments <ArrowRight size={14} /></button>
                </article>
              </div>
            )}

            <div className="section-intro">
              <div>
                <span className="eyebrow">YOUR FOUNDER TOOLKIT</span>
                <h2>Move from a hunch to a clearer next step.</h2>
              </div>
              <p>Every tool is here to help you learn, make a decision, or find support.</p>
            </div>

            <div className="tool-grid">
              {[
                ['AI Validation', 'Pressure-test the problem, market, and your next move.', Brain, 'Get a second perspective', 'tool-ai'],
                ['Experiments', 'Record what you tried, what happened, and what you learned.', FlaskConical, 'Keep the learning', 'tool-experiments'],
                ['Evidence', 'Trace supporting findings, contradictions, and missing information.', Target, 'Review evidence', 'tool-evidence'],
                ['Patent Intelligence', 'Explore existing technical work around your idea.', Microscope, 'Explore the landscape', 'tool-patents'],
                ['Community', 'Discover startups, share work, and ask for useful feedback.', Users, 'Find your people', 'tool-community'],
                ['Founder Experiences', 'Learn from decisions and lessons other founders share.', BookOpen, 'Read founder lessons', 'tool-stories'],
                ['Documentation', 'Understand which documents matter at each stage.', FileText, 'See practical guides', 'tool-docs'],
                ['OCR Documents', 'Turn text in an image into searchable startup notes.', Upload, 'Extract document text', 'tool-ocr']
              ].map(([destination, description, Icon, action, tone]) => (
                <button className={`tool-card ${tone}`} key={destination} onClick={() => setActive(destination)}>
                  <span className="tool-icon"><Icon size={20} aria-hidden="true" /></span>
                  <span className="tool-card-copy">
                    <strong>{destination}</strong>
                    <span>{description}</span>
                  </span>
                  <span className="tool-action">{action}<ArrowRight size={14} /></span>
                </button>
              ))}
            </div>
          </>
        )}

        {active === 'Startup Profile' && (
          <div className="profile-layout">
            <Card title={selectedStartupId ? 'Shape your startup' : 'Give your idea a home'} icon={<Building2 />}>
              <p className="section-lede">A clear problem and a specific customer make every next step easier. You can refine these details as you learn.</p>
              {startupsLoading && <p role="status">Loading startups...</p>}
              {startupsError && <p className="feedback error" role="alert">{startupsError}</p>}
              {startups.length > 0 && (
                <div className="profile-top-actions">
                  <span>{selectedStartupId ? 'Working on a saved startup' : 'Drafting a new startup'}</span>
                  <button className="secondary" type="button" onClick={startNewStartup}><Plus size={15} />Start another startup</button>
                </div>
              )}
              <div className="profile-form-grid">
                <label>Startup name<input placeholder="e.g. Neighbourhood Pantry" value={startup.name} onChange={e => setStartup({ ...startup, name: e.target.value })} required /></label>
                <label>Short description<input placeholder="What do you help people do?" value={startup.tagline} onChange={e => setStartup({ ...startup, tagline: e.target.value })} /></label>
                <label>Industry<input placeholder="e.g. Education, climate, food" value={startup.industry} onChange={e => setStartup({ ...startup, industry: e.target.value })} /></label>
                <label>Current stage<select value={startup.stage} onChange={e => setStartup({ ...startup, stage: e.target.value })}>{['Idea', 'Validation', 'MVP', 'Early Users', 'Growth'].map(stage => <option key={stage} value={stage}>{stage}</option>)}</select></label>
                <label>Innovation domain
                  <select value={startup.domain_id || 'open-innovations'} onChange={e => {
                    setStartup({ ...startup, domain_id: e.target.value });
                    setSelectedDomainId(e.target.value);
                  }}>
                    {validationDomains.map(domain => <option key={domain.id} value={domain.id}>{domain.name}</option>)}
                  </select>
                </label>
                <label>Validation track
                  <select value={startup.validation_track_id || 'startup-track'} onChange={e => {
                    setStartup({ ...startup, validation_track_id: e.target.value });
                    setSelectedTrackId(e.target.value);
                  }}>
                    {validationTracks.map(track => <option key={track.id} value={track.id}>{track.name}</option>)}
                  </select>
                </label>
                <label className="profile-field-wide">Problem you want to solve<textarea placeholder="Who has this problem, and what makes it difficult for them?" value={startup.problem} onChange={e => setStartup({ ...startup, problem: e.target.value })} /></label>
                <label className="profile-field-wide">Your current solution idea<textarea placeholder="How might you make this problem easier to solve?" value={startup.solution} onChange={e => setStartup({ ...startup, solution: e.target.value })} /></label>
                <label>Who is this for?<input placeholder="Describe your first likely customer" value={startup.target_customer} onChange={e => setStartup({ ...startup, target_customer: e.target.value })} /></label>
                <label>How might it sustain itself?<input placeholder="Possible way to earn or sustain revenue" value={startup.business_model} onChange={e => setStartup({ ...startup, business_model: e.target.value })} /></label>
                <label className="profile-field-wide">What makes your approach different?<textarea placeholder="A useful difference you want to explore" value={startup.usp} onChange={e => setStartup({ ...startup, usp: e.target.value })} /></label>
                <label className="profile-field-wide">Website (optional)<input type="url" placeholder="https://" value={startup.website} onChange={e => setStartup({ ...startup, website: e.target.value })} /></label>
              </div>
              <label className="visibility-toggle">
                <input type="checkbox" checked={startup.is_public} onChange={event => setStartup({ ...startup, is_public: event.target.checked })} />
                <span>Share this startup in public discovery and invite community feedback</span>
              </label>
              <small className="privacy-hint">{startup.is_public ? 'This startup is visible in Discover and can receive community feedback.' : 'Your startup stays private unless you choose to share it.'}</small>
              <div className="profile-form-actions">
                <button className="primary" onClick={saveStartup} disabled={savingStartup || !startup.name.trim()}>
                  <CheckCircle size={17} />{savingStartup ? 'Saving...' : selectedStartupId ? 'Save startup details' : 'Create my startup'}
                </button>
                {selectedStartupId && <button className="danger" onClick={deleteStartup}>Delete Startup</button>}
              </div>
            </Card>
            <aside className="profile-aside">
              <span className="profile-aside-icon"><Target size={22} /></span>
              <span className="eyebrow">START WITH PEOPLE</span>
              <h2>Clarity comes from listening.</h2>
              <p>You do not need a perfect plan. Capture what you believe today, then use experiments and conversations to improve it.</p>
              <button className="text-link" onClick={() => setActive('Experiments')}>Plan a small experiment <ArrowRight size={15} /></button>
              <div className="profile-tip"><b>Keep it private while you explore.</b><span>You choose when to share a startup with the community.</span></div>
            </aside>
          </div>
        )}

        {active === 'AI Validation' && (
          <Card
            title="Idea validation brief"
            icon={<Brain />}
          >
            <section className="feature-intro feature-ai">
              <span className="eyebrow">VALIDATION LAB · AI COACH</span>
              <h2>Find the questions your idea still needs to answer.</h2>
              <p>Describe the problem and who experiences it. Use the feedback to choose a small real-world test, not as a final verdict.</p>
            </section>
            <p className="mode-label">
              Analysis mode: <b>{analysisMode}</b>
              {analysisMode === 'unconfigured' && ' — configure Groq or explicitly enable demo mode.'}
            </p>
            {analysisMode === 'demo' && <p className="demo-notice">Demo example: this sample analysis is fixed and does not reflect the idea you enter.</p>}
            {analysisMode === 'live' && analysisDailyLimit && (
              <p className="field-hint">Pilot limit: up to {analysisDailyLimit} live AI analyses per account every 24 hours.</p>
            )}
            <div className="profile-form-grid">
              <label>Innovation domain
                <select value={selectedDomainId} onChange={e => setSelectedDomainId(e.target.value)}>
                  {validationDomains.map(domain => <option key={domain.id} value={domain.id}>{domain.name}</option>)}
                </select>
              </label>
              <label>Validation track
                <select value={selectedTrackId} onChange={e => setSelectedTrackId(e.target.value)}>
                  {validationTracks.map(track => <option key={track.id} value={track.id}>{track.name}</option>)}
                </select>
              </label>
            </div>
            <label className="field-label" htmlFor="validation-idea">What problem are you exploring?</label>
            <textarea
              id="validation-idea"
              maxLength={8000}
              aria-describedby="validation-idea-hint"
              placeholder="Describe who has the problem, when it happens, and how they handle it today."
              value={idea}
              onChange={e => setIdea(e.target.value)}
            />
            <div className="field-hint" id="validation-idea-hint">
              <span>Specific customer details lead to more useful questions.</span>
              <span>{idea.length}/8000</span>
            </div>

            <button
              className="primary"
              onClick={analyze}
              disabled={loading || !idea.trim() || analysisMode === 'unconfigured'}
            >
              {loading
                ? 'Building your brief...'
                : 'Generate validation brief'}
            </button>

            {analysisError && (
              <p className="feedback error" role="alert">{analysisError}</p>
            )}

            {analysis && (
              <Analysis a={analysis} />
            )}

            <h3 className="subsection-title">Previous validation briefs</h3>
            {analysisHistoryError && (
              <p className="feedback error" role="alert">{analysisHistoryError}</p>
            )}
            {analysisHistory.length === 0 && !analysisHistoryError && (
              <p>No saved analyses for this startup yet.</p>
            )}
            {analysisHistory.map(item => (
              <button
                className="history-item"
                key={item.id}
                onClick={() => {
                  setIdea(item.idea);
                  setAnalysis(item.result);
                  setAnalysisError('');
                }}
              >
                <span>{item.idea}</span>
                <b>{item.result?.overall_score ?? '—'}/100</b>
                <small>{new Date(item.created_at).toLocaleString()}</small>
              </button>
            ))}

          </Card>
        )}

        {active === 'Evidence' && (
          <Card title="Evidence and traceability" icon={<Target />}>
            <section className="feature-intro">
              <span className="eyebrow">VALIDATION LAB · EVIDENCE</span>
              <h2>Separate verified findings from assumptions and feedback.</h2>
              <p>Add sources you can trace, and classify whether they support or challenge the idea.</p>
            </section>

            {evidenceSummary && (
              <p className="demo-notice">Confidence: <b>{evidenceSummary.confidence}</b></p>
            )}
            {evidenceError && <p className="feedback error" role="alert">{evidenceError}</p>}

            <form onSubmit={saveEvidence}>
              <div className="profile-form-grid">
                <label>Evidence type
                  <select value={evidenceForm.evidence_type} onChange={e => setEvidenceForm({ ...evidenceForm, evidence_type: e.target.value })}>
                    {['scientific_research','existing_patent','government_dataset','customer_survey','experiment','ai_hypothesis','manual'].map(type => (
                      <option key={type} value={type}>{type.replaceAll('_', ' ')}</option>
                    ))}
                  </select>
                </label>
                <label>Classification
                  <select value={evidenceForm.stance} onChange={e => setEvidenceForm({ ...evidenceForm, stance: e.target.value })}>
                    {['supporting','contradictory','missing','neutral'].map(stance => <option key={stance} value={stance}>{stance}</option>)}
                  </select>
                </label>
                <label>Verification
                  <select value={evidenceForm.verification_status} onChange={e => setEvidenceForm({ ...evidenceForm, verification_status: e.target.value })}>
                    {['verified_external','user_provided','customer_feedback','experiment_result','ai_generated','unverified'].map(status => (
                      <option key={status} value={status}>{status.replaceAll('_', ' ')}</option>
                    ))}
                  </select>
                </label>
                <label>Source name
                  <input value={evidenceForm.source_name} onChange={e => setEvidenceForm({ ...evidenceForm, source_name: e.target.value })} placeholder="Research database, survey, or report" />
                </label>
                <label className="profile-field-wide">Source URL
                  <input type="url" value={evidenceForm.source_url} onChange={e => setEvidenceForm({ ...evidenceForm, source_url: e.target.value })} placeholder="https://" />
                </label>
                <label>Evidence title
                  <input value={evidenceForm.title} onChange={e => setEvidenceForm({ ...evidenceForm, title: e.target.value })} />
                </label>
                <label>Claim or question
                  <input value={evidenceForm.claim} onChange={e => setEvidenceForm({ ...evidenceForm, claim: e.target.value })} />
                </label>
                <label className="profile-field-wide">Description
                  <textarea value={evidenceForm.description} onChange={e => setEvidenceForm({ ...evidenceForm, description: e.target.value })} placeholder="Describe what was found and how it relates to the idea." />
                </label>
              </div>
              <button className="primary" type="submit" disabled={evidenceLoading || !selectedStartupId}>
                {evidenceLoading ? 'Saving evidence...' : 'Add evidence'}
              </button>
            </form>

            <h3 className="subsection-title">Evidence records</h3>
            {evidenceLoading && <p role="status">Loading evidence...</p>}
            {!evidenceLoading && evidenceRecords.length === 0 && <p>No evidence records have been added yet.</p>}
            {evidenceRecords.map(record => (
              <article className="experience" key={record.id}>
                <span className="tag">{record.evidence_type.replaceAll('_', ' ')}</span>
                <h3>{record.title || record.source_name}</h3>
                <p>{record.description}</p>
                <p><b>{record.stance}</b> · {record.verification_status.replaceAll('_', ' ')}</p>
                {record.source_url && <a href={record.source_url} target="_blank" rel="noreferrer">Open source</a>}
                <button className="secondary" type="button" onClick={() => deleteEvidence(record.id)}>Delete</button>
              </article>
            ))}
          </Card>
        )}

        {active === 'Founder Experiences' && (
          <Card
            title="Learn from founder history"
            icon={<Users />}
          >

            {experiencesLoading && <p role="status">Loading founder experiences...</p>}
            {experiencesError && (
              <p className="feedback error" role="alert">{experiencesError}</p>
            )}
            {!experiencesLoading && !experiencesError && experiences.length === 0 && (
              <p>No founder experiences are available yet.</p>
            )}
            {experiences.map(e => (
              <article
                className="experience"
                key={e.id}
              >

                <span className="tag">
                  {e.industry}
                </span>

                <h3>{e.title}</h3>

                <p>{e.situation}</p>

                <b>Action:</b>
                <p>{e.action_taken}</p>

                <b>Result:</b>
                <p>{e.result}</p>

                <b>Learning:</b>
                <p>{e.learning}</p>

              </article>
            ))}

          </Card>
        )}

        {active === 'Documentation' && (
          <Card
            title="Documentation, step by step"
            icon={<BookOpen />}
          >

            {docsLoading && <p role="status">Loading documentation guides...</p>}
            {docsError && (
              <p className="feedback error" role="alert">{docsError}</p>
            )}
            {!docsLoading && !docsError && docs.length === 0 && (
              <p>No documentation guides are available yet.</p>
            )}
            {docs.map(d => (
              <article
                className="doc"
                key={d.id}
              >

                <h3>{d.title}</h3>

                <span className="tag">
                  {d.category}
                </span>

                <p>
                  <b>Why it is needed:</b> {d.why_needed}
                </p>

                <p>
                  <b>When it is needed:</b> {d.when_needed}
                </p>

                <p>
                  <b>Who needs it:</b> {d.who_needs_it}
                </p>

                <p>
                  <b>Steps:</b> {d.steps}
                </p>

                {d.official_reference && (
                  <p>
                    <b>Official Reference:</b>{' '}
                    {d.official_reference}
                  </p>
                )}

              </article>
            ))}

          </Card>
        )}

        {active === 'Community' && (
          <Card title="FounderHub community" icon={<Users />}>
            <Community user={user} onUserChange={onUserChange} />
          </Card>
        )}

        {active === 'Patent Intelligence' && (
          <Card title="Patent Intelligence" icon={<Microscope />}>
            <PatentIntelligence
              startupId={selectedStartupId}
              initialIdea={selectedStartupId
                ? [
                    startup.name,
                    startup.tagline,
                    startup.problem,
                    startup.solution,
                    startup.target_customer
                  ].filter(Boolean).join('. ')
                : idea}
            />
          </Card>
        )}

        {active === 'Roadmap' && (
          <Card
            title="Founder roadmap"
            icon={<ArrowRight />}
          >

            {!selectedStartupId && <p>Select or create a startup to view its roadmap.</p>}
            {roadmapLoading && <p role="status">Loading roadmap...</p>}
            {roadmapError && <p className="feedback error" role="alert">{roadmapError}</p>}
            {!roadmapLoading && selectedStartupId && roadmapTasks.length === 0 && !roadmapError && (
              <p>No roadmap tasks found. Rerun the schema setup to seed tasks for existing startups.</p>
            )}
            {roadmapTasks.length > 0 && (
              <div className="steps">
                {roadmapTasks.map((task, index) => (
                  <button
                    className={`step roadmap-task${task.completed ? ' completed' : ''}`}
                    key={task.id}
                    onClick={() => toggleRoadmapTask(task)}
                    aria-pressed={task.completed}
                  >
                    <div>{index + 1}</div>
                    <section>
                      <b>{task.title}</b>
                      <p><span className="tag">{task.stage}</span> {task.description}</p>
                    </section>
                    <CheckCircle size={18} />
                  </button>
                ))}
              </div>
            )}

          </Card>
        )}

        {active === 'Experiments' && (
          <Card
            title="Experiment journal"
            icon={<FlaskConical />}
          >
            <section className="feature-intro feature-experiments">
              <span className="eyebrow">VALIDATION LAB · LEARN BY DOING</span>
              <h2>Make your next test small enough to run.</h2>
              <p>Write down what you believe, what you will try, and what the result teaches you. Progress comes from learning, not guessing.</p>
            </section>

            {!selectedStartupId && <p>Select or create a startup before adding experiments.</p>}
            <form onSubmit={saveExperiment} className="experiment-form">
              <label className="field-label">What do you believe?
                <input
                  placeholder="We believe [specific customer] struggles with [problem]."
                  value={experimentForm.hypothesis}
                  onChange={event => setExperimentForm({ ...experimentForm, hypothesis: event.target.value })}
                  required
                />
              </label>
              <label className="field-label">What small test will you run?
                <textarea
                  placeholder="Who will you talk to, what will you show them, or what will you measure?"
                  value={experimentForm.experiment}
                  onChange={event => setExperimentForm({ ...experimentForm, experiment: event.target.value })}
                />
              </label>
              <div className="experiment-reflection-grid">
                <label className="field-label">What happened?
                  <textarea
                    placeholder="Record observations or results."
                    value={experimentForm.result}
                    onChange={event => setExperimentForm({ ...experimentForm, result: event.target.value })}
                  />
                </label>
                <label className="field-label">What did you learn?
                  <textarea
                    placeholder="What did the evidence change or confirm?"
                    value={experimentForm.learning}
                    onChange={event => setExperimentForm({ ...experimentForm, learning: event.target.value })}
                  />
                </label>
              </div>
              <label className="field-label">What will you do next?
                <textarea
                  placeholder="Repeat, adjust, or explore a different assumption?"
                  value={experimentForm.next_action}
                  onChange={event => setExperimentForm({ ...experimentForm, next_action: event.target.value })}
                />
              </label>
              <label className="visibility-toggle">
                <input
                  type="checkbox"
                  checked={experimentForm.is_public}
                  onChange={event => setExperimentForm({ ...experimentForm, is_public: event.target.checked })}
                />
                <span>Share this experiment with the community for feedback</span>
              </label>
              <small className="privacy-hint">Experiments stay private unless you choose to share them.</small>
              <button
                className="primary"
                type="submit"
                disabled={savingExperiment || !selectedStartupId}
              >
                <Plus size={17} />
                {savingExperiment ? 'Saving...' : 'Save this experiment'}
              </button>
            </form>
            {experimentMessage && (
              <p className={`feedback ${experimentMessage.type}`} role={experimentMessage.type === 'error' ? 'alert' : 'status'}>
                {experimentMessage.text}
              </p>
            )}
            {experimentsLoading && <p role="status">Loading experiments...</p>}
            {experimentsError && <p className="feedback error" role="alert">{experimentsError}</p>}
            {!experimentsLoading && selectedStartupId && experiments.length === 0 && !experimentsError && (
              <p>No experiments recorded for this startup yet.</p>
            )}
            {experiments.map(experiment => (
              <article className="experience" key={experiment.id}>
                <div className="inline-actions">
                  <h3>{experiment.hypothesis}</h3>
                  <select
                    aria-label={`Status for ${experiment.hypothesis}`}
                    value={experiment.status}
                    onChange={event => updateExperimentStatus(experiment, event.target.value)}
                  >
                    {['Planned', 'In Progress', 'Completed', 'Abandoned'].map(status => (
                      <option key={status} value={status}>{status}</option>
                    ))}
                  </select>
                </div>
                {experiment.experiment && <p><b>Experiment:</b> {experiment.experiment}</p>}
                {experiment.result && <p><b>Result:</b> {experiment.result}</p>}
                {experiment.learning && <p><b>Learning:</b> {experiment.learning}</p>}
                {experiment.next_action && <p><b>Next action:</b> {experiment.next_action}</p>}
                <button className="danger" onClick={() => deleteExperiment(experiment.id)}>
                  Delete
                </button>
              </article>
            ))}

          </Card>
        )}

        {active === 'OCR Documents' && (
          <Card
            title="Tesseract OCR"
            icon={<Upload />}
          >

            <p>
              Upload a document image and extract
              its text locally with Tesseract.
            </p>

            {!selectedStartupId && <p>Select or create a startup before uploading a document.</p>}
            <input
              type="file"
              accept="image/png,image/jpeg,image/webp,image/tiff,image/bmp"
              onChange={uploadOcrImage}
              disabled={!selectedStartupId || ocrLoading}
            />
            {ocrLoading && <p role="status">Extracting text...</p>}
            {ocrError && <p className="feedback error" role="alert">{ocrError}</p>}
            {ocrText && (
              <div className="ocr-result">
                <h3>Extracted text</h3>
                <pre>{ocrText}</pre>
              </div>
            )}
            {ocrDocuments.length > 0 && (
              <>
                <h3>Saved documents</h3>
                {ocrDocuments.map(document => (
                  <article className="doc" key={document.id}>
                    <b>{document.file_name}</b>
                    <span className="tag">{document.status}</span>
                    <small>{new Date(document.created_at).toLocaleString()}</small>
                    {document.extracted_text && (
                      <details>
                        <summary>View extracted text</summary>
                        <pre>{document.extracted_text}</pre>
                      </details>
                    )}
                  </article>
                ))}
              </>
            )}

          </Card>
        )}

      </main>

    </div>
  );
}

function App() {
  const [user, setUser] = useState(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [sessionError, setSessionError] = useState('');
  const [route, setRoute] = useState(
    () => `${window.location.pathname}${window.location.search}${window.location.hash}`
  );

  function navigate(path, replace = false) {
    if (replace) {
      window.history.replaceState({}, '', path);
    } else {
      window.history.pushState({}, '', path);
    }
    setRoute(`${window.location.pathname}${window.location.search}${window.location.hash}`);
  }

  function authenticatedReturnPath(currentRoute = route) {
    const currentUrl = new URL(currentRoute, window.location.origin);
    const requestedPath = currentUrl.searchParams.get('next');
    const fallbackPath = currentUrl.pathname === '/app'
      ? `${currentUrl.pathname}${currentUrl.search}`
      : '/app';
    const candidate = requestedPath || fallbackPath;
    try {
      const target = new URL(candidate, window.location.origin);
      if (target.origin === window.location.origin && target.pathname === '/app') {
        return `${target.pathname}${target.search}`;
      }
    } catch {
      return '/app';
    }
    return '/app';
  }

  function handleAuthenticated(account) {
    setUser(account);
    navigate(authenticatedReturnPath(), true);
  }

  useEffect(() => {
    const handlePopState = () => {
      setRoute(`${window.location.pathname}${window.location.search}${window.location.hash}`);
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const token = window.sessionStorage.getItem('founderhub_access_token');
    if (!token) {
      setCheckingSession(false);
      return () => { cancelled = true; };
    }

    apiFetch(`${API}/api/auth/me`)
      .then(readResponse)
      .then(account => {
        if (!cancelled) setUser(account);
      })
      .catch(error => {
        if (!cancelled) {
          setSessionError(error.message || 'Could not verify your session.');
          window.sessionStorage.removeItem('founderhub_access_token');
        }
      })
      .finally(() => {
        if (!cancelled) setCheckingSession(false);
      });

    return () => { cancelled = true; };
  }, []);

  const currentUrl = new URL(route, window.location.origin);
  const pathname = currentUrl.pathname.replace(/\/+$/, '') || '/';
  const resetRequested = currentUrl.searchParams.has('reset_token');
  const isAuthRoute = ['/login', '/register'].includes(pathname) || resetRequested;
  const isPublicRoute = !resetRequested
    && (pathname === '/' || pathname === '/domains' || pathname.startsWith('/domains/'));

  useEffect(() => {
    if (user && isAuthRoute) {
      navigate(authenticatedReturnPath(route), true);
    }
  }, [user, isAuthRoute, route]);

  useEffect(() => {
    if (!checkingSession && !user && !isPublicRoute && !isAuthRoute) {
      const intendedPath = `${pathname}${currentUrl.search}`;
      navigate(`/login?next=${encodeURIComponent(intendedPath)}`, true);
    }
  }, [checkingSession, user, isPublicRoute, isAuthRoute, pathname, currentUrl.search]);

  function signOut() {
    window.sessionStorage.removeItem('founderhub_access_token');
    setUser(null);
    setSessionError('');
    navigate('/login', true);
  }

  if (isPublicRoute) {
    return <PublicSite path={route} user={user} onNavigate={navigate} />;
  }
  if (checkingSession && !user) {
    return <main className="auth-page"><p role="status">Checking your session...</p></main>;
  }
  if (isAuthRoute && !user) {
    const initialMode = pathname === '/register' ? 'register' : 'login';
    return (
      <AuthPage
        initialError={sessionError}
        initialMode={initialMode}
        onAuthenticated={handleAuthenticated}
      />
    );
  }
  if (!user) {
    return <main className="auth-page"><p role="status">Taking you to sign in...</p></main>;
  }
  return <Workspace user={user} onUserChange={setUser} onLogout={signOut} />;
}

createRoot(
  document.getElementById('root')
).render(<App />);
