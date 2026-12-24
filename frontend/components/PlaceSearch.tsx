"use client";
import React, { useEffect, useRef, useState } from "react";
import { ROUTING_API, type Place } from "@/lib/routing";

interface Props {
  id: string;
  label: string;
  onSelect: (place: Place | null) => void;
}

/** A place in Surat, picked from search results. Editing the text clears the choice. */
export default function PlaceSearch({ id, label, onSelect }: Props) {
  const [text, setText] = useState("");
  const [results, setResults] = useState<Place[]>([]);
  const [message, setMessage] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const latest = useRef(0); // ignores answers to earlier searches

  useEffect(() => () => clearTimeout(timer.current), []);

  const search = async (query: string, request: number) => {
    let found: Place[] = [];
    let problem = "";
    try {
      const res = await fetch(`${ROUTING_API}/geocode?q=${encodeURIComponent(query)}`);
      if (!res.ok) throw new Error(`Status ${res.status}`);
      found = await res.json();
      if (found.length === 0) problem = "Nothing found in Surat. Try a nearby area or landmark.";
    } catch {
      problem = "Search isn't working right now. Please try again.";
    }
    if (request !== latest.current) return;
    setResults(found);
    setMessage(problem);
    setActive(0);
    setOpen(true);
  };

  const handleChange = (value: string) => {
    setText(value);
    onSelect(null);
    setResults([]);
    setMessage("");
    clearTimeout(timer.current);
    const request = ++latest.current;
    const query = value.trim();
    if (query.length >= 2) timer.current = setTimeout(() => search(query, request), 400);
  };

  const choose = (place: Place) => {
    setText(place.name);
    setResults([]);
    setOpen(false);
    onSelect(place);
  };

  const showing = open && results.length > 0;

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!showing) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((active + step + results.length) % results.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      choose(results[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="relative">
      <label htmlFor={id} className="label">{label}</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={showing}
        aria-controls={`${id}-results`}
        aria-autocomplete="list"
        aria-activedescendant={showing ? `${id}-${active}` : undefined}
        autoComplete="off"
        placeholder="Area or landmark"
        className="field"
        value={text}
        onChange={(e) => handleChange(e.target.value)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={handleKeyDown}
      />
      <ul
        id={`${id}-results`}
        role="listbox"
        aria-label={label}
        hidden={!showing}
        className="absolute inset-x-0 top-full z-20 mt-1 max-h-64 overflow-y-auto rounded-md border border-field bg-white"
      >
        {results.map((place, i) => (
          <li
            key={`${place.lat},${place.lon}`}
            id={`${id}-${i}`}
            role="option"
            aria-selected={i === active}
            className={`cursor-pointer px-3 py-2.5 ${i === active ? "bg-marigold" : "hover:bg-surface"}`}
            onMouseDown={(e) => e.preventDefault()} // keeps the field focused until the click
            onClick={() => choose(place)}
          >
            {place.name}
          </li>
        ))}
      </ul>
      <p aria-live="polite" className={message ? "mt-1.5 text-muted" : ""}>{message}</p>
    </div>
  );
}
