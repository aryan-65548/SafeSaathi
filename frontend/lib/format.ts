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
