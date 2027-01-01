"use client";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { createSiren } from "@/lib/siren";
import { getCurrentLocation, whatsAppAlertLink, type Location } from "@/lib/sos";
import { ROUTING_API } from "@/lib/routing";

const COUNTDOWN = 5; // seconds to close an accidental tap before anything happens

// The same numbers as the legal assistant, plus the ambulance and police direct lines
const OTHER_NUMBERS = [
  { name: "Women's helpline", number: "181" },
  { name: "Ambulance", number: "108" },
  { name: "Police", number: "100" }
];

export default function SOSButton() {
  const { user, accessToken } = useAuth();
  const [contact, setContact] = useState({ name: "", phone: "" });
  const [open, setOpen] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(COUNTDOWN);
  const [sound, setSound] = useState(true); // the siren is on, or will be after the countdown
  const [location, setLocation] = useState<Location | null | "finding">("finding");
  const [report, setReport] = useState<"waiting" | "saved" | "failed">("waiting");

  const dialog = useRef<HTMLDialogElement>(null);
  const siren = useRef<ReturnType<typeof createSiren> | null>(null);
  const timer = useRef<ReturnType<typeof setInterval>>(undefined);
  const silent = useRef(false);
  const run = useRef(0); // increases on every start and close, so late results are ignored

  const endRun = () => {
    run.current++;
    clearInterval(timer.current);
    siren.current?.close();
    siren.current = null;
  };

  useEffect(() => endRun, []);

  const sendReport = async (position: Location) => {
    try {
      // Not apiFetch: it logs the user out if the session can't be renewed, in the middle of an emergency
      const res = await fetch(`${ROUTING_API}/incidents/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
        body: JSON.stringify({ ...position, category: "SOS", severity_weight: 5.0 })
      });
      return res.ok;
    } catch {
      return false;
    }
  };

  const start = () => {
    endRun();
    const current = run.current;
    silent.current = false;
    // Copied, so the contact stays on screen even if the session ends now
    setContact({ name: user?.angel_name || "your contact", phone: user?.angel_phone || "" });
    setSecondsLeft(COUNTDOWN);
    setSound(true);
    setLocation("finding");
    setReport("waiting");
    setOpen(true);
    dialog.current?.showModal();

    try {
      siren.current = createSiren();
    } catch {
      setSound(false); // no audio on this device; everything else still works
    }

    const position = getCurrentLocation();
    position.then((found) => {
      if (run.current === current) setLocation(found);
    });

    let left = COUNTDOWN;
    timer.current = setInterval(async () => {
      setSecondsLeft(--left);
      if (left > 0) return;
      clearInterval(timer.current);
      if (!silent.current) siren.current?.start();

      // Without a real position, send nothing: this changes live risk scores,
      // so a placeholder would mark the wrong streets as dangerous.
      const found = await position;
      if (!found || run.current !== current) return;
      const saved = await sendReport(found);
      if (run.current === current) setReport(saved ? "saved" : "failed");
    }, 1000);
  };

  const close = () => {
    endRun();
    setOpen(false);
  };

  const setSiren = (on: boolean) => {
    silent.current = !on;
    setSound(on);
    if (!on) siren.current?.stop();
    else if (secondsLeft === 0) siren.current?.start();
  };

  if (!user && !open) return null;

  const counting = secondsLeft > 0;

  return (
    <>
      <button
        onClick={start}
        aria-label="SOS, get emergency help"
        className="sos-button fixed bottom-5 right-5 z-40 size-16 rounded-full border-3 border-white bg-sos shadow-float text-lg font-bold text-white transition hover:bg-sos-dark"
      >
        SOS
      </button>

      {/* Closing also covers the Escape key */}
      <dialog
        ref={dialog}
        onClose={close}
        aria-labelledby="sos-title"
        className="m-auto max-h-dvh w-full max-w-lg overflow-y-auto bg-white p-5 text-ink backdrop:bg-ink/80 max-sm:h-dvh max-sm:max-w-none sm:max-h-[95dvh] sm:rounded-2xl sm:p-8"
      >
        <h2 id="sos-title" className="title">Get help</h2>
        <p className="mt-2 text-muted">SafeSaathi can&apos;t call for you. Tap to call or send a message.</p>

        <a
          href="tel:112"
          onClick={() => setSiren(false)} // so you can be heard on the phone
          className="mt-5 btn flex min-h-16 justify-center rounded-xl bg-sos px-4 text-2xl font-bold text-white transition hover:bg-sos-dark"
        >
          Call 112
        </a>
        {contact.phone ? (
          <a
            href={whatsAppAlertLink(contact.phone, location === "finding" ? null : location)}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary mt-3 min-h-14 w-full text-lg"
          >
            Send {contact.name} a WhatsApp message
          </a>
        ) : (
          <p className="mt-3 text-muted">You haven&apos;t added an emergency contact. You can do that on the home page.</p>
        )}

        <div className="mt-6 flex items-center justify-between gap-4 border-y border-line py-4">
          <p className="font-semibold">
            {counting && sound && `Siren starts in ${secondsLeft}`}
            {!counting && sound && "Siren is on"}
            {!sound && "Siren is off"}
          </p>
          <button onClick={() => setSiren(!sound)} className="btn btn-plain">
            {sound ? (counting ? "Stay silent" : "Turn siren off") : "Turn siren on"}
          </button>
        </div>

        <p role="status" className="mt-4">
          {location === "finding" && "Finding your location…"}
          {location === null && "We can't get your location. Tell people where you are."}
          {location && location !== "finding" && (
            <>
              You are at {location.lat.toFixed(5)}, {location.lon.toFixed(5)}.{" "}
              {report === "waiting" && "This place will be added to the risk map."}
              {report === "saved" && "This place was sent to the risk map. That doesn't alert the police."}
              {report === "failed" && "We couldn't add this place to the risk map."}
            </>
          )}
        </p>

        <h3 className="mb-2 mt-6 font-semibold">Other numbers</h3>
        <ul className="grid grid-cols-3 gap-3">
          {OTHER_NUMBERS.map(({ name, number }) => (
            <li key={number}>
              <a
                href={`tel:${number}`}
                onClick={() => setSiren(false)}
                className="block h-full rounded-xl bg-surface p-3.5 transition-colors hover:bg-line"
              >
                <span className="block text-2xl font-bold">{number}</span>
                <span className="text-sm">{name}</span>
              </a>
            </li>
          ))}
        </ul>

        <button onClick={() => dialog.current?.close()} className="btn btn-plain mt-6 w-full">I&apos;m safe, close this</button>
      </dialog>
    </>
  );
}
