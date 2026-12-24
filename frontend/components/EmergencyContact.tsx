"use client";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { useSaveProfile } from "@/lib/profile";
import { getCurrentLocation, toWhatsAppNumber, whatsAppAlertLink, type Location } from "@/lib/sos";

export default function EmergencyContact() {
  const { user } = useAuth();
  const { save, saving, error, setError } = useSaveProfile();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState<Location | null>(null);

  const saved = user?.angel_name && user?.angel_phone;

  useEffect(() => {
    if (saved) getCurrentLocation().then(setLocation);
  }, [saved]);

  const startEditing = () => {
    setName(user?.angel_name || "");
    setPhone(user?.angel_phone || "");
    setError("");
    setEditing(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    // With the country code, so a wrong number is noticed now and not in an emergency
    const digits = toWhatsAppNumber(phone).length;
    if (digits < 11 || digits > 15) {
      setError("That phone number doesn't look complete. For example: 98765 43210");
      return;
    }
    if (await save({ angel_name: name.trim(), angel_phone: phone.trim() })) setEditing(false);
  };

  if (editing) {
    return (
      <section>
        <h2 className="text-2xl font-bold">Emergency contact</h2>
        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label htmlFor="contact-name" className="label">Name</label>
            <input id="contact-name" required className="field" value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div>
            <label htmlFor="contact-phone" className="label">WhatsApp number</label>
            <input
              id="contact-phone"
              type="tel"
              required
              className="field"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
          {error && <p role="alert" className="font-medium">{error}</p>}
          <div className="flex gap-3">
            <button type="submit" disabled={saving} className="btn btn-primary">{saving ? "Saving…" : "Save"}</button>
            <button type="button" onClick={() => setEditing(false)} className="btn btn-plain">Cancel</button>
          </div>
        </form>
      </section>
    );
  }

  return (
    <section>
      <h2 className="text-2xl font-bold">Emergency contact</h2>
      {saved ? (
        <>
          <p className="mt-3 text-lg font-semibold">{user.angel_name}</p>
          <p className="text-muted">{user.angel_phone}</p>
          <a
            href={whatsAppAlertLink(user.angel_phone!, location)}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary mt-4 w-full"
          >
            Ask {user.angel_name} for help
          </a>
          <p className="mt-2 text-muted">
            {location
              ? "Opens WhatsApp with a message and your location. You press send."
              : "Opens WhatsApp with a message. Turn on location to include where you are."}
          </p>
          <button onClick={startEditing} className="link mt-4">Change contact</button>
        </>
      ) : (
        <>
          <p className="mt-3">
            Choose someone you trust. If you need help, you can send them your location in two taps.
          </p>
          <button onClick={startEditing} className="btn btn-primary mt-4 w-full">Add a contact</button>
        </>
      )}
    </section>
  );
}
