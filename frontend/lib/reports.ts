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
