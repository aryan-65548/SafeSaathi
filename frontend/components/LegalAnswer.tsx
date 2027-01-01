import React from "react";

export interface Law {
  section_code: string;
  formerly: string | null;
  title: string;
  summary: string;
  content: string;
  source: string;
}

export interface Helpline {
  name: string;
  number: string;
}

export interface Answer {
  answer: string;
  urgent: string | null;
  citations: Law[];
  helplines: Helpline[];
}

export function Helplines({ lines, urgent = false, dark = false }: { lines: Helpline[]; urgent?: boolean; dark?: boolean }) {
  return (
    <ul className={`divide-y ${dark ? "divide-white/15" : "divide-line"}`}>
      {lines.map(({ name, number }) => (
        <li key={number}>
          <a href={`tel:${number}`} className="flex min-h-14 items-center gap-3 py-2 hover:underline">
            <span className={`w-16 shrink-0 text-2xl font-bold ${urgent ? "text-sos" : ""} ${dark ? "text-mint" : ""}`}>{number}</span>
            <span>{name}</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

function LawDetails({ law }: { law: Law }) {
  return (
    <details>
      <summary className="py-3.5">
        <span>
          <span className="block font-semibold">{law.title}</span>
          <span className="text-muted">
            {law.section_code}
            {law.formerly && `, was ${law.formerly}`}
          </span>
        </span>
      </summary>
      <div className="space-y-3 pb-5">
        <p>{law.summary}</p>
        <p className="font-semibold">Wording of the law</p>
        <blockquote className="break-words border-l-4 border-line pl-4">{law.content}</blockquote>
        <p className="text-muted">{law.source}</p>
      </div>
    </details>
  );
}

export default function LegalAnswer({ answer }: { answer: Answer }) {
  const urgent = Boolean(answer.urgent);
  // 112 and 181 are always on the page, so they are only repeated when it matters
  const showHelplines = urgent || answer.helplines.length > 2;

  return (
    <div className={answer.citations.length > 0 ? "grid gap-x-10 gap-y-6 lg:grid-cols-2" : ""}>
      <div className="max-w-prose space-y-5">
        {urgent ? (
          <div role="alert" className="rounded-xl border-l-4 border-sos bg-surface p-4 sm:p-5">
            <p className="mb-2 text-lg font-bold text-sos">Get help now</p>
            <Helplines lines={answer.helplines} urgent />
            <p className="mt-4 whitespace-pre-line">{answer.answer}</p>
          </div>
        ) : (
          <p className="whitespace-pre-line text-lg leading-relaxed">{answer.answer}</p>
        )}

        {showHelplines && !urgent && <Helplines lines={answer.helplines} />}
      </div>

      {answer.citations.length > 0 && (
        <section>
          <h3 className="mb-2 font-semibold">Laws that may apply, closest first</h3>
          <div className="divide-y divide-line border-y border-line">
            {answer.citations.map((law) => <LawDetails key={law.section_code} law={law} />)}
          </div>
        </section>
      )}
    </div>
  );
}
