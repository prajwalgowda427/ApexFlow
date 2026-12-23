import { FolderPlus, ListPlus, Rocket } from 'lucide-react'

const steps = [
  {
    step: '01',
    icon: FolderPlus,
    title: 'Create your project',
    description: 'Set up your workspace, invite team members, and choose your workflow — Kanban, Scrum, or ITIL.',
  },
  {
    step: '02',
    icon: ListPlus,
    title: 'Add tickets',
    description: 'Create IT incidents, developer stories, QA bugs, and tasks. Assign owners, priorities, and due dates.',
  },
  {
    step: '03',
    icon: Rocket,
    title: 'Run your sprint',
    description: 'Drag tickets across the board, track velocity, and close cycles with built-in reporting.',
  },
]

export function HowItWorks() {
  return (
    <section id="how-it-works" className="relative border-y border-af-border bg-af-surface-2/50 py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <span className="eyebrow">Workflow</span>
          <h2 className="section-title mt-4">From backlog to production</h2>
          <p className="section-subtitle !mb-0">
            ApexFlow guides your team through every stage of the delivery cycle.
          </p>
        </div>
        <div className="relative grid gap-6 md:grid-cols-3">
          <div
            aria-hidden="true"
            className="absolute left-[16%] right-[16%] top-12 hidden h-px bg-gradient-to-r from-transparent via-af-primary/40 to-transparent md:block"
          />
          {steps.map((step) => (
            <div key={step.step} className="card relative p-7 transition-all duration-300 hover:-translate-y-1 hover:shadow-af-md">
              <div className="mb-6 flex items-center justify-between">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-af-grad text-white shadow-af-glow">
                  <step.icon className="h-5 w-5" />
                </span>
                <span className="font-mono text-3xl font-bold text-af-border-strong">{step.step}</span>
              </div>
              <h3 className="mb-2.5 text-xl font-semibold text-af-ink">{step.title}</h3>
              <p className="text-sm leading-relaxed text-af-body">{step.description}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default HowItWorks
