import React, { useState } from 'react';
import {
  Check,
  Copy,
  ExternalLink,
  Mail,
  Sparkles,
  Trash2,
  UserCheck,
  UserPlus,
} from 'lucide-react';
import type { Job } from '../../types';

interface JobContactsTabProps {
  activeJob: Job;
  onUpdateJob: React.Dispatch<React.SetStateAction<Job | null>>;
}

export const JobContactsTab: React.FC<JobContactsTabProps> = ({
  activeJob,
  onUpdateJob,
}) => {
  const [generatingOutreach, setGeneratingOutreach] = useState<Record<string, boolean>>({});
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [showAddContact, setShowAddContact] = useState<boolean>(false);
  const [isAddingContact, setIsAddingContact] = useState<boolean>(false);
  const [copiedAgentCmd, setCopiedAgentCmd] = useState<boolean>(false);
  const [newContact, setNewContact] = useState({
    name: '',
    role_title: '',
    contact_type: 'hiring_manager',
    linkedin_url: '',
    email: '',
    notes: '',
  });

  const handleGenerateOutreach = async (contactId: string) => {
    setGeneratingOutreach((prev) => ({ ...prev, [contactId]: true }));
    try {
      const res = await fetch(`/api/jobs/${activeJob.id}/contacts/${contactId}/generate-outreach`, { method: 'POST' });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to generate outreach');
      }
      const data = await res.json();
      if (data.contact) {
        onUpdateJob((prev) => {
          if (!prev) return null;
          const updatedContacts = (prev.contacts || []).map((c) =>
            c.id === contactId ? { ...c, messages: data.messages } : c
          );
          return { ...prev, contacts: updatedContacts };
        });
      }
    } catch (err: any) {
      console.error('Generate outreach error:', err);
      alert(`Outreach generation failed: ${err.message}`);
    } finally {
      setGeneratingOutreach((prev) => ({ ...prev, [contactId]: false }));
    }
  };

  const handleCopyMessage = (msgId: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedMsgId(msgId);
    setTimeout(() => setCopiedMsgId(null), 2500);
  };

  const handleUpdateMessageStatus = async (messageId: string, status: string) => {
    try {
      const res = await fetch(`/api/jobs/messages/${messageId}/status`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      if (res.ok) {
        onUpdateJob((prev) => {
          if (!prev) return null;
          const updatedContacts = (prev.contacts || []).map((c) => ({
            ...c,
            messages: (c.messages || []).map((m) =>
              m.id === messageId ? { ...m, status, sent_at: status === 'sent' ? new Date().toISOString() : m.sent_at } : m
            ),
          }));
          return { ...prev, contacts: updatedContacts };
        });
      }
    } catch (err) {
      console.error('Update message status error:', err);
    }
  };

  const handleAddContactSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newContact.name || !newContact.role_title) return;
    setIsAddingContact(true);
    try {
      const res = await fetch(`/api/jobs/${activeJob.id}/contacts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newContact),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to add contact');
      }
      const added = await res.json();
      onUpdateJob((prev) => {
        if (!prev) return null;
        return { ...prev, contacts: [...(prev.contacts || []), { ...added, messages: [] }] };
      });
      setShowAddContact(false);
      setNewContact({ name: '', role_title: '', contact_type: 'hiring_manager', linkedin_url: '', email: '', notes: '' });
    } catch (err: any) {
      console.error('Add contact error:', err);
      alert(`Add contact failed: ${err.message}`);
    } finally {
      setIsAddingContact(false);
    }
  };

  const handleCopyAgentCommand = () => {
    const cmd = `scout gatekeepers for job ${activeJob.id} (${activeJob.company} - ${activeJob.title})`;
    navigator.clipboard.writeText(cmd);
    setCopiedAgentCmd(true);
    setTimeout(() => setCopiedAgentCmd(false), 2500);
  };

  const handleDeleteContact = async (contactId: string) => {
    if (!confirm('Are you sure you want to delete this gatekeeper and all their outreach drafts?')) return;
    try {
      const res = await fetch(`/api/jobs/contacts/${contactId}`, { method: 'DELETE' });
      if (res.ok) {
        onUpdateJob((prev) => {
          if (!prev) return null;
          return { ...prev, contacts: (prev.contacts || []).filter((c) => c.id !== contactId) };
        });
      }
    } catch (err) {
      console.error('Delete contact error:', err);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header and Add Contact Trigger */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-2 border-b border-ui-line-soft">
        <div>
          <h3 className="text-sm font-bold text-ui-heading flex items-center gap-2">
            <UserCheck className="h-4 w-4 text-ui-ink-blue-400" />
            <span>Gatekeeper Recon & Outreach Console</span>
          </h3>
          <p className="text-xs text-ui-muted mt-0.5">
            Target decision-makers at {activeJob.company} with tailored Sepia-compliant outreach drafts.
          </p>
        </div>

        <button
          onClick={() => setShowAddContact(!showAddContact)}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-ui-fill-blue-600 hover:bg-ui-fill-blue-500 text-ui-on-color transition shadow-sm"
        >
          <UserPlus className="h-3.5 w-3.5" />
          <span>{showAddContact ? 'Cancel' : 'Add Gatekeeper'}</span>
        </button>
      </div>

      {/* Agent Command Banner */}
      <div className="bg-gradient-to-r from-ui-fill-blue-950/40 via-ui-panel to-ui-page p-4 rounded-xl border border-ui-line-blue-500/30 space-y-2.5 shadow-md">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="text-sm font-bold text-ui-ink-blue-400 flex items-center gap-1.5">
              <Sparkles className="h-4 w-4 text-ui-ink-blue-400" />
              AI Agent Recon Instructions (LinkedIn MCP)
            </span>
            <span className="text-[0.625rem] font-mono px-2 py-0.5 rounded bg-ui-fill-blue-500/10 text-ui-ink-blue-300 border border-ui-line-blue-500/30">
              doorknock-scout
            </span>
          </div>
          <button
            onClick={handleCopyAgentCommand}
            className="flex items-center gap-1.5 px-3 py-1 text-xs font-semibold rounded-lg bg-ui-fill-blue-600/30 hover:bg-ui-fill-blue-600/50 text-ui-ink-blue-200 border border-ui-line-blue-500/40 transition"
          >
            {copiedAgentCmd ? <Check className="h-3.5 w-3.5 text-ui-ink-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            <span>{copiedAgentCmd ? 'Command Copied!' : 'Copy Agent Command'}</span>
          </button>
        </div>
        <div className="bg-ui-page/80 p-2.5 rounded-lg border border-ui-line-soft flex items-center justify-between gap-3 text-xs font-mono text-ui-body select-text">
          <span className="text-ui-ink-amber-300 truncate">{`scout gatekeepers for job ${activeJob.id} (${activeJob.company} - ${activeJob.title})`}</span>
          <span className="text-[0.625rem] text-ui-subtle font-sans shrink-0">Paste into Antigravity or Codex CLI</span>
        </div>
        <p className="text-[0.6875rem] text-ui-muted leading-relaxed">
          💡 The AI Agent invokes <code className="text-ui-body">linkedin-mcp-server</code> safely, discovers Hiring Manager / Recruiter / Peer, and has full authority to rewrite/update the DoorKnock DB via <code className="text-ui-body">POST /api/jobs/{'{job_id}'}/contacts</code>.
        </p>
      </div>

      {/* Add Contact Inline Form */}
      {showAddContact && (
        <form onSubmit={handleAddContactSubmit} className="bg-ui-page p-4 rounded-xl border border-ui-line-soft space-y-3 animate-fadeIn">
          <h4 className="text-xs font-bold text-ui-secondary uppercase tracking-wider">New Gatekeeper Record</h4>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div>
              <label className="text-ui-muted block mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={newContact.name}
                onChange={(e) => setNewContact({ ...newContact, name: e.target.value })}
                placeholder="e.g. Alex Kowalski"
                className="w-full bg-ui-panel border border-ui-line rounded-lg px-3 py-1.5 text-ui-primary focus:outline-none focus:border-ui-line-blue-500"
              />
            </div>
            <div>
              <label className="text-ui-muted block mb-1">Role Title *</label>
              <input
                type="text"
                required
                value={newContact.role_title}
                onChange={(e) => setNewContact({ ...newContact, role_title: e.target.value })}
                placeholder="e.g. Head of Engineering"
                className="w-full bg-ui-panel border border-ui-line rounded-lg px-3 py-1.5 text-ui-primary focus:outline-none focus:border-ui-line-blue-500"
              />
            </div>
            <div>
              <label className="text-ui-muted block mb-1">Contact Type</label>
              <select
                value={newContact.contact_type}
                onChange={(e) => setNewContact({ ...newContact, contact_type: e.target.value })}
                className="w-full bg-ui-panel border border-ui-line rounded-lg px-3 py-1.5 text-ui-primary focus:outline-none focus:border-ui-line-blue-500"
              >
                <option value="hiring_manager">Hiring Manager</option>
                <option value="recruiter">Recruiter / Talent Partner</option>
                <option value="peer">Peer / Teammate</option>
                <option value="alumni">Alumni / Insider</option>
                <option value="other">Other Gatekeeper</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="text-ui-muted block mb-1">LinkedIn Profile URL</label>
              <input
                type="url"
                value={newContact.linkedin_url}
                onChange={(e) => setNewContact({ ...newContact, linkedin_url: e.target.value })}
                placeholder="https://linkedin.com/in/..."
                className="w-full bg-ui-panel border border-ui-line rounded-lg px-3 py-1.5 text-ui-primary focus:outline-none focus:border-ui-line-blue-500"
              />
            </div>
            <div>
              <label className="text-ui-muted block mb-1">Email (Optional)</label>
              <input
                type="email"
                value={newContact.email}
                onChange={(e) => setNewContact({ ...newContact, email: e.target.value })}
                placeholder="alex@company.com"
                className="w-full bg-ui-panel border border-ui-line rounded-lg px-3 py-1.5 text-ui-primary focus:outline-none focus:border-ui-line-blue-500"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setShowAddContact(false)}
              className="px-3 py-1.5 text-xs text-ui-muted hover:text-ui-heading"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isAddingContact}
              className="px-4 py-1.5 text-xs font-semibold rounded-lg bg-ui-fill-blue-600 hover:bg-ui-fill-blue-500 text-ui-on-color transition disabled:opacity-50"
            >
              {isAddingContact ? 'Saving...' : 'Save Gatekeeper'}
            </button>
          </div>
        </form>
      )}

      {/* Contacts List & Outreach Decks */}
      {(!activeJob.contacts || activeJob.contacts.length === 0) ? (
        <div className="text-center py-12 border border-dashed border-ui-line-soft rounded-xl space-y-3 bg-ui-page/40">
          <UserCheck className="h-10 w-10 text-ui-faint mx-auto" />
          <div>
            <p className="text-sm font-semibold text-ui-body">No gatekeepers recorded yet for this position.</p>
            <p className="text-xs text-ui-subtle mt-1 max-w-md mx-auto">
              Add the Hiring Manager, Recruiter, or Peer from LinkedIn to generate tailored outreach drafts.
            </p>
          </div>
          <button
            onClick={() => setShowAddContact(true)}
            className="px-4 py-2 text-xs font-bold rounded-xl bg-ui-fill-blue-600 hover:bg-ui-fill-blue-500 text-ui-on-color transition shadow-lg shadow-blue-950/50 inline-flex items-center gap-2"
          >
            <UserPlus className="h-4 w-4" />
            <span>Add First Gatekeeper</span>
          </button>
        </div>
      ) : (
        <div className="space-y-6">
          {activeJob.contacts.map((contact) => (
            <div key={contact.id} className="bg-ui-page rounded-xl border border-ui-line-soft overflow-hidden shadow-lg">
              {/* Gatekeeper Card Header */}
              <div className="p-4 bg-ui-panel/70 border-b border-ui-line-soft/80 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-ui-heading">{contact.name}</span>
                    <span className="text-[0.625rem] uppercase font-semibold px-2 py-0.5 rounded bg-ui-raised text-ui-ink-amber-300 border border-ui-line">
                      {contact.contact_type.replace('_', ' ')}
                    </span>
                  </div>
                  <p className="text-xs text-ui-muted">{contact.role_title}</p>
                  <div className="flex items-center gap-3 text-xs text-ui-subtle pt-0.5">
                    {contact.linkedin_url && (
                      <a
                        href={contact.linkedin_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-ui-ink-blue-400 hover:underline flex items-center gap-1"
                      >
                        LinkedIn Profile <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                    {contact.email && (
                      <span className="text-ui-muted flex items-center gap-1 font-mono text-[0.6875rem]">
                        <Mail className="h-3 w-3 text-ui-subtle" /> {contact.email}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleGenerateOutreach(contact.id)}
                    disabled={generatingOutreach[contact.id]}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-ui-fill-emerald-500/10 hover:bg-ui-fill-emerald-500/20 text-ui-ink-emerald-300 border border-ui-line-emerald-500/40 transition shadow-sm disabled:opacity-50 cursor-pointer"
                    title="Generate Sepia De-AI outreach drafts"
                  >
                    <Sparkles className={`h-3.5 w-3.5 ${generatingOutreach[contact.id] ? 'animate-spin' : ''}`} />
                    <span>{generatingOutreach[contact.id] ? 'Generating Drafts...' : (contact.messages && contact.messages.length > 0) ? 'Regenerate Drafts' : 'Generate Outreach Drafts'}</span>
                  </button>

                  <button
                    onClick={() => handleDeleteContact(contact.id)}
                    className="p-1.5 text-ui-subtle hover:text-ui-ink-red-400 hover:bg-ui-fill-red-950/40 border border-transparent hover:border-ui-line-red-900/50 rounded-lg transition"
                    title="Delete gatekeeper and drafts from DB"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Outreach Messages List */}
              <div className="p-4 space-y-4">
                {(!contact.messages || contact.messages.length === 0) ? (
                  <div className="text-center py-6 text-ui-subtle text-xs">
                    No outreach messages drafted yet. Click "Generate Outreach Drafts" to create personalized messages.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {contact.messages.map((msg) => {
                      const isConnect = msg.channel === 'linkedin_connect';
                      const charCount = msg.body.length;
                      const wordCount = msg.body.split(/\s+/).filter(Boolean).length;
                      const isCopied = copiedMsgId === msg.id;

                      return (
                        <div key={msg.id} className="bg-ui-panel/80 rounded-xl border border-ui-line-soft p-4 flex flex-col justify-between space-y-3">
                          <div className="space-y-2">
                            <div className="flex items-center justify-between pb-2 border-b border-ui-line-soft">
                              <div>
                                <span className="text-xs font-bold text-ui-heading capitalize">
                                  {isConnect ? 'LinkedIn Connection Note' : 'InMail / Cold Email'}
                                </span>
                                <span className="text-[0.625rem] text-ui-muted block mt-0.5">
                                  {isConnect ? 'Strictly ≤ 300 characters' : '80–120 words (Problem-First)'}
                                </span>
                              </div>
                              <span className={`text-[0.625rem] font-mono px-2 py-0.5 rounded border ${
                                isConnect
                                  ? (charCount <= 300 ? 'bg-ui-page text-ui-ink-emerald-400 border-ui-line-soft' : 'bg-ui-fill-red-950 text-ui-ink-red-400 border-ui-line-red-800')
                                  : 'bg-ui-page text-ui-ink-blue-400 border-ui-line-soft'
                              }`}>
                                {isConnect ? `${charCount}/300 chars` : `${wordCount} words`}
                              </span>
                            </div>

                            {msg.subject && (
                              <div className="text-xs font-mono text-ui-body bg-ui-page px-2.5 py-1.5 rounded border border-ui-line-soft/80">
                                <span className="text-ui-subtle">Subject: </span>{msg.subject}
                              </div>
                            )}

                            <div className="text-xs text-ui-secondary font-sans leading-relaxed whitespace-pre-wrap select-text bg-ui-page/70 p-3 rounded-lg border border-ui-line-soft/60 max-h-56 overflow-y-auto">
                              {msg.body}
                            </div>
                          </div>

                          <div className="pt-2 border-t border-ui-line-soft/80 flex items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5 text-xs">
                              <span className="text-ui-subtle text-[0.6875rem]">Status:</span>
                              <select
                                value={msg.status}
                                onChange={(e) => handleUpdateMessageStatus(msg.id, e.target.value)}
                                className="bg-ui-page border border-ui-line text-ui-body text-[0.6875rem] rounded px-2 py-0.5 focus:outline-none focus:border-ui-line-amber-500"
                              >
                                <option value="draft">Draft</option>
                                <option value="ready_to_send">Ready to Send</option>
                                <option value="sent">Sent</option>
                                <option value="replied">Replied</option>
                                <option value="ignored">Ignored</option>
                              </select>
                              {msg.sent_at && (
                                <span className="text-[0.625rem] text-ui-ink-emerald-400">✓ Sent</span>
                              )}
                            </div>

                            <button
                              onClick={() => handleCopyMessage(msg.id, msg.body)}
                              className={`px-3 py-1.5 text-xs font-semibold rounded-lg flex items-center gap-1.5 transition ${
                                isCopied
                                  ? 'bg-ui-fill-emerald-600 text-ui-on-color'
                                  : 'bg-ui-raised hover:bg-ui-hover text-ui-secondary'
                              }`}
                            >
                              {isCopied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                              <span>{isCopied ? 'Copied!' : 'Copy'}</span>
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
