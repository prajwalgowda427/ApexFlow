import React from 'react'
import { Link, useInRouterContext } from 'react-router-dom'

type SafeLinkProps = {
  to: string
  className?: string
  children?: React.ReactNode
  onClick?: React.MouseEventHandler<HTMLAnchorElement>
  title?: string
  'aria-label'?: string
}

/**
 * Router `<Link>` when inside a Router, plain `<a>` otherwise.
 * Keeps pages usable in isolated component tests that do not mount a Router.
 */
export function SafeLink({ to, ...rest }: SafeLinkProps) {
  const inRouter = useInRouterContext()
  if (inRouter) {
    return <Link to={to} {...rest} />
  }
  return <a href={to} {...rest} />
}

export default SafeLink
