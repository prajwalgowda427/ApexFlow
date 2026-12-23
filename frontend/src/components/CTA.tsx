import { ArrowRight, MessageSquare } from 'lucide-react'
import { Link } from 'react-router-dom'
import { LogoMark } from '@/components/Logo'

export function CTA() {
  return (
    <section id="cta" className="py-20 lg:py-24">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="relative overflow-hidden rounded-3xl bg-slate-950 px-6 py-16 text-center shadow-af-lg sm:px-12 lg:py-20">
          {/* Decorative background */}
          <div aria-hidden="true" className="pointer-events-none absolute inset-0">
            <div className="absolute inset-0 bg-grid opacity-[0.12]" />
            <div className="absolute -left-24 -top-24 h-80 w-80 rounded-full bg-indigo-500/40 blur-[100px]" />
            <div className="absolute -bottom-32 -right-16 h-96 w-96 rounded-full bg-cyan-500/30 blur-[110px]" />
            <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-indigo-400/60 to-transparent" />
          </div>
          <div className="relative z-10 mx-auto max-w-2xl">
            <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl border border-white/10 bg-white/5 shadow-af-glow backdrop-blur">
              <LogoMark size={40} />
            </div>
            <h2 className="mb-4 text-3xl font-extrabold tracking-tight text-white md:text-5xl">
              Ready to <span className="bg-gradient-to-r from-indigo-300 to-cyan-300 bg-clip-text text-transparent">flow?</span>
            </h2>
            <p className="mx-auto mb-9 max-w-xl text-base leading-relaxed text-slate-300 md:text-lg">
              Join thousands of teams shipping better software with ApexFlow.
              Start free today — upgrade only when your team grows.
            </p>
            <div className="flex flex-col justify-center gap-3 sm:flex-row">
              <Link
                to="/register"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-semibold text-slate-900 shadow-lg transition-all hover:-translate-y-0.5 hover:bg-slate-100 active:translate-y-0"
              >
                Start free trial
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="mailto:sales@apexflow.io"
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-white/20 bg-white/5 px-6 py-3 text-sm font-semibold text-white backdrop-blur transition-all hover:-translate-y-0.5 hover:bg-white/10 active:translate-y-0"
              >
                <MessageSquare className="h-4 w-4" />
                Talk to sales
              </a>
            </div>
            <p className="mt-6 text-xs text-slate-400">
              Free forever for small teams · No credit card required · Cancel anytime
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}

export default CTA
