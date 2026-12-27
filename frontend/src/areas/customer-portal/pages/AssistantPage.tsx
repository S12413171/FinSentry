import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { api } from "../../../api";
import type { ChatResponse } from "../../../api";
import { Icon } from "../../../components/Icon";

type Message = { role: "customer" | "assistant"; text: string; response?: ChatResponse };
type PromptCategory = { id: string; label: string; icon: "wallet" | "bank" | "receipt" | "transfer" | "support"; prompts: string[] };

function ResponseText({ text }: { text: string }) {
  const blocks = text.split(/\n\s*\n/).map((block) => block.trim()).filter(Boolean);
  return <div className="response-copy">{blocks.map((block, index) => {
    const lines = block.split("\n").map((line) => line.trim()).filter(Boolean);
    if (lines.every((line) => /^([-*•]|\d+[.)])\s+/.test(line))) {
      const List = /^\d+[.)]/.test(lines[0]) ? "ol" : "ul";
      return <List key={index}>{lines.map((line, itemIndex) => <li key={itemIndex}>{line.replace(/^([-*•]|\d+[.)])\s+/, "")}</li>)}</List>;
    }
    if (lines.length === 1 && /^#{1,3}\s+/.test(lines[0])) return <h3 key={index}>{lines[0].replace(/^#{1,3}\s+/, "")}</h3>;
    return <p key={index}>{lines.map((line, lineIndex) => <span key={lineIndex}>{line}{lineIndex < lines.length - 1 && <br />}</span>)}</p>;
  })}</div>;
}

const CATEGORIES: PromptCategory[] = [
  { id: "accounts", label: "Accounts", icon: "wallet", prompts: ["Show my account balance", "Show my recent transactions"] },
  { id: "deposits", label: "Deposits", icon: "bank", prompts: ["What is the difference between FD and RD?", "What are the current FD rates?", "Calculate FD maturity for INR 200000 at 6% for 18 months."] },
  { id: "loans", label: "Loans and EMI", icon: "receipt", prompts: ["Calculate EMI for a loan of INR 500000 at 9% for 5 years.", "What are loan foreclosure charges?"] },
  { id: "payments", label: "Payments", icon: "transfer", prompts: ["How does NEFT work?", "How do bank transfers work?"] },
  { id: "complaints", label: "Complaints and support", icon: "support", prompts: ["My transfer failed yesterday.", "How do I raise a complaint?"] },
];

const SOURCE_LABELS: Record<string, string> = {
  LOCAL_KNOWLEDGE: "Local knowledge", LOCAL_CALCULATOR: "Estimate", AUTHORIZED_TOOL: "Authenticated account information",
  CLARIFICATION: "Clarification", AUTH_REQUIRED: "Authentication required", ESCALATION_REQUIRED: "Support escalation",
  SAFE_REFUSAL: "Safety response", UNRESOLVED: "Unresolved", LLM_FALLBACK_ELIGIBLE: "No answer provider enabled", LLM_RESPONSE: "Assisted response",
};
const WORKFLOW_LABELS: Record<string, string> = {
  AUTH_REQUIRED: "Sign-in required", ESCALATION_REQUIRED: "Support review required", AWAITING_CLARIFICATION: "More detail requested",
  AWAITING_CORRECTION: "Check the estimate details", TOOL_COMPLETED: "Account information retrieved", TOOL_FAILED: "Account information unavailable",
  TRANSFER_PARAMETERS_REQUIRED: "Use the transfer form", OUTPUT_BLOCKED: "Response withheld by safety checks",
  NEEDS_VERIFIED_PRODUCT_DATA: "Verified product information unavailable", LLM_COMPLETED: "Response returned",
  PROVIDER_DISABLED: "No answer provider is enabled", PROVIDER_UNAVAILABLE: "Answer provider unavailable", UNRESOLVED: "More information needed",
};

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "FinSentry could not send that question. Please try again.";
}

function provenanceLabel(value: string) {
  if (value.includes("DEMO_SYNTHETIC")) return "Fictional demonstration catalogue · not a bank quote";
  if (value.startsWith("User-supplied hypothetical")) return "Hypothetical rate supplied in your question";
  return value;
}

export default function AssistantPage({ token }: { token: string }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [categoryId, setCategoryId] = useState(CATEGORIES[0].id);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [retryQuestion, setRetryQuestion] = useState("");
  const [showLatest, setShowLatest] = useState(false);
  const sessionId = useRef<string | undefined>(undefined);
  const endOfThread = useRef<HTMLDivElement>(null);
  const scrollRegion = useRef<HTMLDivElement>(null);
  const followLatest = useRef(true);
  const category = CATEGORIES.find((item) => item.id === categoryId) ?? CATEGORIES[0];

  useEffect(() => {
    if (messages.length === 0) {
      if (scrollRegion.current) scrollRegion.current.scrollTop = 0;
      return;
    }
    if (followLatest.current) endOfThread.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  async function ask(question: string, appendCustomer = true) {
    const text = question.trim();
    if (!text || sending) return;
    if (appendCustomer) setMessages((current) => [...current, { role: "customer", text }]);
    setDraft("");
    setSending(true);
    setError("");
    setRetryQuestion("");
    try {
      const result = await api.chat(token, text, sessionId.current);
      sessionId.current = result.session_id;
      setMessages((current) => [...current, { role: "assistant", text: result.response, response: result }]);
    } catch (failure) {
      setError(errorMessage(failure));
      setRetryQuestion(text);
    } finally {
      setSending(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ask(draft);
  }

  function composerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  return <div className="page-stack assistant-page">
    <header className="page-intro assistant-page__intro">
      <div><span className="eyebrow">BANKING, IN CONVERSATION</span><h1>Ask FinSentry</h1><p>Answers begin with local knowledge and deterministic estimates. Account details use your authenticated customer session.</p></div>
      <div className="guardrail-chip"><Icon name="shield" size={16} /><span><strong>Guardrails active</strong><small>Every response is checked</small></span></div>
    </header>

    <section className={`assistant-workspace${messages.length === 0 ? " assistant-workspace--start" : " assistant-workspace--conversation"}`} aria-label="FinSentry banking assistant">
      <div className="assistant-workspace__top"><div className="assistant-identity"><span className="assistant-identity__mark"><Icon name="spark" size={19} /></span><span><strong>FinSentry Assistant</strong><small>Customer session · Local-first resolution</small></span></div><span className="assistant-workspace__badge"><i /> {sending ? "RESPONDING" : "READY"}</span></div>

      <div className="assistant-scroll-region" ref={scrollRegion} onScroll={(event) => {
        const element = event.currentTarget;
        followLatest.current = element.scrollHeight - element.scrollTop - element.clientHeight < 120;
        setShowLatest(!followLatest.current);
      }}>
      <div className={`assistant-thread${messages.length === 0 ? " assistant-thread--welcome" : ""}`} aria-live="polite">
        {messages.length === 0 ? <div className="assistant-welcome">
          <span className="assistant-welcome__ornament"><Icon name="spark" size={24} /></span>
          <span className="eyebrow">HERE FOR YOUR EVERYDAY BANKING</span>
          <h2>How can I help today?</h2>
          <p>Explore an account question, understand a banking concept, or find the right next step. Answers come from the connected service.</p>
          <div className="assistant-category-tabs" role="tablist" aria-label="Suggested question categories">
            {CATEGORIES.map((item) => <button key={item.id} type="button" className={item.id === categoryId ? "is-selected" : ""} role="tab" aria-selected={item.id === categoryId} onClick={() => setCategoryId(item.id)}><Icon name={item.icon} size={15} />{item.label}</button>)}
          </div>
          <div className="assistant-prompt-list" role="tabpanel" aria-label={`${category.label} questions`}>
            {category.prompts.map((prompt, index) => <button key={prompt} type="button" onClick={() => void ask(prompt)} disabled={sending}><span className="prompt-index">0{index + 1}</span><span>{prompt}</span><Icon name="arrow-up-right" size={17} /></button>)}
          </div>
        </div> : <div className="assistant-messages">
          {messages.map((message, index) => <article className={`chat-message chat-message--${message.role}`} key={`${message.role}-${index}`}>
            {message.role === "assistant" && <span className="chat-message__avatar chat-message__avatar--assistant"><Icon name="spark" size={15} /></span>}
            <div className="chat-message__content"><span className="chat-message__speaker">{message.role === "assistant" ? "FinSentry" : "You"}</span><div className="chat-message__bubble">{message.role === "assistant" ? <ResponseText text={message.text} /> : message.text}</div>
              {message.response && <div className="answer-metadata"><span className="answer-metadata__source"><Icon name={message.response.routing_source === "AUTHORIZED_TOOL" ? "lock" : message.response.routing_source === "LOCAL_CALCULATOR" ? "receipt" : "shield"} size={13} />{SOURCE_LABELS[message.response.routing_source] ?? "Banking response"}</span>{message.response.workflow_status !== "NONE" && <span>{WORKFLOW_LABELS[message.response.workflow_status] ?? "Request status updated"}</span>}{message.response.obligations.length > 0 && <span>{message.response.obligations.map((item) => item.toLowerCase().replaceAll("_", " ")).join(" · ")}</span>}{message.response.source_title && <span>{message.response.source_title}</span>}{message.response.rate_provenance && <span>{provenanceLabel(message.response.rate_provenance)}</span>}{message.response.source_url && <a href={message.response.source_url} target="_blank" rel="noreferrer">View source <Icon name="arrow-up-right" size={12} /></a>}</div>}
            </div>
          </article>)}
          {sending && <div className="chat-message chat-message--assistant"><span className="chat-message__avatar chat-message__avatar--assistant"><Icon name="spark" size={15} /></span><div className="chat-message__content"><span className="chat-message__speaker">FinSentry</span><div className="chat-message__bubble chat-thinking"><span />Checking the request locally<span className="thinking-dots"><i /><i /><i /></span></div></div></div>}
          <div ref={endOfThread} />
        </div>}
      </div>

      {messages.length > 0 && <div className="assistant-quick-prompts"><div className="assistant-quick-prompts__heading"><span className="eyebrow">KEEP EXPLORING</span><span>{category.label}</span></div><div>{category.prompts.slice(0, 2).map((prompt) => <button key={prompt} type="button" onClick={() => void ask(prompt)} disabled={sending}>{prompt}<Icon name="arrow-up-right" size={14} /></button>)}</div></div>}

      {error && <div className="assistant-error" role="alert"><Icon name="info" size={16} /><span>{error}</span>{retryQuestion && <button type="button" onClick={() => void ask(retryQuestion, false)} disabled={sending}><Icon name="refresh" size={15} />Retry</button>}</div>}
      </div>
      {messages.length > 0 && showLatest && <button className="assistant-latest" type="button" onClick={() => { endOfThread.current?.scrollIntoView({ behavior: "smooth", block: "end" }); followLatest.current = true; setShowLatest(false); }}>↓ Return to latest</button>}
      <form className="assistant-composer" onSubmit={submit}>
        <label className="sr-only" htmlFor="assistant-question">Ask a banking question</label>
        <textarea id="assistant-question" value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={composerKeyDown} rows={2} maxLength={20000} disabled={sending} placeholder="Ask about accounts, deposits, payments or support…" />
        <div className="assistant-composer__foot"><span><Icon name="shield" size={13} />Never initiates transfers through chat</span><span>Enter to send · Shift + Enter for a new line</span><button type="submit" className="composer-send" disabled={!draft.trim() || sending} aria-label="Send question"><Icon name="send" size={17} /></button></div>
      </form>
    </section>

    <div className="assistant-page__note"><Icon name="info" size={15} /><span>Answers reflect the local knowledge and synthetic catalogue available to this demo. Estimates are illustrative; they are not bank quotes.</span></div>
  </div>;
}
