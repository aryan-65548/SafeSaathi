# SafeSaathi frontend

Next.js app for SafeSaathi. Setup for the whole project is in the [main README](../README.md).

```bash
npm install
npm run dev     # http://localhost:3000
npm run lint
npm run build   # also type checks
```

| Folder | What is in it |
|---|---|
| `app/` | One folder per page, the login session (`context/AuthContext.tsx`) and the colours and shared styles (`globals.css`) |
| `components/` | The parts the pages are made of |
| `lib/` | Service addresses, data types and helpers |

`public/surat-roads.svg` is drawn from OpenStreetMap data (© OpenStreetMap contributors, ODbL).
Red is only used for emergencies.
