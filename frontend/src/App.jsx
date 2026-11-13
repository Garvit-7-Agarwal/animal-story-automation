import React, { useEffect, useState, useRef } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  Clock,
  DollarSign,
  Film,
  History,
  Lock,
  LogOut,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Upload,
  User,
  Youtube,
} from 'lucide-react';

const TABS = [
  { id: 'overview', label: 'Overview', icon: Activity },
  { id: 'story', label: 'Story Studio', icon: BookOpen },
  { id: 'video', label: 'Video Studio', icon: Film },
  { id: 'audience', label: 'Audience Intelligence', icon: BarChart3 },
  { id: 'automation', label: 'Automation', icon: Clock },
  { id: 'costs', label: 'API & Cost Guard', icon: DollarSign },
  { id: 'history', label: 'History', icon: History },
];

const TOKEN_KEY = 'animal_story_access_token';

function getStoredToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

function setStoredToken(token) {
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_KEY);
    }
  } catch {}
}

async function api(path, options = {}, onAuthError = null) {
  const token = getStoredToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  let res;
  try {
    res = await fetch(path, {
      credentials: 'same-origin',
      ...options,
      headers,
    });
  } catch (netErr) {
    throw new Error(netErr.message || 'Network connection failed');
  }

  if (res.status === 401) {
    setStoredToken('');
    if (onAuthError) {
      onAuthError();
    }
    const err = await res.json().catch(() => ({ detail: 'Unauthorized' }));
    throw new Error(err.detail || 'Session expired. Please log in.');
  }

  if (!res.ok) {
    let errorMsg = '';
    try {
      const errJson = await res.json();
      if (typeof errJson.detail === 'string') {
        errorMsg = errJson.detail;
      } else if (Array.isArray(errJson.detail)) {
        errorMsg = errJson.detail.map((d) => d.msg || JSON.stringify(d)).join(', ');
      } else if (errJson.message) {
        errorMsg = errJson.message;
      } else if (errJson.error) {
        errorMsg = errJson.error;
      } else {
        errorMsg = JSON.stringify(errJson);
      }
    } catch {
      try {
        const text = await res.text();
        errorMsg = text ? text.slice(0, 150) : '';
      } catch {}
    }
    throw new Error(errorMsg || res.statusText || `Request failed with HTTP ${res.status}`);
  }
  return res.json();
}

export default function App() {
  const [tab, setTab] = useState('overview');
  const [toast, setToast] = useState('');
  const [loading, setLoading] = useState(false);
  const [activeJob, setActiveJob] = useState(null);
  const toastTimerRef = useRef(null);

  // Authentication State
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [currentUser, setCurrentUser] = useState('');
  const [loginUsername, setLoginUsername] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [loginError, setLoginError] = useState('');
  const [loginSubmitting, setLoginSubmitting] = useState(false);

  const [overview, setOverview] = useState(null);
  const [storiesData, setStoriesData] = useState({ categories: [], stories: [] });
  const [charsData, setCharsData] = useState({ characters: [], relationships: [] });
  const [videosData, setVideosData] = useState({ videos: [] });
  const [audienceData, setAudienceData] = useState(null);
  const [autoData, setAutoData] = useState(null);
  const [costsData, setCostsData] = useState(null);
  const [historyData, setHistoryData] = useState({ stories: [], videos: [], jobs: [] });

  const [genCat, setGenCat] = useState('funny_animal');
  const [genLang, setGenLang] = useState('en');
  const [publishTime, setPublishTime] = useState('19:00');
  const [uploadMode, setUploadMode] = useState('manual_approval');

  const notify = (msg) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast(msg);
    toastTimerRef.current = setTimeout(() => setToast(''), 5000);
  };

  const handleAuthFailure = () => {
    setStoredToken('');
    setIsAuthenticated(false);
    setCurrentUser('');
  };

  const loadAll = async () => {
    try {
      const [ov, st, ch, vd, au, at, cs, hs] = await Promise.all([
        api('/api/overview', {}, handleAuthFailure),
        api('/api/stories', {}, handleAuthFailure),
        api('/api/characters', {}, handleAuthFailure),
        api('/api/videos', {}, handleAuthFailure),
        api('/api/audience/intelligence', {}, handleAuthFailure),
        api('/api/automation/status', {}, handleAuthFailure),
        api('/api/costs/summary', {}, handleAuthFailure),
        api('/api/history', {}, handleAuthFailure),
      ]);
      setOverview(ov);
      setStoriesData(st);
      setCharsData(ch);
      setVideosData(vd);
      setAudienceData(au);
      setAutoData(at);
      setCostsData(cs);
      setHistoryData(hs);
      if (at?.scheduler?.publish_time_ist) setPublishTime(at.scheduler.publish_time_ist);
      if (at?.scheduler?.upload_mode) setUploadMode(at.scheduler.upload_mode);
    } catch (err) {
      if (err.message && (err.message.includes('Missing Bearer') || err.message.includes('expired') || err.message.includes('Unauthorized'))) {
        handleAuthFailure();
      } else {
        notify(`Error loading data: ${err.message}`);
      }
    }
  };

  useEffect(() => {
    const checkAuthStatus = async () => {
      try {
        const me = await api('/api/auth/me', {}, handleAuthFailure);
        if (!me.auth_enabled || me.authenticated) {
          setIsAuthenticated(true);
          setCurrentUser(me.username || 'admin');
          await loadAll();
        } else {
          setIsAuthenticated(false);
        }
      } catch {
        setIsAuthenticated(false);
      } finally {
        setCheckingAuth(false);
      }
    };
    checkAuthStatus();
  }, []);

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setLoginError('');
    setLoginSubmitting(true);
    try {
      const res = await api('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          username: loginUsername.trim(),
          password: loginPassword,
        }),
      });
      setStoredToken(res.access_token);
      setIsAuthenticated(true);
      setCurrentUser(res.username || loginUsername.trim());
      setLoginPassword('');
      notify(`Signed in as ${res.username || loginUsername.trim()}`);
      await loadAll();
    } catch (err) {
      setLoginError(err.message || 'Invalid username or password');
    } finally {
      setLoginSubmitting(false);
    }
  };

  const handleLogout = async () => {
    try {
      await api('/api/auth/logout', { method: 'POST' });
    } catch {}
    handleAuthFailure();
    setOverview(null);
    notify('Signed out successfully.');
  };

  const formatJobStep = (step) => {
    if (!step) return 'Processing workflow...';
    if (step === 'generating_script') return 'Step 1/5: Writing script & dialogue...';
    if (step.startsWith('rendering_scene_')) {
      const match = step.match(/rendering_scene_(\d+)_of_(\d+)/);
      if (match) {
        return `Step 2/5: Rendering scene animation ${match[1]} of ${match[2]} (visual motion + voiceover)...`;
      }
      return 'Step 2/5: Rendering scene animation clips...';
    }
    if (step === 'rendering_scenes') return 'Step 2/5: Synthesizing voiceovers & scene animation clips...';
    if (step === 'assembling_video') return 'Step 3/5: Concatenating MP4 video clips & audio track...';
    if (step === 'thumbnail_and_seo') return 'Step 4/5: Generating thumbnail & YouTube SEO tags...';
    if (step === 'done') return 'Step 5/5: Short production complete!';
    return `Processing: ${step}...`;
  };

  const pollJobUntilDone = (jobUid, taskName = 'Video Production') => {
    return new Promise((resolve) => {
      let attempts = 0;
      const maxAttempts = 240; // 10 minutes max polling
      setActiveJob({ taskName, label: 'Initializing background studio render pipeline...' });

      const timer = setInterval(async () => {
        attempts += 1;
        try {
          const job = await api(`/api/jobs/${jobUid}/status`);
          if (job.status === 'completed') {
            clearInterval(timer);
            setActiveJob(null);
            notify(`🎉 ${taskName} complete! Video ready in Video Studio.`);
            setTab('video');
            await loadAll();
            setLoading(false);
            resolve(job);
            return;
          }
          if (job.status === 'failed') {
            clearInterval(timer);
            setActiveJob(null);
            notify(`❌ ${taskName} failed: ${job.error_message || 'Rendering error'}`);
            setLoading(false);
            resolve(null);
            return;
          }
          const stepMsg = formatJobStep(job.current_step);
          setActiveJob({ taskName, label: stepMsg, step: job.current_step });
        } catch (e) {
          // Keep polling
        }

        if (attempts >= maxAttempts) {
          clearInterval(timer);
          setActiveJob(null);
          notify(`⚠️ ${taskName} is taking longer in the background. Refreshing studio...`);
          setLoading(false);
          await loadAll();
          resolve(null);
        }
      }, 2500);
    });
  };

  const handleGenerateStory = async (fullPipeline = false) => {
    setLoading(true);
    if (fullPipeline) {
      setActiveJob({ taskName: 'Short Production', label: 'Starting production pipeline...' });
    }
    try {
      const res = await api('/api/stories/generate', {
        method: 'POST',
        body: JSON.stringify({
          category: genCat,
          language: genLang,
          run_full_pipeline: fullPipeline,
        }),
      });
      if (fullPipeline && res.job_uid) {
        pollJobUntilDone(res.job_uid, 'Short Production');
      } else {
        notify(`Generated script: "${res.story?.title}"`);
        await loadAll();
        setLoading(false);
      }
    } catch (err) {
      setActiveJob(null);
      notify(`Failed: ${err.message}`);
      setLoading(false);
    }
  };

  const handleGenerateFullShortNow = async () => {
    setLoading(true);
    setActiveJob({
      taskName: 'Short Production',
      label: `Starting full Short generation (${genLang === 'hi' ? 'Hindi / सरल हिन्दी' : 'English'})...`,
    });
    try {
      const res = await api('/api/videos/generate-full', {
        method: 'POST',
        body: JSON.stringify({
          category: genCat,
          language: genLang,
        }),
      });
      if (res.job_uid) {
        pollJobUntilDone(res.job_uid, 'Short Production');
      } else {
        setActiveJob(null);
        notify(res.message || 'Started!');
        await loadAll();
        setLoading(false);
      }
    } catch (err) {
      setActiveJob(null);
      notify(`Failed: ${err.message}`);
      setLoading(false);
    }
  };

  const handleRenderStoryVideo = async (storyId) => {
    setLoading(true);
    setActiveJob({
      taskName: 'Story Video Render',
      label: 'Starting story video rendering...',
    });
    try {
      const res = await api(`/api/stories/${storyId}/render-video`, { method: 'POST' });
      if (res.job_uid) {
        pollJobUntilDone(res.job_uid, 'Story Video Render');
      } else {
        setActiveJob(null);
        notify(res.message || 'Rendering started!');
        await loadAll();
        setLoading(false);
      }
    } catch (err) {
      setActiveJob(null);
      notify(`Video render failed: ${err.message}`);
      setLoading(false);
    }
  };

  const handleRegenerateScene = async (sceneId) => {
    setLoading(true);
    try {
      await api(`/api/scenes/${sceneId}/regenerate`, { method: 'POST' });
      notify(`Scene #${sceneId} regenerated and video reassembled.`);
      await loadAll();
    } catch (err) {
      notify(`Scene regeneration failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleApproveUpload = async (videoId, privacy = 'private') => {
    setLoading(true);
    try {
      const res = await api(`/api/videos/${videoId}/approve-upload?privacy=${privacy}`, {
        method: 'POST',
      });
      notify(`YouTube upload status: ${res.status} ${res.message || res.youtube_url || ''}`);
      await loadAll();
    } catch (err) {
      notify(`Upload error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSeedAnalytics = async () => {
    setLoading(true);
    try {
      const res = await api('/api/audience/seed-sample', { method: 'POST' });
      notify(`Seeded ${res.seeded_snapshots} sample analytics snapshots for testing.`);
      await loadAll();
    } catch (err) {
      notify(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveAutomation = async () => {
    setLoading(true);
    try {
      await api('/api/automation/config', {
        method: 'POST',
        body: JSON.stringify({
          publish_time_ist: publishTime,
          upload_mode: uploadMode,
          default_language: genLang,
        }),
      });
      notify('Automation settings updated.');
      await loadAll();
    } catch (err) {
      notify(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleConnectYouTube = async () => {
    try {
      const res = await api('/api/youtube/oauth/url');
      window.open(res.auth_url, '_blank', 'noopener,noreferrer');
    } catch (err) {
      notify(err.message);
    }
  };

  if (checkingAuth) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg)' }}>
        <p style={{ color: 'var(--muted)', fontSize: '0.95rem' }}>🐒 Connecting to Animal Story AI Studio...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg)', padding: 20 }}>
        <div className="card" style={{ maxWidth: 420, width: '100%', padding: '36px 32px', textAlign: 'center', boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)' }}>
          <div style={{ fontSize: '2.5rem', marginBottom: 12 }}>🐒</div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 700, marginBottom: 6 }}>Animal Story AI Studio</h2>
          <p style={{ fontSize: '0.86rem', color: 'var(--muted)', marginBottom: 24 }}>Enter your dashboard credentials to access the studio.</p>

          {loginError && (
            <div style={{ background: 'rgba(239, 68, 68, 0.15)', border: '1px solid var(--danger)', color: '#fca5a5', padding: '10px 14px', borderRadius: 8, fontSize: '0.85rem', marginBottom: 18, textAlign: 'left' }}>
              {loginError}
            </div>
          )}

          <form onSubmit={handleLoginSubmit} style={{ display: 'grid', gap: 16, textAlign: 'left' }}>
            <label>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 6 }}>
                <User size={14} /> Username
              </div>
              <input
                type="text"
                required
                autoFocus
                placeholder="e.g. admin"
                value={loginUsername}
                onChange={(e) => setLoginUsername(e.target.value)}
                style={{ width: '100%' }}
              />
            </label>

            <label>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Lock size={14} /> Password
              </div>
              <input
                type="password"
                required
                placeholder="Enter password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                style={{ width: '100%' }}
              />
            </label>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: '100%', justifyContent: 'center', padding: '12px 16px', marginTop: 8 }}
              disabled={loginSubmitting}
            >
              {loginSubmitting ? 'Signing in...' : 'Sign In to Dashboard'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <h1>🐒 Animal Story AI</h1>
          <p>₹0 Zero-Budget Mode Active</p>
        </div>
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              className={`nav-btn ${tab === t.id ? 'active' : ''}`}
              onClick={() => setTab(t.id)}
            >
              <Icon size={17} />
              {t.label}
            </button>
          );
        })}
        <div style={{ marginTop: 'auto', borderTop: '1px solid var(--border)', paddingTop: 14 }}>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <User size={13} /> {currentUser || 'admin'}
          </div>
          <button
            className="btn"
            style={{ width: '100%', justifyContent: 'center', fontSize: '0.8rem', padding: '7px 10px' }}
            onClick={handleLogout}
          >
            <LogOut size={13} /> Sign Out
          </button>
        </div>
      </aside>

      <main className="main-content">
        <div className="page-header">
          <h2>{TABS.find((t) => t.id === tab)?.label}</h2>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn" onClick={loadAll} disabled={loading}>
              <RefreshCw size={15} /> Refresh
            </button>
            <button
              className="btn btn-primary"
              onClick={handleGenerateFullShortNow}
              disabled={loading}
            >
              <Sparkles size={15} /> {loading ? 'Rendering Short...' : 'Generate Full Short Now'}
            </button>
          </div>
        </div>

        {activeJob && (
          <div
            className="card"
            style={{
              background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.12) 0%, rgba(59, 130, 246, 0.12) 100%)',
              border: '1px solid rgba(16, 185, 129, 0.5)',
              marginBottom: 16,
              padding: '14px 18px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 16,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
              <RefreshCw size={22} className="spin" style={{ color: 'var(--accent)', flexShrink: 0 }} />
              <div>
                <div style={{ fontWeight: 600, color: 'var(--accent)', fontSize: '0.94rem', display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span>🎬 {activeJob.taskName} Active</span>
                  <span className="badge badge-blue" style={{ fontSize: '0.72rem' }}>In Progress</span>
                </div>
                <div style={{ fontSize: '0.86rem', color: 'var(--text)', marginTop: 4 }}>
                  {activeJob.label}
                </div>
              </div>
            </div>
            <span style={{ fontSize: '0.8rem', color: 'var(--muted)', whiteSpace: 'nowrap' }}>
              Free Tier Cloud Engine
            </span>
          </div>
        )}

        {toast && <div className="toast">{toast}</div>}

        {tab === 'overview' && overview && (
          <>
            <div className="grid-4">
              <div className="card">
                <div className="stat-label">Today's Story</div>
                <div className="stat-value" style={{ fontSize: '1.1rem' }}>
                  {overview.today_story?.title || 'No story generated yet'}
                </div>
                <span className="badge badge-blue" style={{ marginTop: 8 }}>
                  {overview.today_story?.status || 'idle'}
                </span>
              </div>
              <div className="card">
                <div className="stat-label">Latest Video QA</div>
                <div className="stat-value">
                  {overview.latest_video
                    ? overview.latest_video.qa_passed
                      ? 'QA Passed'
                      : 'Needs Review'
                    : 'Pending'}
                </div>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 6 }}>
                  Upload: {overview.latest_video?.upload_status || 'N/A'}
                </div>
              </div>
              <div className="card">
                <div className="stat-label">Next Scheduled Job</div>
                <div className="stat-value" style={{ fontSize: '1.05rem' }}>
                  {overview.scheduler?.publish_time_ist} IST
                </div>
                <span
                  className={`badge ${overview.scheduler?.paused ? 'badge-amber' : 'badge-green'}`}
                  style={{ marginTop: 8 }}
                >
                  {overview.scheduler?.paused ? 'Paused' : 'Active'}
                </span>
              </div>
              <div className="card">
                <div className="stat-label">API Spend</div>
                <div className="stat-value" style={{ color: 'var(--accent)' }}>
                  ₹0.00
                </div>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 6 }}>
                  Paid APIs Blocked
                </div>
              </div>
            </div>

            <div className="card">
              <h3><Film size={18} /> Recent Generated Shorts</h3>
              {overview.recent_videos?.length === 0 ? (
                <p style={{ color: 'var(--muted)' }}>
                  Click "Generate Full Short Now" above to create your first animated animal Short!
                </p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Duration</th>
                      <th>Provider</th>
                      <th>QA</th>
                      <th>Upload Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.recent_videos.map((v) => (
                      <tr key={v.id}>
                        <td>{v.title}</td>
                        <td>{v.duration_sec}s</td>
                        <td>{v.provider_used}</td>
                        <td>
                          <span className={`badge ${v.qa_passed ? 'badge-green' : 'badge-red'}`}>
                            {v.qa_passed ? 'Passed' : 'Failed'}
                          </span>
                        </td>
                        <td>{v.upload_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </>
        )}

        {tab === 'story' && (
          <>
            <div className="card" style={{ marginBottom: 20 }}>
              <h3><Sparkles size={18} /> Generate New Story</h3>
              <p style={{ fontSize: '0.84rem', color: 'var(--muted)', marginBottom: 12 }}>
                Select a theme and language. Scripts use simple child-friendly English or pure easy Hindi (सरल हिन्दी) with Momo and friends.
              </p>
              <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                <select value={genCat} onChange={(e) => setGenCat(e.target.value)}>
                  {(storiesData.categories || []).map((c) => (
                    <option key={c} value={c}>
                      {c.replace(/_/g, ' ')}
                    </option>
                  ))}
                </select>
                <select value={genLang} onChange={(e) => setGenLang(e.target.value)}>
                  <option value="en">English (Simple & Easy)</option>
                  <option value="hi">Hindi (सरल और आसान हिन्दी)</option>
                </select>
                <button className="btn" onClick={() => handleGenerateStory(false)} disabled={loading}>
                  Generate Script Only
                </button>
                <button
                  className="btn btn-primary"
                  onClick={handleGenerateFullShortNow}
                  disabled={loading}
                >
                  <Sparkles size={14} /> {loading ? 'Rendering...' : 'Generate Script + Full Video'}
                </button>
              </div>
            </div>

            <div className="card" style={{ marginBottom: 20 }}>
              <h3>🐒 Permanent Animal Character Universe ({charsData.characters.length})</h3>
              <div className="char-grid">
                {charsData.characters.map((c) => (
                  <div className="char-card" key={c.id}>
                    <img
                      src={`/media/assets/characters/${c.slug}_ref.png`}
                      alt={c.name}
                    />
                    <div style={{ fontWeight: 700 }}>
                      {c.name}{' '}
                      {c.is_primary && <span className="badge badge-amber">Lead</span>}
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--blue)' }}>{c.species}</div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 4 }}>
                      {c.clothing}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="card">
              <h3>📜 Generated Scripts & Scene Breakdowns</h3>
              {storiesData.stories.map((st) => (
                <div
                  key={st.id}
                  style={{
                    borderTop: '1px solid var(--border)',
                    paddingTop: 14,
                    marginTop: 14,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
                    <div>
                      <strong>
                        #{st.episode_number} — {st.title} {st.title_hi ? `(${st.title_hi})` : ''}
                      </strong>
                      <div style={{ marginTop: 4 }}>
                        <span className="badge badge-blue">
                          {st.category} • {st.language === 'hi' ? 'Hindi (सरल हिन्दी)' : 'English'} • {st.llm_provider}
                        </span>
                      </div>
                    </div>
                    <button
                      className="btn btn-primary"
                      style={{ fontSize: '0.8rem', padding: '6px 12px' }}
                      onClick={() => handleRenderStoryVideo(st.id)}
                      disabled={loading}
                    >
                      <Film size={13} /> Render Video from this Story
                    </button>
                  </div>
                  <p style={{ fontSize: '0.85rem', color: 'var(--warn)', margin: '6px 0' }}>
                    Hook: "{st.opening_hook}"
                  </p>
                  <div style={{ display: 'grid', gap: 8, marginTop: 8 }}>
                    {(st.scenes || []).map((sc) => (
                      <div
                        key={sc.id}
                        style={{
                          background: 'var(--panel-alt)',
                          padding: 10,
                          borderRadius: 8,
                          fontSize: '0.82rem',
                        }}
                      >
                        <strong>Scene {sc.scene_index}</strong> ({sc.duration_sec}s •{' '}
                        {sc.environment} • {sc.camera_direction}):{' '}
                        {sc.dialogue?.[0]?.text || sc.actions}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {tab === 'video' && (
          <div style={{ display: 'grid', gap: 20 }}>
            <div className="card">
              <h3><Film size={18} /> Manual Video Studio & Production</h3>
              <p style={{ fontSize: '0.85rem', color: 'var(--muted)', marginBottom: 12 }}>
                Pick a category and language, then click <strong>Generate & Render Short</strong> to create an animated Short immediately, or upload finished videos to your connected YouTube channel.
              </p>
              <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
                <select value={genCat} onChange={(e) => setGenCat(e.target.value)}>
                  {(storiesData.categories || []).map((c) => (
                    <option key={c} value={c}>
                      {c.replace(/_/g, ' ')}
                    </option>
                  ))}
                </select>
                <select value={genLang} onChange={(e) => setGenLang(e.target.value)}>
                  <option value="en">English (Simple & Easy)</option>
                  <option value="hi">Hindi (सरल और आसान हिन्दी)</option>
                </select>
                <button
                  className="btn btn-primary"
                  onClick={handleGenerateFullShortNow}
                  disabled={loading}
                >
                  <Sparkles size={14} /> {loading ? 'Rendering Short...' : 'Generate & Render Short Now'}
                </button>
              </div>
            </div>

            {activeJob && (
              <div
                className="card"
                style={{
                  background: 'rgba(59, 130, 246, 0.08)',
                  border: '1px solid rgba(59, 130, 246, 0.35)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 14,
                  padding: '16px 20px',
                }}
              >
                <RefreshCw size={22} className="spin" style={{ color: 'var(--blue)', flexShrink: 0 }} />
                <div>
                  <div style={{ fontWeight: 600, color: 'var(--blue)', fontSize: '0.94rem' }}>
                    {activeJob.taskName} in Progress...
                  </div>
                  <div style={{ fontSize: '0.86rem', color: 'var(--text)', marginTop: 4 }}>
                    {activeJob.label}
                  </div>
                </div>
              </div>
            )}

            {videosData.videos.length === 0 ? (
              <div className="card" style={{ textAlign: 'center', padding: '36px 20px' }}>
                <Film size={36} style={{ color: 'var(--muted)', marginBottom: 10 }} />
                <h3>No videos rendered yet.</h3>
                <p style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 6 }}>
                  Click "Generate & Render Short Now" above to create your first animated animal Short!
                </p>
              </div>
            ) : (
              videosData.videos.map((v) => (
                <div className="card" key={v.id}>
                  <div className="page-header" style={{ marginBottom: 12 }}>
                    <div>
                      <h3>{v.title}</h3>
                      <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
                        {v.width}×{v.height} • {v.fps} FPS • {v.duration_sec}s • {v.file_size_mb} MB •{' '}
                        {v.provider_used}
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span className={`badge ${v.qa_passed ? 'badge-green' : 'badge-red'}`}>
                        {v.qa_passed ? 'QA Passed' : 'QA Failed'}
                      </span>
                      {v.youtube_url ? (
                        <a
                          href={v.youtube_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="btn btn-primary"
                          style={{ fontSize: '0.82rem' }}
                        >
                          <Youtube size={14} /> View on YouTube
                        </a>
                      ) : (
                        <div style={{ display: 'flex', gap: 6 }}>
                          <button
                            className="btn btn-primary"
                            onClick={() => handleApproveUpload(v.id, 'private')}
                            disabled={loading}
                            title="Upload as private video on YouTube"
                          >
                            <Upload size={14} /> Upload (Private)
                          </button>
                          <button
                            className="btn"
                            onClick={() => handleApproveUpload(v.id, 'public')}
                            disabled={loading}
                            title="Upload as public video on YouTube"
                          >
                            <Upload size={14} /> Upload (Public)
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                  <div className="grid-2">
                    <div>
                      {v.video_url && (
                        <video className="video-player-vertical" controls src={v.video_url} />
                      )}
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                      {v.thumbnail_url && (
                        <img className="thumb-preview" src={v.thumbnail_url} alt="Thumbnail" />
                      )}
                      <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                        {v.description}
                      </div>
                      <div>
                        <strong>Scene Clips & Regeneration</strong>
                        <div style={{ display: 'grid', gap: 8, marginTop: 8 }}>
                          {(v.scenes || []).map((sc) => (
                            <div
                              key={sc.id}
                              style={{
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center',
                                background: 'var(--panel-alt)',
                                padding: '8px 12px',
                                borderRadius: 8,
                                fontSize: '0.82rem',
                              }}
                            >
                              <span>
                                Scene {sc.scene_index} ({sc.status})
                              </span>
                              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                                {sc.audio_url && (
                                  <audio controls src={sc.audio_url} style={{ height: 28 }} />
                                )}
                                <button
                                  className="btn"
                                  style={{ padding: '5px 10px', fontSize: '0.75rem' }}
                                  onClick={() => handleRegenerateScene(sc.id)}
                                  disabled={loading}
                                >
                                  Regenerate
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'audience' && audienceData && (
          <>
            <div style={{ display: 'flex', gap: 10, marginBottom: 16 }}>
              <button
                className="btn btn-primary"
                onClick={() => api('/api/audience/collect', { method: 'POST' }).then(loadAll)}
              >
                Collect YouTube Analytics
              </button>
              <button className="btn" onClick={handleSeedAnalytics}>
                Seed Sample Analytics (Test)
              </button>
            </div>
            <div className="grid-4">
              <div className="card">
                <div className="stat-label">28-Day Views</div>
                <div className="stat-value">{audienceData.analysis?.total_views_28d || 0}</div>
              </div>
              <div className="card">
                <div className="stat-label">7-Day Avg Retention</div>
                <div className="stat-value">{audienceData.analysis?.avg_retention_7d || 0}%</div>
              </div>
              <div className="card">
                <div className="stat-label">28-Day Avg Retention</div>
                <div className="stat-value">{audienceData.analysis?.avg_retention_28d || 0}%</div>
              </div>
              <div className="card">
                <div className="stat-label">Net Subscribers</div>
                <div className="stat-value">{audienceData.analysis?.net_subscribers_28d || 0}</div>
              </div>
            </div>
            <div className="grid-2">
              <div className="card">
                <h3>🎯 AI Next Story Recommendation</h3>
                <p style={{ fontSize: '0.9rem', marginBottom: 8 }}>
                  <strong>Category:</strong> {audienceData.next_recommendation?.category}
                </p>
                <p style={{ fontSize: '0.9rem', marginBottom: 8 }}>
                  <strong>Characters:</strong>{' '}
                  {(audienceData.next_recommendation?.character_slugs || []).join(', ')}
                </p>
                <p style={{ fontSize: '0.84rem', color: 'var(--accent)' }}>
                  {audienceData.next_recommendation?.rationale}
                </p>
                <hr style={{ borderColor: 'var(--border)', margin: '12px 0' }} />
                {(audienceData.analysis?.insights || []).map((ins, i) => (
                  <p key={i} style={{ fontSize: '0.85rem', color: 'var(--muted)', marginBottom: 6 }}>
                    • {ins}
                  </p>
                ))}
              </div>
              <div className="card">
                <h3>🏆 Top Performing Categories</h3>
                <table>
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th>Views</th>
                      <th>Retention</th>
                      <th>Share %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(audienceData.analysis?.top_categories || []).map((c) => (
                      <tr key={c.category}>
                        <td>{c.category}</td>
                        <td>{c.views}</td>
                        <td>{c.avg_retention}%</td>
                        <td>{c.share_rate_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}

        {tab === 'automation' && autoData && (
          <div className="grid-2">
            <div className="card">
              <h3><Clock size={18} /> Daily Scheduler Configuration</h3>
              <div style={{ display: 'grid', gap: 12 }}>
                <label>
                  <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Publish Time (IST)</div>
                  <input
                    type="time"
                    value={publishTime}
                    onChange={(e) => setPublishTime(e.target.value)}
                  />
                </label>
                <label>
                  <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Upload Mode</div>
                  <select value={uploadMode} onChange={(e) => setUploadMode(e.target.value)}>
                    <option value="manual_approval">Manual Approval (Recommended Initially)</option>
                    <option value="private_test">Private Test Uploads</option>
                    <option value="auto_public">Fully Automatic Public Publishing</option>
                  </select>
                </label>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  <button className="btn btn-primary" onClick={handleSaveAutomation}>
                    Save Configuration
                  </button>
                  <button
                    className="btn"
                    onClick={() => api('/api/automation/pause', { method: 'POST' }).then(loadAll)}
                  >
                    Pause Scheduler
                  </button>
                  <button
                    className="btn"
                    onClick={() => api('/api/automation/resume', { method: 'POST' }).then(loadAll)}
                  >
                    Resume Scheduler
                  </button>
                </div>
              </div>
            </div>

            <div className="card">
              <h3><Youtube size={18} /> YouTube Channel Connection</h3>
              <p style={{ fontSize: '0.86rem', color: 'var(--muted)', marginBottom: 12 }}>
                Status:{' '}
                <strong style={{ color: 'var(--text)' }}>
                  {overview?.youtube?.connected ? 'Connected' : 'Not Connected'}
                </strong>
              </p>
              <p style={{ fontSize: '0.82rem', color: 'var(--muted)', marginBottom: 14 }}>
                Client Secrets:{' '}
                {overview?.youtube?.client_secrets_configured
                  ? `Configured (${overview.youtube.client_secrets_source === 'render_secret_files' ? 'Render Secret Files: /etc/secrets' : 'database/client_secrets.json'})`
                  : 'Missing — add client_secrets.json in Render Secret Files (/etc/secrets) or database/'}
              </p>
              <button className="btn btn-primary" onClick={handleConnectYouTube}>
                <Play size={14} /> Connect YouTube OAuth 2.0
              </button>
            </div>
          </div>
        )}

        {tab === 'costs' && costsData && (
          <>
            <div className="card" style={{ marginBottom: 18 }}>
              <h3><ShieldCheck size={18} /> Strict Zero-Budget Guardrails</h3>
              <p style={{ fontSize: '0.88rem', color: 'var(--accent)' }}>
                ZERO_BUDGET_MODE={String(costsData.zero_budget_mode)} • PAID_APIS_ENABLED=
                {String(costsData.paid_apis_enabled)} • Estimated API Cost: ₹
                {costsData.estimated_api_cost_inr.toFixed(2)}
              </p>
              <p style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 6 }}>
                Local Generated Storage: {costsData.infrastructure_metrics?.generated_storage_mb} MB •
                Free Disk: {costsData.infrastructure_metrics?.free_disk_gb} GB
              </p>
            </div>
            <div className="card">
              <h3>Free & Blocked Provider Matrix</h3>
              <table>
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Category</th>
                    <th>Status</th>
                    <th>Daily Used / Limit</th>
                    <th>Commercial Use</th>
                  </tr>
                </thead>
                <tbody>
                  {(costsData.providers || []).map((p) => (
                    <tr key={p.key}>
                      <td>{p.name}</td>
                      <td>{p.category}</td>
                      <td>
                        <span
                          className={`badge ${
                            p.status === 'available'
                              ? 'badge-green'
                              : p.status === 'blocked_paid'
                              ? 'badge-red'
                              : 'badge-amber'
                          }`}
                        >
                          {p.status}
                        </span>
                      </td>
                      <td>
                        {p.daily_used} / {p.daily_limit === 0 ? 'Unlimited' : p.daily_limit}
                      </td>
                      <td>{p.commercial_use_allowed ? 'Yes' : 'No'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === 'history' && (
          <div className="card">
            <h3><History size={18} /> Pipeline Jobs & Production History</h3>
            <table>
              <thead>
                <tr>
                  <th>Job UID</th>
                  <th>Status</th>
                  <th>Step</th>
                  <th>Story ID</th>
                  <th>Video ID</th>
                  <th>Retries</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {(historyData.jobs || []).map((j) => (
                  <tr key={j.id}>
                    <td>{j.job_uid}</td>
                    <td>
                      <span
                        className={`badge ${
                          j.status === 'completed'
                            ? 'badge-green'
                            : j.status === 'failed'
                            ? 'badge-red'
                            : 'badge-amber'
                        }`}
                      >
                        {j.status}
                      </span>
                    </td>
                    <td>{j.current_step}</td>
                    <td>{j.story_id || '-'}</td>
                    <td>{j.video_id || '-'}</td>
                    <td>{j.retry_count}</td>
                    <td style={{ color: 'var(--danger)', maxWidth: 260 }}>{j.error_message || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}
