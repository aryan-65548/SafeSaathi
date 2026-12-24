/** The reason a request was refused. Validation problems arrive as a list. */
export async function refusalReason(res: Response, fallback: string): Promise<string> {
  const detail = (await res.json().catch(() => null))?.detail;
  if (Array.isArray(detail)) {
    return detail.map((problem: { msg: string }) => problem.msg.replace("Value error, ", "")).join(". ");
  }
  return typeof detail === "string" ? detail : fallback;
}
