import { Quote, Star } from 'lucide-react'

const testimonials = [
  {
    name: 'Sarah Chen',
    role: 'Engineering Manager',
    company: 'TechFlow Inc.',
    initials: 'SC',
    accent: 'from-indigo-500 to-violet-500',
    content: 'ApexFlow replaced Jira for our team. The sprint planning is intuitive, and our QA team finally has a proper bug workflow.',
  },
  {
    name: 'Marcus Rivers',
    role: 'CTO',
    company: 'DevStudio',
    initials: 'MR',
    accent: 'from-cyan-500 to-sky-500',
    content: 'We went from three tools to one. IT tickets, dev stories, and bugs are all in ApexFlow. Huge time saver.',
  },
  {
    name: 'Elena Petrov',
    role: 'QA Lead',
    company: 'ScaleUp Systems',
    initials: 'EP',
    accent: 'from-amber-500 to-orange-500',
    content: 'The bug tracking with severity levels and reproduction steps has cut our regression time in half.',
  },
]

export function Testimonials() {
  return (
    <section className="py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <span className="eyebrow">Customers</span>
          <h2 className="section-title mt-4">Loved by teams that ship</h2>
          <p className="section-subtitle !mb-0">See what engineering and QA leaders are saying.</p>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {testimonials.map((t) => (
            <figure key={t.name} className="feature-card flex flex-col">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-0.5 text-amber-400" aria-label="5 out of 5 stars">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <Star key={star} className="h-4 w-4 fill-current" />
                  ))}
                </div>
                <Quote className="h-6 w-6 text-af-primary/25" />
              </div>
              <blockquote className="mb-6 flex-1 text-sm leading-relaxed text-af-body">
                “{t.content}”
              </blockquote>
              <figcaption className="flex items-center gap-3">
                <span className={`inline-flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br ${t.accent} text-xs font-bold text-white`}>
                  {t.initials}
                </span>
                <span>
                  <span className="block text-sm font-semibold text-af-ink">{t.name}</span>
                  <span className="block text-xs text-af-muted">{t.role}, {t.company}</span>
                </span>
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
    </section>
  )
}

export default Testimonials
