import { Moon, Sun } from 'lucide-react'
import { useTheme } from '@/context/ThemeContext'
import { cn } from '@/lib/utils'

export function ThemeToggle({
  className,
  label = 'Toggle colour theme',
}: {
  className?: string
  label?: string
}) {
  const { resolvedTheme, toggleTheme } = useTheme()
  const isDark = resolvedTheme === 'dark'

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      className={cn(
        'relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-af-border bg-af-surface text-af-body transition-all hover:text-af-primary hover:border-af-primary/40 hover:bg-af-surface-2 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-af-primary/20 active:scale-95',
        className,
      )}
    >
      {isDark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
    </button>
  )
}

export default ThemeToggle
