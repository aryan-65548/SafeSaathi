"use client";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import LegalAnswer, { Helplines, type Answer } from "@/components/LegalAnswer";
import SiteHeader from "@/components/SiteHeader";

const LEGAL_API = process.env.NEXT_PUBLIC_LEGAL_API || "http://localhost:8004";

const HELPLINES = [
  { name: "Emergency", number: "112" },
  { name: "Women's helpline, free advice", number: "181" }
];

const EXAMPLES = [
  "Someone keeps following and messaging me. Is that a crime?",
  "My supervisor is harassing me at work. What can I do?",
  "My husband hits me. What can I do?",
  "The police refused to take my complaint."
];

const HISTORY_SENT = 10; // messages, as many as the assistant reads

interface Exchange {
  id: number;
  question: string;
  answer: Answer | null; // null while waiting
}

export default function LegalPage() {
  const { user, loading, apiFetch } = useAuth(); // which also sends visitors to the login page
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");
  const latest = useRef(0); // ignores the answer if the conversation was cleared meanwhile
  const newest = useRef<HTMLElement>(null);

  const waiting = exchanges.some((exchange) => !exchange.answer);

  // Keeps the newest question at the top, so its answer is read from the start
  useEffect(() => {
    if (exchanges.length > 0) newest.current?.scrollIntoView({ block: "start" });
  }, [exchanges]);

  const ask = async (text: string) => {
    if (!text.trim() || waiting) return;
    const id = ++latest.current;
    const history = exchanges
      .flatMap(({ question, answer }) => [
        { role: "user", content: question },
        { role: "assistant", content: answer?.answer ?? "" }
      ])
      .slice(-HISTORY_SENT);

    setExchanges([...exchanges, { id, question: text.trim(), answer: null }]);
    setQuestion("");
    setError("");

    let answer: Answer | null = null;
    let problem = "The legal assistant isn't available right now. In danger, call 112.";
    try {
      const res = await apiFetch(`${LEGAL_API}/legal/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, history })
      });
      const data = await res.json();
      if (res.ok) answer = data;
      else if (typeof data?.detail === "string") problem = data.detail;
    } catch {
      // Offline, or a reply we can't read: the message above covers both
    }
    if (id !== latest.current) return;

    if (answer) {
      setExchanges((shown) => shown.map((exchange) => (exchange.id === id ? { ...exchange, answer } : exchange)));
    } else {
      // Give the question back, so it can be sent again
      setExchanges((shown) => shown.filter((exchange) => exchange.id !== id));
      setQuestion(text);
      setError(problem);
    }
  };

  const startAgain = () => {
    latest.current++;
    setExchanges([]);
    setQuestion("");
    setError("");
  };

  if (loading || !user) return <p className="p-8 text-muted">Loading…</p>;

  const started = exchanges.length > 0;

  return (
    <div className="min-h-full pb-28">
      <SiteHeader />
      <main className="mx-auto grid max-w-6xl gap-x-16 gap-y-8 px-5 py-8 sm:px-8 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="lg:col-start-1">
          <h1 className="text-3xl font-bold leading-tight">Know your rights</h1>
          <p className="mt-2 max-w-2xl">
            Say what happened in your own words. You&apos;ll see which laws may apply and what you can do next.
          </p>
        </div>

        <aside className="lg:sticky lg:top-8 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:self-start">
          <h2 className="mb-3 text-xl font-bold">Talk to someone now</h2>
          <Helplines lines={HELPLINES} />
        </aside>

        <div className="lg:col-start-1">
          <div role="log" aria-label="Questions and answers">
            {exchanges.map((exchange, i) => (
              <article
                key={exchange.id}
                ref={i === exchanges.length - 1 ? newest : undefined}
                className="scroll-mt-4 pb-10"
              >
                <h2 className="mb-4 whitespace-pre-line break-words border-l-8 border-marigold pl-4 text-xl font-semibold">
                  {exchange.question}
                </h2>
                {exchange.answer
                  ? <LegalAnswer answer={exchange.answer} />
                  : <p className="text-muted">Looking up the law…</p>}
              </article>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(question);
            }}
          >
            <label htmlFor="question" className="label">{started ? "Ask something else" : "What happened?"}</label>
            <textarea
              id="question"
              aria-describedby="question-hint"
              className="field h-28"
              maxLength={2000}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  ask(question);
                }
              }}
            />
            <p id="question-hint" className="mt-1.5 text-muted">
              Leave out names and addresses. An AI service (Groq) may process your message. Answers are general
              information, not a lawyer&apos;s advice.
            </p>
            {error && <p role="alert" className="notice mt-4 border-ink font-medium">{error}</p>}
            <div className="mt-4 flex flex-wrap gap-3">
              <button type="submit" disabled={waiting || !question.trim()} className="btn btn-primary">Ask</button>
              {started && (
                <button type="button" onClick={startAgain} className="btn btn-plain">Clear conversation</button>
              )}
            </div>
          </form>

          {!started && (
            <section className="mt-10">
              <h2 className="mb-2 text-xl font-bold">Questions people ask</h2>
              <ul className="divide-y divide-line border-y border-line">
                {EXAMPLES.map((example) => (
                  <li key={example}>
                    <button onClick={() => ask(example)} className="min-h-12 w-full py-3 text-left hover:bg-surface">
                      {example}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
