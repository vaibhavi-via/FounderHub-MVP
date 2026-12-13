import React, { useEffect, useState } from 'react';
import { API, apiFetch } from './api';

export default function AuthPage({ initialError = '', initialMode = 'login', onAuthenticated }) {
  const initialResetToken = new URLSearchParams(window.location.search).get('reset_token') || '';
  const routeMode = window.location.pathname === '/register' ? 'register' : initialMode;
  const [mode, setMode] = useState(initialResetToken ? 'reset' : routeMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [inviteOnly, setInviteOnly] = useState(true);
  const [confirmPassword, setConfirmPassword] = useState('');
  const [resetToken, setResetToken] = useState(initialResetToken);
  const [error, setError] = useState(initialError);
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let cancelled = false;
    apiFetch(`${API}/api/auth/registration-config`)
      .then(response => {
        if (!response.ok) throw new Error('Could not load registration settings.');
        return response.json();
      })
      .then(config => {
        if (!cancelled) setInviteOnly(config.invite_only === true);
      })
      .catch(() => {
        // Keep the invite field visible if the public registration mode cannot be loaded.
      });
    return () => { cancelled = true; };
  }, []);

  async function submit(event) {
    event.preventDefault();
    setError('');
    setNotice('');
    if (mode === 'reset' && password !== confirmPassword) {
      setError('The passwords do not match.');
      return;
    }
    if (mode === 'register' && inviteOnly && !inviteCode.trim()) {
      setError('Enter the pilot invite code you received.');
      return;
    }
    setSaving(true);
    try {
      const endpoint = mode === 'forgot'
        ? 'password-reset/request'
        : mode === 'reset'
          ? 'password-reset/complete'
          : mode === 'login' ? 'login' : 'register';
      const body = mode === 'forgot'
        ? { email: email.trim() }
        : mode === 'reset'
          ? { token: resetToken, password }
          : {
              ...(mode === 'register' ? { name: name.trim() } : {}),
              ...(mode === 'register' && inviteOnly ? { invite_code: inviteCode.trim() } : {}),
              email: email.trim(),
              password
            };
      const response = await apiFetch(`${API}/api/auth/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (HTTP ${response.status}).`);
      }
      if (mode === 'forgot') {
        setNotice(data.detail || 'If an account exists, reset instructions are on their way.');
        return;
      }
      if (mode === 'reset') {
        setMode('login');
        setPassword('');
        setConfirmPassword('');
        setResetToken('');
        window.history.replaceState({}, '', window.location.pathname);
        setNotice('Password updated. Sign in with your new password.');
        return;
      }
      window.sessionStorage.setItem('founderhub_access_token', data.access_token);
      onAuthenticated(data.user);
    } catch (requestError) {
      setError(requestError.message || 'Could not authenticate.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="logo">F</div>
        <span className="eyebrow">FOUNDERHUB COMMUNITY</span>
        <h1>
          {mode === 'login' ? 'Welcome back'
            : mode === 'register' ? 'Create your account'
              : mode === 'forgot' ? 'Reset your password'
                : 'Choose a new password'}
        </h1>
        <p>
          {mode === 'forgot'
            ? 'Enter your account email and we’ll send a reset link if an account exists.'
            : mode === 'reset'
              ? 'Choose a new password with at least 12 characters.'
              : 'Meet founders, discover early-stage startups, and share useful feedback.'}
        </p>
        <form onSubmit={submit}>
          {mode === 'register' && (
            <label>
              Name
              <input
                autoComplete="name"
                maxLength={120}
                value={name}
                onChange={event => setName(event.target.value)}
                required
              />
            </label>
          )}
          {mode === 'register' && inviteOnly && (
            <label>
              Pilot invite code
              <input
                autoComplete="one-time-code"
                maxLength={128}
                value={inviteCode}
                onChange={event => setInviteCode(event.target.value)}
                required
              />
              <small>Use the private code shared with your test group.</small>
            </label>
          )}
          {mode !== 'reset' && (
            <label>
              Email
              <input
                autoComplete="email"
                type="email"
                maxLength={255}
                value={email}
                onChange={event => setEmail(event.target.value)}
                required
              />
            </label>
          )}
          {mode !== 'forgot' && (
            <label>
              {mode === 'reset' ? 'New password' : 'Password'}
              <input
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                type="password"
                minLength={mode === 'login' ? 1 : 12}
                maxLength={128}
                value={password}
                onChange={event => setPassword(event.target.value)}
                required
              />
              {mode !== 'login' && <small>Use at least 12 characters.</small>}
            </label>
          )}
          {mode === 'reset' && (
            <label>
              Confirm new password
              <input
                autoComplete="new-password"
                type="password"
                minLength={12}
                maxLength={128}
                value={confirmPassword}
                onChange={event => setConfirmPassword(event.target.value)}
                required
              />
            </label>
          )}
          {mode === 'login' && (
            <button className="auth-link" type="button" onClick={() => { setMode('forgot'); setError(''); setNotice(''); }}>
              Forgot your password?
            </button>
          )}
          {error && <p className="feedback error" role="alert">{error}</p>}
          {notice && <p className="feedback success" role="status">{notice}</p>}
          <button className="primary" type="submit" disabled={saving}>
            {saving ? 'Please wait...'
              : mode === 'login' ? 'Sign in'
                : mode === 'register' ? 'Create account'
                  : mode === 'forgot' ? 'Send reset link' : 'Update password'}
          </button>
        </form>
        <button className="auth-switch" type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); setNotice(''); }}>
          {mode === 'login'
            ? inviteOnly ? 'Have a pilot invite? Create an account' : 'New to FounderHub? Create an account'
            : 'Already registered? Sign in'}
        </button>
        <a className="auth-switch auth-home-link" href="/">Back to FounderBase home</a>
        <p className="auth-privacy">Your email is private and is never shown on public profiles.</p>
      </section>
    </main>
  );
}
