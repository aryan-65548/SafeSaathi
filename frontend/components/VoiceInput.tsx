"use client";
import React, { useEffect, useRef, useState } from "react";

// Browsers' speech recognition isn't in TypeScript's own types yet
interface Recognition {
  continuous: boolean;
  lang: string;
  onresult: (event: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
  start: () => void;
  abort: () => void;
  stop: () => void;
}
type RecognitionWindow = { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition };

/** A button that passes on what is said. Not shown in browsers that can't do it. */
export default function VoiceInput({ onText }: { onText: (text: string) => void }) {
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState("");
  const recognition = useRef<Recognition | null>(null);

  useEffect(() => () => recognition.current?.abort(), []);

  const { SpeechRecognition, webkitSpeechRecognition } = window as unknown as RecognitionWindow;
  const Recognizer = SpeechRecognition || webkitSpeechRecognition;
  if (!Recognizer) return null;

  const start = () => {
    const rec = new Recognizer();
    rec.continuous = true;
    rec.lang = "en-IN";
    rec.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) onText(event.results[i][0].transcript.trim());
      }
    };
    rec.onerror = ({ error }) => {
      if (error === "not-allowed") setProblem("Allow the microphone in your browser to speak instead of typing.");
      else if (error !== "aborted" && error !== "no-speech") setProblem("Voice typing isn't working right now.");
    };
    rec.onend = () => setListening(false);
    recognition.current = rec;
    setProblem("");
    setListening(true);
    rec.start();
  };

  return (
    <div className="mt-2">
      <button
        type="button"
        aria-pressed={listening}
        onClick={listening ? () => recognition.current?.stop() : start}
        className={`btn ${listening ? "bg-marigold text-ink" : "btn-plain"}`}
      >
        {listening ? "Listening. Tap to stop" : "Speak instead"}
      </button>
      <p aria-live="polite" className={problem ? "mt-1.5 text-muted" : ""}>{problem}</p>
    </div>
  );
}
