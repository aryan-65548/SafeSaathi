import type { RouteStep } from "@/lib/routing";

/** "eve-teasing" -> "Eve-teasing", "sexual-assault" -> "Sexual assault" */
export function categoryName(category: string) {
  const words = category === "eve-teasing" ? category : category.replace(/-/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Reports only carry the hour, to protect whoever sent them, so this doesn't suggest more. */
export function incidentTime(iso: string) {
  const time = new Date(iso);
  const day = time.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  const hour = time.toLocaleTimeString("en-IN", { hour: "numeric", hour12: true });
  return `${day}, around ${hour}`;
}

/** "[REDACTED_NAME]" -> "[name hidden]" */
export function readableText(redacted: string) {
  return redacted.replace(/\[REDACTED_(\w+)\]/g, (_, kind: string) => `[${kind.toLowerCase()} hidden]`);
}

export function distance(metres: number) {
  return metres < 1000 ? `${Math.max(10, Math.round(metres / 10) * 10)} m` : `${(metres / 1000).toFixed(1)} km`;
}

const TURNS: Record<RouteStep["turn"], { arrow: string; words: string }> = {
  start: { arrow: "●", words: "Start" },
  straight: { arrow: "↑", words: "Go straight" },
  left: { arrow: "←", words: "Turn left" },
  right: { arrow: "→", words: "Turn right" },
  uturn: { arrow: "↶", words: "Make a U-turn" },
  arrive: { arrow: "⚑", words: "You arrive" }
};

/** What to do at a step. Roads without a name come back as their OpenStreetMap type, such as "living_street". */
export function instruction({ turn, street }: RouteStep) {
  const { arrow, words } = TURNS[turn];
  const unnamed = turn === "arrive" || /^[a-z_ ]+$/.test(street);
  return { arrow, words: unnamed ? words : `${words} on ${street}` };
}
