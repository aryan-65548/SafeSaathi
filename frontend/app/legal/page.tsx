"use client";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import Icon from "@/components/Icon";
import LegalAnswer, { Helplines, type Answer } from "@/components/LegalAnswer";
import PageLoading from "@/components/PageLoading";
import Saathi from "@/components/Saathi";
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
    let problem = "Vidhi isn't available right now. In danger, call 112.";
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

  if (loading || !user) return <PageLoading />;

  const started = exchanges.length > 0;

  return (
    <div className="min-h-full">
      <SiteHeader />
      <main id="main" className="mx-auto w-full min-w-0 max-w-7xl px-4 pb-28 pt-4 sm:px-8 sm:pt-8">
        <section className="grid overflow-hidden rounded-3xl lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="flex items-end justify-between gap-6 bg-mint px-6 sm:px-8 lg:px-10">
            <div className="self-center py-7 sm:py-10">
              <h1 className="title">Know your rights</h1>
              <p className="mt-3 max-w-md text-lg leading-relaxed">
                I&apos;m Vidhi, SafeSaathi&apos;s automated legal assistant. Tell me what happened in your own words, and
                I&apos;ll show you which laws may apply and what you can do next.
              </p>
            </div>
            <Saathi className="h-60 w-2/5 shrink-0 max-md:hidden" />
          </div>
          <div className="panel-dark flex flex-col justify-center p-6 sm:px-8">
            <h2 className="heading mb-2">Talk to someone now</h2>
            <Helplines lines={HELPLINES} dark />
          </div>
        </section>

        <div className="mt-5">
          <div role="log" aria-label="Questions and answers">
            {exchanges.map((exchange, i) => (
              <article
                key={exchange.id}
                ref={i === exchanges.length - 1 ? newest : undefined}
                className="panel mb-5 scroll-mt-5"
              >
                <h2 className="mb-4 whitespace-pre-line break-words border-l-4 border-mint pl-4 text-xl font-semibold">
                  {exchange.question}
                </h2>
                <p className="mb-2 flex items-center gap-2 font-semibold">
                  <span className="avatar size-9"><Icon name="legal" /></span>Vidhi
                </p>
                {exchange.answer
                  ? <LegalAnswer answer={exchange.answer} />
                  : <p className="text-muted">Looking up the law…</p>}
              </article>
            ))}
          </div>

          <div className={`panel grid gap-x-10 gap-y-8 ${started ? "" : "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"}`}>
            <form
              className="flex flex-col"
              onSubmit={(e) => {
                e.preventDefault();
                ask(question);
              }}
            >
              <label htmlFor="question" className="label">{started ? "Ask Vidhi something else" : "What happened?"}</label>
              <textarea
                id="question"
                aria-describedby="question-hint"
                className="field min-h-28 flex-1"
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
              <p id="question-hint" className="mt-2 text-muted">
                Leave out names and addresses. An AI service (Groq) may process your message. Answers are general
                information, not a lawyer&apos;s advice.
              </p>
              {error && <p role="alert" className="notice mt-4 border-ink font-medium">{error}</p>}
              <div className="mt-4 flex flex-wrap gap-3">
                <button type="submit" disabled={waiting || !question.trim()} className="btn btn-primary px-7">Ask Vidhi</button>
                {started && (
                  <button type="button" onClick={startAgain} className="btn btn-plain">Clear conversation</button>
                )}
              </div>
            </form>

            {!started && (
              <section>
                <h2 className="heading mb-3">Questions people ask</h2>
                <ul className="space-y-2">
                  {EXAMPLES.map((example) => (
                    <li key={example}>
                      <button
                        onClick={() => ask(example)}
                        className="w-full text-balance rounded-xl bg-surface px-4 py-3.5 text-left font-medium transition-colors hover:bg-mint"
                      >
                        {example}
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
