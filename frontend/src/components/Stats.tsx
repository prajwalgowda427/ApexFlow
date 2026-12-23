const stats = [
  { value: '50K+', label: 'Tickets tracked monthly' },
  { value: '99.9%', label: 'Uptime SLA' },
  { value: '200+', label: 'Integrations' },
  { value: '10x', label: 'Faster resolution' },
]

export function Stats() {
  return (
    <section className="relative border-y border-af-border bg-af-surface/60">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid grid-cols-2 gap-8 text-center md:grid-cols-4">
          {stats.map((stat) => (
            <div key={stat.label}>
              <div className="text-3xl font-extrabold tracking-tight text-gradient md:text-4xl">
                {stat.value}
              </div>
              <p className="mt-1.5 text-sm font-medium text-af-muted">{stat.label}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Stats
