import React, { useEffect, useState } from 'react';
import { API, apiFetch } from './api';
import './patent-intelligence.css';

const PATENT_STOP_WORDS = new Set([
  'a', 'an', 'and', 'app', 'based', 'by', 'for', 'from', 'help', 'helps',
  'in', 'into', 'of', 'on', 'or', 'platform', 'solution', 'startup', 'system',
  'that', 'the', 'their', 'to', 'using', 'with'
]);
const PATENT_RESULT_LIMIT = 5;

function previewSearchTerms(value) {
  const words = value.toLowerCase().match(/[a-z0-9][a-z0-9-]{1,}/g) || [];
  return [...new Set(words.filter(word => !PATENT_STOP_WORDS.has(word)))].slice(0, 8);
}

async function readResponse(response) {
  let payload;
  try {
    payload = response.status === 204 ? null : await response.json();
  } catch {
    throw new Error(`Server returned an invalid response (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    throw new Error(
      payload && typeof payload.detail === 'string'
        ? payload.detail
        : `Request failed (HTTP ${response.status}).`
    );
  }
  return payload;
}

function PatentInsights({ title, insights, patentsByNumber }) {
  if (!insights?.length) return null;
  return (
    <section className="patent-insights">
      <h3>{title}</h3>
      <ul>
        {insights.map((item, index) => {
          const text = typeof item === 'string' ? item : item.insight;
          const references = typeof item === 'string'
            ? []
            : item.evidence_publication_numbers || [];
          return (
            <li key={`${title}-${index}`}>
              <p>{text}</p>
              {references.length > 0 && (
                <small>
                  Evidence:{' '}
                  {references.map((publicationNumber, referenceIndex) => {
                    const patent = patentsByNumber.get(publicationNumber);
                    return (
                      <React.Fragment key={publicationNumber}>
                        {referenceIndex > 0 && ', '}
                        {patent ? (
                          <a
                            href={patent.source_reference}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {publicationNumber}
                          </a>
                        ) : publicationNumber}
                      </React.Fragment>
                    );
                  })}
                </small>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function PatentIntelligence({ startupId, initialIdea }) {
  const [idea, setIdea] = useState((initialIdea || '').slice(0, 8000));
  const [searchKeyword, setSearchKeyword] = useState('');
  const [quotaAcknowledged, setQuotaAcknowledged] = useState(false);
  const [report, setReport] = useState(null);
  const [reports, setReports] = useState([]);
  const [searching, setSearching] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [error, setError] = useState('');
  const [historyError, setHistoryError] = useState('');
  const [status, setStatus] = useState(null);
  const [statusError, setStatusError] = useState('');

  useEffect(() => {
    if (initialIdea) setIdea(initialIdea.slice(0, 8000));
    setSearchKeyword('');
  }, [initialIdea, startupId]);

  useEffect(() => {
    let cancelled = false;
    setReport(null);
    setReports([]);
    const query = startupId
      ? `?startup_id=${encodeURIComponent(startupId)}`
      : '';

    async function loadHistory() {
      setHistoryLoading(true);
      setHistoryError('');
      setStatusError('');
      try {
        const historyResponse = await apiFetch(`${API}/api/patents/reports${query}`);
        const history = await readResponse(historyResponse);
        if (!Array.isArray(history)) {
          throw new Error('The patent reports endpoint returned an unexpected response.');
        }
        if (!cancelled) {
          setReports(history);
          setReport(current => {
            if (current && history.some(item => item.id === current.id)) return current;
            return history[0] || null;
          });
        }
      } catch (loadError) {
        if (!cancelled) {
          setHistoryError(loadError.message || 'Could not load saved patent reports.');
        }
      } finally {
        if (!cancelled) setHistoryLoading(false);
      }

      try {
        const statusResponse = await apiFetch(`${API}/api/patents/status`);
        const currentStatus = await readResponse(statusResponse);
        if (!cancelled) setStatus(currentStatus);
      } catch (loadError) {
        if (!cancelled) {
          setStatusError(loadError.message || 'Could not load patent service status.');
        }
      }
    }

    loadHistory();
    return () => { cancelled = true; };
  }, [startupId]);

  async function search(event) {
    event.preventDefault();
    if (!idea.trim() && !searchKeyword.trim()) {
      setError('Enter a startup idea or a technical search keyword.');
      return;
    }
    if (!searchTerms.length) {
      setError('Add a specific technical term, such as a technology, method, or product component.');
      return;
    }
    if (!quotaAcknowledged) {
      setError('Review and confirm the search quota notice before searching.');
      return;
    }

    setSearching(true);
    setError('');
    try {
      const response = await apiFetch(`${API}/api/patents/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          idea: idea.trim() || undefined,
          search_keyword: searchKeyword.trim() || undefined,
          limit: PATENT_RESULT_LIMIT,
          ...(startupId ? { startup_id: startupId } : {})
        })
      });
      const savedReport = await readResponse(response);
      setReport(savedReport);
      setReports(current => [
        savedReport,
        ...current.filter(item => item.id !== savedReport.id)
      ]);
    } catch (searchError) {
      setError(searchError.message || 'Could not search public patent records.');
    } finally {
      setSearching(false);
    }
  }

  const patents = report?.patents || [];
  const patentsByNumber = new Map(
    patents.map(patent => [patent.publication_number, patent])
  );
  const analysis = report?.analysis;
  const searchTerms = previewSearchTerms(searchKeyword.trim() || idea);

  return (
    <div className="patent-intelligence">
      <section className="patent-intro">
        <div>
          <span className="tag">PUBLIC PATENT EVIDENCE</span>
          <h2>Explore existing technology</h2>
          <p>
            Search Google Public Patents, review the source records, and get
            evidence-linked research guidance. This is not a legal opinion.
          </p>
        </div>
        {status && (
          <div className={`patent-service-status${status.search_configured ? ' ready' : ''}`}>
            <b>Patent search: {status.search_configured ? 'configured' : 'setup required'}</b>
            <span>AI evidence analysis: {status.analysis_enabled ? 'enabled' : 'not enabled'}</span>
          </div>
        )}
      </section>

      {statusError && <p className="feedback error" role="alert">{statusError}</p>}

      <form className="patent-search-form" onSubmit={search}>
        <label htmlFor="patent-idea">Startup idea or technology context</label>
        <textarea
          id="patent-idea"
          value={idea}
          onChange={event => setIdea(event.target.value)}
          maxLength={8000}
          placeholder="Describe your startup idea. This helps make sense of the patent results."
        />
        <label htmlFor="patent-keywords">Focused patent search terms</label>
        <input
          id="patent-keywords"
          value={searchKeyword}
          onChange={event => setSearchKeyword(event.target.value)}
          maxLength={200}
          placeholder="e.g. adaptive exam preparation, spaced repetition"
        />
        <p className="patent-keyword-preview" aria-live="polite">
          {searchTerms.length
            ? <>Search will use: <b>{searchTerms.join(', ')}</b></>
            : 'Add a technical phrase to preview the search terms.'}
        </p>
        <aside className="patent-quota-notice" role="note">
          <b>Search quota notice</b>
          <p>A broad search can scan about 237 GB (about 24% of the 1 TB monthly BigQuery Sandbox query quota). Showing fewer results does not reduce the table scan. Each query is capped at 300 GB. Use a Sandbox project with no billing account and keep search terms specific.</p>
          <label>
            <input
              type="checkbox"
              checked={quotaAcknowledged}
              onChange={event => setQuotaAcknowledged(event.target.checked)}
            />
            I understand this search uses BigQuery query quota.
          </label>
        </aside>
        <button className="primary" type="submit" disabled={searching || !quotaAcknowledged || !searchTerms.length}>
          {searching ? 'Searching public patents...' : `Search up to ${PATENT_RESULT_LIMIT} patents`}
        </button>
      </form>

      {searching && <p role="status">Searching the Google Public Patents dataset...</p>}
      {error && <p className="feedback error" role="alert">{error}</p>}

      <section className="patent-history">
        <div className="patent-section-heading">
          <h3>Saved reports</h3>
          <span>{startupId ? 'For this startup' : 'Your reports'}</span>
        </div>
        {historyLoading && <p role="status">Loading saved reports...</p>}
        {historyError && <p className="feedback error" role="alert">{historyError}</p>}
        {!historyLoading && !historyError && reports.length === 0 && (
          <p>No patent reports saved yet.</p>
        )}
        {reports.length > 0 && (
          <div className="patent-report-list">
            {reports.map(item => (
              <button
                className={`patent-report-option${report?.id === item.id ? ' selected' : ''}`}
                key={item.id}
                type="button"
                onClick={() => setReport(item)}
              >
                <span>{item.search_keyword}</span>
                <small>{new Date(item.created_at).toLocaleString()}</small>
              </button>
            ))}
          </div>
        )}
      </section>

      {report && (
        <div className="patent-report">
          <div className="patent-section-heading">
            <h2>Patent search results</h2>
            <span>{patents.length} record{patents.length === 1 ? '' : 's'} · new searches cap at {PATENT_RESULT_LIMIT}</span>
          </div>
          <details className="patent-search-context">
            <summary>View search context</summary>
            <p><b>Idea:</b> {report.idea}</p>
            <p><b>Search terms:</b> {report.search_keyword}</p>
          </details>

          {patents.length === 0 && (
            <p className="patent-empty">
              No matching patent records were found. Try a more specific technical
              keyword; an empty search does not show that an idea is novel.
            </p>
          )}
          {patents.length > 0 && (
            <div className="patent-results">
              {patents.map(patent => (
                <article className="patent-result" key={patent.publication_number}>
                  <div className="patent-result-heading">
                    <h3>{patent.title || 'Untitled patent record'}</h3>
                    <span>{patent.country || 'Country not listed'}</span>
                  </div>
                  <p className="patent-number">
                    <a href={patent.source_reference} target="_blank" rel="noreferrer">
                      {patent.publication_number}
                    </a>
                  </p>
                  <p className="patent-abstract-preview">
                    {patent.abstract
                      ? `${patent.abstract.slice(0, 260).trim()}${patent.abstract.length > 260 ? '…' : ''}`
                      : 'No abstract is available in this record.'}
                  </p>
                  <div className="patent-result-meta">
                    <span>Filed {patent.filing_date || 'date not listed'}</span>
                    <span>Published {patent.publication_date || 'date not listed'}</span>
                  </div>
                  {patent.abstract && (
                    <details className="patent-full-abstract">
                      <summary>Read full abstract</summary>
                      <p>{patent.abstract}</p>
                    </details>
                  )}
                  <a className="patent-source-link" href={patent.source_reference} target="_blank" rel="noreferrer">
                    Open source record ↗
                  </a>
                </article>
              ))}
            </div>
          )}

          {analysis ? (
            <section className="patent-analysis">
              <div className="patent-analysis-heading">
                <div>
                  <span className="tag">AI RESEARCH NOTES</span>
                  <h2>What to take away</h2>
                </div>
                <small>Based on up to 3 of the strongest matches</small>
              </div>
              <p className="patent-analysis-summary">{analysis.summary}</p>
              <div className="patent-quick-findings">
                <PatentInsights
                  title="Closest match"
                  insights={analysis.similar_innovations?.slice(0, 1).map(item => {
                    const patent = patentsByNumber.get(item.publication_number);
                    return {
                      insight: `${patent?.title || item.publication_number}: ${item.comparison}`,
                      evidence_publication_numbers: [item.publication_number]
                    };
                  })}
                  patentsByNumber={patentsByNumber}
                />
                <PatentInsights
                  title="One area to investigate"
                  insights={analysis.technology_gaps?.slice(0, 1)}
                  patentsByNumber={patentsByNumber}
                />
              </div>
              <details className="patent-analysis-details">
                <summary>View the full evidence breakdown</summary>
                <PatentInsights
                  title="Additional similar innovations"
                  insights={analysis.similar_innovations?.slice(1).map(item => {
                    const patent = patentsByNumber.get(item.publication_number);
                    return {
                      insight: `${patent?.title || item.publication_number}: ${item.comparison}`,
                      evidence_publication_numbers: [item.publication_number]
                    };
                  })}
                  patentsByNumber={patentsByNumber}
                />
                <PatentInsights title="Technology trends" insights={analysis.technology_trends} patentsByNumber={patentsByNumber} />
                <PatentInsights title="Existing technical approaches" insights={analysis.technical_approaches} patentsByNumber={patentsByNumber} />
                <PatentInsights title="Other technology gaps to research" insights={analysis.technology_gaps?.slice(1)} patentsByNumber={patentsByNumber} />
                <PatentInsights title="Differentiation opportunities" insights={analysis.differentiation_opportunities} patentsByNumber={patentsByNumber} />
                {analysis.further_research_questions?.length > 0 && (
                  <section className="patent-insights">
                    <h3>Further research questions</h3>
                    <ul>{analysis.further_research_questions.map((item, index) => <li key={index}>{item}</li>)}</ul>
                  </section>
                )}
                {analysis.software_mvp_recommendations?.length > 0 && (
                  <section className="patent-insights">
                    <h3>Suggested MVP features</h3>
                    <ul>{analysis.software_mvp_recommendations.map((item, index) => <li key={index}>{item}</li>)}</ul>
                  </section>
                )}
                {analysis.assumptions?.length > 0 && (
                  <section className="patent-assumptions">
                    <h3>Assumptions to validate</h3>
                    <ul>{analysis.assumptions.map((item, index) => <li key={index}>{item}</li>)}</ul>
                  </section>
                )}
              </details>
              <p className="patent-limitations">{analysis.limitations}</p>
            </section>
          ) : patents.length > 0 && (
            <p className="patent-analysis-unavailable" role="status">
              {report.analysis_error || 'AI analysis was not generated for this report.'}
            </p>
          )}
          {analysis && report.analysis_error && (
            <p className="patent-analysis-unavailable" role="status">{report.analysis_error}</p>
          )}
        </div>
      )}
    </div>
  );
}

export default PatentIntelligence;
