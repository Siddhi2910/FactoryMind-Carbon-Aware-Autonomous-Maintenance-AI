import Link from "next/link";

export default function HomePage() {
  return (
    <main className="min-h-screen flex items-center justify-center p-8">
      <div className="max-w-2xl w-full bg-[hsl(var(--card))] border border-[hsl(var(--border))] rounded-xl p-8">
        <div className="text-sm text-[hsl(var(--muted-foreground))]">FactoryMind</div>
        <h1 className="text-3xl font-semibold mt-2">Carbon-Aware Autonomous Maintenance</h1>
        <p className="text-[hsl(var(--muted-foreground))] mt-3">
          Realtime predictive maintenance + multi-agent decision intelligence optimizing risk, downtime, and carbon impact.
        </p>
        <div className="mt-6">
          <Link
            href="/login"
            className="inline-flex items-center justify-center rounded-md bg-[hsl(var(--primary))] px-4 py-2 text-sm font-medium text-[hsl(var(--primary-foreground))]"
          >
            Enter demo
          </Link>
        </div>
      </div>
    </main>
  );
}

