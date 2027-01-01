import { RISK_LEVELS, RISK_OPACITY } from "@/components/RouteMap";

/** What the colours on a map mean, in its top left corner. `failed` when there are none to explain. */
export default function RiskKey({ failed }: { failed: boolean }) {
  return (
    <div className="floating absolute left-3 top-3 px-4 py-2.5">
      {failed ? (
        <p>Risk areas can&apos;t be loaded right now.</p>
      ) : (
        <>
          <p className="font-semibold">Reported risk</p>
          <ul className="flex gap-4">
            {[...RISK_LEVELS].reverse().map(({ name, color }) => (
              <li key={name} className="flex items-center gap-1.5">
                <span className="size-3.5 rounded-sm" style={{ background: color, opacity: RISK_OPACITY }} />
                {name}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
