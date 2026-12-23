export interface Location {
  lat: number;
  lon: number;
}

const SOS_EVENT = "safesaathi:sos";

/** Opens the SOS screen, which is mounted once in the root layout. */
export function openSos() {
  window.dispatchEvent(new Event(SOS_EVENT));
}

export function onOpenSos(handler: () => void) {
  window.addEventListener(SOS_EVENT, handler);
  return () => window.removeEventListener(SOS_EVENT, handler);
}

/** The device's position, or null. Never a placeholder: help could be sent to the wrong place. */
export function getCurrentLocation(): Promise<Location | null> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      (position) => resolve({ lat: position.coords.latitude, lon: position.coords.longitude }),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  });
}

/** wa.me needs digits only, with a country code. Numbers without one are assumed to be Indian. */
export function toWhatsAppNumber(phone: string) {
  const digits = phone.replace(/\D/g, "");
  if (phone.trim().startsWith("+")) return digits;
  if (digits.startsWith("00")) return digits.slice(2);
  const local = digits.replace(/^0/, "");
  return local.length === 10 ? `91${local}` : digits;
}

export function whatsAppAlertLink(phone: string, location: Location | null) {
  const where = location
    ? `📍 My location when I sent this: https://www.google.com/maps?q=${location.lat.toFixed(6)},${location.lon.toFixed(6)}`
    : "I couldn't get my location. Please call me.";
  const message = `🚨 EMERGENCY 🚨\n\nI am in danger and need help immediately!\n\n${where}`;
  return `https://wa.me/${toWhatsAppNumber(phone)}?text=${encodeURIComponent(message)}`;
}
