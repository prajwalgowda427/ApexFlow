import { Check } from 'lucide-react'
import { Link } from 'react-router-dom'

const plans = [
  {
    name: 'Starter',
    price: '$0',
    period: '/month',
    description: 'For small teams getting started',
    features: ['Up to 5 users', 'Unlimited projects', 'Kanban boards', 'Basic reporting', 'Community support'],
    highlighted: false,
    button: 'Get started',
    to: '/register',
  },
  {
    name: 'Professional',
    price: '$9',
    period: '/user/month',
    description: 'For growing engineering teams',
    features: ['Unlimited users', 'Sprints & backlog', 'Bug & QA tracking', 'Advanced reporting', 'SLA tracking', 'Email support', 'Integrations'],
    highlighted: true,
    button: 'Start free trial',
    to: '/register',
  },
  {
    name: 'Enterprise',
    price: 'Custom',
    period: '',
    description: 'For large organizations',
    features: ['Everything in Pro', 'SSO / SAML', 'Audit logs', 'Custom workflows', 'Data residency', 'Dedicated support', 'Self-hosted option'],
    highlighted: false,
    button: 'Contact sales',
    to: '/#cta',
  },
]

export function Pricing() {
  return (
    <section id="pricing" className="relative border-t border-af-border bg-af-surface-2/50 py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <span className="eyebrow">Pricing</span>
          <h2 className="section-title mt-4">Simple, transparent pricing</h2>
          <p className="section-subtitle !mb-0">
            Start free. Scale when you're ready. No credit card required.
          </p>
        </div>
        <div className="grid items-stretch gap-6 md:grid-cols-3">
          {plans.map((plan) => (
            <div
              key={plan.name}
              className={`relative flex flex-col rounded-3xl border p-7 transition-all duration-300 ${
                plan.highlighted
                  ? 'border-af-primary/50 bg-af-surface shadow-af-glow md:-translate-y-3'
                  : 'border-af-border bg-af-surface shadow-af-sm hover:-translate-y-1 hover:border-af-primary/30 hover:shadow-af-md'
              }`}
            >
              {plan.highlighted && (
                <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-af-grad px-3.5 py-1 text-[11px] font-bold uppercase tracking-wider text-white shadow-af-md">
                  Most popular
                </span>
              )}
              <div className="mb-1 flex items-center justify-between">
                <h3 className="text-lg font-semibold text-af-ink">{plan.name}</h3>
                {plan.highlighted && (
                  <span className="rounded-full bg-af-primary/10 px-2.5 py-0.5 text-[11px] font-semibold text-af-primary">
                    Best value
                  </span>
                )}
              </div>
              <div className="mb-3 flex items-baseline gap-1">
                <span className="text-4xl font-extrabold tracking-tight text-af-ink">{plan.price}</span>
                <span className="text-sm text-af-muted">{plan.period}</span>
              </div>
              <p className="mb-7 text-sm text-af-body">{plan.description}</p>
              <ul className="mb-8 flex-1 space-y-3">
                {plan.features.map((feature) => (
                  <li key={feature} className="flex items-center gap-2.5 text-sm text-af-body">
                    <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-af-success/15 text-af-success">
                      <Check className="h-3 w-3" strokeWidth={3} />
                    </span>
                    {feature}
                  </li>
                ))}
              </ul>
              <Link
                to={plan.to}
                className={plan.highlighted ? 'btn-primary w-full' : 'btn-outline w-full'}
              >
                {plan.button}
              </Link>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Pricing
