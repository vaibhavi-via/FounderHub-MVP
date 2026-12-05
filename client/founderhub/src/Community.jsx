import React, { useEffect, useState } from 'react';
import { API, apiFetch } from './api';

async function request(path, options) {
  const response = await apiFetch(`${API}${path}`, options);
  if (response.status === 204) {
    if (!response.ok) throw new Error(`Request failed (HTTP ${response.status}).`);
    return null;
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (HTTP ${response.status}).`);
  }
  return data;
}

function Community({ user, onUserChange }) {
  const [section, setSection] = useState('discover');
  const [startups, setStartups] = useState([]);
  const [ideas, setIdeas] = useState([]);
  const [people, setPeople] = useState([]);
  const [connections, setConnections] = useState([]);
  const [selectedStartup, setSelectedStartup] = useState('');
  const [posts, setPosts] = useState([]);
  const [experiments, setExperiments] = useState([]);
  const [comments, setComments] = useState({});
  const [openComments, setOpenComments] = useState({});
  const [search, setSearch] = useState('');
  const [postForm, setPostForm] = useState({ post_type: 'update', title: '', body: '' });
  const [ideaForm, setIdeaForm] = useState({ post_type: 'problem', title: '', body: '' });
  const [commentDrafts, setCommentDrafts] = useState({});
  const [profile, setProfile] = useState({
    name: user.name || '',
    bio: user.bio || '',
    skills: user.skills || '',
    interests: user.interests || '',
    availability: user.availability || '',
    website: user.website || ''
  });
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(false);

  async function loadStartups(query = '') {
    const data = await request(`/api/community/startups${query ? `?q=${encodeURIComponent(query)}` : ''}`);
    setStartups(data);
    if (!selectedStartup && data.length) setSelectedStartup(data[0].id);
  }

  async function loadPeople(query = '') {
    setPeople(await request(`/api/community/people${query ? `?q=${encodeURIComponent(query)}` : ''}`));
  }

  async function loadConnections() {
    setConnections(await request('/api/community/connections'));
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      request('/api/community/startups'),
      request('/api/community/ideas'),
      request('/api/community/people'),
      request('/api/community/connections')
    ]).then(([startupData, ideaData, peopleData, connectionData]) => {
      if (!active) return;
      setStartups(startupData);
      setIdeas(ideaData);
      setPeople(peopleData);
      setConnections(connectionData);
      if (startupData.length) setSelectedStartup(startupData[0].id);
    }).catch(loadError => {
      if (active) setError(loadError.message || 'Could not load community data.');
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!selectedStartup) {
      setPosts([]);
      setExperiments([]);
      return undefined;
    }
    let active = true;
    Promise.all([
      request(`/api/community/startups/${selectedStartup}/posts`),
      request(`/api/community/startups/${selectedStartup}/experiments`)
    ]).then(([postData, experimentData]) => {
      if (!active) return;
      setPosts(postData);
      setExperiments(experimentData);
    }).catch(loadError => {
      if (active) setError(loadError.message || 'Could not load startup activity.');
    });
    return () => { active = false; };
  }, [selectedStartup]);

  async function perform(action, successMessage) {
    setError('');
    setNotice('');
    setLoading(true);
    try {
      await action();
      if (successMessage) setNotice(successMessage);
    } catch (actionError) {
      setError(actionError.message || 'The action could not be completed.');
    } finally {
      setLoading(false);
    }
  }

  function toggleFollow(startup) {
    perform(async () => {
      await request(`/api/community/startups/${startup.id}/follow`, {
        method: startup.followed_by_me ? 'DELETE' : 'POST'
      });
      await loadStartups(search);
    }, startup.followed_by_me ? 'Startup unfollowed.' : 'You are now following this startup.');
  }

  function createPost(event) {
    event.preventDefault();
    if (!selectedStartup) return;
    perform(async () => {
      await request(`/api/community/startups/${selectedStartup}/posts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(postForm)
      });
      setPostForm({ post_type: 'update', title: '', body: '' });
      setPosts(await request(`/api/community/startups/${selectedStartup}/posts`));
    }, 'Your post is live.');
  }

  function createIdea(event) {
    event.preventDefault();
    perform(async () => {
      await request('/api/community/ideas', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(ideaForm)
      });
      setIdeaForm({ post_type: 'problem', title: '', body: '' });
      setIdeas(await request('/api/community/ideas'));
    }, 'Your idea was shared with the community.');
  }

  async function toggleThread(kind, id) {
    const key = `${kind}:${id}`;
    if (openComments[key]) {
      setOpenComments(current => ({ ...current, [key]: false }));
      return;
    }
    const path = kind === 'post'
      ? `/api/community/posts/${id}/comments`
      : `/api/community/experiments/${id}/comments`;
    perform(async () => {
      const thread = await request(path);
      setComments(current => ({ ...current, [key]: thread }));
      setOpenComments(current => ({ ...current, [key]: true }));
    });
  }

  function addComment(kind, id) {
    const key = `${kind}:${id}`;
    const body = (commentDrafts[key] || '').trim();
    if (!body) return;
    const path = kind === 'post'
      ? `/api/community/posts/${id}/comments`
      : `/api/community/experiments/${id}/comments`;
    perform(async () => {
      await request(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ body })
      });
      setCommentDrafts(current => ({ ...current, [key]: '' }));
      setComments(current => ({
        ...current,
        [key]: [...(current[key] || []), { author_id: user.id, author_name: user.name, body }]
      }));
    }, 'Feedback added.');
  }

  function vote(post) {
    perform(async () => {
      await request(`/api/community/posts/${post.id}/vote`, {
        method: post.voted_by_me ? 'DELETE' : 'POST'
      });
      if (post.startup_id) {
        setPosts(await request(`/api/community/startups/${post.startup_id}/posts`));
      } else {
        setIdeas(await request('/api/community/ideas'));
      }
    });
  }

  function connect(person) {
    perform(async () => {
      await request(`/api/community/connections/${person.id}`, { method: 'POST' });
      await loadConnections();
    }, `Connection request sent to ${person.name}.`);
  }

  function updateConnection(connection, status) {
    perform(async () => {
      await request(`/api/community/connections/${connection.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status })
      });
      await loadConnections();
    }, status === 'accepted' ? 'Connection accepted.' : status === 'declined' ? 'Request declined.' : 'Request cancelled.');
  }

  function saveProfile(event) {
    event.preventDefault();
    perform(async () => {
      const updated = await request('/api/auth/me', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(profile)
      });
      setProfile({
        name: updated.name || '',
        bio: updated.bio || '',
        skills: updated.skills || '',
        interests: updated.interests || '',
        availability: updated.availability || '',
        website: updated.website || ''
      });
      onUserChange(updated);
    }, 'Profile saved.');
  }

  return (
    <section className="card community">
      <div className="community-tabs" role="tablist" aria-label="Community sections">
        {[
          ['discover', 'Discover startups'],
          ['ideas', 'Problem board'],
          ['people', 'People'],
          ['connections', `Connections${connections.length ? ` (${connections.length})` : ''}`],
          ['profile', 'My profile']
        ].map(([key, title]) => (
          <button
            type="button"
            className={section === key ? 'secondary' : 'community-tab'}
            key={key}
            role="tab"
            aria-selected={section === key}
            onClick={() => setSection(key)}
          >
            {title}
          </button>
        ))}
      </div>

      {error && <p className="feedback error" role="alert">{error}</p>}
      {notice && <p className="feedback success" role="status">{notice}</p>}

      {section === 'discover' && (
        <>
          <div className="community-search">
            <input
              aria-label="Search startups"
              placeholder="Search startups, problems, or industries"
              value={search}
              onChange={event => setSearch(event.target.value)}
            />
            <button className="secondary" type="button" onClick={() => perform(() => loadStartups(search))}>
              Search
            </button>
          </div>
          {startups.length === 0 && <p>No public startups found yet.</p>}
          <div className="community-startup-list">
            {startups.map(startup => (
              <article className="community-startup" key={startup.id}>
                <div className="community-card-header">
                  <div>
                    <span className="tag">{startup.industry || 'Startup'}</span>
                    <h3>{startup.name}</h3>
                    <p className="muted">{startup.tagline}</p>
                    <small>Founded by {startup.founder_name || 'FounderHub member'} · {startup.follower_count} followers</small>
                  </div>
                  <button
                    className={startup.followed_by_me ? 'secondary' : 'primary'}
                    type="button"
                    disabled={loading}
                    onClick={() => toggleFollow(startup)}
                  >
                    {startup.followed_by_me ? 'Following' : 'Follow'}
                  </button>
                </div>
                {(startup.problem || startup.solution) && (
                  <div className="startup-story">
                    {startup.problem && <p><b>Problem:</b> {startup.problem}</p>}
                    {startup.solution && <p><b>Solution:</b> {startup.solution}</p>}
                    {startup.target_customer && <p><b>For:</b> {startup.target_customer}</p>}
                  </div>
                )}
                {startup.website && <p><a href={startup.website} target="_blank" rel="noreferrer">Startup website</a></p>}
                <button
                  type="button"
                  className="community-tab"
                  aria-expanded={selectedStartup === startup.id}
                  onClick={() => {
                    if (startup.owner_id !== user.id && postForm.post_type === 'update') {
                      setPostForm({ ...postForm, post_type: 'question' });
                    }
                    setSelectedStartup(selectedStartup === startup.id ? '' : startup.id);
                  }}
                >
                  {selectedStartup === startup.id ? 'Hide community activity' : 'View community activity'}
                </button>
                {selectedStartup === startup.id && (
                  <div className="startup-activity">
                    <form className="community-post-form" onSubmit={createPost}>
                      <h4>{startup.owner_id === user.id ? 'Share an update or ask the community' : 'Share an idea or question'}</h4>
                      <select
                        value={postForm.post_type}
                        onChange={event => setPostForm({ ...postForm, post_type: event.target.value })}
                      >
                        {startup.owner_id === user.id && <option value="update">Milestone or update</option>}
                        <option value="question">Question</option>
                        <option value="idea">Idea to vote on</option>
                        <option value="suggestion">Feature suggestion</option>
                      </select>
                      <label className="community-field">
                        Post title
                        <input
                          maxLength={200}
                          value={postForm.title}
                          onChange={event => setPostForm({ ...postForm, title: event.target.value })}
                          required
                        />
                      </label>
                      <label className="community-field">
                        Message
                        <textarea
                          maxLength={5000}
                          value={postForm.body}
                          onChange={event => setPostForm({ ...postForm, body: event.target.value })}
                          required
                        />
                      </label>
                      <button className="primary" type="submit" disabled={loading}>Post</button>
                    </form>
                    <h4>Updates and discussions</h4>
                    {posts.length === 0 && <p>No public posts for this startup yet.</p>}
                    {posts.map(post => {
                      const key = `post:${post.id}`;
                      return (
                        <article className="community-post" key={post.id}>
                          <span className="tag">{post.post_type}</span>
                          <h4>{post.title}</h4>
                          <small>By {post.author_name} · {new Date(post.created_at).toLocaleDateString()}</small>
                          <p>{post.body}</p>
                          <div className="community-actions">
                            {['idea', 'suggestion'].includes(post.post_type) && (
                              <button type="button" className="community-tab" onClick={() => vote(post)}>
                                {post.voted_by_me ? 'Remove vote' : 'Vote'} · {post.vote_count}
                              </button>
                            )}
                            <button type="button" className="community-tab" onClick={() => toggleThread('post', post.id)}>
                              {openComments[key] ? 'Hide feedback' : `Feedback (${post.comment_count})`}
                            </button>
                            {(post.author_id === user.id || startup.owner_id === user.id) && (
                              <button
                                type="button"
                                className="danger"
                                onClick={() => perform(async () => {
                                  await request(`/api/community/posts/${post.id}`, { method: 'DELETE' });
                                  setPosts(await request(`/api/community/startups/${selectedStartup}/posts`));
                                }, 'Post deleted.')}
                              >
                                Delete
                              </button>
                            )}
                          </div>
                          {openComments[key] && (
                            <div className="community-thread">
                              {(comments[key] || []).map((comment, index) => (
                                <p key={comment.id || `${comment.author_id}-${index}`}>
                                  <b>{comment.author_name}</b>: {comment.body}
                                </p>
                              ))}
                              <div className="community-search">
                                <input
                                  placeholder="Leave constructive feedback"
                                  value={commentDrafts[key] || ''}
                                  onChange={event => setCommentDrafts({ ...commentDrafts, [key]: event.target.value })}
                                />
                                <button className="secondary" type="button" onClick={() => addComment('post', post.id)}>Send</button>
                              </div>
                            </div>
                          )}
                        </article>
                      );
                    })}
                    <h4>Public experiments</h4>
                    {experiments.length === 0 && <p>No public experiments shared yet.</p>}
                    {experiments.map(experiment => {
                      const key = `experiment:${experiment.id}`;
                      return (
                        <article className="community-post" key={experiment.id}>
                          <span className="tag">{experiment.status}</span>
                          <h4>{experiment.hypothesis}</h4>
                          {experiment.experiment && <p><b>Test:</b> {experiment.experiment}</p>}
                          {experiment.result && <p><b>Result:</b> {experiment.result}</p>}
                          {experiment.learning && <p><b>Learning:</b> {experiment.learning}</p>}
                          <button type="button" className="community-tab" onClick={() => toggleThread('experiment', experiment.id)}>
                            {openComments[key] ? 'Hide feedback' : `Give feedback (${experiment.comment_count})`}
                          </button>
                          {openComments[key] && (
                            <div className="community-thread">
                              {(comments[key] || []).map((comment, index) => (
                                <p key={comment.id || `${comment.author_id}-${index}`}>
                                  <b>{comment.author_name}</b>: {comment.body}
                                </p>
                              ))}
                              <div className="community-search">
                                <input
                                  placeholder="Share a useful observation"
                                  value={commentDrafts[key] || ''}
                                  onChange={event => setCommentDrafts({ ...commentDrafts, [key]: event.target.value })}
                                />
                                <button className="secondary" type="button" onClick={() => addComment('experiment', experiment.id)}>Send</button>
                              </div>
                            </div>
                          )}
                        </article>
                      );
                    })}
                  </div>
                )}
              </article>
            ))}
          </div>
        </>
      )}

      {section === 'ideas' && (
        <>
          <p>Share a real problem, an early idea, or a feature suggestion. Founders and members can discuss and vote on it.</p>
          <form className="community-post-form" onSubmit={createIdea}>
            <label>
              Contribution type
              <select
                value={ideaForm.post_type}
                onChange={event => setIdeaForm({ ...ideaForm, post_type: event.target.value })}
              >
                <option value="problem">Problem I face</option>
                <option value="idea">Startup or product idea</option>
                <option value="question">Question for the community</option>
                <option value="suggestion">Feature suggestion</option>
              </select>
            </label>
            <input
              placeholder={ideaForm.post_type === 'problem' ? 'What problem do you face?' : 'Give your post a title'}
              maxLength={200}
              value={ideaForm.title}
              onChange={event => setIdeaForm({ ...ideaForm, title: event.target.value })}
              required
            />
            <textarea
              placeholder="Describe who it affects, how you handle it today, and any solution you have in mind."
              maxLength={5000}
              value={ideaForm.body}
              onChange={event => setIdeaForm({ ...ideaForm, body: event.target.value })}
              required
            />
            <button className="primary" type="submit" disabled={loading}>Share with community</button>
          </form>
          {ideas.length === 0 && <p>No community ideas yet. Be the first to share one.</p>}
          {ideas.map(idea => {
            const key = `post:${idea.id}`;
            return (
              <article className="community-post" key={idea.id}>
                <span className="tag">{idea.post_type}</span>
                <h3>{idea.title}</h3>
                <small>Shared by {idea.author_name} · {new Date(idea.created_at).toLocaleDateString()}</small>
                <p>{idea.body}</p>
                <div className="community-actions">
                  <button type="button" className="community-tab" onClick={() => vote(idea)}>
                    {idea.voted_by_me ? 'Remove vote' : 'Vote'} · {idea.vote_count}
                  </button>
                  <button type="button" className="community-tab" onClick={() => toggleThread('post', idea.id)}>
                    {openComments[key] ? 'Hide discussion' : `Discuss (${idea.comment_count})`}
                  </button>
                  {idea.author_id === user.id && (
                    <button
                      type="button"
                      className="danger"
                      onClick={() => perform(async () => {
                        await request(`/api/community/posts/${idea.id}`, { method: 'DELETE' });
                        setIdeas(await request('/api/community/ideas'));
                      }, 'Idea removed.')}
                    >
                      Delete
                    </button>
                  )}
                </div>
                {openComments[key] && (
                  <div className="community-thread">
                    {(comments[key] || []).map((comment, index) => (
                      <p key={comment.id || `${comment.author_id}-${index}`}>
                        <b>{comment.author_name}</b>: {comment.body}
                      </p>
                    ))}
                    <div className="community-search">
                      <input
                        aria-label="Add a constructive response"
                        placeholder="Add a constructive response"
                        value={commentDrafts[key] || ''}
                        onChange={event => setCommentDrafts({ ...commentDrafts, [key]: event.target.value })}
                      />
                      <button className="secondary" type="button" onClick={() => addComment('post', idea.id)}>Send</button>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </>
      )}

      {section === 'people' && (
        <>
          <div className="community-search">
            <input
              aria-label="Search people"
              placeholder="Search people, skills, or interests"
              value={search}
              onChange={event => setSearch(event.target.value)}
            />
            <button className="secondary" type="button" onClick={() => perform(() => loadPeople(search))}>Search</button>
          </div>
          {people.length === 0 && <p>No members found.</p>}
          {people.map(person => {
            const existing = connections.find(item => item.other_user_id === person.id);
            return (
              <article className="community-person" key={person.id}>
                <div>
                  <span className="tag">{person.account_type}</span>
                  <h3>{person.name}</h3>
                  {person.bio && <p>{person.bio}</p>}
                  {person.skills && <p><b>Skills:</b> {person.skills}</p>}
                  {person.interests && <p><b>Interests:</b> {person.interests}</p>}
                  {person.availability && <p><b>Open to:</b> {person.availability}</p>}
                </div>
                {existing?.status === 'accepted'
                  ? <span className="tag">Connected</span>
                  : existing?.status === 'pending'
                    ? <span className="tag">Request pending</span>
                    : (
                      <button className="secondary" type="button" disabled={loading} onClick={() => connect(person)}>
                        Connect
                      </button>
                    )}
              </article>
            );
          })}
        </>
      )}

      {section === 'connections' && (
        <>
          {connections.length === 0 && <p>You do not have any connection requests yet. Discover members to connect.</p>}
          {connections.map(connection => (
            <article className="community-person" key={connection.id}>
              <div>
                <h3>{connection.other_name}</h3>
                <span className="tag">{connection.status}</span>
                <p>{connection.incoming ? 'They sent you a request.' : 'You sent this request.'}</p>
              </div>
              {connection.status === 'pending' && (
                <div className="community-actions">
                  {connection.incoming ? (
                    <>
                      <button className="primary" type="button" onClick={() => updateConnection(connection, 'accepted')}>Accept</button>
                      <button className="secondary" type="button" onClick={() => updateConnection(connection, 'declined')}>Decline</button>
                    </>
                  ) : (
                    <button className="secondary" type="button" onClick={() => updateConnection(connection, 'cancelled')}>Cancel request</button>
                  )}
                </div>
              )}
            </article>
          ))}
        </>
      )}

      {section === 'profile' && (
        <form className="profile-form" onSubmit={saveProfile}>
          <p>Your profile is visible to signed-in FounderHub members. Your email stays private.</p>
          <label>Name<input maxLength={120} value={profile.name} onChange={event => setProfile({ ...profile, name: event.target.value })} required /></label>
          <label>About you<textarea maxLength={2000} value={profile.bio} onChange={event => setProfile({ ...profile, bio: event.target.value })} /></label>
          <label>Skills<textarea maxLength={2000} value={profile.skills} onChange={event => setProfile({ ...profile, skills: event.target.value })} placeholder="Research, design, engineering..." /></label>
          <label>Interests<textarea maxLength={2000} value={profile.interests} onChange={event => setProfile({ ...profile, interests: event.target.value })} /></label>
          <label>Available for<input maxLength={500} value={profile.availability} onChange={event => setProfile({ ...profile, availability: event.target.value })} placeholder="Co-founder, mentorship, early testing..." /></label>
          <label>Website<input type="url" maxLength={500} value={profile.website} onChange={event => setProfile({ ...profile, website: event.target.value })} /></label>
          <button className="primary" type="submit" disabled={loading}>Save profile</button>
        </form>
      )}
    </section>
  );
}

export default Community;
