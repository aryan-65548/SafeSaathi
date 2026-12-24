export const REPORTING_API = process.env.NEXT_PUBLIC_REPORTING_API || "http://localhost:8003";

export const CATEGORIES = ["sexual-assault", "assault", "stalking", "theft", "eve-teasing", "harassment"];

export interface Report {
  id: number;
  category: string;
  severity: number;
  lat: number;
  lon: number;
  redacted_text: string;
  upvotes: number;
  downvotes: number;
  my_vote: -1 | 0 | 1;
  occurred_at: string;
}

/** The reason a request was refused. Validation problems arrive as a list. */
export async function refusalReason(res: Response, fallback: string): Promise<string> {
  const detail = (await res.json().catch(() => null))?.detail;
  if (Array.isArray(detail)) {
    return detail.map((problem: { msg: string }) => problem.msg.replace("Value error, ", "")).join(". ");
  }
  return typeof detail === "string" ? detail : fallback;
}
